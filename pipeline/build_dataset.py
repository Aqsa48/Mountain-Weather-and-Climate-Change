"""
ClimateShift-75: build a global, quality-controlled, 76-year (1950-2025) daily
weather-station dataset plus climate-change indices from open, online sources.

Sources (all fetched live, nothing hand-edited):
  * NOAA NCEI GHCN-Daily v3  (station observations, public domain)
  * NOAA GML Mauna Loa CO2 monthly means
  * NASA GISS GISTEMP v4 global land+ocean temperature anomaly
  * NOAA PSL Oceanic Nino Index (ENSO)

Usage:
    python pipeline/build_dataset.py            # full build
    python pipeline/build_dataset.py --max-candidates 40   # quick test build

Outputs land in ./output (see README.md for the data dictionary).
"""
from __future__ import annotations

import argparse
import gzip
import io
import json
import math
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
STATION_DIR = RAW / "by_station"
OUT = ROOT / "output"

GHCN = "https://www.ncei.noaa.gov/pub/data/ghcn/daily"
CO2_URL = "https://gml.noaa.gov/webdata/ccgg/trends/co2/co2_mm_mlo.csv"
GISTEMP_URL = "https://data.giss.nasa.gov/gistemp/tabledata_v4/GLB.Ts+dSST.csv"
ONI_URL = "https://psl.noaa.gov/data/correlation/oni.data"

START_YEAR, END_YEAR = 1950, 2025
BASE_START, BASE_END = 1961, 1990          # WMO reference period for percentiles/anomalies
EARLY, LATE = (1951, 1980), (1996, 2025)    # "then vs now" comparison windows
CELL_DEG = 3.0                              # one station per 3x3 degree cell
CANDIDATES_PER_CELL = 4
MIN_DAYS_VALID_YEAR = 330                   # a year counts as complete with >= 330 obs
MAX_STEP_TAVG_C = 4.0                       # homogeneity: max detrended 10y-vs-10y jump in mean temp
MAX_STEP_DTR_C = 2.0                        # homogeneity: max 10y-vs-10y jump in diurnal range
ELEMENTS = ["TMAX", "TMIN", "PRCP", "SNOW", "SNWD"]
HEADERS = {"User-Agent": "climateshift-75-dataset-builder/1.0"}


# --------------------------------------------------------------------------- io
def fetch(url: str, dest: Path, retries: int = 4) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(retries):
        try:
            r = requests.get(url, headers=HEADERS, timeout=120)
            r.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(r.content)
            tmp.rename(dest)
            return dest
        except Exception as exc:  # noqa: BLE001
            if attempt == retries - 1:
                raise RuntimeError(f"failed {url}: {exc}") from exc
            time.sleep(2 ** attempt)
    return dest


def load_station_meta() -> pd.DataFrame:
    fetch(f"{GHCN}/ghcnd-stations.txt", RAW / "ghcnd-stations.txt")
    fetch(f"{GHCN}/ghcnd-countries.txt", RAW / "ghcnd-countries.txt")
    colspecs = [(0, 11), (12, 20), (21, 30), (31, 37), (38, 40), (41, 71), (72, 75), (76, 79), (80, 85)]
    names = ["station_id", "latitude", "longitude", "elevation_m", "state", "name", "gsn_flag", "hcn_crn_flag", "wmo_id"]
    st = pd.read_fwf(RAW / "ghcnd-stations.txt", colspecs=colspecs, names=names, dtype=str)
    for c in ["latitude", "longitude", "elevation_m"]:
        st[c] = pd.to_numeric(st[c], errors="coerce")
    st.loc[st["elevation_m"] <= -999, "elevation_m"] = np.nan
    st["country_code"] = st["station_id"].str[:2]
    countries = pd.read_fwf(RAW / "ghcnd-countries.txt", colspecs=[(0, 2), (3, 64)], names=["country_code", "country"], dtype=str)
    st = st.merge(countries, on="country_code", how="left")
    st["country"] = st["country"].str.replace(r"\s*\[.*\]$", "", regex=True).str.strip()
    st["name"] = st["name"].str.strip().str.title()
    return st


