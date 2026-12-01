# /// script
# requires-python = ">=3.10"
# dependencies = ["requests>=2.31"]
# ///
"""
Henter råd data fra NVDB API Les v4 (NLOD) til data/:
  vegnett_er.jsonl   segmentert vegnett E og R (kjørende, fase V, VT/VTKB), UTM33
  fart_105.jsonl     fartsgrense på E og R (stedfesting, uten geometri)
  adt_540.jsonl      trafikkmengde på E og R (ÅDT total og andel lange kjøretøy)
  dhp_809.jsonl      døgnhvileplasser, hele landet
  raste_39.jsonl     rasteplasser, hele landet
  katalog.json       datakatalogversjon og tidspunkt
Kjør:  uv run skript/01_hent_nvdb.py
"""
import json, sys, time
from datetime import datetime, timezone
from pathlib import Path
import requests

API = "https://nvdbapiles.atlas.vegvesen.no"
UT = Path(__file__).resolve().parent.parent / "data"
s = requests.Session()
s.headers.update({"Accept": "application/json", "X-Client": "IS-930 dognhvile (UiA, student)"})


def hent(url, params):
    for i in range(6):
        try:
            r = s.get(url, params=params, timeout=180)
        except requests.RequestException:
            time.sleep(2 ** i); continue
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 ** i); continue
        if not r.ok:
            sys.exit(f"{r.status_code} {r.url}\n{r.text[:400]}")
        return r.json()
    sys.exit(f"ga opp: {url}")


def lagre(url, params, fil):
    params = dict(params); n = 0
    with open(UT / fil, "w") as f:
        while True:
            d = hent(url, params)
            ob = d.get("objekter", [])
            if not ob: break
            for o in ob: f.write(json.dumps(o, ensure_ascii=False) + "\n")
            n += len(ob); print(f"\r  {fil}: {n}", end="", flush=True)
            nx = (d.get("metadata") or {}).get("neste")
            if not nx or not nx.get("start"): break
            params["start"] = nx["start"]
    print()


UT.mkdir(exist_ok=True)
ER = {"vegsystemreferanse": "E,R"}
VO = f"{API}/vegobjekter/api/v4/vegobjekter"
(UT / "katalog.json").write_text(json.dumps({
    "hentet": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "katalog": hent(f"{API}/datakatalog/api/v1/versjon", {})}, ensure_ascii=False))
lagre(f"{VO}/809", {"inkluder": "metadata,egenskaper,lokasjon,geometri", "srid": "5973", "antall": 1000}, "dhp_809.jsonl")
lagre(f"{VO}/39", {"inkluder": "metadata,egenskaper,lokasjon,geometri", "srid": "5973", "antall": 1000}, "raste_39.jsonl")
lagre(f"{VO}/540", {**ER, "inkluder": "egenskaper,lokasjon", "antall": 1000}, "adt_540.jsonl")
lagre(f"{VO}/105", {**ER, "inkluder": "egenskaper,lokasjon", "antall": 1000}, "fart_105.jsonl")
lagre(f"{API}/vegnett/api/v4/veglenkesekvenser/segmentert",
      {**ER, "trafikantgruppe": "K", "detaljniva": "VT,VTKB", "srid": "5973", "antall": 1000}, "vegnett_er.jsonl")
