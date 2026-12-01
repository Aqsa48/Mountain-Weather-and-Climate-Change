"""Make the headline figures (Kaggle cover, LinkedIn carousel, video b-roll).

    python pipeline/make_figures.py
Writes PNGs to output/figures/.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output"
FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "sans-serif", "font.size": 12, "axes.spines.top": False, "axes.spines.right": False})

st = pd.read_csv(OUT / "stations.csv")
ann = pd.read_csv(OUT / "annual_climate_indices.csv")
tr = pd.read_csv(OUT / "station_trends.csv")
glob = pd.read_csv(OUT / "global_context_annual.csv")

# 1. Station-network warming stripes (median anomaly across all stations) -> cover image
net = ann.groupby("year")["tavg_anomaly_vs_1961_1990_c"].median()
fig = plt.figure(figsize=(16, 9))
ax = fig.add_axes([0, 0, 1, 1])
lim = np.nanmax(np.abs(net.values))
ax.bar(net.index, 1, width=1, color=plt.cm.RdBu_r(TwoSlopeNorm(0, -lim, lim)(net.values)))
ax.set_xlim(net.index.min() - 0.5, net.index.max() + 0.5)
ax.set_ylim(0, 1)
ax.axis("off")
fig.text(0.04, 0.12, "ClimateShift-75", color="white", fontsize=64, fontweight="bold")
fig.text(0.04, 0.05, f"{len(st)} weather stations · {st['country'].nunique()} countries · 1950–2025",
         color="white", fontsize=26)
fig.savefig(FIG / "cover_warming_stripes.png", dpi=100)
plt.close(fig)

# 2. Map of warming per decade
w = st.dropna(subset=["warming_c_per_decade"])
fig, ax = plt.subplots(figsize=(14, 7))
sc = ax.scatter(w["longitude"], w["latitude"], c=w["warming_c_per_decade"], cmap="RdBu_r",
                norm=TwoSlopeNorm(0, -0.6, 0.6), s=28, edgecolor="k", linewidth=0.3)
ax.set_xlim(-180, 180); ax.set_ylim(-60, 85)
ax.set_xlabel("Longitude"); ax.set_ylabel("Latitude")
ax.set_title(f"Temperature trend at {len(w)} stations, 1950–2025 (°C per decade)", loc="left", fontweight="bold")
fig.colorbar(sc, ax=ax, shrink=0.8, label="°C per decade")
fig.tight_layout(); fig.savefig(FIG / "map_warming_per_decade.png", dpi=120); plt.close(fig)

# 3. Station network vs global anomaly vs CO2
fig, ax1 = plt.subplots(figsize=(12, 6))
ax1.plot(net.index, net.values, color="#c0392b", lw=1.5, label="Station network median anomaly (vs 1961–1990)")
ax1.plot(net.index, net.rolling(10, center=True).mean(), color="#c0392b", lw=3, alpha=0.5)
ax1.set_ylabel("°C anomaly")
ax2 = ax1.twinx()
ax2.plot(glob["year"], glob["co2_ppm"], color="#2c3e50", lw=2, ls="--", label="CO₂ at Mauna Loa (ppm)")
ax2.set_ylabel("CO₂ ppm"); ax2.spines["right"].set_visible(True)
h1, l1 = ax1.get_legend_handles_labels(); h2, l2 = ax2.get_legend_handles_labels()
ax1.legend(h1 + h2, l1 + l2, loc="upper left", frameon=False)
ax1.set_title("Local stations warm in step with rising CO₂", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "anomaly_vs_co2.png", dpi=120); plt.close(fig)

# 4. Then vs now: extremes
labels = {"frost_days": "Frost nights / yr", "summer_days": "Days > 25 °C / yr", "tropical_nights": "Nights > 20 °C / yr",
          "warm_nights_pct": "Warm nights (% of yr)", "snow_cover_days": "Snow-cover days / yr",
          "rx1day_mm": "Wettest day (mm)"}
t = tr[tr["variable"].isin(labels)].groupby("variable")[["mean_1951_1980", "mean_1996_2025"]].mean().loc[list(labels)]
fig, ax = plt.subplots(figsize=(12, 6))
y = np.arange(len(t))
ax.barh(y + 0.2, t["mean_1951_1980"], height=0.4, color="#7fb3d5", label="1951–1980")
ax.barh(y - 0.2, t["mean_1996_2025"], height=0.4, color="#e74c3c", label="1996–2025")
ax.set_yticks(y, [labels[v] for v in t.index]); ax.invert_yaxis()
for i, (a, b) in enumerate(zip(t["mean_1951_1980"], t["mean_1996_2025"])):
    ax.text(max(a, b) * 1.02, i, f"{(b - a) / a * 100:+.0f}%", va="center", fontweight="bold")
ax.legend(frameon=False); ax.set_title("Then vs now: station average of each indicator", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "then_vs_now_extremes.png", dpi=120); plt.close(fig)

# 5. Warming by latitude zone
order = ["tropical", "subtropical", "temperate", "subpolar", "polar"]
z = st.groupby("latitude_zone")["warming_c_per_decade"].agg(["median", "count"]).reindex(order).dropna()
fig, ax = plt.subplots(figsize=(10, 5))
ax.bar(z.index, z["median"], color=plt.cm.Reds(np.linspace(0.4, 0.9, len(z))))
for i, (m, n) in enumerate(zip(z["median"], z["count"])):
    ax.text(i, m, f"{m:.2f}\n(n={n})", ha="center", va="bottom")
ax.set_ylabel("Median °C per decade")
ax.set_title("The colder the place, the faster it warms", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "warming_by_latitude.png", dpi=120); plt.close(fig)

print("figures written to", FIG)
