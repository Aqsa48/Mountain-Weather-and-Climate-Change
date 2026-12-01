"""Headline figures for ClimateShift-Alps -> alps/output/figures/."""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.colors import TwoSlopeNorm

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_alps import ALPS_POLYGON, OUT  # noqa: E402

FIG = OUT / "figures"
FIG.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.size": 12, "axes.spines.top": False, "axes.spines.right": False})
st = pd.read_csv(OUT / "stations.csv")
ann = pd.read_csv(OUT / "annual_climate_indices.csv")
ss = pd.read_csv(OUT / "snow_seasons.csv")
tr = pd.read_csv(OUT / "station_trends.csv")
gl = pd.read_csv(OUT / "glacier_mass_balance.csv")
glob = pd.read_csv(OUT / "global_context_annual.csv")
BANDS = ["low (<800 m)", "mid (800-1500 m)", "high (1500-2500 m)", "summit (>2500 m)"]
px, py = ALPS_POLYGON.exterior.xy

# 1. cover: Alpine warming stripes
net = ann.groupby("year")["tavg_anomaly_vs_1961_1990_c"].median()
fig = plt.figure(figsize=(16, 9)); ax = fig.add_axes([0, 0, 1, 1])
lim = np.nanmax(np.abs(net.values))
ax.bar(net.index, 1, width=1, color=plt.cm.RdBu_r(TwoSlopeNorm(0, -lim, lim)(net.values)))
ax.set_xlim(net.index.min() - .5, net.index.max() + .5); ax.set_ylim(0, 1); ax.axis("off")
fig.text(.04, .12, "ClimateShift-Alps", color="white", fontsize=64, fontweight="bold")
fig.text(.04, .05, f"{len(st)} stations · {st.country.nunique()} countries · snow · glaciers · 1950–2025", color="white", fontsize=26)
fig.savefig(FIG / "cover_alps_warming_stripes.png", dpi=100); plt.close(fig)

# 2. map
fig, ax = plt.subplots(figsize=(13, 7))
ax.plot(px, py, color="0.5", lw=1)
s2 = st[~st.has_climate_series]
ax.scatter(s2.longitude, s2.latitude, s=14, facecolor="none", edgecolor="0.4", lw=.6, label="snow-only series")
c = st[st.has_climate_series]
sc = ax.scatter(c.longitude, c.latitude, c=c.warming_c_per_decade, cmap="RdBu_r", norm=TwoSlopeNorm(0, -.6, .6),
                s=30 + c.elevation_m / 40, edgecolor="k", lw=.3, label="temperature series (size = elevation)")
fig.colorbar(sc, ax=ax, shrink=.8, label="°C per decade, 1950–2025")
ax.set_aspect(1.45); ax.legend(loc="lower right", frameon=False, fontsize=10)
ax.set_title("Warming at every Alpine station", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "map_alps_warming.png", dpi=120); plt.close(fig)

# 3. snow then vs now by elevation band
s = tr[tr.variable == "snow_cover_days"].merge(st[["station_id", "elevation_band"]], on="station_id")
b = s.groupby("elevation_band")[["mean_1951_1980", "mean_1996_2025"]].mean().reindex(BANDS).dropna()
n = s.groupby("elevation_band").size().reindex(b.index)
fig, ax = plt.subplots(figsize=(11, 6)); x = np.arange(len(b))
ax.bar(x - .2, b.mean_1951_1980, .4, color="#7fb3d5", label="1951–1980")
ax.bar(x + .2, b.mean_1996_2025, .4, color="#e74c3c", label="1996–2025")
for i, (e, l) in enumerate(zip(b.mean_1951_1980, b.mean_1996_2025)):
    ax.text(i + .2, l + 3, f"{l - e:+.0f} days\n({(l - e) / e * 100:+.0f}%)", ha="center", fontweight="bold", fontsize=10)
ax.set_xticks(x, [f"{k}\nn={v}" for k, v in zip(b.index, n)]); ax.set_ylabel("Days with snow on the ground per winter")
ax.legend(frameon=False); ax.set_title("Alpine winters have lost snow days at every elevation", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "snow_days_by_elevation.png", dpi=120); plt.close(fig)

# 4. warming vs elevation
c = st.dropna(subset=["warming_c_per_decade", "elevation_m"])
fig, ax = plt.subplots(figsize=(10, 6))
ax.scatter(c.elevation_m, c.warming_c_per_decade, c="#c0392b", alpha=.7)
k = np.polyfit(c.elevation_m, c.warming_c_per_decade, 1); xx = np.linspace(c.elevation_m.min(), c.elevation_m.max(), 50)
ax.plot(xx, np.polyval(k, xx), "k--", lw=1)
ax.axhline(glob.set_index("year").loc[1950:2025, "global_temp_anomaly_c"].pipe(
    lambda s: np.polyfit(s.index, s.values, 1)[0] * 10), color="#2c3e50", lw=2, label="global average trend (GISTEMP)")
ax.set_xlabel("Station elevation (m)"); ax.set_ylabel("°C per decade"); ax.legend(frameon=False)
ax.set_title("Every elevation band warms about twice as fast as the planet", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "warming_vs_elevation.png", dpi=120); plt.close(fig)

# 5. glaciers: cumulative annual mass balance since 1950 for continuously measured glaciers
g = gl[(gl.hydrological_year > 1950)].dropna(subset=["annual_balance_mm_we"])
counts = g.groupby("glacier").hydrological_year.nunique()
long = counts[counts >= 60].index
fig, ax = plt.subplots(figsize=(12, 6))
for name in long:
    x = g[g.glacier == name].set_index("hydrological_year")["annual_balance_mm_we"].sort_index()
    ax.plot(x.index, x.cumsum() / 1000, lw=2, label=name)
ax.axhline(0, color="0.6", lw=.8)
ax.set_ylabel("Cumulative mass balance since 1950 (m water equivalent)")
ax.legend(frameon=False, fontsize=9, ncol=2)
ax.set_title("Since 1950, Swiss reference glaciers lost 22–61 m of water equivalent", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "glacier_cumulative_mass_balance.png", dpi=120); plt.close(fig)

# 6. Alps vs global
gg = glob.set_index("year")["global_temp_anomaly_c"]
gg = gg - gg.loc[1961:1990].mean()
fig, ax = plt.subplots(figsize=(12, 6))
ax.plot(net.index, net.rolling(10, center=True).mean(), color="#c0392b", lw=3, label="Alps (station median, 10-yr mean)")
ax.plot(net.index, net, color="#c0392b", lw=1, alpha=.4)
ax.plot(gg.index, gg.rolling(10, center=True).mean(), color="#2c3e50", lw=3, label="Global (GISTEMP, 10-yr mean)")
ax.plot(gg.index, gg, color="#2c3e50", lw=1, alpha=.4)
ax.set_ylabel("°C vs 1961–1990"); ax.legend(frameon=False, loc="upper left")
ax.set_title("The Alps are warming about twice as fast as the world", loc="left", fontweight="bold")
fig.tight_layout(); fig.savefig(FIG / "alps_vs_global.png", dpi=120); plt.close(fig)
print("figures ->", FIG)
