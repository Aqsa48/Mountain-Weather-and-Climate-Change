# ClimateShift-75 launch kit

Every number below comes from the v1.0 build (`output/build_summary.json`, `station_trends.csv`).
Rebuild the dataset? Re-check the numbers before posting.

---

## 1. LinkedIn post (main launch)

Attach the **5 figures as a PDF carousel** (`output/figures/`, in this order: cover → then_vs_now → map → warming_by_latitude → anomaly_vs_co2).
Put the Kaggle and GitHub links in the **first comment**, not the post (LinkedIn shows posts with links to fewer people).

> In the 1950s, about 1 night in 11 counted as "unusually warm."
> Today it's 1 in 6.
>
> I wanted to see climate change in raw measurements, not in models or headlines.
> So I built an open dataset from 75 years of thermometer and rain-gauge readings.
>
> 🌍 ClimateShift-75
> • 483 weather stations in 27 countries, 1950–2025
> • 13.2 million daily observations
> • 29 climate indicators per station per year: heat, frost, warm nights, heavy rain, dry spells, snow
> • Trend tests for every station, plus CO₂, global temperature and El Niño for context
>
> What the data says:
> 🔥 97% of stations warmed significantly. None cooled significantly.
> 🌙 Unusually warm nights almost doubled (8.9% → 16.3% of nights).
> ❄️ 10 fewer frost nights a year than in 1951–1980.
> 🧊 The colder the place, the faster it warms: polar stations +0.39 °C per decade, tropical +0.14 °C.
> 📈 2024 was the hottest year across the network.
>
> How it's built:
> ✅ Only official open data (NOAA GHCN-Daily, NASA GISTEMP, NOAA CO₂)
> ✅ One script rebuilds everything, so every number can be checked
> ✅ Quality control and an automatic check that removes station moves and instrument changes
> ✅ Updated every year
>
> It's free on Kaggle and GitHub, with a starter notebook. Links in the first comment 👇
>
> If you work in data science, climate, or teaching, I'd love to see what you find in it.
> Which place should I look at next?
>
> #ClimateChange #DataScience #OpenData #Kaggle #Python #ClimateData #DataVisualization

**First comment:**
> 📦 Kaggle: https://www.kaggle.com/datasets/aqsaumar/climateshift-75-global-climate-change
> 💻 GitHub (code + docs): <link>
> 📓 Starter notebook "Is your city warming?": <link>
> Sources: NOAA NCEI GHCN-Daily, NASA GISS GISTEMP v4, NOAA GML Mauna Loa CO₂, NOAA PSL ONI.

### Follow-up posts (one a week, same carousel style)
1. **"Is your city warming?"** — 3 or 4 station charts (pick ones your network knows), asking people to request a city in the comments
2. **"How I cleaned 13 million rows"** — the East London (South Africa) station with a fake 6 °C drop in 2000, and how the homogeneity check caught it. Behind-the-scenes posts do well with data people.
3. **"The Arctic is warming 3× faster than the tropics"** — the latitude chart
4. **"Community notebooks"** — feature the best Kaggle notebooks other people wrote with your data and tag their authors

---

## 2. Video script (≈ 2½ minutes, horizontal 16:9; cut a 60-second vertical version from scenes 1, 3, 4, 6)

| # | Time | On screen | Voice-over |
|---|---|---|---|
| 1 | 0:00–0:10 | `cover_warming_stripes.png`, stripes appear one by one from left to right | "Each stripe is one year, from 1950 to 2025. Blue is cooler, red is warmer. This isn't a model. It's thermometer readings." |
| 2 | 0:10–0:30 | Map of the stations, zooming out | "I took 75 years of daily readings from weather stations all over the world: almost five hundred stations and thirteen million days. All of it comes from open data published by NOAA and NASA." |
| 3 | 0:30–0:55 | `then_vs_now_extremes.png`, bars growing | "Compare the 1950s–70s with the last thirty years. Frost nights are down by ten a year. Hot days are up. And unusually warm nights have almost doubled." |
| 4 | 0:55–1:15 | `map_warming_per_decade.png` | "Ninety-seven percent of stations warmed significantly, and not one cooled significantly. The darkest red is in the Arctic: Siberia, Alaska, Svalbard." |
| 5 | 1:15–1:35 | `warming_by_latitude.png` | "There's a clear pattern: the colder the place, the faster it warms. Polar stations warm almost three times as fast as tropical ones." |
| 6 | 1:35–1:55 | `anomaly_vs_co2.png` | "Put local temperatures next to carbon dioxide measured at Mauna Loa, and they rise together." |
| 7 | 1:55–2:15 | Screen recording: README, pipeline code scrolling, then the Kaggle page | "The dataset is free. One Python script downloads the raw data, removes bad values, finds stations with broken records, and calculates 29 climate indicators. Anyone can run it and check my work." |
| 8 | 2:15–2:30 | Kaggle page plus the starter notebook; a station search for a city | "It's on Kaggle and GitHub, with a starter notebook where you type in a city. Link below. Tell me which place I should look at next." |

**Recording tips:** record the voice-over first, then time the visuals to it. Show your face for scenes 1 and 8 (people trust a person more than a slideshow).
Add burned-in captions, because most LinkedIn video is watched without sound. Upload the video natively to LinkedIn; don't just post a YouTube link.

**Short titles to test:** "75 years of weather data, one chart" · "Warm nights have doubled since the 1950s" · "I analysed 13 million weather records"

---

## 3. Kaggle description (paste into the dataset page)

Use the README from "What the data shows" down to "Limitations". Then:
- Cover image: `output/figures/cover_warming_stripes.png`
- Column descriptions: copy from the README data dictionary into each file's column panel (this is needed for a 10/10 usability score)
- Upload `notebooks/starter_climateshift75.ipynb` as a public notebook attached to the dataset
- Tags: climate change, weather, earth and nature, environment, time series analysis, global
- Update frequency: annually

## 4. Reddit (r/datasets), day 1
**Title:** [OC] ClimateShift-75: 13M daily weather observations from 483 stations, 1950–2025, with 29 climate-extreme indices (open, reproducible)
**Body:** 3–4 sentences on what it is and how it's built, plus the limitations paragraph from the README (being upfront about the coverage gap earns trust on Reddit), and the links.
