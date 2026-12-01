# /// script
# requires-python = ">=3.10"
# dependencies = ["pyarrow>=17", "s3fs", "shapely>=2"]
# ///
"""
Henter steder fra Overture Maps (places, release 2026-11-18.0) i Norge som kan være
oppstillingsplasser for tunge kjøretøy: kategori med «truck» eller «rest_area»,
eller navn med «døgnhvile», «hvileplass», «rasteplass» eller «truck».
Leser GeoParquet rett fra S3 med filter på bbox-kolonnen (radgruppe-statistikk),
så bare små deler av datasettet lastes ned. (DuckDB-utvidelser er sperret i sandkassen.)
Skriver data/overture_steder.parquet.
"""
from pathlib import Path
import pyarrow.dataset as ds, pyarrow.compute as pc, pyarrow.parquet as pq, pyarrow as pa, s3fs

UT = Path(__file__).resolve().parent.parent / "data" / "overture_steder.parquet"
REL = "2026-11-18.0"
fs = s3fs.S3FileSystem(anon=True)
d = ds.dataset(f"overturemaps-us-west-2/release/{REL}/theme=places/type=place/", filesystem=fs, format="parquet")
f = ((pc.field("bbox", "xmin") > 4.0) & (pc.field("bbox", "xmax") < 31.5)
     & (pc.field("bbox", "ymin") > 57.8) & (pc.field("bbox", "ymax") < 71.3))
t = d.to_table(filter=f, columns=["id", "names", "taxonomy", "basic_category", "confidence", "addresses", "geometry", "sources"])
print("i bbox:", t.num_rows)
navn = pc.utf8_lower(pc.struct_field(t["names"], "primary").fill_null(""))
kat = pc.utf8_lower(pc.struct_field(t["taxonomy"], "primary").fill_null(""))
bas = pc.utf8_lower(t["basic_category"].fill_null(""))
m = None
for kol, ord_ in ((kat, ["truck", "rest_area"]), (bas, ["truck", "rest_area"]),
                  (navn, ["døgnhvile", "hvileplass", "rasteplass", "truck"])):
    for o in ord_:
        x = pc.match_substring(kol, o)
        m = x if m is None else pc.or_(m, x)
u = t.filter(m)
ut = pa.table({"id": u["id"], "navn": pc.struct_field(u["names"], "primary"),
               "kategori": pc.struct_field(u["taxonomy"], "primary"),
               "basic_category": u["basic_category"], "confidence": u["confidence"],
               "geometry": u["geometry"]})
pq.write_table(ut, UT)
print("treff:", ut.num_rows)
import collections
print(collections.Counter(ut["kategori"].to_pylist()).most_common(20))
