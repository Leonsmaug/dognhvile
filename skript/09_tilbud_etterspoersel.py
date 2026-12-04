# /// script
# requires-python = ">=3.10"
# dependencies = ["geopandas>=1.0", "pyarrow>=17", "matplotlib>=3.8", "shapely>=2", "requests>=2.31"]
# ///
"""
Tilbud mot etterspørsel per fylke (kompendiet 12, kort sagt: normaliser, aldri bare antall; 3.1: koropletkart for rater).

  tilbud      = oppstillingsplasser for vogntog på døgnhvileplassene (NVDB 809, egenskap
                «Antall oppstillingsplasser vogntog»), E39 Sokn telles én gang
  etterspørsel = vogntog-km per døgn på E/R i fylket (ÅDT lange kjøretøy × km, fra ut/vegnett_hull.parquet)
  rate        = oppstillingsplasser per 100 000 km kjørt av lange kjøretøy per døgn

Fylkesgrenser: Kartverket «Kommuner» (Geonorge nedlasting, NLOD), slått sammen til fylker
etter de to første sifrene i kommunenummeret. Lagres forenklet i data/fylker.parquet.
Skriver ut/tilbud_etterspoersel.csv og ut/fig_tilbud_etterspoersel.png.
"""
import io, json, zipfile
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import requests
from matplotlib.patches import Patch

ROT = Path(__file__).resolve().parent.parent
DATA, UT = ROT / "data", ROT / "ut"
KOMMUNER_UUID = "041f1e6e-bdbc-4091-b48f-8a5990f3cc5b"
FYLKER = {"03": "Oslo", "11": "Rogaland", "15": "Møre og Romsdal", "18": "Nordland", "31": "Østfold",
          "32": "Akershus", "33": "Buskerud", "34": "Innlandet", "39": "Vestfold", "40": "Telemark",
          "42": "Agder", "46": "Vestland", "50": "Trøndelag", "55": "Troms", "56": "Finnmark"}
DUPLIKAT = {1027840766}   # E39 Sokn, registrert to ganger (se kvalitet.json)


def fylker():
    fil = DATA / "fylker.parquet"
    if fil.exists():
        return gpd.read_parquet(fil)
    bestill = {"email": "", "orderLines": [{"metadataUuid": KOMMUNER_UUID,
               "areas": [{"code": "0000", "type": "landsdekkende", "name": "Hele landet"}],
               "projections": [{"code": "25833"}], "formats": [{"name": "GeoJSON "}]}]}   # merk mellomrom i «GeoJSON »
    o = requests.post("https://nedlasting.geonorge.no/api/order", json=bestill, timeout=60).json()
    z = zipfile.ZipFile(io.BytesIO(requests.get(o["files"][0]["downloadUrl"], timeout=300).content))
    navn = next(n for n in z.namelist() if n.endswith(".geojson"))
    d = json.loads(z.read(navn).decode("utf-8-sig"))
    d["features"] = [f for f in d["features"] if f["properties"]["objtype"] == "Kommune"]
    k = gpd.GeoDataFrame.from_features(d["features"], crs=25833)
    k["fylkesnr"] = k["kommunenummer"].str[:2]
    f = k.dissolve(by="fylkesnr", as_index=False)[["fylkesnr", "geometry"]]
    f["fylke"] = f["fylkesnr"].map(FYLKER)
    f["geometry"] = f.geometry.simplify(500)
    f.to_parquet(fil)
    return f


def main():
    f = fylker()
    veg = gpd.read_parquet(UT / "vegnett_hull.parquet")
    veg = veg[~veg["ferje"]]
    veg["vtkm"] = veg["lengde_km"] * veg["adt_lange"].fillna(0)
    ett = veg.groupby("fylke")["vtkm"].sum()
    dh = gpd.read_parquet(UT / "dognhvileplasser.parquet")
    dh = dh[~dh["nvdb_id"].isin(DUPLIKAT)]
    tilb = dh.groupby("fylke")["plasser_vogntog"].sum()
    ant = dh.groupby("fylke").size()
    f["vogntogkm_dogn"] = f["fylke"].map(ett).fillna(0).round()
    f["oppstillingsplasser"] = f["fylke"].map(tilb).fillna(0).astype(int)
    f["dognhvileplasser"] = f["fylke"].map(ant).fillna(0).astype(int)
    f["rate"] = (f["oppstillingsplasser"] / (f["vogntogkm_dogn"] / 1e5)).round(1)
    f.drop(columns="geometry").sort_values("rate").to_csv(UT / "tilbud_etterspoersel.csv", index=False)
    print(f.drop(columns="geometry").sort_values("rate").to_string())

    # choropleth: sekvensiell blå, 5 klasser (kvantiler), lys = lite tilbud per etterspørsel
    farger = ["#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"]
    import numpy as np
    grenser = np.unique(np.quantile(f["rate"], [0, .2, .4, .6, .8, 1]))
    f["klasse"] = np.clip(np.searchsorted(grenser, f["rate"], side="right") - 1, 0, len(grenser) - 2)
    fig, ax = plt.subplots(figsize=(7, 9))
    for i in range(len(grenser) - 1):
        f[f.klasse == i].plot(ax=ax, color=farger[i], edgecolor="white", linewidth=0.6)
    smaa = f[f.geometry.area < 1.0e10]            # små fylker rundt Oslofjorden får verdien i en liste
    for r in f[f.geometry.area >= 1.0e10].itertuples():
        p = r.geometry.representative_point()
        ax.annotate(f"{r.fylke}\n{r.rate:.0f}".replace(".", ","), (p.x, p.y), ha="center", fontsize=6.5,
                    color="white" if r.klasse >= 2 else "#222")
    ax.text(0.62, 0.42, "Små fylker:\n" + "\n".join(f"{r.fylke}: {r.rate:.0f}" for r in smaa.sort_values("rate").itertuples()),
            transform=ax.transAxes, fontsize=8, va="top")
    ax.set_axis_off(); ax.set_aspect("equal")
    ax.legend(handles=[Patch(color=farger[i], label=f"{grenser[i]:.0f}–{grenser[i + 1]:.0f}")
                       for i in range(len(grenser) - 1)], title="Oppstillingsplasser per 100 000 km\nmed lange kjøretøy per døgn",
              loc="lower right", frameon=False, fontsize=8, title_fontsize=8)
    # Tittel og kilde står som figurtekst i rapporten, ikke i bildet.
    if False: ax.set_title("Tilbud mot etterspørsel: oppstillingsplasser for vogntog\nper 100 000 km kjørt av lange kjøretøy per døgn på E/R", loc="left", fontsize=10)
    if False: fig.text(0.01, 0.01, "Kilder: NVDB 809 og 540 (Statens vegvesen, NLOD), Kartverket kommuner (NLOD). Klasser: kvintiler. "
             "E39 Sokn telt én gang. Lange kjøretøy = over 5,6 m (ikke bare vogntog).", fontsize=6.5, color="#555")
    fig.savefig(UT / "fig_tilbud_etterspoersel.png", dpi=200, bbox_inches="tight")


if __name__ == "__main__":
    main()
