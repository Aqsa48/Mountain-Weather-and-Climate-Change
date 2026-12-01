"""Build complete Kaggle metadata (title, subtitle, tags, file + column descriptions,
sources, cover image) for both ClimateShift datasets.

    python kaggle/build_kaggle_metadata.py            # writes kaggle/meta_global/, kaggle/meta_alps/
    kaggle datasets metadata --update -p kaggle/meta_global aqsaumar/climateshift-75-global-climate-change
    kaggle datasets metadata --update -p kaggle/meta_alps   aqsaumar/climateshift-alps-snow-weather-glaciers

Kaggle only accepts tags from its own list; every tag below was checked against it.
`isPrivate` is kept True: switch to public on the Kaggle website when you are ready.
"""
import json
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.colors import TwoSlopeNorm

ROOT = Path(__file__).resolve().parents[1]
OWNER = "aqsaumar"
GITHUB = "https://github.com/Aqsa48/Mountain-Weather-and-Climate-Change"
URL_GLOBAL = f"https://www.kaggle.com/datasets/{OWNER}/climateshift-75-global-climate-change"
URL_ALPS = f"https://www.kaggle.com/datasets/{OWNER}/climateshift-alps-snow-weather-glaciers"

# ---------------------------------------------------------------- column dictionary
C = {
    # ids and time
    "station_id": "Station identifier. Global: NOAA GHCN-Daily ID (first 2 letters = FIPS country code). Alps: prefixed by source (CH-SMN-, CH-NIME-, AT-, DE-, FR-, GHCN-). Joins every file to stations.csv.",
    "date": "Calendar date of the observation (YYYY-MM-DD).",
    "year": "Calendar year.",
    "month": "Calendar month (1-12).",
    # daily
    "tmax_c": "Daily maximum air temperature (°C). Empty if missing or failed quality control.",
    "tmin_c": "Daily minimum air temperature (°C). Empty if missing or failed quality control.",
    "tavg_c": "Daily mean temperature (°C), computed as (tmax + tmin) / 2, the convention used for climate indices.",
    "prcp_mm": "Daily precipitation total (mm). 0 = measured, no precipitation.",
    "snowfall_mm": "Daily fresh snowfall (mm of snow depth, as reported by GHCN-Daily).",
    "snow_depth_cm": "Depth of snow on the ground (cm). 0 = no snow.",
    "new_snow_cm": "Fresh snow that fell in the last 24 hours (cm), where the station measures it.",
    # monthly
    "tmax_mean_c": "Mean of daily maximum temperature (°C).",
    "tmin_mean_c": "Mean of daily minimum temperature (°C).",
    "tavg_mean_c": "Mean of daily mean temperature (°C).",
    "prcp_total_mm": "Total precipitation (mm).",
    "snow_depth_mean_cm": "Mean snow depth on the ground (cm).",
    "new_snow_sum_cm": "Total fresh snowfall (cm).",
    "days_with_temp": "Number of days with a valid temperature observation.",
    "days_with_prcp": "Number of days with a valid precipitation observation.",
    "days_with_snow": "Number of days with a valid snow-depth observation.",
    "tavg_anomaly_c": "Monthly mean temperature minus the station's 1961-1990 mean for the same month (°C). Positive = warmer than normal.",
    # annual indices
    "temp_complete": "True if the year has ≥330 days of max and min temperature; temperature indices are only filled for complete years.",
    "prcp_complete": "True if the year has ≥330 days of precipitation; precipitation indices are only filled for complete years.",
    "snow_complete": "True if the year has enough snow-depth observations for the snow indices.",
    "txx_c": "TXx: hottest day of the year, highest daily maximum (°C).",
    "tnn_c": "TNn: coldest night of the year, lowest daily minimum (°C).",
    "txn_c": "TXn: coldest day of the year, lowest daily maximum (°C).",
    "tnx_c": "TNx: warmest night of the year, highest daily minimum (°C).",
    "dtr_mean_c": "Mean diurnal temperature range, tmax - tmin (°C).",
    "frost_days": "Days with minimum temperature below 0 °C.",
    "ice_days": "Days with maximum temperature below 0 °C (it never thawed).",
    "summer_days": "Days with maximum temperature above 25 °C.",
    "hot_days_35c": "Days with maximum temperature above 35 °C.",
    "tropical_nights": "Nights with minimum temperature above 20 °C.",
    "warm_days_pct": "TX90p: % of days warmer than the 90th percentile of 1961-1990 for that calendar day (5-day window). About 10 % in a stable climate.",
    "warm_nights_pct": "TN90p: % of nights warmer than the 90th percentile of 1961-1990 for that calendar day. About 10 % in a stable climate.",
    "cool_days_pct": "TX10p: % of days colder than the 10th percentile of 1961-1990 for that calendar day.",
    "cool_nights_pct": "TN10p: % of nights colder than the 10th percentile of 1961-1990 for that calendar day.",
    "wet_days": "Days with ≥1 mm of precipitation.",
    "heavy_prcp_days_20mm": "R20mm: days with ≥20 mm of precipitation.",
    "rx1day_mm": "Rx1day: wettest day of the year (mm).",
    "rx5day_mm": "Rx5day: wettest 5 consecutive days of the year (mm).",
    "sdii_mm_per_wet_day": "SDII: simple daily intensity, mean precipitation per wet day (mm).",
    "cdd_max_dry_spell_days": "CDD: longest run of consecutive dry days (<1 mm). A drought indicator.",
    "cwd_max_wet_spell_days": "CWD: longest run of consecutive wet days (≥1 mm).",
    "snow_cover_days": "Days with ≥1 cm of snow on the ground.",
    "max_snow_depth_cm": "Maximum snow depth on the ground (cm).",
    "snowfall_total_cm": "Total fresh snowfall over the year (cm).",
    "tavg_anomaly_vs_1961_1990_c": "Annual mean temperature minus the station's 1961-1990 mean (°C). The main warming signal.",
    # trends
    "variable": "Indicator the trend is for (column name in annual_climate_indices.csv or snow_seasons.csv).",
    "n_years": "Number of complete years used for the trend.",
    "sen_slope_per_decade": "Theil-Sen trend, in the indicator's unit per decade. Robust to outliers.",
    "mann_kendall_p": "p-value of the Mann-Kendall trend test.",
    "significant_5pct": "True if mann_kendall_p < 0.05 (statistically significant trend).",
    "mean_1951_1980": "Mean of the indicator over 1951-1980 (the 'then' period).",
    "mean_1996_2025": "Mean of the indicator over 1996-2025 (the 'now' period).",
    "change_late_minus_early": "mean_1996_2025 minus mean_1951_1980.",
    # stations
    "name": "Station name.",
    "country": "Country.",
    "country_code": "FIPS country code from GHCN-Daily.",
    "state": "US state or Canadian province (empty elsewhere).",
    "latitude": "Latitude (decimal degrees, north positive).",
    "longitude": "Longitude (decimal degrees, east positive).",
    "elevation_m": "Elevation above sea level (m).",
    "hemisphere": "Northern or Southern hemisphere.",
    "latitude_zone": "tropical (<23.5°), subtropical (<35°), temperate (<55°), subpolar (<66.5°) or polar.",
    "network_tier": "core = ≥80 % complete years and current to 2024/25; extended = ≥45 complete years incl. ≥15 in both 1951-1980 and 1996-2025, ending 2015 or later.",
    "wmo_id": "World Meteorological Organization station number.",
    "gsn_station": "True if the station belongs to the GCOS Surface Network.",
    "first_complete_year": "First year with complete temperature data.",
    "last_complete_year": "Last year with complete temperature data.",
    "years_complete_temp": "Number of complete temperature years.",
    "years_complete_prcp": "Number of complete precipitation years.",
    "years_complete_snow_depth": "Number of complete snow-depth years.",
    "pct_years_complete_temp": "Share of 1950-2025 with complete temperature data (%).",
    "max_step_detrended_tavg_c": "Homogeneity check: largest jump between 10-year means of detrended annual temperature (°C). >4 °C was rejected.",
    "max_step_dtr_c": "Homogeneity check: largest jump between 10-year means of the diurnal range (°C). >2 °C was rejected.",
    "warming_c_per_decade": "Theil-Sen trend of annual mean temperature (°C per decade).",
    "warming_1951_1980_to_1996_2025_c": "Mean temperature 1996-2025 minus 1951-1980 (°C).",
    "source": "Data provider and network.",
    "elevation_band": "low (<800 m), mid (800-1500 m), high (1500-2500 m), summit (>2500 m).",
    "region": "Alps (inside an approximate Alpine Convention perimeter) or Alpine foreland (within about 25 km of it).",
    "has_climate_series": "True if the temperature/precipitation series passed quality control and is published.",
    "has_snow_series": "True if the snow-depth series passed quality control and is published.",
    "homogenized_temperature": "True for Swiss climate-network (NBCN) stations, where MeteoSwiss' homogenised temperatures are used.",
    "snow_seasons_complete": "Number of complete snow seasons.",
    "last_snow_season": "Last complete snow season (labelled by the year it ends).",
    "snow_cover_days_trend_per_decade": "Theil-Sen trend of snow-cover days per winter (days per decade).",
    "snow_cover_days_change_1951_1980_to_1996_2025": "Snow-cover days per winter, 1996-2025 minus 1951-1980.",
    # snow seasons
    "season": "Snow season 1 Sep - 31 Aug, labelled by the year it ends (2024 = winter 2023/24).",
    "winter": "Readable winter label, e.g. 2023/24.",
    "days_with_snow_obs": "Days in the season with a snow-depth observation.",
    "days_snow_depth_ge_30cm": "Days with ≥30 cm of snow on the ground (a common skiing threshold).",
    "mean_snow_depth_djf_cm": "Mean snow depth from December to February (cm).",
    "first_snow_cover_date": "First day of the season with ≥1 cm of snow on the ground.",
    "last_snow_cover_date": "Last day of the season with ≥1 cm of snow on the ground.",
    "snow_season_length_days": "Days from the first to the last day with snow on the ground.",
    # glaciers
    "glacier": "Glacier name.",
    "glacier_id": "Swiss Glacier Inventory ID.",
    "date_start": "Start of the measurement year (end of the previous summer).",
    "date_end_winter": "End of the winter (accumulation) period.",
    "date_end": "End of the measurement year.",
    "hydrological_year": "Hydrological year (labelled by the year it ends).",
    "winter_balance_mm_we": "Winter mass balance, snow gained (mm water equivalent).",
    "summer_balance_mm_we": "Summer mass balance, ice and snow lost (mm water equivalent, negative = loss).",
    "annual_balance_mm_we": "Annual mass balance (mm water equivalent). Negative = the glacier lost mass that year.",
    "ela_m": "Equilibrium-line altitude (m): the height where gain equals loss.",
    "aar_pct": "Accumulation-area ratio (%): share of the glacier that gained mass.",
    "area_km2": "Glacier area (km²).",
    "min_elev_m": "Lowest point of the glacier (m).",
    "max_elev_m": "Highest point of the glacier (m).",
    # global context
    "global_temp_anomaly_c": "Global land-ocean temperature anomaly vs 1951-1980 (°C), NASA GISTEMP v4.",
    "co2_ppm": "Atmospheric CO₂ at Mauna Loa (ppm), NOAA GML. From 1958.",
    "oni_enso_index": "Oceanic Niño Index (°C), NOAA. Positive = El Niño conditions, negative = La Niña.",
    "enso_phase": "El Niño (ONI ≥ +0.5), La Niña (ONI ≤ -0.5) or Neutral.",
}