def select_candidates(meta: pd.DataFrame, max_candidates: int | None) -> pd.DataFrame:
    fetch(f"{GHCN}/ghcnd-inventory.txt", RAW / "ghcnd-inventory.txt")
    inv = pd.read_csv(RAW / "ghcnd-inventory.txt", sep=r"\s+", header=None,
                      names=["station_id", "lat", "lon", "element", "first", "last"])
    core = inv[inv["element"].isin(["TMAX", "TMIN", "PRCP"])]
    ok = core[(core["first"] <= START_YEAR) & (core["last"] >= END_YEAR)]
    ids = ok.groupby("station_id")["element"].nunique()
    ids = ids[ids == 3].index
    has_snow = set(inv[(inv["element"] == "SNWD") & (inv["last"] >= END_YEAR)]["station_id"])

    c = meta[meta["station_id"].isin(ids)].copy()
    c["cell"] = (np.floor(c["latitude"] / CELL_DEG).astype(int).astype(str) + "_" +
                 np.floor(c["longitude"] / CELL_DEG).astype(int).astype(str))
    # priority: GCOS Surface Network > WMO-registered > US HCN/CRN > rest; then has snow depth
    c["priority"] = ((c["gsn_flag"] == "GSN") * 4 + c["wmo_id"].notna() * 2 +
                     c["hcn_crn_flag"].isin(["HCN", "CRN"]) * 1 + c["station_id"].isin(has_snow) * 0.5)
    c = c.sort_values(["cell", "priority"], ascending=[True, False])
    c = c.groupby("cell").head(CANDIDATES_PER_CELL)
    if max_candidates:
        c = c.sample(min(max_candidates, len(c)), random_state=42)
    return c.reset_index(drop=True)


def download_stations(ids: list[str]) -> None:
    def one(sid: str):
        return fetch(f"{GHCN}/by_station/{sid}.csv.gz", STATION_DIR / f"{sid}.csv.gz")

    done = 0
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(one, s): s for s in ids}
        for f in as_completed(futs):
            done += 1
            try:
                f.result()
            except Exception as exc:  # noqa: BLE001
                print(f"  ! {exc}", file=sys.stderr)
            if done % 50 == 0 or done == len(ids):
                print(f"  downloaded {done}/{len(ids)}")


# ---------------------------------------------------------------- per station
def read_station(sid: str) -> pd.DataFrame | None:
    path = STATION_DIR / f"{sid}.csv.gz"
    if not path.exists():
        return None
    df = pd.read_csv(path, header=None, usecols=[0, 1, 2, 3, 5],
                     names=["station_id", "date", "element", "value", "qflag"],
                     dtype={"date": str, "element": str, "qflag": str})
    df = df[df["element"].isin(ELEMENTS)]
    df = df[df["qflag"].isna()]                         # drop anything that failed NOAA QC
    df["date"] = pd.to_datetime(df["date"], format="%Y%m%d")
    df = df[(df["date"].dt.year >= START_YEAR) & (df["date"].dt.year <= END_YEAR)]
    if df.empty:
        return None
    wide = df.pivot_table(index="date", columns="element", values="value", aggfunc="first")
    for e in ELEMENTS:
        if e not in wide:
            wide[e] = np.nan
    out = pd.DataFrame(index=wide.index)
    out["tmax_c"] = wide["TMAX"] / 10.0
    out["tmin_c"] = wide["TMIN"] / 10.0
    out["prcp_mm"] = wide["PRCP"] / 10.0
    out["snowfall_mm"] = wide["SNOW"].astype(float)
    out["snow_depth_cm"] = wide["SNWD"] / 10.0
    # physical sanity checks on top of NOAA QC
    bad_t = (out["tmax_c"] < out["tmin_c"]) | (out["tmax_c"].abs() > 60) | (out["tmin_c"].abs() > 90)
    out.loc[bad_t, ["tmax_c", "tmin_c"]] = np.nan
    out.loc[(out["prcp_mm"] < 0) | (out["prcp_mm"] > 1000), "prcp_mm"] = np.nan
    out.loc[(out["snow_depth_cm"] < 0) | (out["snow_depth_cm"] > 2000), "snow_depth_cm"] = np.nan
    out["tavg_c"] = (out["tmax_c"] + out["tmin_c"]) / 2.0
    out = out.reset_index()
    out.insert(0, "station_id", sid)
    return out


