# Mountain Weather and Climate Change — ClimateShift-75 🌡️
### 75 years of a changing climate, station by station

> **Why this project?** It started with climatic change in the European Alps, a region with a wealth of
> high-quality data that shows how climate and the environmental systems that depend on it have changed over the
> 20th century, and how Alpine climate may change further in the 21st century as greenhouse gases keep rising.
> **ClimateShift-75** asks the same question worldwide with open, quality-controlled station data. That includes
> 47 mountain and high-plateau stations above 800 m, such as Embrun and Salzburg in and around the Alps, Feldberg
> (Black Forest), Mount Washington and the Rockies.
>
> 🏔️ **New: [ClimateShift-Alps](alps/README.md)**, the dedicated Alps edition: 219 stations from the national weather
> services of Austria, Switzerland, France and Germany, 116 long snow-depth series and 44 Swiss glaciers.

![cover](output/figures/cover_warming_stripes.png)

**ClimateShift-75** is an open, reproducible dataset of **13.2 million daily weather observations** from
**483 long-running weather stations in 27 countries and territories, 1950–2025**. It also includes
ready-made climate-change indicators (heatwaves, frost, warm nights, heavy rain, drought spells, snow cover),
per-station trend statistics, and the global drivers (CO₂, global temperature, El Niño).

Everything is built by one script from official, public online sources. Nothing is edited by hand,
so anyone can rebuild it and verify it.

