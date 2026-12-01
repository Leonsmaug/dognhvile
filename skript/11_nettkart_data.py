# /// script
# requires-python = ">=3.10"
# dependencies = ["geopandas>=1.0", "pyarrow>=17", "shapely>=2"]
# ///
"""
Lager små GeoJSON-filer til nettkartet (nettkart/data/, EPSG:25833, koordinater rundet til meter).
  vegnett.fgb       hele E/R-nettet slått sammen per veg og fylke, forenklet (FlatGeobuf)
  hull.fgb          bare kanter som er i hull i minst én variant, med klasse og tid til nærmeste plass
  plasser.geojson   døgnhvileplassene med oppstillingsplasser og lading
  forslag.geojson   foreslåtte plasser (rasteplass først, deretter fritt)
  meta.json         hovedtall og antakelser
"""
import json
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
    g = g[~g.geometry.is_empty]
    if navn.endswith(".fgb"):
        # FlatGeobuf med romlig indeks: nettleseren henter bare objektene i kartutsnittet
        # med HTTP range requests (cloud native, pensum 2.4)
        g.to_file(KART / navn, driver="FlatGeobuf", SPATIAL_INDEX="YES")
    else:
        g.to_file(KART / navn, driver="GeoJSON", COORDINATE_PRECISION=0)
    print(navn, round((KART / navn).stat().st_size / 1e6, 2), "MB")


v = gpd.read_parquet(UT / "vegnett_hull.parquet")
v = v[~v["ferje"]]
nett = v.dissolve(by=["veg", "fylke"], as_index=False)[["veg", "fylke", "geometry"]]
nett["geometry"] = shapely.line_merge(nett.geometry.values)   # slå sammen småbiter før forenkling
nett = nett.explode(index_parts=False)
skriv(nett, "vegnett.fgb", 300)

h = v[(v.hull_andel > 0) | (v.hull_andel_uten_grense > 0) | (v.hull_andel_diff > 0)].copy()
h["klasse"] = h["hull_klasse"].fillna("")
h["klasse_ug"] = h["hull_klasse_uten_grense"].fillna("")
h["i_hoved"] = (h.hull_andel > 0).astype(int)
h["i_ug"] = (h.hull_andel_uten_grense > 0).astype(int)
h["i_diff"] = (h.hull_andel_diff > 0).astype(int)
h = h.dissolve(by=["veg", "hull_id", "klasse", "klasse_ug", "i_hoved", "i_ug", "i_diff"], as_index=False,
               aggfunc={"t_til_plass": "max", "adt_lange": "max", "fylke": "first"})
skriv(h[["veg", "fylke", "hull_id", "klasse", "klasse_ug", "i_hoved", "i_ug", "i_diff", "t_til_plass", "adt_lange", "geometry"]],
      "hull.fgb", 60)

p = gpd.read_parquet(UT / "dognhvileplasser.parquet")
skriv(p[["nvdb_id", "navn", "veg", "fylke", "plasser_vogntog", "lading_store", "lading_ovrig", "eier", "lokalisert_ved", "geometry"]],
      "plasser.geojson")
k = gpd.read_parquet(UT / "kandidater_rasteplass_forst.parquet")
skriv(k[["rang", "type", "navn", "veg", "km_fjernet", "geometry"]], "forslag.geojson")

r = json.loads((UT / "resultat_v2.json").read_text())
meta = {"laget": r["laget"], "dognhvileplasser": r["dognhvileplasser"], "med_lading": r["med_lading_tunge"],
        "varianter": {n: {k: x[k] for k in ("km_er", "km_hull", "andel_hull", "vtkm_andel_hull", "antall_hull_10km")}
                      for n, x in r["varianter"].items()},
        "forslag": len(r["varianter"]["fast_2.5_grense"]["rasteplass_forst"]),
        "forslag_rasteplass": sum(1 for x in r["varianter"]["fast_2.5_grense"]["rasteplass_forst"] if x["type"] == "rasteplass")}
(KART / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
print(meta)
