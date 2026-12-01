# /// script
# requires-python = ">=3.10"
# dependencies = ["requests>=2.31", "shapely>=2"]
# ///
"""
Henter vegobjektene analysen trenger fra NVDB API Les v4 og skriver data/objekter.json.

Kjør:   uv run skript/02_hent_objekter.py

 - 809 Døgnhvileplass: alle (hele landet, alle vegkategorier)
 - 39 Rasteplass: alle (kandidater til nye døgnhvileplasser)
 - 540 Trafikkmengde: på E og R, med ÅDT total og andel lange kjøretøy

Hvert objekt får egenskaper (navn -> verdi), stedfesting på veglenkesekvens
(vls, posisjon) og et punkt i UTM 33 (EPSG:5973 uten høyde = 25833 i plan).
"""
import json, sys, time
from datetime import datetime, timezone
from pathlib import Path

import requests
import shapely

API = "https://nvdbapiles.atlas.vegvesen.no"
s = requests.Session()
s.headers.update({"Accept": "application/json", "X-Client": "IS-930 dognhvile"})
UT = Path(__file__).resolve().parent.parent / "data" / "objekter.json"


def hent(url, params=None):
    for i in range(6):
        r = s.get(url, params=params, timeout=180)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 ** i)
            continue
        if not r.ok:
            sys.exit(f"{r.status_code} fra {r.url}\n{r.text[:500]}")
        return r.json()
    r.raise_for_status()


def paginer(tid, params, navn):
    params = dict(params)
    n = 0
    while True:
        d = hent(f"{API}/vegobjekter/api/v4/vegobjekter/{tid}", params)
        ob = d.get("objekter", [])
        if not ob:
            break
        n += len(ob)
        print(f"\r  {navn}: {n}", end="", flush=True)
        yield from ob
        neste = (d.get("metadata") or {}).get("neste")
        if not neste or not neste.get("start"):
            break
        params["start"] = neste["start"]
    print()


def forenkle(o, med_punkt=True):
    eg = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", [])
          if "verdi" in e and not str(e.get("egenskapstype", "")).startswith("Geometri")}
    lok = o.get("lokasjon") or {}
    steder = []
    for st in lok.get("stedfestinger", []):
        vls = st.get("veglenkesekvensid")
        if vls is None:
            continue
        p = st.get("relativPosisjon", st.get("posisjon", st.get("startposisjon")))
        q = st.get("sluttposisjon", p)
        if p is not None:
            steder.append([vls, p, q])
    ut = {"id": o["id"], "eg": eg, "steder": steder,
          "vsr": [v.get("kortform") for v in lok.get("vegsystemreferanser", [])],
          "kommune": (lok.get("kommuner") or [None])[0],
          "fylke": (lok.get("fylker") or [None])[0]}
    if med_punkt:
        wkt = (o.get("geometri") or {}).get("wkt")
        if wkt:
            g = shapely.force_2d(shapely.from_wkt(wkt))
            c = g if g.geom_type == "Point" else g.representative_point()
            ut["xy"] = [round(c.x, 1), round(c.y, 1)]
    return ut


def main():
    ut = {"laget": datetime.now(timezone.utc).isoformat(timespec="seconds"),
          "kilde": "NVDB API Les v4, Statens vegvesen (NLOD)"}
    felles = {"inkluder": "egenskaper,lokasjon,geometri", "srid": "5973", "antall": 1000}
    ut["dognhvile"] = [forenkle(o) for o in paginer(809, felles, "døgnhvileplass")]
    ut["rasteplass"] = [forenkle(o) for o in paginer(39, felles, "rasteplass")]
    ut["trafikk"] = [forenkle(o, False) for o in paginer(
        540, {"vegsystemreferanse": "E,R", "inkluder": "egenskaper,lokasjon", "antall": 1000}, "trafikkmengde")]
    UT.write_text(json.dumps(ut, ensure_ascii=False, separators=(",", ":")))
    print(f"Skrev {UT} ({UT.stat().st_size / 1e6:.1f} MB): "
          f"{len(ut['dognhvile'])} døgnhvile, {len(ut['rasteplass'])} raste, {len(ut['trafikk'])} trafikk")


if __name__ == "__main__":
    main()
