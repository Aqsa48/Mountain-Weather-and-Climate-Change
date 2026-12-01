# ClimateShift-Alps 🏔️ — 75 years of weather, snow and glaciers in the European Alps

![cover](output/figures/cover_alps_warming_stripes.png)

**ClimateShift-Alps** brings together the open data of the Alpine national weather services into one harmonised,
quality-controlled dataset:

- **219 stations** in Austria, Switzerland, France, Germany and Slovenia, 1950–2025
- **173 temperature and precipitation series**, 17 of them with **homogenised** temperatures from MeteoSwiss
- **116 long snow-depth series**, with 8 snow indicators for each winter
- **44 Swiss glaciers** with yearly mass balance from GLAMOS, 1,297 glacier-years
- From the Mediterranean coast near Nice up to **Jungfraujoch (3,571 m), Sonnblick (3,109 m) and Zugspitze (2,956 m)**

**Kaggle:** [ClimateShift-Alps](https://www.kaggle.com/datasets/aqsaumar/climateshift-alps-snow-weather-glaciers) · **GitHub:** [Mountain-Weather-and-Climate-Change](https://github.com/Aqsa48/Mountain-Weather-and-Climate-Change)

Everything is built by one script from official online sources. Nothing is edited by hand.

---

## What the data shows (1951–1980 vs 1996–2025)

| | 1951–1980 | 1996–2025 | Stations with a significant trend* |
|---|---|---|---|
| Mean temperature | 7.1 °C | 8.7 °C (**+1.6 °C**) | **99 % warming** |
| Warming rate | | **+0.33 °C per decade**, about **2× the global average** (0.16 °C) | |
| Days above 25 °C | 28 | 46 (**+65 %**) | 90 % increasing |
| Frost days | 134 | 116 (**−18**) | 89 % decreasing |
| Unusually warm days (top 10 % by 1961–90 standards) | 9.3 % | 19.9 % (**more than doubled**) | 99 % increasing |
| **Days with snow on the ground per winter** | 117 | 96 (**−21 days, −18 %**) | **95 % decreasing**, 0 % increasing |
| Maximum snow depth per winter | 87 cm | 68 cm (−21 %) | 69 % decreasing |
| Fresh snowfall per winter | 354 cm | 258 cm (−27 %) | 58 % decreasing |
| Annual precipitation | 1,133 mm | 1,129 mm (no change) | 8 % wetter, 6 % drier |

\*Mann–Kendall test, p < 0.05.

- **Snow is disappearing fastest where it was already thin.** Below 800 m, winters lost 29 % of their snow days. Above 2,500 m they lost 2 %.
- **Rain and snow totals tell different stories.** Total precipitation hasn't changed, but fresh snowfall fell by 27 %, so a growing share of it falls as rain.
- **Glaciers:** every Swiss reference glacier measured since 1950 has lost **22–61 m of water equivalent**. Gries and Great Aletsch lost the most.
- **2024 was the warmest year** on record across the Alpine stations (+2.8 °C above 1961–1990).

![snow](output/figures/snow_days_by_elevation.png)
![alps vs global](output/figures/alps_vs_global.png)
![glaciers](output/figures/glacier_cumulative_mass_balance.png)
![map](output/figures/map_alps_warming.png)

---

## Files (`alps/output/`)

| File | Rows | Description |
|---|---|---|
| `stations.csv` | 219 | Station metadata, data source, elevation band, which series passed QC, trends |
| `daily_observations.parquet` / `.csv.gz` | 6.0 M | Daily max/min/mean temperature, precipitation, snow depth and fresh snow |
| `monthly_station_climate.csv` | 197 k | Monthly means and totals, plus the temperature anomaly against 1961–1990 |
| `annual_climate_indices.csv` | 13.0 k | Yearly heat, cold, rain and drought indices per temperature station (same definitions as the [global edition](../README.md)) |
| `snow_seasons.csv` | 8.6 k | One row per station and winter (1 Sep – 31 Aug): 8 snow indicators |
| `station_trends.csv` | 3.1 k | Trend per decade, its significance, and the then-vs-now change per station and indicator (climate and snow) |
| `glacier_mass_balance.csv` | 1,297 | Annual, winter and summer mass balance of 44 Swiss glaciers (GLAMOS), 1885–2026 |
| `global_context_monthly.csv` / `_annual.csv` | 912 / 76 | Global temperature (GISTEMP), CO₂ (Mauna Loa), ENSO index |

### `stations.csv`
| Column | Meaning |
|---|---|
| `station_id` | Prefixed by source: `CH-SMN-`, `CH-NIME-` (MeteoSwiss), `AT-` (GeoSphere), `DE-` (DWD), `FR-` (Météo-France), `GHCN-` |
| `source` | Data provider and network |
| `elevation_band` | low (<800 m), mid (800–1500 m), high (1500–2500 m), summit (>2500 m) |
| `region` | `Alps` (inside an approximate Alpine Convention perimeter) or `Alpine foreland` (within about 25 km of it) |
| `has_climate_series` | Temperature passed QC: ≥15 complete years in 1951–1980 and ≥20 in 1996–2025, current to 2024, homogeneity check passed |
| `has_snow_series` | Snow depth passed QC: ≥15 complete winters in 1951–1980 and ≥20 in 1996–2025, current to 2024 |
| `homogenized_temperature` | True for Swiss climate-network (NBCN) stations, where MeteoSwiss' homogenised series is used |
| `warming_c_per_decade`, `warming_1951_1980_to_1996_2025_c` | Theil–Sen trend, and late-minus-early mean of annual temperature |
| `snow_cover_days_trend_per_decade`, `snow_cover_days_change_1951_1980_to_1996_2025` | The same for snow-cover days |
| Other columns | Completeness counts and homogeneity statistics, as in the global edition |

Only the series that passed QC are published. For example, a station with a good snow record but a broken temperature record has its temperatures left empty.

### `snow_seasons.csv`
A season runs from 1 September to 31 August and is labelled by the year it ends (`season` 2024 = `winter` 2023/24).
It is complete (`snow_complete`) when snow depth was observed on ≥90 % of days from November to April.

| Column | Meaning |
|---|---|
| `snow_cover_days` | Days with ≥1 cm of snow on the ground |
| `days_snow_depth_ge_30cm` | Days with ≥30 cm, a common threshold for skiing |
| `max_snow_depth_cm`, `mean_snow_depth_djf_cm` | Peak depth; mean depth from December to February |
| `first_snow_cover_date`, `last_snow_cover_date`, `snow_season_length_days` | First and last day with snow on the ground, and the days between them |
| `new_snow_sum_cm` | Total fresh snowfall (where it is measured) |

### `glacier_mass_balance.csv`
`glacier`, `glacier_id` (Swiss Glacier Inventory), `date_start`, `date_end_winter`, `date_end`, `hydrological_year`,
`winter_balance_mm_we`, `summer_balance_mm_we`, `annual_balance_mm_we` (millimetres of water equivalent),
`ela_m` (equilibrium-line altitude), `aar_pct` (accumulation-area ratio), `area_km2`, `min_elev_m`, `max_elev_m`.

---

## How it is built
```bash
pip install -r requirements.txt
python pipeline/build_dataset.py        # global edition; the Alps edition reuses its QC and index code
python alps/pipeline/build_alps.py      # about 20 minutes
python alps/pipeline/make_alps_figures.py
```
1. **Candidates:** stations inside or near the Alpine perimeter with records starting in 1965 or earlier and still running in 2025 (483 candidates).
2. **Harmonise:** °C, mm and cm; "no snow" and "no rain" codes become 0; each provider's "doubtful" quality flags are removed; physical range checks.
3. **Homogeneity:** the same step-change test as the global edition (5 temperature series rejected). For Swiss climate-network stations, MeteoSwiss' own homogenised temperatures are used.
4. **Duplicates:** where the same site appears in two networks, the longer series is kept.

## Limitations
- **Italy is missing.** Its regional services (ARPA) have no national bulk download, and the GHCN stations in the Italian Alps did not pass QC. Slovenia has one station.
- Swiss snow series come from the manual network. Some high sites (for example Jungfraujoch) were not available for download.
- Only 7 stations are above 2,500 m, so results for the summit band rest on a few sites.
- Apart from the Swiss climate network, temperatures are not homogenised. Use the trends to explore, and compare with HISTALP or national homogenised products before publishing research.

## Sources and licences
| Source | Data | Licence |
|---|---|---|
| [MeteoSwiss Open Data](https://opendata.swiss/en/organization/bundesamt-fur-meteorologie-und-klimatologie-meteoschweiz) (SMN, NIME, NBCN) | Swiss stations | Open use, with the source credited |
| [GeoSphere Austria Data Hub](https://data.hub.geosphere.at/) (klima-v2-1d) | Austrian stations | CC BY 4.0 |
| [Deutscher Wetterdienst Open Data](https://opendata.dwd.de/) (daily KL) | Bavarian Alps | CC BY 4.0 |
| [Météo-France, données climatologiques de base quotidiennes](https://www.data.gouv.fr/datasets/donnees-climatologiques-de-base-quotidiennes/) | French Alps | Licence Ouverte 2.0 |
| [NOAA GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily) | Slovenia | Public domain |
| [GLAMOS](https://www.glamos.ch) — GLAMOS (2026), *Swiss Glacier Mass Balance*, release 2026, doi:10.18750/massbalance.2026.r2026 | Glaciers | Free for scientific and **non-commercial** use, with the source credited |
| NASA GISTEMP, NOAA GML CO₂, NOAA PSL ONI | Global context | Public domain |

**Licence of this dataset: CC BY-NC 4.0.** It is non-commercial because the glacier data is. Everything else may also be reused under its source's own licence.