FILES = {
    "stations.csv": "One row per station: location, data source, completeness, quality-control statistics and its headline warming trend. Start here and join on station_id.",
    "daily_observations.parquet": "Every daily observation (temperature, precipitation, snow), one row per station and day. Parquet: fast and small; use pd.read_parquet().",
    "daily_observations.csv": "Same content as daily_observations.parquet, as plain CSV for tools that cannot read Parquet (large: use the Parquet file in Python).",
    "monthly_station_climate.csv": "Monthly means and totals per station, plus the temperature anomaly against 1961-1990. Easiest file for charts and seasonal analysis.",
    "annual_climate_indices.csv": "One row per station and year with ETCCDI-style climate-extreme indices: heat, frost, warm nights, heavy rain, dry spells and snow.",
    "station_trends.csv": "One row per station and indicator: Theil-Sen trend per decade, Mann-Kendall significance, and the 1951-1980 vs 1996-2025 change.",
    "global_context_monthly.csv": "Monthly global drivers: NASA global temperature anomaly, Mauna Loa CO₂ and the El Niño (ONI) index.",
    "global_context_annual.csv": "Annual global drivers: global temperature anomaly, CO₂, ENSO index and El Niño / La Niña phase.",
    "snow_seasons.csv": "One row per station and winter (1 Sep - 31 Aug): snow-cover days, days with ≥30 cm, peak and mean depth, first and last snow, fresh snowfall.",
    "glacier_mass_balance.csv": "Annual, winter and summer mass balance of 44 Swiss glaciers from GLAMOS (1885-2026), with equilibrium-line altitude and area.",
}