def year_counts(d: pd.DataFrame) -> pd.DataFrame:
    y = d["date"].dt.year
    return d[["tmax_c", "tmin_c", "prcp_mm", "snow_depth_cm"]].notna().groupby(y).sum() \
        .reindex(range(START_YEAR, END_YEAR + 1), fill_value=0)


def max_step(s: pd.Series, w: int = 10) -> float:
    """Largest |mean(next w yrs) - mean(previous w yrs)| over all break years."""
    best = 0.0
    for y in range(START_YEAR + w, END_YEAR - w + 2):
        pre, post = s.loc[y - w:y - 1].dropna(), s.loc[y:y + w - 1].dropna()
        if len(pre) >= 6 and len(post) >= 6:
            best = max(best, abs(post.mean() - pre.mean()))
    return round(best, 2)


def homogeneity(d: pd.DataFrame) -> dict:
    """Detect artificial jumps (station moves, instrument changes) in annual series.
    Mean temperature is detrended first so genuine fast (e.g. Arctic) warming is not flagged;
    a jump in the diurnal range (tmax - tmin) is a classic inhomogeneity fingerprint."""
    yc = year_counts(d)
    ok = (yc["tmax_c"] >= MIN_DAYS_VALID_YEAR) & (yc["tmin_c"] >= MIN_DAYS_VALID_YEAR)
    y = d["date"].dt.year
    ann = pd.DataFrame({"tavg": d["tavg_c"].groupby(y).mean(), "dtr": (d["tmax_c"] - d["tmin_c"]).groupby(y).mean()})
    ann = ann.reindex(range(START_YEAR, END_YEAR + 1)).where(ok)
    t = ann["tavg"].dropna()
    if len(t) < 20:
        return {"max_step_detrended_tavg_c": np.nan, "max_step_dtr_c": np.nan}
    x, v = t.index.to_numpy(float), t.to_numpy()
    i, j = np.triu_indices(len(v), 1)
    slope = np.median((v[j] - v[i]) / (x[j] - x[i]))
    return {"max_step_detrended_tavg_c": max_step(ann["tavg"] - slope * (ann.index - 1990)),
            "max_step_dtr_c": max_step(ann["dtr"])}


def coverage(d: pd.DataFrame) -> dict:
    yc = year_counts(d)
    full = yc >= MIN_DAYS_VALID_YEAR
    n_years = END_YEAR - START_YEAR + 1
    t_ok = full["tmax_c"] & full["tmin_c"]
    return {
        **homogeneity(d),
        "years_complete_temp": int(t_ok.sum()),
        "years_complete_prcp": int(full["prcp_mm"].sum()),
        "years_complete_snow_depth": int(full["snow_depth_cm"].sum()),
        "pct_years_complete_temp": round(100 * t_ok.sum() / n_years, 1),
        "early_years_temp": int(t_ok.loc[EARLY[0]:EARLY[1]].sum()),
        "late_years_temp": int(t_ok.loc[LATE[0]:LATE[1]].sum()),
        "first_complete_year": int(t_ok[t_ok].index.min()) if t_ok.any() else None,
        "last_complete_year": int(t_ok[t_ok].index.max()) if t_ok.any() else None,
    }


def network_tier(cov: dict) -> str | None:
    """core: long, continuous, current to END_YEAR-1 (use for headline trends).
    extended: still >= 15 complete years in BOTH the 1951-1980 and 1996-2025 windows,
    reaching at least 2015 - added so data-sparse regions (e.g. Russia) are represented."""
    if cov["last_complete_year"] is None:
        return None
    if not (cov["max_step_detrended_tavg_c"] <= MAX_STEP_TAVG_C and cov["max_step_dtr_c"] <= MAX_STEP_DTR_C):
        return None
    if (cov["pct_years_complete_temp"] >= 80 and cov["years_complete_prcp"] >= 55
            and cov["early_years_temp"] >= 20 and cov["late_years_temp"] >= 25
            and cov["last_complete_year"] >= END_YEAR - 1):
        return "core"
    if (cov["years_complete_temp"] >= 45 and cov["early_years_temp"] >= 15
            and cov["late_years_temp"] >= 15 and cov["last_complete_year"] >= 2015):
        return "extended"
    return None


