# /// script
# requires-python = ">=3.10"
# dependencies = ["geopandas>=1.0", "pyarrow>=17", "shapely>=2", "pyproj>=3.6"]
# ///
"""
Lager små GeoJSON-filer til nettkartet (nettkart/data/, EPSG:25833, koordinater rundet til meter).
  vegnett.fgb       hele E/R-nettet slått sammen per veg og fylke, forenklet (FlatGeobuf)
  hull.fgb          bare kanter som er i hull i minst én variant, med klasse og tid til nærmeste plass
  plasser.geojson   døgnhvileplassene med oppstillingsplasser og lading
  forslag.geojson   foreslåtte plasser (rasteplass først, deretter fritt)
  rasteplasser.geojson  hovedrasteplasser (NVDB 39) på E/R, merket om de er kandidater for døgnhvile
  ten_t.geojson     TEN-T veg (NVDB 826), delt i hovednett og samlet nett (avledet, se ten_t_nett())
  meta.json         hovedtall og antakelser
"""
import json
import numpy as np
import pandas as pd
from pyproj import Transformer
from pathlib import Path
import geopandas as gpd
import shapely

ROT = Path(__file__).resolve().parent.parent
UT, KART = ROT / "ut", ROT / "nettkart" / "data"
KART.mkdir(parents=True, exist_ok=True)


def skriv(gdf, navn, toleranse=0):
    g = gdf.copy()
    if toleranse:
        g["geometry"] = g.geometry.simplify(toleranse)
    g["geometry"] = shapely.set_precision(g.geometry.values, 1)
    g = g[~g.geometry.is_empty & g.geometry.notna()]
    if navn.endswith(".fgb"):
        # FlatGeobuf med romlig indeks: nettleseren henter bare objektene i kartutsnittet
        # med HTTP range requests (cloud native, kompendiet 7.3 og 8.4)
        g.to_file(KART / navn, driver="FlatGeobuf", SPATIAL_INDEX="YES")
    else:
        g.to_file(KART / navn, driver="GeoJSON", COORDINATE_PRECISION=0)
    print(navn, round((KART / navn).stat().st_size / 1e6, 2), "MB")


v = gpd.read_parquet(UT / "vegnett_hull.parquet")
v = v[~v["ferje"]]
nett = v.dissolve(by=["veg", "fylke"], as_index=False)[["veg", "fylke", "geometry"]]
nett["geometry"] = shapely.line_merge(nett.geometry.values)   # slå sammen småbiter før forenkling
nett = nett.explode(index_parts=False)
skriv(nett, "vegnett.fgb", 25)   # 25 m: følger vegen i bykart (300 m ga rette streker), +0,3 MB

h = v[(v.hull_andel > 0) | (v.hull_andel_uten_grense > 0) | (v.hull_andel_diff > 0)].copy()
h["klasse"] = h["hull_klasse"].fillna("")
h["klasse_ug"] = h["hull_klasse_uten_grense"].fillna("")
h["i_hoved"] = (h.hull_andel > 0).astype(int)
h["i_ug"] = (h.hull_andel_uten_grense > 0).astype(int)
h["i_diff"] = (h.hull_andel_diff > 0).astype(int)
h = h.dissolve(by=["veg", "hull_id", "klasse", "klasse_ug", "i_hoved", "i_ug", "i_diff"], as_index=False,
               aggfunc={"t_til_plass": "max", "adt_lange": "max", "fylke": "first"})
skriv(h[["veg", "fylke", "hull_id", "klasse", "klasse_ug", "i_hoved", "i_ug", "i_diff", "t_til_plass", "adt_lange", "geometry"]],
      "hull.fgb", 25)

p = gpd.read_parquet(UT / "dognhvileplasser.parquet")
skriv(p[["nvdb_id", "navn", "veg", "fylke", "plasser_vogntog", "lading_store", "lading_ovrig", "eier", "lokalisert_ved", "geometry"]],
      "plasser.geojson")
k = gpd.read_parquet(UT / "kandidater_rasteplass_forst.parquet")
skriv(k[["rang", "type", "navn", "veg", "km_fjernet", "geometry"]], "forslag.geojson")