COMMON_SOURCES = [
    "NASA GISS GISTEMP v4 (Lenssen et al. 2019): https://data.giss.nasa.gov/gistemp/",
    "NOAA GML Mauna Loa CO2: https://gml.noaa.gov/ccgg/trends/",
    "NOAA PSL Oceanic Nino Index: https://psl.noaa.gov/data/correlation/oni.data",
]

EDITIONS = {
    "global": dict(
        id=f"{OWNER}/climateshift-75-global-climate-change",
        title="Climate Change: Global Weather Stations 1950-2025",
        subtitle="ClimateShift-75: 13M daily obs, 483 stations, heat & frost indices, CO2, ENSO",
        license="Attribution 4.0 International (CC BY 4.0)",
        keywords=["weather and climate", "earth and nature", "environment", "atmospheric science",
                  "earth science", "global", "time series analysis", "geospatial analysis",
                  "data visualization", "exploratory data analysis", "tabular", "beginner",
                  "geography", "natural disasters"],
        sources=["NOAA NCEI GHCN-Daily, Menne et al. (2012), J. Atmos. Oceanic Technol. 29, 897-910: "
                 "https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily"]
                + COMMON_SOURCES + [f"Build code: {GITHUB}"],
        upload=ROOT.parent / "kaggle_upload" / "global",
        cover_from=ROOT / "output" / "annual_climate_indices.csv",
        cover_title="ClimateShift-75", cover_sub="1950 → 2025",
        intro=f"""**Climate change, measured.** 75 years of daily thermometer, rain-gauge and snow readings from 483 weather
stations in 27 countries, with ready-made climate-change indicators (heatwaves, warm nights, frost, heavy rain,
drought spells, snow cover), per-station trend tests, and the global drivers (CO₂, global temperature, El Niño).

🏔️ **Companion dataset:** [ClimateShift-Alps: snow, weather and glaciers]({URL_ALPS}) · 💻 **Code:** {GITHUB}

### Start here
- **Is my city warming?** Find a station in `stations.csv`, then plot `tavg_anomaly_vs_1961_1990_c` from `annual_climate_indices.csv`.
- **Then vs now:** `station_trends.csv` already compares 1951-1980 with 1996-2025 for 16 indicators at every station.
- **Machine learning:** forecast monthly anomalies, cluster stations by climate change, or relate local warming to CO₂ and ENSO.
- **Teaching:** a clean, documented time-series dataset for EDA, trend tests and geospatial maps.

""",
    ),
    "alps": dict(
        id=f"{OWNER}/climateshift-alps-snow-weather-glaciers",
        title="Alps Climate Change: Snow, Weather & Glaciers",
        subtitle="ClimateShift-Alps: 219 stations, 75 winters of snow, 44 glaciers, 1950-2025",
        license="Attribution-NonCommercial 4.0 International (CC BY-NC 4.0)",
        keywords=["weather and climate", "mountains", "europe", "earth and nature", "environment",
                  "atmospheric science", "earth science", "water bodies", "time series analysis",
                  "geospatial analysis", "data visualization", "exploratory data analysis", "tabular",
                  "travel", "sports"],
        sources=["MeteoSwiss Open Data (SMN, NIME, NBCN): https://opendata.swiss/en/organization/bundesamt-fur-meteorologie-und-klimatologie-meteoschweiz",
                 "GeoSphere Austria Data Hub, klima-v2-1d (CC BY 4.0): https://data.hub.geosphere.at/",
                 "Deutscher Wetterdienst Open Data, daily KL (CC BY 4.0): https://opendata.dwd.de/",
                 "Meteo-France, donnees climatologiques de base quotidiennes (Licence Ouverte 2.0): https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-quotidiennes/",
                 "NOAA NCEI GHCN-Daily (Slovenia): https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily",
                 "GLAMOS (2026), Swiss Glacier Mass Balance, release 2026, doi:10.18750/massbalance.2026.r2026 (non-commercial use): https://www.glamos.ch"]
                + COMMON_SOURCES + [f"Build code: {GITHUB}"],
        upload=ROOT.parent / "kaggle_upload" / "alps",
        cover_from=ROOT / "alps" / "output" / "annual_climate_indices.csv",
        cover_title="ClimateShift-Alps", cover_sub="1950 → 2025",
        intro=f"""**How climate change is reshaping the European Alps.** Daily weather and snow from 219 stations in
Switzerland, Austria, France, Germany and Slovenia (up to Jungfraujoch, 3,571 m), 75 winters of snow-cover indicators,
and the yearly mass balance of 44 Swiss glaciers. One harmonised, quality-controlled dataset from five national
weather services.

🌍 **Companion dataset:** [ClimateShift-75: global weather stations]({URL_GLOBAL}) · 💻 **Code:** {GITHUB}

### Start here
- **Is there still snow?** `snow_seasons.csv` has snow-cover days for every station and winter. Compare low and high elevation bands.
- **Glacier melt:** cumulative sum of `annual_balance_mm_we` in `glacier_mass_balance.csv` per glacier.
- **Alps vs the world:** compare the station median of `tavg_anomaly_vs_1961_1990_c` with `global_temp_anomaly_c`.
- **Ski tourism and water:** model days with ≥30 cm of snow (`days_snow_depth_ge_30cm`) against elevation and temperature.

""",
    ),
}