# ------------------------------------------------------------- climate indices
def doy_percentile(d: pd.DataFrame, col: str, q: float) -> np.ndarray:
    """ETCCDI-style calendar-day percentile from the base period, 5-day window."""
    b = d[(d["date"].dt.year >= BASE_START) & (d["date"].dt.year <= BASE_END)]
    doy = b["date"].dt.day_of_year.clip(upper=365).to_numpy()
    v = b[col].to_numpy()
    thr = np.full(366, np.nan)
    for day in range(1, 366):
        win = ((doy - day + 2) % 365) <= 4      # day-2 .. day+2, wrapping the year
        vals = v[win]
        vals = vals[~np.isnan(vals)]
        if len(vals) >= 50:
            thr[day] = np.percentile(vals, q)
    thr[0] = thr[1]
    return thr


def max_run(mask: np.ndarray) -> int:
    best = run = 0
    for m in mask:
        run = run + 1 if m else 0
        best = max(best, run)
    return best


def annual_indices(d: pd.DataFrame) -> pd.DataFrame:
    d = d.copy()
    d["year"] = d["date"].dt.year
    doy = d["date"].dt.day_of_year.clip(upper=365).to_numpy()
    tx90, tn90 = doy_percentile(d, "tmax_c", 90), doy_percentile(d, "tmin_c", 90)
    tx10, tn10 = doy_percentile(d, "tmax_c", 10), doy_percentile(d, "tmin_c", 10)
    d["tx90"], d["tn90"], d["tx10"], d["tn10"] = tx90[doy], tn90[doy], tx10[doy], tn10[doy]
    yc = year_counts(d)

    rows = []
    for yr, g in d.groupby("year"):
        tx, tn, pr, sd = g["tmax_c"], g["tmin_c"], g["prcp_mm"], g["snow_depth_cm"]
        t_ok = yc.loc[yr, "tmax_c"] >= MIN_DAYS_VALID_YEAR and yc.loc[yr, "tmin_c"] >= MIN_DAYS_VALID_YEAR
        p_ok = yc.loc[yr, "prcp_mm"] >= MIN_DAYS_VALID_YEAR
        s_ok = yc.loc[yr, "snow_depth_cm"] >= MIN_DAYS_VALID_YEAR
        r = {"year": yr, "temp_complete": t_ok, "prcp_complete": p_ok, "snow_complete": s_ok,
             "days_with_temp": int(min(tx.notna().sum(), tn.notna().sum())), "days_with_prcp": int(pr.notna().sum())}
        if t_ok:
            n = (tx.notna() & tn.notna()).sum()
            r.update({
                "tavg_mean_c": g["tavg_c"].mean(), "tmax_mean_c": tx.mean(), "tmin_mean_c": tn.mean(),
                "txx_c": tx.max(), "tnn_c": tn.min(), "txn_c": tx.min(), "tnx_c": tn.max(),
                "dtr_mean_c": (tx - tn).mean(),
                "frost_days": int((tn < 0).sum()), "ice_days": int((tx < 0).sum()),
                "summer_days": int((tx > 25).sum()), "hot_days_35c": int((tx > 35).sum()),
                "tropical_nights": int((tn > 20).sum()),
                "warm_days_pct": 100 * (tx > g["tx90"]).sum() / n,
                "warm_nights_pct": 100 * (tn > g["tn90"]).sum() / n,
                "cool_days_pct": 100 * (tx < g["tx10"]).sum() / n,
                "cool_nights_pct": 100 * (tn < g["tn10"]).sum() / n,
            })
        if p_ok:
            p = pr.fillna(0).to_numpy()
            wet = p >= 1.0
            r.update({
                "prcp_total_mm": pr.sum(), "wet_days": int(wet.sum()),
                "heavy_prcp_days_20mm": int((p >= 20).sum()), "rx1day_mm": pr.max(),
                "rx5day_mm": float(pd.Series(p).rolling(5).sum().max()),
                "sdii_mm_per_wet_day": float(p[wet].mean()) if wet.any() else 0.0,
                "cdd_max_dry_spell_days": max_run(~wet), "cwd_max_wet_spell_days": max_run(wet),
            })
        if s_ok:
            r.update({"snow_cover_days": int((sd >= 1).sum()), "max_snow_depth_cm": sd.max(),
                      "snowfall_total_cm": g["snowfall_mm"].sum() / 10.0 if g["snowfall_mm"].notna().any() else np.nan})
        rows.append(r)
    return pd.DataFrame(rows)