# ---------- hovedrasteplasser (NVDB 39) på E- og riksveg ----------
obj = json.loads((ROT / "data" / "objekter.json").read_text())
nett_union = shapely.union_all(nett.geometry.values)
rad = []
for o in obj["rasteplass"]:
    eg = o["eg"]
    vsr = (o.get("vsr") or [""])[0]
    if eg.get("Type") != "Hovedrasteplass" or not o.get("xy"):
        continue
    # som i 05: på E/R, eller høyst 1 km fra E/R-nettet (mange er registrert på rampe, fv eller kv)
    if vsr[:2] not in ("EV", "RV") and nett_union.distance(shapely.Point(o["xy"])) > 1000:
        continue
    kandidat = (eg.get("Kjøretøytype, dimensjonerende") in ("Vogntog", "Lastebil")
                and eg.get("Vinterstengning") != "Helt vinterstengt")   # samme filter som 05
    rad.append({"nvdb_id": o["id"], "navn": eg.get("Navn"), "veg": vsr.split(" ")[0], "fylke": o.get("fylke"),
                "dimensjonerende": eg.get("Kjøretøytype, dimensjonerende"), "vinterstengning": eg.get("Vinterstengning"),
                "plasser_store": eg.get("Antall oppstillingspl. store kjt."),
                "lading_store": eg.get("Antall oppstillingspl. med lading, store kjt."),
                "kandidat": int(kandidat), "geometry": shapely.Point(o["xy"])})
rp = gpd.GeoDataFrame(rad, geometry="geometry", crs=25833)
print("hovedrasteplasser på E/R:", len(rp), "kandidater:", int(rp.kandidat.sum()))
skriv(rp, "rasteplasser.geojson")


# ---------- TEN-T (NVDB 826) ----------
def ten_t_nett(vegnr, fylker, x, y):
    """Hovednett etter Prop. 71 LS (2025–2026) kap. 4.2: E6 Oslo–Riksgrensen (Svinesund), E18 Oslo–Riksgrensen
    (Ørje) og E6 Fagernes (sør for Narvik)–Narvik + E10 Narvik–Riksgrensen. Resten av 826 = samlet nett.
    NVDB 826 har ingen egenskap som skiller de to, så dette er avledet (sideanlegg-skillen, ten-t-norge.md)."""
    ost = bool(set(fylker) & {3, 31, 32})
    lon, lat = TIL_LL.transform(x, y)
    if vegnr == "E6" and ost and lat < 59.92:                       # Oslo sentrum og sørover
        return "hovednett"
    if vegnr == "E18" and ost and lon > 10.76 and lat < 59.93:      # Oslo sentrum og østover mot Ørje
        return "hovednett"
    if vegnr == "E6" and 18 in fylker and 68.37 < lat < 68.48 and 17.2 < lon < 17.6:   # Fagernes–Narvik
        return "hovednett"
    if vegnr == "E10" and 18 in fylker and lon > 17.4:              # Narvik–Bjørnfjell
        return "hovednett"
    return "samlet nett"


TIL_LL = Transformer.from_crs(25833, 4326, always_xy=True)
tt = json.loads((ROT / "data" / "ten_t_826.json").read_text())["objekter"]
rad = []
for o in tt:
    lok = o["lokasjon"]
    g = shapely.force_2d(shapely.from_wkt(lok["geometri"]["wkt"]))
    vs = [v["vegsystem"] for v in lok.get("vegsystemreferanser", [])]
    nr = next((f'{v["vegkategori"]}{v.get("nummer")}' for v in vs if v["vegkategori"] in ("E", "R")), None)
    if nr is None:
        continue
    eg = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", [])}
    c = g.centroid
    rad.append({"nvdb_id": o["id"], "veg": nr, "nett": ten_t_nett(nr, lok.get("fylker", []), c.x, c.y),
                "cedr_navn": eg.get("CEDR Strekningsnavn"), "geometry": g})
tg = gpd.GeoDataFrame(rad, geometry="geometry", crs=25833)
km = tg.assign(km=tg.length / 1000).groupby("nett").km.sum().round()
print("TEN-T km (sum av løp, begge retninger ved adskilte løp):", km.to_dict())
tg = tg.dissolve(by=["veg", "nett"], as_index=False)
tg["geometry"] = shapely.line_merge(tg.geometry.values)
skriv(tg[["veg", "nett", "geometry"]], "ten_t.geojson", 150)

r = json.loads((UT / "resultat_v2.json").read_text())
meta = {"laget": r["laget"], "dognhvileplasser": r["dognhvileplasser"], "med_lading": r["med_lading_tunge"],
        "varianter": {n: {k: x[k] for k in ("km_er", "km_hull", "andel_hull", "vtkm_andel_hull", "antall_hull_10km")}
                      for n, x in r["varianter"].items()},
        "hovedrasteplasser": int(len(rp)), "hovedrasteplasser_kandidat": int(rp.kandidat.sum()),
        "ten_t_km": km.to_dict(),
        "forslag": len(r["varianter"]["fast_2.5_grense"]["rasteplass_forst"]),
        "forslag_rasteplass": sum(1 for x in r["varianter"]["fast_2.5_grense"]["rasteplass_forst"] if x["type"] == "rasteplass")}
(KART / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
print(meta)
