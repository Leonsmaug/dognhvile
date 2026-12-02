# /// script
# requires-python = ">=3.10"
# dependencies = ["duckdb>=1.4"]
# ///
"""
Tekniske kvalitetskontroller med spatial SQL i DuckDB (kompendiet 6.4 og 8), mot GeoParquet-filene i ut/.
Spørringene står i sql/kvalitet.sql. Kjør fra rotmappa: uv run skript/12_kvalitet_duckdb.py
Skriver ut/kvalitet_duckdb.md (tabellene) og kontrollerer at km i hull er lik tallet fra 05_hullanalyse.py.
"""
import json, os, re
from pathlib import Path
import duckdb

ROT = Path(__file__).resolve().parent.parent
os.chdir(ROT)
con = duckdb.connect()
try:
    con.load_extension("spatial")
except duckdb.Error:
    con.install_extension("spatial")   # henter utvidelsen fra extensions.duckdb.org første gang
    con.load_extension("spatial")

sql = (ROT / "sql" / "kvalitet.sql").read_text()
deler = re.split(r"^-- name: (\w+)\s*$", sql, flags=re.M)[1:]
ut = ["# Kvalitetskontroller i DuckDB", "", "Laget av `skript/12_kvalitet_duckdb.py` fra `sql/kvalitet.sql`.", ""]
svar = {}
for navn, spm in zip(deler[::2], deler[1::2]):
    rel = con.sql(spm.strip().rstrip(";"))
    kol, rader = rel.columns, rel.fetchall()
    svar[navn] = rader
    print(f"\n== {navn}\n{rel}")
    ut += [f"## {navn}", "", "| " + " | ".join(kol) + " |", "|" + "---|" * len(kol)]
    ut += ["| " + " | ".join("" if v is None else str(v) for v in r) + " |" for r in rader] or ["| (ingen rader) |"]
    ut.append("")

# kontroll mot Python-analysen
r = json.loads((ROT / "ut" / "resultat_v2.json").read_text())["varianter"]["fast_2.5_grense"]
km_sql = svar["km_i_hull_totalt"][0][1]
avvik = abs(km_sql - r["km_hull"])
ut += ["Tolkning av dobbeltregistrering: E39 Sokn er registrert to ganger (0 m). E18 Lillesand YX og Circle K",
       "(473 m) er to ulike plasser på hver sin side av vegen (kontrollert i Vegkart 1.12.2026), ikke en feil.", ""]
ut += ["## Kontroll mot 05_hullanalyse.py", "",
       f"Km i hull: DuckDB {km_sql}, Python {r['km_hull']}, avvik {avvik} km.", ""]
print(f"\nKm i hull: DuckDB {km_sql} mot Python {r['km_hull']} (avvik {avvik} km)")
(ROT / "ut" / "kvalitet_duckdb.md").write_text("\n".join(ut))
print("Skrev ut/kvalitet_duckdb.md")
