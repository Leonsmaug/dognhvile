# /// script
# requires-python = ">=3.10"
# dependencies = ["geopandas>=1.0", "pyarrow>=17", "matplotlib>=3.8", "shapely>=2"]
# ///
"""
Figurer til rapporten (PNG, 200 dpi) fra ut/ (hovedvarianten: fast 2,5 t, grense = plass):
  ut/fig_hullkart.png     E/R-vegnettet, hull, døgnhvileplasser og foreslåtte plasser
  ut/fig_fylker.png       andel av E/R-km i hull per fylke
Farger: blå #257de0 (døgnhvileplass), oransje #f47230 (hull), grå vegnett, svarte ruter for forslag.
"""
import json
from pathlib import Path
import geopandas as gpd
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

UT = Path(__file__).resolve().parent.parent / "ut"
BLAA, ORANSJE, GRAA, TEKST = "#257de0", "#f47230", "#c8c8c8", "#222222"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": "#888"})

res = json.loads((UT / "resultat_v2.json").read_text())
v = res["varianter"]["fast_2.5_grense"]
veg = gpd.read_parquet(UT / "vegnett_hull.parquet")
dhp = gpd.read_parquet(UT / "dognhvileplasser.parquet")
kand = gpd.read_parquet(UT / "kandidater_rasteplass_forst.parquet")

fig, ax = plt.subplots(figsize=(8, 10))
veg[~veg.ferje].plot(ax=ax, color=GRAA, linewidth=0.6)
veg[(veg.hull_andel > 0) & ~veg.ferje].plot(ax=ax, color=ORANSJE, linewidth=2.2)
dhp.plot(ax=ax, color=BLAA, markersize=22, edgecolor="white", linewidth=0.6, zorder=5)
kand.plot(ax=ax, marker="D", color="white", edgecolor="black", markersize=26, linewidth=1.1, zorder=6)
for r in kand.itertuples():
    ax.annotate(str(r.rang), (r.geometry.x, r.geometry.y), xytext=(4, 3), textcoords="offset points",
                fontsize=7, color=TEKST, zorder=7)
ax.set_axis_off(); ax.set_aspect("equal")
ax.legend(handles=[
    Line2D([], [], color=GRAA, lw=1.5, label="E- og riksveg"),
    Line2D([], [], color=ORANSJE, lw=3, label="Hull: over 1,25 t til nærmeste plass (2,5 t mellom)"),
    Line2D([], [], marker="o", ls="", color=BLAA, markeredgecolor="white", ms=7, label=f"Døgnhvileplass (NVDB 809, {len(dhp)})"),
    Line2D([], [], marker="D", ls="", color="white", markeredgecolor="black", ms=6, label="Foreslått plass, nummer = rekkefølge"),
], loc="lower right", frameon=False, fontsize=8)
# ax.set_title(f"Hull mellom døgnhvileplasser: {v['km_hull']:,} av {v['km_er']:,} km E/R ({v["andel_hull"]*100:.1f} %)".replace(",", " ").replace(".", ","),
#             loc="left", fontsize=11, color=TEKST)
# Tittel og kilde står som figurtekst i rapporten, ikke i bildet.
# fig.text(0.01, 0.01, "Kilde: NVDB API Les v4 (Statens vegvesen, NLOD). Kjøretid for vogntog fra fartsgrense (maks 80 km/t). "
#         "Grenseoverganger regnet som plass.\nKrav: håndbok V136 (2014) kap. 4.1. EUREF89 UTM 33.", fontsize=6.5, color="#555")
fig.savefig(UT / "fig_hullkart.png", dpi=200, bbox_inches="tight"); plt.close(fig)

pf = [x for x in v["per_fylke"] if x["fylke"] not in ("None",)]
pf.sort(key=lambda x: x["andel"])
fig, ax = plt.subplots(figsize=(6.5, 4.2))
ax.barh([x["fylke"] for x in pf], [x["andel"] * 100 for x in pf], color=ORANSJE, height=0.7)
for i, x in enumerate(pf):
    if x["andel"] > 0:
        ax.text(x["andel"] * 100 + 0.4, i, f"{x['andel']:.0%} ({x['km_hull']} km)".replace(".", ","), va="center", fontsize=7.5, color=TEKST)
ax.set_xlabel("Andel av fylkets E/R-km i hull (%)"); ax.spines[["top", "right"]].set_visible(False)
ax.grid(axis="x", color="#eee"); ax.set_axisbelow(True)
# ax.set_title("Andel av E- og riksvegnettet i hull, per fylke", loc="left", fontsize=10)
fig.savefig(UT / "fig_fylker.png", dpi=200, bbox_inches="tight"); plt.close(fig)
print("ok")