> 💻 GitHub: https://github.com/Aqsa48/Mountain-Weather-and-Climate-Change
> 📦 Kaggle: [ClimateShift-75 (global)](https://www.kaggle.com/datasets/aqsaumar/climateshift-75-global-climate-change) · [ClimateShift-Alps](https://www.kaggle.com/datasets/aqsaumar/climateshift-alps-snow-weather-glaciers)

---

## What the data shows (1951–1980 vs 1996–2025)

| Indicator (station average) | 1951–1980 | 1996–2025 | Stations with a significant trend* |
|---|---|---|---|
| Mean temperature | 5.1 °C | 6.3 °C (**+1.2 °C**) | **97 % warming**, 0 % cooling |
| Warm nights (hottest 10 % by 1961–90 standards) | 8.9 % of nights | 16.3 % (**nearly doubled**) | 96 % increasing |
| Warm days | 9.3 % of days | 15.2 % | 92 % increasing |
| Frost nights per year | 148 | 138 (**−10**) | 75 % decreasing |
| Days above 25 °C per year | 67 | 74 (**+8**) | 59 % increasing |
| Snow-cover days per year (191 stations) | 62 | 59 | 24 % decreasing |
| Annual precipitation | 644 mm | 675 mm (+5 %) | 33 % wetter, 6 % drier |

\*Mann–Kendall test, p < 0.05, 1950–2025.

- **Median warming: +0.28 °C per decade** (about +2 °C since 1950 at a typical station).
- **The colder the place, the faster it warms:** polar stations +0.39 °C/decade, tropical +0.14 °C/decade.
- **2024 was the warmest year** in the station network (+1.9 °C above 1961–1990).

![then vs now](output/figures/then_vs_now_extremes.png)
![map](output/figures/map_warming_per_decade.png)

---

## Files

| File | Rows | Description |
|---|---|---|
| `stations.csv` | 483 | Station metadata, data coverage, quality statistics and headline warming trend |
| `daily_observations.parquet` | 13.2 M | Daily temperature, precipitation, snowfall and snow depth (a CSV version is on Kaggle, or run the pipeline) |
| `monthly_station_climate.csv` | 437 k | Monthly means and totals plus the temperature anomaly against 1961–1990 |
| `annual_climate_indices.csv` | 36.6 k | 29 yearly climate indicators per station (ETCCDI-style) |
| `station_trends.csv` | 7.1 k | Trend per decade, its significance, and the then-vs-now change for 16 indicators per station |
| `global_context_monthly.csv` / `_annual.csv` | 912 / 76 | Global temperature anomaly, CO₂ and the ENSO index |

### `stations.csv`
| Column | Meaning |
|---|---|
| `station_id` | GHCN-Daily station ID (first 2 letters = FIPS country code) |
| `name`, `country`, `country_code`, `state` | Station name, country, and US/Canadian state or province |
| `latitude`, `longitude`, `elevation_m` | Location (decimal degrees, metres above sea level) |
| `hemisphere`, `latitude_zone` | North/South; tropical (<23.5°), subtropical (<35°), temperate (<55°), subpolar (<66.5°), polar |
| `network_tier` | `core` = ≥80 % complete years and current to 2024/25. `extended` = ≥45 complete years including ≥15 in both 1951–1980 and 1996–2025, ending in 2015 or later (mostly Russia) |
| `wmo_id`, `gsn_station` | WMO number; whether it belongs to the GCOS Surface Network |
| `first_complete_year`, `last_complete_year` | First and last year with ≥330 days of max and min temperature |
| `years_complete_temp`, `_prcp`, `_snow_depth` | Number of complete years for each variable |
| `pct_years_complete_temp` | Share of 1950–2025 with complete temperature data |
| `max_step_detrended_tavg_c`, `max_step_dtr_c` | Homogeneity statistics (see Quality control) |
| `warming_c_per_decade` | Theil–Sen trend of annual mean temperature |
| `warming_1951_1980_to_1996_2025_c` | Mean temperature in 1996–2025 minus 1951–1980 |

### `daily_observations`
`station_id`, `date`, `tmax_c`, `tmin_c`, `tavg_c` (= (tmax+tmin)/2), `prcp_mm`, `snowfall_mm`, `snow_depth_cm`.
Missing values are left empty; nothing is gap-filled.

### `monthly_station_climate.csv`
`tmax_mean_c`, `tmin_mean_c`, `tavg_mean_c`, `prcp_total_mm`, `snow_depth_mean_cm`, `days_with_temp`, `days_with_prcp`,
`tavg_anomaly_c` (against that station's 1961–1990 mean for the same month). A monthly value is blanked if more than 5 days are missing.

### `annual_climate_indices.csv`
Each index is only filled when that year is complete (≥330 days). The `temp_complete`, `prcp_complete` and `snow_complete` flags say which ones are.

| Column | Meaning |
|---|---|
| `tavg_mean_c`, `tmax_mean_c`, `tmin_mean_c` | Annual means |
| `tavg_anomaly_vs_1961_1990_c` | Annual mean minus the station's 1961–1990 mean |
| `txx_c`, `tnn_c`, `txn_c`, `tnx_c` | Hottest day, coldest night, coldest day, warmest night |
| `dtr_mean_c` | Mean diurnal temperature range |
| `frost_days`, `ice_days` | Days with min < 0 °C; days with max < 0 °C |
| `summer_days`, `hot_days_35c`, `tropical_nights` | Days with max > 25 °C; days with max > 35 °C; nights with min > 20 °C |
| `warm_days_pct`, `warm_nights_pct`, `cool_days_pct`, `cool_nights_pct` | % of days above the 90th / below the 10th calendar-day percentile of 1961–1990 (5-day window) |
| `prcp_total_mm`, `wet_days` | Annual precipitation; days with ≥1 mm |
| `heavy_prcp_days_20mm`, `rx1day_mm`, `rx5day_mm` | Days with ≥20 mm; wettest day; wettest 5 days |
| `sdii_mm_per_wet_day` | Mean rain per wet day |
| `cdd_max_dry_spell_days`, `cwd_max_wet_spell_days` | Longest run of dry (<1 mm) days; longest run of wet days |
| `snow_cover_days`, `max_snow_depth_cm`, `snowfall_total_cm` | Days with ≥1 cm of snow on the ground; peak depth; total snowfall |

### `station_trends.csv`
One row per station and indicator: `n_years`, `sen_slope_per_decade` (Theil–Sen), `mann_kendall_p`, `significant_5pct`,
`mean_1951_1980`, `mean_1996_2025`, `change_late_minus_early`.

### `global_context_*.csv`
`global_temp_anomaly_c` (NASA GISTEMP v4, against 1951–1980), `co2_ppm` (Mauna Loa, from 1958),
`oni_enso_index` (Oceanic Niño Index), and `enso_phase` (El Niño ≥ +0.5, La Niña ≤ −0.5; annual file only).

---

## How it is built

```
NOAA GHCN-Daily (≈130k stations)
  └─ stations with max temp, min temp and precipitation from ≤1950 to ≥2025 ............ 3,399
      └─ best 4 candidates per 3°×3° grid cell (GSN > WMO > HCN priority) ............... 1,372
          └─ NOAA quality flags removed + physical range checks
              └─ completeness tiers (core / extended)
                  └─ homogeneity check (rejects station moves and instrument jumps) ..... 53 rejected
                      └─ best station per cell ........................................... 483
```

- **One station per 3° cell** keeps the sample spatially balanced, so dense networks (US, Europe) do not swamp the statistics.
- **Quality control:** every value NOAA flagged is dropped; tmax < tmin, impossible temperatures, and negative or extreme rain or snow are removed.
- **Homogeneity:** for every possible break year, the 10 years before are compared with the 10 years after.
  A station is rejected if the jump in its **detrended** mean temperature is > 4 °C, or the jump in its diurnal range is > 2 °C.
  Detrending first keeps genuine fast warming (for example Svalbard); a jump in diurnal range is a typical sign of a station move or instrument change.

### Rebuild it yourself
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python pipeline/build_dataset.py          # about 15 minutes; downloads about 1 GB of station files from NOAA
python pipeline/make_figures.py
```
A GitHub Action (`.github/workflows/yearly-rebuild.yml`) rebuilds the dataset every January and publishes a new Kaggle version.

---

## Limitations (please read)
- **Coverage is uneven.** GHCN-Daily has few long, current daily records in Africa, South Asia, South America and the Middle East,
  so the network is mostly North America, Europe, Russia and Australia (16 tropical stations). Treat "global" results as *mid/high-latitude land*.
- The homogeneity check catches large jumps, not small ones. For research-grade trends, compare against homogenised products such as Berkeley Earth or HadEX.
- Many Russian stations are in the `extended` tier because their GHCN-Daily records thin out after about 2018.
- `tavg_c` is (tmax+tmin)/2, which is the convention for climate indices, not a 24-hour average.

## Sources and credit
| Source | Used for | Licence |
|---|---|---|
| [NOAA NCEI GHCN-Daily](https://www.ncei.noaa.gov/products/land-based-station/global-historical-climatology-network-daily) — Menne et al. (2012), *J. Atmos. Oceanic Technol.* 29, 897–910 | Station observations | U.S. Government, public domain |
| [NOAA GML Mauna Loa CO₂](https://gml.noaa.gov/ccgg/trends/) | CO₂ | Public domain (please cite) |
| [NASA GISS GISTEMP v4](https://data.giss.nasa.gov/gistemp/) — Lenssen et al. (2019) | Global temperature anomaly | Public domain |
| [NOAA PSL Oceanic Niño Index](https://psl.noaa.gov/data/correlation/oni.data) | ENSO | Public domain |

Index definitions follow the [ETCCDI](http://etccdi.pacificclimate.org/list_27_indices.shtml) climate-extremes conventions.

**Licence:** data CC BY 4.0, code MIT. Please cite as:
> ClimateShift-75: Global daily weather-station observations and climate-change indices, 1950–2025 (v1.0, 2026). https://github.com/Aqsa48/Mountain-Weather-and-Climate-Change
