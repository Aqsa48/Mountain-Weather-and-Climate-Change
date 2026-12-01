"""
ClimateShift-Alps: 75 years of weather, snow and glaciers in the European Alps (1950-2025).

Combines the national open-data services of the Alpine countries into one harmonised,
quality-controlled station dataset:
  * MeteoSwiss Open Data      - SwissMetNet (SMN), manual precipitation/snow network (NIME),
                                homogenised temperature of the Swiss climate network (NBCN)
  * GeoSphere Austria          - klima-v2-1d daily station data
  * Deutscher Wetterdienst     - daily climate (KL) for the Bavarian Alps
  * Meteo-France               - daily base climatological data, Alpine departments
  * NOAA GHCN-Daily            - Italy, Slovenia, Liechtenstein (no national bulk download)
  * GLAMOS                     - Swiss glacier mass balance
  * NOAA / NASA                - CO2, global temperature, ENSO (from the global pipeline)

Usage:  python alps/pipeline/build_alps.py
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from shapely.geometry import Point, Polygon

HERE = Path(__file__).resolve()
ALPS = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(REPO / "pipeline"))
import build_dataset as bd  # noqa: E402  (shared QC, indices, trends, global context)

RAW = ALPS / "data" / "raw"
OUT = ALPS / "output"
START, END = bd.START_YEAR, bd.END_YEAR          # 1950-2025
EARLY, LATE = bd.EARLY, bd.LATE                  # 1951-1980 vs 1996-2025
HEADERS = bd.HEADERS

# Approximate Alpine Convention perimeter (lon, lat), traced along the foot of the mountains.
ALPS_POLYGON = Polygon([
    (5.20, 43.75), (6.20, 43.65), (7.50, 43.78), (8.20, 44.05), (8.10, 44.35), (7.55, 44.40),
    (7.35, 44.80), (7.40, 45.10), (7.70, 45.40), (8.05, 45.60), (8.80, 45.85), (9.70, 45.80),
    (10.25, 45.62), (10.65, 45.55), (11.05, 45.58), (11.55, 45.70), (12.25, 45.92), (13.20, 46.15),
    (13.65, 45.95), (14.40, 45.95), (15.10, 46.15), (15.65, 46.55), (15.95, 47.05), (16.20, 47.60),
    (16.30, 48.15), (15.20, 48.10), (14.30, 47.92), (13.00, 47.78), (12.10, 47.78), (11.30, 47.68),
    (10.30, 47.62), (9.55, 47.48), (8.60, 47.10), (7.60, 46.78), (6.60, 46.48), (6.05, 46.15),
    (5.75, 45.85), (5.55, 45.40), (5.35, 45.10), (5.15, 44.80), (4.95, 44.30), (5.20, 43.75),
])
FORELAND = ALPS_POLYGON.buffer(0.25)             # ~20-28 km fringe: Alpine foreland
BBOX = FORELAND.bounds


def region_of(lat: float, lon: float) -> str | None:
    p = Point(lon, lat)
    if ALPS_POLYGON.contains(p):
        return "Alps"
    if FORELAND.contains(p):
        return "Alpine foreland"
    return None


def elevation_band(e: float) -> str:
    if pd.isna(e):
        return "unknown"
    return "low (<800 m)" if e < 800 else "mid (800-1500 m)" if e < 1500 else "high (1500-2500 m)" if e < 2500 else "summit (>2500 m)"


def get(url: str, dest: Path, **kw) -> Path:
    if dest.exists() and dest.stat().st_size > 0:
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    for attempt in range(5):
        try:
            r = requests.get(url, headers=HEADERS, timeout=300, **kw)
            if r.status_code == 429:
                time.sleep(int(r.headers.get("retry-after", 30)))
                continue
            r.raise_for_status()
            tmp = dest.with_suffix(dest.suffix + ".part")
            tmp.write_bytes(r.content)
            tmp.rename(dest)
            return dest
        except Exception as exc:  # noqa: BLE001
            if attempt == 4:
                raise RuntimeError(f"failed {url}: {exc}") from exc
            time.sleep(3 * 2 ** attempt)
    return dest


def frame(df: pd.DataFrame) -> pd.DataFrame:
    """Standardise one station's daily frame: date + tmax/tmin/prcp/snow_depth/new_snow, QC'd."""
    out = pd.DataFrame({"date": pd.to_datetime(df["date"]).dt.normalize()})
    for c in ["tmax_c", "tmin_c", "prcp_mm", "snow_depth_cm", "new_snow_cm"]:
        out[c] = pd.to_numeric(df[c], errors="coerce").to_numpy() if c in df else np.nan
    out = out[(out["date"].dt.year >= START) & (out["date"].dt.year <= END)]
    out = out.groupby("date", as_index=False).first().sort_values("date")
    bad = (out["tmax_c"] < out["tmin_c"]) | (out["tmax_c"].abs() > 50) | (out["tmin_c"].abs() > 60)
    out.loc[bad, ["tmax_c", "tmin_c"]] = np.nan
    out.loc[(out["prcp_mm"] < 0) | (out["prcp_mm"] > 600), "prcp_mm"] = np.nan
    out.loc[(out["snow_depth_cm"] < 0) | (out["snow_depth_cm"] > 1500), "snow_depth_cm"] = np.nan
    out.loc[(out["new_snow_cm"] < 0) | (out["new_snow_cm"] > 400), "new_snow_cm"] = np.nan
    out["tavg_c"] = (out["tmax_c"] + out["tmin_c"]) / 2
    out["snowfall_mm"] = out["new_snow_cm"] * 10          # column name expected by bd.annual_indices
    return out.reset_index(drop=True)


# =============================================================== sources
def src_meteoswiss() -> tuple[pd.DataFrame, dict]:
    base = "https://data.geo.admin.ch"
    meta, loaders = [], {}

    def read_ch(urls: list[str], cols: dict) -> pd.DataFrame:
        parts = []
        for u in urls:
            p = get(u, RAW / "ch" / u.split("/")[-1])
            d = pd.read_csv(p, sep=";", encoding="latin1", dtype=str)
            parts.append(d)
        d = pd.concat(parts).drop_duplicates("reference_timestamp", keep="last")
        out = pd.DataFrame({"date": pd.to_datetime(d["reference_timestamp"].str[:10], format="%d.%m.%Y")})
        for src, dst in cols.items():
            out[dst] = pd.to_numeric(d[src], errors="coerce").to_numpy() if src in d else np.nan
        return out

    nbcn_ids = {f["id"] for f in requests.get(f"{base}/api/stac/v1/collections/ch.meteoschweiz.ogd-nbcn/items?limit=100",
                                               headers=HEADERS, timeout=60).json()["features"]}
    for coll, short in [("ogd-smn", "SMN"), ("ogd-nime", "NIME")]:
        m = pd.read_csv(get(f"{base}/ch.meteoschweiz.{coll}/ogd-{coll.split('-')[1]}_meta_stations.csv",
                            RAW / "ch" / f"{coll}_meta_stations.csv"), sep=";", encoding="latin1")
        for _, r in m.iterrows():
            abbr = r["station_abbr"].lower()
            since = pd.to_datetime(r.get("station_data_since"), format="%d.%m.%Y", errors="coerce")
            if pd.isna(since) or since.year > 1965:
                continue
            lat, lon = r["station_coordinates_wgs84_lat"], r["station_coordinates_wgs84_lon"]
            if region_of(lat, lon) is None:
                continue
            sid = f"CH-{short}-{abbr.upper()}"
            urls = [f"{base}/ch.meteoschweiz.{coll}/{abbr}/{coll}_{abbr}_d_{k}.csv" for k in ("historical", "recent")]
            homog = short == "SMN" and abbr in nbcn_ids
            if short == "SMN":
                cols = {"tre200dx": "tmax_c", "tre200dn": "tmin_c", "rre150d0": "prcp_mm", "htoautd0": "snow_depth_cm"}
            else:
                cols = {"rre150d0": "prcp_mm", "hto000d0": "snow_depth_cm", "hns000d0": "new_snow_cm"}

            def load(urls=urls, cols=cols, homog=homog, abbr=abbr):
                d = read_ch(urls, cols)
                if homog:   # replace raw temperature with MeteoSwiss' homogenised series
                    hu = [f"{base}/ch.meteoschweiz.ogd-nbcn/{abbr}/ogd-nbcn_{abbr}_d_{k}.csv" for k in ("historical", "recent")]
                    h = read_ch(hu, {"ths200dx": "tmax_c", "ths200dn": "tmin_c"})
                    d = d.drop(columns=["tmax_c", "tmin_c"]).merge(h, on="date", how="outer")
                return d
            loaders[sid] = load
            meta.append({"station_id": sid, "name": r["station_name"], "country": "Switzerland",
                         "source": f"MeteoSwiss {short}", "latitude": lat, "longitude": lon,
                         "elevation_m": r["station_height_masl"], "homogenized_temperature": homog})
    return pd.DataFrame(meta), loaders


def src_geosphere() -> tuple[pd.DataFrame, dict]:
    api = "https://dataset.api.hub.geosphere.at/v1/station/historical/klima-v2-1d"
    m = requests.get(f"{api}/metadata", headers=HEADERS, timeout=120).json()["stations"]
    rows = []
    for s in m:
        if s["valid_from"][:4] > "1965" or s["valid_to"][:4] < "2025":
            continue
        if region_of(s["lat"], s["lon"]) is None:
            continue
        rows.append({"station_id": f"AT-{s['id']}", "gs_id": s["id"], "name": s["name"], "country": "Austria",
                     "source": "GeoSphere Austria", "latitude": s["lat"], "longitude": s["lon"],
                     "elevation_m": s["altitude"], "homogenized_temperature": False})
    meta = pd.DataFrame(rows)
    params = "tlmax,tlmin,rr,sh,sh_manu,shneu_manu"
    frames = {}
    ids = meta["gs_id"].tolist()
    for i in range(0, len(ids), 10):
        chunk = ids[i:i + 10]
        dest = RAW / "at" / f"klima_{chunk[0]}_{chunk[-1]}.csv"
        url = f"{api}?parameters={params}&station_ids={','.join(map(str, chunk))}&start={START}-01-01&end={END}-12-31&output_format=csv"
        get(url, dest)
        time.sleep(0.3)
        d = pd.read_csv(dest)
        for c in ["rr", "sh", "sh_manu", "shneu_manu"]:
            d.loc[d[c] < 0, c] = 0.0                    # -1 = "no precipitation / no snow"
        d["date"] = d["time"].str[:10]
        d["snow_depth_cm"] = d["sh_manu"].fillna(d["sh"])
        d = d.rename(columns={"tlmax": "tmax_c", "tlmin": "tmin_c", "rr": "prcp_mm", "shneu_manu": "new_snow_cm"})
        for sid, g in d.groupby("station"):
            frames[f"AT-{sid}"] = g
        print(f"  GeoSphere {min(i + 10, len(ids))}/{len(ids)}")
    loaders = {sid: (lambda sid=sid: frames[sid]) for sid in meta["station_id"]}
    return meta.drop(columns="gs_id"), loaders


def src_dwd() -> tuple[pd.DataFrame, dict]:
    base = "https://opendata.dwd.de/climate_environment/CDC/observations_germany/climate/daily/kl/historical/"
    desc = get(base + "KL_Tageswerte_Beschreibung_Stationen.txt", RAW / "de" / "stations.txt").read_text(encoding="latin1")
    listing = requests.get(base, headers=HEADERS, timeout=60).text
    files = {sid: fn for fn, sid in re.findall(r'(tageswerte_KL_(\d{5})_\d{8}_\d{8}_hist\.zip)', listing)}
    rows, loaders = [], {}
    for ln in desc.splitlines()[2:]:
        p = ln.split()
        if len(p) < 7 or not p[0].isdigit():
            continue
        sid, von, bis, elev, lat, lon = p[0], p[1], p[2], float(p[3]), float(p[4]), float(p[5])
        name = " ".join(p[6:-2])
        if von[:4] > "1965" or bis[:4] < "2025" or region_of(lat, lon) is None or sid not in files:
            continue
        fn = files[sid]

        def load(fn=fn):
            z = zipfile.ZipFile(get(base + fn, RAW / "de" / fn))
            prod = [n for n in z.namelist() if n.startswith("produkt_klima_tag")][0]
            d = pd.read_csv(z.open(prod), sep=";", skipinitialspace=True, na_values=[-999, "-999"])
            d.columns = [c.strip() for c in d.columns]
            return pd.DataFrame({"date": pd.to_datetime(d["MESS_DATUM"].astype(str), format="%Y%m%d"),
                                 "tmax_c": d["TXK"], "tmin_c": d["TNK"], "prcp_mm": d["RSK"],
                                 "snow_depth_cm": d["SHK_TAG"]})
        st = f"DE-{sid}"
        loaders[st] = load
        rows.append({"station_id": st, "name": name, "country": "Germany", "source": "DWD",
                     "latitude": lat, "longitude": lon, "elevation_m": elev, "homogenized_temperature": False})
    return pd.DataFrame(rows), loaders


def src_meteofrance() -> tuple[pd.DataFrame, dict]:
    s3 = "https://meteofrance.s3.sbg.io.cloud.ovh.net/data/synchro_ftp/BASE/QUOT/"
    depts = ["01", "04", "05", "06", "26", "38", "73", "74", "83", "84"]
    tcols = ["NUM_POSTE", "NOM_USUEL", "LAT", "LON", "ALTI", "AAAAMMJJ", "RR", "QRR", "TN", "QTN", "TX", "QTX"]
    scols = ["NUM_POSTE", "AAAAMMJJ", "HNEIGEF", "QHNEIGEF", "NEIGETOT06", "QNEIGETOT06", "NEIGETOTX", "QNEIGETOTX"]
    frames, rows = {}, []
    for dep in depts:
        t, s = [], []
        for per in ["previous-1950-2024", "latest-2025-2026"]:
            t.append(pd.read_csv(get(f"{s3}Q_{dep}_{per}_RR-T-Vent.csv.gz", RAW / "fr" / f"Q_{dep}_{per}_RR-T-Vent.csv.gz"),
                                 sep=";", usecols=tcols, dtype={"NUM_POSTE": str, "AAAAMMJJ": str}))
            s.append(pd.read_csv(get(f"{s3}Q_{dep}_{per}_autres-parametres.csv.gz", RAW / "fr" / f"Q_{dep}_{per}_autres-parametres.csv.gz"),
                                 sep=";", usecols=scols, dtype={"NUM_POSTE": str, "AAAAMMJJ": str}))
        t, s = pd.concat(t), pd.concat(s)
        for v in ["RR", "TN", "TX"]:
            t.loc[t[f"Q{v}"] == 2, v] = np.nan                      # 2 = doubtful
        for v in ["HNEIGEF", "NEIGETOT06", "NEIGETOTX"]:
            s.loc[s[f"Q{v}"] == 2, v] = np.nan
        s["snow_depth_cm"] = s["NEIGETOT06"].fillna(s["NEIGETOTX"])
        d = t.merge(s[["NUM_POSTE", "AAAAMMJJ", "snow_depth_cm", "HNEIGEF"]], on=["NUM_POSTE", "AAAAMMJJ"], how="outer")
        d["date"] = pd.to_datetime(d["AAAAMMJJ"], format="%Y%m%d")
        first = d.groupby("NUM_POSTE")["date"].agg(["min", "max"])
        keep = first[(first["min"].dt.year <= 1965) & (first["max"].dt.year >= 2025)].index
        d = d[d["NUM_POSTE"].isin(keep)].rename(columns={"TX": "tmax_c", "TN": "tmin_c", "RR": "prcp_mm", "HNEIGEF": "new_snow_cm"})
        for num, g in d.groupby("NUM_POSTE"):
            located = g.dropna(subset=["LAT"])
            if located.empty:            # snow-only rows without station coordinates
                continue
            info = located.iloc[-1]
            if region_of(info["LAT"], info["LON"]) is None:
                continue
            sid = f"FR-{num}"
            frames[sid] = g
            rows.append({"station_id": sid, "name": str(info["NOM_USUEL"]).title(), "country": "France",
                         "source": "Meteo-France", "latitude": info["LAT"], "longitude": info["LON"],
                         "elevation_m": info["ALTI"], "homogenized_temperature": False})
        print(f"  Meteo-France dept {dep}: {len(rows)} stations so far")
    return pd.DataFrame(rows), {sid: (lambda sid=sid: frames[sid]) for sid in frames}


def src_ghcn() -> tuple[pd.DataFrame, dict]:
    meta = bd.load_station_meta()
    bd.fetch(f"{bd.GHCN}/ghcnd-inventory.txt", bd.RAW / "ghcnd-inventory.txt")
    inv = pd.read_csv(bd.RAW / "ghcnd-inventory.txt", sep=r"\s+", header=None,
                      names=["station_id", "lat", "lon", "element", "first", "last"])
    inv = inv[inv["station_id"].str[:2].isin(["IT", "SI", "LS"])]      # countries without a national bulk download
    ok = inv[inv["element"].isin(["TMAX", "TMIN", "SNWD"]) & (inv["first"] <= 1965) & (inv["last"] >= 2025)]
    ids = set(ok["station_id"])
    m = meta[meta["station_id"].isin(ids)].copy()
    m = m[[region_of(a, b) is not None for a, b in zip(m["latitude"], m["longitude"])]]
    bd.STATION_DIR.mkdir(parents=True, exist_ok=True)
    bd.download_stations(m["station_id"].tolist())
    rows, loaders = [], {}
    for _, r in m.iterrows():
        sid = f"GHCN-{r['station_id']}"

        def load(g=r["station_id"]):
            d = bd.read_station(g)
            return d.rename(columns={"snowfall_mm": "new_snow_mm"}).assign(new_snow_cm=lambda x: x["new_snow_mm"] / 10)
        loaders[sid] = load
        rows.append({"station_id": sid, "name": r["name"], "country": r["country"], "source": "NOAA GHCN-Daily",
                     "latitude": r["latitude"], "longitude": r["longitude"], "elevation_m": r["elevation_m"],
                     "homogenized_temperature": False})
    return pd.DataFrame(rows), loaders


# ======================================================== snow seasons
def snow_seasons(d: pd.DataFrame) -> pd.DataFrame:
    """Indicators per snow season (1 Sep - 31 Aug), labelled by the year it ends (2024 = winter 2023/24)."""
    d = d[["date", "snow_depth_cm", "new_snow_cm"]].copy()
    d["season"] = d["date"].dt.year + (d["date"].dt.month >= 9)
    rows = []
    for s, g in d.groupby("season"):
        if s <= START or s > END:
            continue
        core = g[g["date"].dt.month.isin([11, 12, 1, 2, 3, 4])]
        complete = core["snow_depth_cm"].notna().sum() >= 163          # >= 90 % of Nov-Apr
        r = {"season": int(s), "winter": f"{s - 1}/{str(s)[-2:]}", "snow_complete": bool(complete),
             "days_with_snow_obs": int(g["snow_depth_cm"].notna().sum())}
        if complete:
            sd = g["snow_depth_cm"]
            covered = g.loc[sd >= 1, "date"]
            djf = g[g["date"].dt.month.isin([12, 1, 2])]["snow_depth_cm"]
            r.update({
                "snow_cover_days": int((sd >= 1).sum()),
                "days_snow_depth_ge_30cm": int((sd >= 30).sum()),
                "max_snow_depth_cm": float(sd.max()),
                "mean_snow_depth_djf_cm": float(djf.mean()),
                "first_snow_cover_date": covered.min().date().isoformat() if len(covered) else None,
                "last_snow_cover_date": covered.max().date().isoformat() if len(covered) else None,
                "snow_season_length_days": int((covered.max() - covered.min()).days + 1) if len(covered) else 0,
                "new_snow_sum_cm": float(g["new_snow_cm"].sum()) if g["new_snow_cm"].notna().sum() >= 163 else np.nan,
            })
        rows.append(r)
    return pd.DataFrame(rows)


def snow_coverage(ss: pd.DataFrame) -> dict:
    c = ss[ss["snow_complete"]] if len(ss) else ss
    yrs = set(c["season"]) if len(c) else set()
    return {"snow_seasons_complete": len(yrs),
            "early_snow_seasons": sum(EARLY[0] <= y <= EARLY[1] for y in yrs),
            "late_snow_seasons": sum(LATE[0] <= y <= LATE[1] for y in yrs),
            "last_snow_season": max(yrs) if yrs else None}


def qualifies_climate(c: dict) -> bool:
    return (c["last_complete_year"] is not None and c["last_complete_year"] >= END - 1
            and c["early_years_temp"] >= 15 and c["late_years_temp"] >= 20
            and c["max_step_detrended_tavg_c"] <= bd.MAX_STEP_TAVG_C and c["max_step_dtr_c"] <= bd.MAX_STEP_DTR_C)


def qualifies_snow(c: dict) -> bool:
    return (c["last_snow_season"] is not None and c["last_snow_season"] >= END - 1
            and c["early_snow_seasons"] >= 15 and c["late_snow_seasons"] >= 20)


def dedupe(st: pd.DataFrame, flag: str, score: str) -> pd.DataFrame:
    """Same site reported twice (e.g. SwissMetNet + manual network): keep the longer series for `flag`."""
    s = st[st[flag]].sort_values(score, ascending=False)
    kept = []
    for i, r in s.iterrows():
        dup = any(abs(r["latitude"] - st.at[k, "latitude"]) < 0.02 and abs(r["longitude"] - st.at[k, "longitude"]) < 0.03
                  and abs((r["elevation_m"] or 0) - (st.at[k, "elevation_m"] or 0)) < 100 for k in kept)
        if dup:
            st.at[i, flag] = False
        else:
            kept.append(i)
    return st


# ================================================================ glaciers
def glaciers() -> pd.DataFrame:
    p = get("https://doi.glamos.ch/data/massbalance/massbalance_observation.csv", RAW / "glamos_massbalance_observation.csv")
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    hdr = next(i for i, ln in enumerate(lines) if ln.startswith("glacier name"))
    cols = ["glacier", "glacier_id", "date_start", "date_end_winter", "date_end", "winter_balance_mm_we",
            "summer_balance_mm_we", "annual_balance_mm_we", "ela_m", "aar_pct", "area_km2", "min_elev_m", "max_elev_m"]
    recs = [r[:13] for r in csv.reader(lines[hdr + 3:]) if len(r) >= 13 and r[0].strip()]   # trailing refs contain commas
    g = pd.DataFrame(recs, columns=cols)
    for c in cols[5:]:
        g[c] = pd.to_numeric(g[c], errors="coerce")
    g["hydrological_year"] = pd.to_datetime(g["date_end"], errors="coerce").dt.year
    g = g.dropna(subset=["hydrological_year"])
    g["hydrological_year"] = g["hydrological_year"].astype(int)
    return g.sort_values(["glacier", "hydrological_year"])


# ==================================================================== main
SNOW_TREND_VARS = ["snow_cover_days", "days_snow_depth_ge_30cm", "max_snow_depth_cm", "mean_snow_depth_djf_cm",
                   "snow_season_length_days", "new_snow_sum_cm"]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    metas, loaders = [], {}
    for name, fn in [("MeteoSwiss", src_meteoswiss), ("GeoSphere Austria", src_geosphere), ("DWD", src_dwd),
                     ("Meteo-France", src_meteofrance), ("GHCN (IT/SI/LI)", src_ghcn)]:
        print(f"source: {name}")
        m, l = fn()
        print(f"  {len(m)} candidate stations")
        metas.append(m)
        loaders.update(l)
    cand = pd.concat(metas, ignore_index=True)

    print("screening candidates")
    data, covs, seasons = {}, [], {}

    def screen(sid):
        try:
            d = frame(loaders[sid]())
        except Exception as exc:  # noqa: BLE001
            print(f"  ! {sid}: {exc}")
            return None
        c = bd.coverage(d)
        ss = snow_seasons(d)
        c.update(snow_coverage(ss))
        c["station_id"] = sid
        c["has_climate_series"] = qualifies_climate(c)
        c["has_snow_series"] = qualifies_snow(c)
        return sid, d, c, ss

    with ThreadPoolExecutor(max_workers=6) as ex:
        for res in ex.map(screen, cand["station_id"]):
            if res is None:
                continue
            sid, d, c, ss = res
            covs.append(c)
            if c["has_climate_series"] or c["has_snow_series"]:
                data[sid], seasons[sid] = d, ss
    cov = pd.DataFrame(covs)
    st = cand.merge(cov, on="station_id")
    st["elevation_m"] = pd.to_numeric(st["elevation_m"], errors="coerce")
    st = dedupe(st, "has_climate_series", "years_complete_temp")
    st = dedupe(st, "has_snow_series", "snow_seasons_complete")
    st = st[st["has_climate_series"] | st["has_snow_series"]].copy()
    print(f"  {len(st)} stations kept: {int(st.has_climate_series.sum())} climate series, {int(st.has_snow_series.sum())} snow series")
    print("  homogeneity rejections:", int(((cov.max_step_detrended_tavg_c > bd.MAX_STEP_TAVG_C) | (cov.max_step_dtr_c > bd.MAX_STEP_DTR_C)).sum()))
    keep = sorted(st["station_id"])

    print("writing daily + monthly")
    daily = pd.concat([data[s].assign(station_id=s) for s in keep], ignore_index=True)
    cl = set(st.loc[st.has_climate_series, "station_id"])
    sn = set(st.loc[st.has_snow_series, "station_id"])
    # only publish the series that passed QC for each station
    daily.loc[~daily["station_id"].isin(cl), ["tmax_c", "tmin_c", "tavg_c"]] = np.nan
    daily.loc[~daily["station_id"].isin(sn), ["snow_depth_cm", "new_snow_cm"]] = np.nan
    cols = ["station_id", "date", "tmax_c", "tmin_c", "tavg_c", "prcp_mm", "snow_depth_cm", "new_snow_cm"]
    daily = daily[cols]
    daily[cols[2:]] = daily[cols[2:]].astype("float32").round(1)
    daily.to_parquet(OUT / "daily_observations.parquet", index=False)
    daily.to_csv(OUT / "daily_observations.csv.gz", index=False, date_format="%Y-%m-%d", compression="gzip")
    daily["year"], daily["month"] = daily["date"].dt.year, daily["date"].dt.month
    mon = daily.groupby(["station_id", "year", "month"]).agg(
        tmax_mean_c=("tmax_c", "mean"), tmin_mean_c=("tmin_c", "mean"), tavg_mean_c=("tavg_c", "mean"),
        prcp_total_mm=("prcp_mm", "sum"), snow_depth_mean_cm=("snow_depth_cm", "mean"), new_snow_sum_cm=("new_snow_cm", "sum"),
        days_with_temp=("tavg_c", "count"), days_with_prcp=("prcp_mm", "count"), days_with_snow=("snow_depth_cm", "count")).reset_index()
    dim = pd.to_datetime(dict(year=mon["year"], month=mon["month"], day=1)).dt.days_in_month
    mon.loc[mon["days_with_temp"] < dim - 5, ["tmax_mean_c", "tmin_mean_c", "tavg_mean_c"]] = np.nan
    mon.loc[mon["days_with_prcp"] < dim - 5, "prcp_total_mm"] = np.nan
    mon.loc[mon["days_with_snow"] < dim - 5, ["snow_depth_mean_cm", "new_snow_sum_cm"]] = np.nan
    base = mon[(mon.year >= bd.BASE_START) & (mon.year <= bd.BASE_END)].groupby(["station_id", "month"])["tavg_mean_c"].mean()
    mon = mon.join(base.rename("b"), on=["station_id", "month"])
    mon["tavg_anomaly_c"] = mon["tavg_mean_c"] - mon["b"]
    mon.drop(columns="b").round(2).to_csv(OUT / "monthly_station_climate.csv", index=False)
    del daily

    print("annual climate indices, snow seasons, trends")
    ann = pd.concat([bd.annual_indices(data[s]).assign(station_id=s) for s in sorted(cl)], ignore_index=True)
    ann = ann.drop(columns=[c for c in ["snow_complete", "snow_cover_days", "max_snow_depth_cm", "snowfall_total_cm"] if c in ann])
    b = ann[(ann.year >= bd.BASE_START) & (ann.year <= bd.BASE_END)].groupby("station_id")["tavg_mean_c"].mean()
    ann["tavg_anomaly_vs_1961_1990_c"] = ann["tavg_mean_c"] - ann["station_id"].map(b)
    ann = ann[["station_id"] + [c for c in ann.columns if c != "station_id"]]
    ann.round(2).to_csv(OUT / "annual_climate_indices.csv", index=False)

    ss = pd.concat([seasons[s].assign(station_id=s) for s in sorted(sn)], ignore_index=True)
    ss = ss[["station_id"] + [c for c in ss.columns if c != "station_id"]]
    ss.round(1).to_csv(OUT / "snow_seasons.csv", index=False)

    tr = bd.station_trends(ann)
    snow_for_trend = ss.rename(columns={"season": "year"})
    rows = []
    for sid, g in snow_for_trend.groupby("station_id"):
        for v in SNOW_TREND_VARS:
            if g[v].notna().sum() < 20:
                continue
            slope, p, n = bd.sen_mk(g["year"].to_numpy(), g[v].astype(float).to_numpy())
            e = g[(g.year >= EARLY[0]) & (g.year <= EARLY[1])][v]
            l = g[(g.year >= LATE[0]) & (g.year <= LATE[1])][v]
            rows.append({"station_id": sid, "variable": v, "n_years": n, "sen_slope_per_decade": slope,
                         "mann_kendall_p": p, "significant_5pct": p < 0.05,
                         "mean_1951_1980": e.mean() if e.notna().sum() >= 15 else np.nan,
                         "mean_1996_2025": l.mean() if l.notna().sum() >= 15 else np.nan})
    snow_tr = pd.DataFrame(rows)
    snow_tr["change_late_minus_early"] = snow_tr["mean_1996_2025"] - snow_tr["mean_1951_1980"]
    tr = pd.concat([tr[~tr["variable"].isin(["snow_cover_days", "max_snow_depth_cm"])], snow_tr], ignore_index=True)
    tr.round(4).to_csv(OUT / "station_trends.csv", index=False)

    tw = tr[tr.variable == "tavg_mean_c"].set_index("station_id")
    sw = tr[tr.variable == "snow_cover_days"].set_index("station_id")
    st["region"] = [region_of(a, b) for a, b in zip(st.latitude, st.longitude)]
    st["elevation_band"] = st["elevation_m"].apply(elevation_band)
    st["warming_c_per_decade"] = st["station_id"].map(tw["sen_slope_per_decade"]).round(3)
    st["warming_1951_1980_to_1996_2025_c"] = st["station_id"].map(tw["change_late_minus_early"]).round(2)
    st["snow_cover_days_trend_per_decade"] = st["station_id"].map(sw["sen_slope_per_decade"]).round(2)
    st["snow_cover_days_change_1951_1980_to_1996_2025"] = st["station_id"].map(sw["change_late_minus_early"]).round(1)
    st = st[["station_id", "name", "country", "source", "latitude", "longitude", "elevation_m", "elevation_band", "region",
             "has_climate_series", "has_snow_series", "homogenized_temperature", "first_complete_year", "last_complete_year",
             "years_complete_temp", "years_complete_prcp", "snow_seasons_complete", "last_snow_season",
             "max_step_detrended_tavg_c", "max_step_dtr_c", "warming_c_per_decade", "warming_1951_1980_to_1996_2025_c",
             "snow_cover_days_trend_per_decade", "snow_cover_days_change_1951_1980_to_1996_2025"]]
    st.sort_values(["country", "name"]).to_csv(OUT / "stations.csv", index=False)

    print("glaciers + global context")
    gl = glaciers()
    gl.to_csv(OUT / "glacier_mass_balance.csv", index=False)
    gm, ga = bd.global_context()
    gm.to_csv(OUT / "global_context_monthly.csv", index=False)
    ga.to_csv(OUT / "global_context_annual.csv", index=False)

    summary = {"built_on": date.today().isoformat(), "period": f"{START}-{END}", "stations": int(len(st)),
               "climate_series": int(st.has_climate_series.sum()), "snow_series": int(st.has_snow_series.sum()),
               "by_country": st["country"].value_counts().to_dict(),
               "median_warming_c_per_decade": float(st["warming_c_per_decade"].median()),
               "median_snow_cover_days_trend_per_decade": float(st["snow_cover_days_trend_per_decade"].median()),
               "glaciers": int(gl["glacier"].nunique()), "glacier_years": int(len(gl))}
    (OUT / "build_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