# ------------------------------------------------------------------- trends
def sen_mk(years: np.ndarray, vals: np.ndarray) -> tuple[float, float, int]:
    """Theil-Sen slope (per decade) and Mann-Kendall two-sided p-value."""
    m = ~np.isnan(vals)
    x, y = years[m].astype(float), vals[m].astype(float)
    n = len(y)
    if n < 20:
        return np.nan, np.nan, n
    i, j = np.triu_indices(n, 1)
    slope = np.median((y[j] - y[i]) / (x[j] - x[i])) * 10
    s = np.sign(y[j] - y[i]).sum()
    var = n * (n - 1) * (2 * n + 5) / 18
    z = (s - np.sign(s)) / math.sqrt(var) if s != 0 else 0.0
    p = math.erfc(abs(z) / math.sqrt(2))
    return float(slope), float(p), n


TREND_VARS = ["tavg_mean_c", "tmax_mean_c", "tmin_mean_c", "txx_c", "tnn_c", "frost_days", "summer_days",
              "tropical_nights", "warm_nights_pct", "warm_days_pct", "prcp_total_mm", "rx1day_mm",
              "heavy_prcp_days_20mm", "cdd_max_dry_spell_days", "snow_cover_days", "max_snow_depth_cm"]


def station_trends(ann: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for sid, g in ann.groupby("station_id"):
        g = g.sort_values("year")
        for v in TREND_VARS:
            if v not in g or g[v].notna().sum() < 20:
                continue
            slope, p, n = sen_mk(g["year"].to_numpy(), g[v].to_numpy())
            e = g[(g["year"] >= EARLY[0]) & (g["year"] <= EARLY[1])][v]
            l = g[(g["year"] >= LATE[0]) & (g["year"] <= LATE[1])][v]
            rows.append({"station_id": sid, "variable": v, "n_years": n,
                         "sen_slope_per_decade": slope, "mann_kendall_p": p, "significant_5pct": p < 0.05,
                         "mean_1951_1980": e.mean() if e.notna().sum() >= 15 else np.nan,
                         "mean_1996_2025": l.mean() if l.notna().sum() >= 15 else np.nan})
    t = pd.DataFrame(rows)
    t["change_late_minus_early"] = t["mean_1996_2025"] - t["mean_1951_1980"]
    return t


# --------------------------------------------------------------- global context
def global_context() -> tuple[pd.DataFrame, pd.DataFrame]:
    co2 = pd.read_csv(fetch(CO2_URL, RAW / "co2_mm_mlo.csv"), comment="#")
    co2 = co2.rename(columns={"average": "co2_ppm"})[["year", "month", "co2_ppm"]]
    co2.loc[co2["co2_ppm"] < 0, "co2_ppm"] = np.nan

    g = pd.read_csv(fetch(GISTEMP_URL, RAW / "gistemp_glb.csv"), skiprows=1, na_values=["***"])
    months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    gm = g.melt(id_vars="Year", value_vars=months, var_name="m", value_name="global_temp_anomaly_c")
    gm["month"] = gm["m"].map({m: i + 1 for i, m in enumerate(months)})
    gm = gm.rename(columns={"Year": "year"})[["year", "month", "global_temp_anomaly_c"]]
    gm["global_temp_anomaly_c"] = pd.to_numeric(gm["global_temp_anomaly_c"], errors="coerce")

    lines = fetch(ONI_URL, RAW / "oni.data").read_text().splitlines()
    recs = []
    for ln in lines[1:]:
        parts = ln.split()
        if len(parts) == 13 and parts[0].isdigit():
            for m, v in enumerate(parts[1:], start=1):
                val = float(v)
                recs.append({"year": int(parts[0]), "month": m, "oni_enso_index": np.nan if val < -90 else val})
    oni = pd.DataFrame(recs)

    monthly = gm.merge(co2, on=["year", "month"], how="outer").merge(oni, on=["year", "month"], how="outer")
    monthly = monthly[(monthly["year"] >= START_YEAR) & (monthly["year"] <= END_YEAR)].sort_values(["year", "month"])
    annual = monthly.groupby("year").agg(global_temp_anomaly_c=("global_temp_anomaly_c", "mean"),
                                         co2_ppm=("co2_ppm", "mean"), oni_enso_index=("oni_enso_index", "mean"),
                                         co2_months=("co2_ppm", "count")).reset_index()
    annual.loc[annual["co2_months"] < 10, "co2_ppm"] = np.nan
    annual = annual.drop(columns="co2_months")
    annual["enso_phase"] = np.select([annual["oni_enso_index"] >= 0.5, annual["oni_enso_index"] <= -0.5],
                                     ["El Nino", "La Nina"], "Neutral")
    return monthly.round(3), annual.round(3)


# ---------------------------------------------------------------------- main
def lat_zone(lat: float) -> str:
    a = abs(lat)
    return "tropical" if a < 23.5 else "subtropical" if a < 35 else "temperate" if a < 55 else "subpolar" if a < 66.5 else "polar"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--max-candidates", type=int, default=None, help="limit candidates for a quick test run")
    ap.add_argument("--end-year", type=int, default=END_YEAR, help="last full calendar year to include")
    args = ap.parse_args()
    globals()["END_YEAR"] = args.end_year
    OUT.mkdir(parents=True, exist_ok=True)

    print("1/6 station metadata + candidate selection")
    meta = load_station_meta()
    cand = select_candidates(meta, args.max_candidates)
    print(f"  {len(cand)} candidate stations in {cand['cell'].nunique()} grid cells")

    print("2/6 downloading station files from NOAA")
    download_stations(cand["station_id"].tolist())

    print("3/6 parsing, QC and coverage screening")
    covs, keep = [], {}
    for i, sid in enumerate(cand["station_id"]):
        d = read_station(sid)
        if d is None:
            continue
        c = coverage(d)
        c["station_id"] = sid
        c["network_tier"] = network_tier(c)
        c["passes"] = c["network_tier"] is not None
        covs.append(c)
        if c["passes"]:
            keep[sid] = d
        if (i + 1) % 100 == 0:
            print(f"  screened {i + 1}/{len(cand)}")
    cov = pd.DataFrame(covs).merge(cand[["station_id", "cell", "priority"]], on="station_id")
    cov["tier_rank"] = cov["network_tier"].map({"core": 0, "extended": 1})
    best = (cov[cov["passes"]].sort_values(["cell", "tier_rank", "pct_years_complete_temp", "priority"],
                                           ascending=[True, True, False, False])
            .groupby("cell").head(1))
    chosen = set(best["station_id"])
    print(f"  {len(chosen)} stations pass QC (one per cell):", best["network_tier"].value_counts().to_dict())
    inhom = cov[(cov["max_step_detrended_tavg_c"] > MAX_STEP_TAVG_C) | (cov["max_step_dtr_c"] > MAX_STEP_DTR_C)]
    print(f"  {len(inhom)} candidates rejected by the homogeneity check")

    print("4/6 writing daily + monthly tables")
    daily = pd.concat([keep[s] for s in sorted(chosen)], ignore_index=True)
    num = ["tmax_c", "tmin_c", "tavg_c", "prcp_mm", "snowfall_mm", "snow_depth_cm"]
    daily[num] = daily[num].round(2).astype("float32")
    daily = daily[["station_id", "date", "tmax_c", "tmin_c", "tavg_c", "prcp_mm", "snowfall_mm", "snow_depth_cm"]]
    daily.to_parquet(OUT / "daily_observations.parquet", index=False)
    daily.to_csv(OUT / "daily_observations.csv.gz", index=False, date_format="%Y-%m-%d", compression="gzip")

    daily["year"], daily["month"] = daily["date"].dt.year, daily["date"].dt.month
    monthly = daily.groupby(["station_id", "year", "month"]).agg(
        tmax_mean_c=("tmax_c", "mean"), tmin_mean_c=("tmin_c", "mean"), tavg_mean_c=("tavg_c", "mean"),
        prcp_total_mm=("prcp_mm", "sum"), snow_depth_mean_cm=("snow_depth_cm", "mean"),
        days_with_temp=("tavg_c", "count"), days_with_prcp=("prcp_mm", "count")).reset_index()
    dim = pd.to_datetime(dict(year=monthly["year"], month=monthly["month"], day=1)).dt.days_in_month
    monthly.loc[monthly["days_with_temp"] < dim - 5, ["tmax_mean_c", "tmin_mean_c", "tavg_mean_c"]] = np.nan
    monthly.loc[monthly["days_with_prcp"] < dim - 5, "prcp_total_mm"] = np.nan
    base = monthly[(monthly["year"] >= BASE_START) & (monthly["year"] <= BASE_END)] \
        .groupby(["station_id", "month"])["tavg_mean_c"].mean().rename("tavg_base_1961_1990_c")
    monthly = monthly.join(base, on=["station_id", "month"])
    monthly["tavg_anomaly_c"] = monthly["tavg_mean_c"] - monthly["tavg_base_1961_1990_c"]
    monthly.drop(columns="tavg_base_1961_1990_c").round(2).to_csv(OUT / "monthly_station_climate.csv", index=False)
    del daily

    print("5/6 annual climate indices + trends")
    ann = []
    for s in sorted(chosen):
        a = annual_indices(keep[s])
        a.insert(0, "station_id", s)
        ann.append(a)
    ann = pd.concat(ann, ignore_index=True)
    base = ann[(ann["year"] >= BASE_START) & (ann["year"] <= BASE_END)].groupby("station_id")["tavg_mean_c"].mean()
    ann["tavg_anomaly_vs_1961_1990_c"] = ann["tavg_mean_c"] - ann["station_id"].map(base)
    ann.round(2).to_csv(OUT / "annual_climate_indices.csv", index=False)
    trends = station_trends(ann)
    trends.round(4).to_csv(OUT / "station_trends.csv", index=False)

    st = meta[meta["station_id"].isin(chosen)].merge(cov.drop(columns=["passes", "priority", "cell", "tier_rank"]), on="station_id")
    st["hemisphere"] = np.where(st["latitude"] >= 0, "North", "South")
    st["latitude_zone"] = st["latitude"].apply(lat_zone)
    st["gsn_station"] = st["gsn_flag"].eq("GSN")
    tw = trends[trends["variable"] == "tavg_mean_c"].set_index("station_id")
    st["warming_c_per_decade"] = st["station_id"].map(tw["sen_slope_per_decade"]).round(3)
    st["warming_1951_1980_to_1996_2025_c"] = st["station_id"].map(tw["change_late_minus_early"]).round(2)
    st = st[["station_id", "name", "country", "country_code", "state", "latitude", "longitude", "elevation_m",
             "hemisphere", "latitude_zone", "network_tier", "wmo_id", "gsn_station", "first_complete_year", "last_complete_year",
             "years_complete_temp", "years_complete_prcp", "years_complete_snow_depth", "pct_years_complete_temp",
             "max_step_detrended_tavg_c", "max_step_dtr_c",
             "warming_c_per_decade", "warming_1951_1980_to_1996_2025_c"]]
    st.sort_values(["country", "name"]).to_csv(OUT / "stations.csv", index=False)

    print("6/6 global context (CO2, global temperature, ENSO)")
    gm, ga = global_context()
    gm.to_csv(OUT / "global_context_monthly.csv", index=False)
    ga.to_csv(OUT / "global_context_annual.csv", index=False)

    summary = {
        "built_on": date.today().isoformat(), "period": f"{START_YEAR}-{END_YEAR}",
        "stations": int(len(st)), "countries": int(st["country"].nunique()),
        "stations_by_tier": st["network_tier"].value_counts().to_dict(),
        "daily_rows": int(sum(len(keep[s]) for s in chosen)),
        "median_warming_c_per_decade": float(st["warming_c_per_decade"].median()),
        "share_stations_significant_warming": float(
            ((tw["sen_slope_per_decade"] > 0) & tw["significant_5pct"]).mean()),
    }
    (OUT / "build_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
