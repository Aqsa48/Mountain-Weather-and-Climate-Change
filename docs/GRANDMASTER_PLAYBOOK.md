# Kaggle Datasets Grandmaster playbook

## 1. What "Datasets Grandmaster" takes

| Tier | Datasets requirement |
|---|---|
| Expert | 3 bronze medals |
| Master | 1 gold + 4 silver medals |
| **Grandmaster** | **5 gold + 5 silver medals** |

| Medal (per dataset) | Upvotes needed* |
|---|---|
| Bronze | 5 |
| Silver | 20 |
| Gold | 50 |

\*Kaggle counts only upvotes from non-novice accounts and removes votes it flags as abusive.
Medals (and the tier) can be **lost** if voters withdraw votes or get banned.
Check the current numbers on Kaggle's Progression page before you plan around them.

**So the real goal is: 5 datasets with 50+ genuine non-novice upvotes, plus 5 more with 20+.**
One dataset will not do it. You need a **series**.

### Never do these (bans and medal removal)
- Upvote rings ("I upvote yours, you upvote mine") in groups, WhatsApp chats or Telegram channels
- Second accounts, paid votes, asking colleagues to make accounts to vote
- Re-uploading someone else's Kaggle dataset as yours (it also gets few votes, because people recognise it)

---

## 2. The plan: a "ClimateShift" dataset series

Build **one reusable pipeline**, then make a family of datasets that link to each other.
Each new one advertises the others, and followers you gain on #1 see #2 straight away.

| # | Dataset | Open online source | Why people want it |
|---|---|---|---|
| 1 | **ClimateShift-75: global weather 1950–2025** (this repo) | NOAA GHCN-Daily, NASA GISTEMP, NOAA CO₂, ENSO | The popular Berkeley Earth temperature dataset on Kaggle stops in 2013; this one is daily, newer and includes extreme-weather indices |
| 2 | ClimateShift-Snow: shrinking winters in the Alps and the Rockies | GHCN SNWD, GeoSphere Austria, MeteoSwiss OGD, DWD | Snow and ski seasons are relatable; you already researched this |
| 3 | ClimateShift-Ice: Arctic and Antarctic sea ice, daily 1978– | NSIDC Sea Ice Index | Striking visuals; strong time-series and forecasting use |
| 4 | ClimateShift-Glaciers: mass balance of world glaciers | WGMS Fluctuations of Glaciers, GLAMOS | Very few clean versions exist on Kaggle |
| 5 | ClimateShift-Sea: tide-gauge sea level 1900– | PSMSL | Long series that coastal cities care about |
| 6 | ClimateShift-Heat: city heatwaves and humid-heat days | GHCN + ERA5 (Copernicus CDS) | Topical every summer; health angle |
| 7 | ClimateShift-Fire: global active-fire detections | NASA FIRMS | Popular with computer-vision and geospatial users |
| 8 | ClimateShift-Air: CO₂, CH₄ and N₂O greenhouse gases | NOAA GML | Small, clean, ideal for beginners, gets steady votes |

Release one every 3–4 weeks so each launch gets your full attention.

---

## 3. Make each dataset win on Kaggle

**Usability score 10/10** (Kaggle shows it on the card, and people filter by it):
- [ ] Title, plus a subtitle that states the benefit
- [ ] Cover image (use `output/figures/cover_warming_stripes.png`) and a thumbnail
- [ ] A description with: what it is, its sources, how it was built, and ideas for using it
- [ ] A description for every file and **every column** (copy from README's data dictionary)
- [ ] Licence (CC BY 4.0), tags, provenance, and the expected update frequency
- [ ] At least one public notebook that uses it

**Notebooks bring upvotes to datasets.** Publish 2–3 of your own on launch day:
1. *Starter EDA*: load the data and make 5 charts (beginners fork it, and forks show up on the dataset page)
2. *"Is my city warming?"*: an interactive notebook where you change one station ID
3. *Forecasting or ML*: for example, predict next year's frost days, or cluster stations by trend

These notebooks also earn **Notebooks** medals, which is a second progression track.

**Keep it alive.** Datasets that update stay in "Recently updated" and keep collecting votes.
The included GitHub Action rebuilds every January and pushes a new Kaggle version.

**Be present.** Answer every comment on the dataset within a day. Upvote and comment on
notebooks other people write with your data, and feature the best ones in your description.

---

## 4. Launch-week publicity (outside Kaggle)

| When | Channel | What to post |
|---|---|---|
| Day 0 (Tue–Thu, about 14:00 UTC) | Kaggle | Publish the dataset and 2 notebooks. Post in the Kaggle *Datasets* discussion forum |
| Day 0 | LinkedIn | Text post + a **PDF carousel** of the 5 figures (carousels get much more reach than links). Put the link in the first comment |
| Day 0 | GitHub | Repo with README, badges, Kaggle link and a **Zenodo DOI** (connect Zenodo to GitHub releases, which makes the dataset citable) |
| Day 1 | Reddit | r/datasets ("[OC] I built…"), r/dataisbeautiful (one strong chart, tagged OC, and follow that subreddit's rules), r/climatechange |
| Day 2 | Video | 90-second vertical cut for LinkedIn and YouTube Shorts; full 3-minute version on YouTube |
| Day 3 | Blog | Medium or Towards Data Science article "How I built a 76-year climate dataset from open data" |
| Week 2 | Lists | Pull request to *awesome-public-datasets* on GitHub; submit to the *Data Is Plural* newsletter; mirror on Hugging Face Datasets |
| Ongoing | News hooks | Re-share around record heat news, COP (November), Earth Day (22 April), and when NOAA or NASA announce the yearly global temperature (January) |

**Messaging that works:** lead with a finding, not with the dataset.
"Nights above 20 °C have increased by X% since the 1950s" gets far more clicks than "New dataset uploaded."

**Build relationships, not vote trades.** Comment thoughtfully on other people's climate datasets
and notebooks, and tag the data providers (NOAA, NASA) and climate educators when you post.
People who find your work useful will follow and vote on their own.

---

## 5. Tracking

Keep a simple sheet: dataset, launch date, upvotes on day 1, 7 and 30, downloads, notebooks using it, and which channel sent traffic.
After 2–3 launches, do more of whatever brought the votes.