def cover(ann_path, out, title, sub):
    """560x280 cover: Kaggle crops the header to 560x280 and the thumbnail to the centre 280x280."""
    ann = pd.read_csv(ann_path, usecols=["year", "tavg_anomaly_vs_1961_1990_c"])
    net = ann.groupby("year")["tavg_anomaly_vs_1961_1990_c"].median()
    lim = net.abs().max()
    fig = plt.figure(figsize=(5.6, 2.8), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.bar(net.index, 1, width=1, color=plt.cm.RdBu_r(TwoSlopeNorm(0, -lim, lim)(net.values)))
    ax.set_xlim(net.index.min() - .5, net.index.max() + .5); ax.set_ylim(0, 1); ax.axis("off")
    # everything stays inside the centre 280 px, so the square thumbnail shows the full name
    fig.patches.append(plt.Rectangle((0, .2), 1, .6, transform=fig.transFigure, color="#111", alpha=.62))
    kw = dict(color="white", ha="center", fontweight="bold")
    first, second = title.split("-", 1)
    fig.text(.5, .60, first, fontsize=24, va="center", **kw)
    fig.text(.5, .43, second, fontsize=26, va="center", color="#ffb3a7", ha="center", fontweight="bold")
    fig.text(.5, .28, sub, fontsize=11, va="center", **kw)
    fig.savefig(out, dpi=100); plt.close(fig)


def describe(path):
    cols = (pd.read_csv(path, nrows=2).columns if path.suffix != ".parquet"
            else __import__("pyarrow.parquet", fromlist=["x"]).read_schema(path).names)
    missing = [c for c in cols if c not in C]
    assert not missing, f"{path.name}: no description for {missing}"
    return [{"name": c, "description": C[c]} for c in cols]


def main():
    for ed, e in EDITIONS.items():
        assert 6 <= len(e["title"]) <= 50, (e["title"], len(e["title"]))
        assert 20 <= len(e["subtitle"]) <= 80, (e["subtitle"], len(e["subtitle"]))
        out = ROOT / "kaggle" / f"meta_{ed}"
        out.mkdir(exist_ok=True)
        old = json.loads((e["upload"] / "dataset-metadata.json").read_text())["description"]
        old = old.replace("A dedicated, denser Alps edition is planned next.",
                          f"A dedicated, denser [Alps edition]({URL_ALPS}) is also on Kaggle.")
        old = re.sub(r"^# .*\n", "", old, count=1)  # Kaggle shows the title already
        # Kaggle unzips .csv.gz on upload, so it is stored as .csv
        data = [{"name": f.name.removesuffix(".gz"), "description": FILES[f.name.removesuffix(".gz")], "columns": describe(f)}
                for f in sorted(e["upload"].iterdir()) if f.name.removesuffix(".gz") in FILES]
        meta = {"id": e["id"], "title": e["title"], "subtitle": e["subtitle"],
                "description": e["intro"] + old, "isPrivate": True,
                "licenses": [{"name": e["license"]}], "keywords": e["keywords"],
                "expectedUpdateFrequency": "annually",
                "userSpecifiedSources": "\n".join(e["sources"]),
                "image": "dataset-cover-image.png", "data": data}
        (out / "dataset-metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
        cover(e["cover_from"], out / "dataset-cover-image.png", e["cover_title"], e["cover_sub"])
        print(ed, "->", out, f"({len(data)} files, {sum(len(d['columns']) for d in data)} columns)")


if __name__ == "__main__":
    main()
