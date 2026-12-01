# /// script
# requires-python = ">=3.10"
# dependencies = ["requests>=2.31", "shapely>=2", "pyproj>=3.6"]
# ///
"""
Henter E- og R-vegnettet med fartsgrense og ferjer fra NVDB API Les v4 og
skriver data/segmenter.json, som bygg_graf.py gjør om til en kjøretidsgraf.

Kjør:   uv run data/hent_segmenter.py            (noen minutter, mest paginering)
        uv run data/hent_segmenter.py --fylke 42 (rask test)

Steg for steg:
 1. Datakatalogversjonen noteres. Katalogtyper med «rute» eller «ferje» i navnet
    skrives ut, så vi har fasit på om det finnes en egen type for riksvegruter.
 2. Segmentert vegnett for E og R (trafikantgruppe K, fase V, vegtrasé) hentes
    med start- og sluttnode, typeveg og geometri i UTM33.
 3. Fartsgrense (type 105) hentes uten geometri og kobles til segmentene på
    veglenkesekvens og posisjon, som i norges-puls.
 4. Ferjestrekninger kjennes igjen på typeveg. De får ingen fartsgrense;
    bygg_graf.py gir dem egen fart og ventetid.
"""
import argparse, json, sys, time
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import requests
import shapely
from pyproj import Transformer

API = "https://nvdbapiles.atlas.vegvesen.no"
HEADERS = {"Accept": "application/json", "X-Client": "IS-930 dognhvile"}
UT = Path(__file__).resolve().parent.parent / "data" / "segmenter.json"
FARTSGRENSE = 105
FORENKLING_M = 15

til_lonlat = Transformer.from_crs(5973, 4326, always_xy=True)
s = requests.Session()
s.headers.update(HEADERS)


def hent(url, params=None, forsok=5):
    for i in range(forsok):
        r = s.get(url, params=params, timeout=120)
        if r.status_code in (429, 500, 502, 503, 504):
            time.sleep(2 ** i)
            continue
        if not r.ok:
            sys.exit(f"{r.status_code} fra {r.url}\n{r.text[:500]}")
        return r.json()
    r.raise_for_status()


def paginer(url, params, navn):
    params = dict(params)
    n = 0
    while True:
        data = hent(url, params)
        objekter = data.get("objekter", [])
        if not objekter:
            break
        n += len(objekter)
        print(f"\r  {navn}: {n}", end="", flush=True)
        yield from objekter
        neste = (data.get("metadata") or {}).get("neste")
        if not neste or not neste.get("start"):
            break
        params["start"] = neste["start"]
    print()


def katalogsjekk():
    """Skriv ut typer med «rute» eller «ferje» i navnet, og egenskapen Fartsgrense."""
    typer = hent(f"{API}/datakatalog/api/v1/vegobjekttyper", {"inkluder": "minimum"})
    print("Katalogtyper med «rute» eller «ferje» i navnet:")
    funn = []
    for t in typer:
        navn = t.get("navn", "")
        if "rute" in navn.lower() or "ferje" in navn.lower():
            print(f"  {t['id']:>5}  {navn}")
            funn.append({"id": t["id"], "navn": navn})
    t = hent(f"{API}/datakatalog/api/v1/vegobjekttyper/{FARTSGRENSE}", {"inkluder": "egenskapstyper"})
    print(f"Type {FARTSGRENSE}: {t['navn']}")
    for e in t.get("egenskapstyper", []):
        if e["navn"].lower() == "fartsgrense":
            print(f"  egenskap {e['id']}: {e['navn']}")
            return e["id"], funn
    sys.exit(f"Fant ikke egenskapen Fartsgrense i type {FARTSGRENSE}")


def hent_bomstasjoner(filt):
    """Bomstasjoner på E og R med alle egenskaper (navn -> verdi) og plass på
    vegnettet. Typen slås opp på navn i katalogen; egenskapene skrives ut, så
    bygg_graf.py kan velge takstfeltene på navn."""
    typer = hent(f"{API}/datakatalog/api/v1/vegobjekttyper", {"inkluder": "minimum"})
    tid = next((t["id"] for t in typer if t.get("navn", "").lower() == "bomstasjon"), None)
    if tid is None:
        print("Fant ikke typen Bomstasjon i katalogen")
        return []
    t = hent(f"{API}/datakatalog/api/v1/vegobjekttyper/{tid}", {"inkluder": "egenskapstyper"})
    print(f"Type {tid}: {t['navn']}")
    for e in t.get("egenskapstyper", []):
        verdier = [v.get("verdi") for v in (e.get("tillatte_verdier") or []) if not v.get("sluttdato")]
        print(f"  {e['id']:>6}  {e['navn']}  [{e.get('egenskapstype')}]" + (f"  {verdier}" if verdier else ""))
    ut = []
    for o in paginer(f"{API}/vegobjekter/api/v4/vegobjekter/{tid}",
                     {**filt, "inkluder": "egenskaper,lokasjon,geometri", "srid": "4326", "antall": 1000},
                     "bomstasjoner"):
        eg = {e["navn"]: e.get("verdi") for e in o.get("egenskaper", [])
              if e.get("egenskapstype") not in ("Geometri", "Punkt", "Linje", "Flate") and "verdi" in e}
        steder = []
        for st in (o.get("lokasjon") or {}).get("stedfestinger", []):
            vls = st.get("veglenkesekvensid")
            pos = st.get("relativPosisjon", st.get("posisjon", st.get("startposisjon")))
            if vls is not None and pos is not None:
                steder.append([vls, pos, st.get("retning")])
        vsr = [v.get("kortform") for v in (o.get("lokasjon") or {}).get("vegsystemreferanser", [])]
        lonlat = None
        wkt = (o.get("geometri") or {}).get("wkt")
        if wkt:
            g = shapely.from_wkt(wkt)
            c = g.representative_point() if not isinstance(g, shapely.Point) else g
            # aksefølgen i WKT for 4326 er uklar; snu hvis første tall ser ut som breddegrad
            x, y = c.x, c.y
            lonlat = [round(y, 5), round(x, 5)] if x > 50 else [round(x, 5), round(y, 5)]
        ut.append({"id": o["id"], "egenskaper": eg, "steder": steder, "vsr": vsr, "lonlat": lonlat})
    print(f"{len(ut)} bomstasjoner. Eksempler:")
    for b in ut[:5]:
        print("  ", json.dumps(b, ensure_ascii=False)[:600])
    return ut


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fylke", help="avgrens til ett fylke, for raske tester")
    a = ap.parse_args()
    filt = {"vegsystemreferanse": "E,R"}
    if a.fylke:
        filt["fylke"] = a.fylke

    versjon = hent(f"{API}/datakatalog/api/v1/versjon")
    print("Datakatalog:", versjon)
    e_fart, rutetyper = katalogsjekk()

    print("Henter vegnett …")
    segmenter = []
    typeveg = Counter()
    for seg in paginer(f"{API}/vegnett/api/v4/veglenkesekvenser/segmentert",
                       {**filt, "trafikantgruppe": "K", "detaljniva": "VT,VTKB",
                        "srid": "5973", "antall": 1000}, "segmenter"):
        vsr = seg.get("vegsystemreferanse") or {}
        vs = vsr.get("vegsystem") or {}
        if vs.get("fase") not in (None, "V"):
            continue
        wkt = (seg.get("geometri") or {}).get("wkt")
        if not wkt:
            continue
        tv = seg.get("typeVeg") or seg.get("typeveg") or ""
        typeveg[tv] += 1
        segmenter.append({
            "veg": f"{vs.get('vegkategori', '?')}{vs.get('nummer', '?')}",
            "vls": seg["veglenkesekvensid"],
            "mid": (seg["startposisjon"] + seg["sluttposisjon"]) / 2,
            "a": seg["startposisjon"], "b": seg["sluttposisjon"],
            "fra": seg.get("startnode"), "til": seg.get("sluttnode"),
            "ferje": "ferje" in tv.lower(),
            "geom": shapely.force_2d(shapely.from_wkt(wkt)),
        })
    print("Typeveg:", dict(typeveg))

    print("Henter fartsgrense …")
    idx = defaultdict(list)
    for o in paginer(f"{API}/vegobjekter/api/v4/vegobjekter/{FARTSGRENSE}",
                     {**filt, "inkluder": "egenskaper,lokasjon", "antall": 1000}, "fartsgrense"):
        v = next((e.get("verdi") for e in o.get("egenskaper", []) if e.get("id") == e_fart), None)
        if v is None:
            continue
        for st in (o.get("lokasjon") or {}).get("stedfestinger", []):
            vls, p, q = st.get("veglenkesekvensid"), st.get("startposisjon"), st.get("sluttposisjon")
            if vls is not None and p is not None and q is not None:
                idx[vls].append((min(p, q), max(p, q), int(float(v))))

    ut = []
    uten_fart = 0.0
    for sg in segmenter:
        fart = next((v for p, q, v in idx.get(sg["vls"], ()) if p <= sg["mid"] <= q), None)
        if fart is None and not sg["ferje"]:
            uten_fart += sg["geom"].length
        xy = shapely.get_coordinates(shapely.simplify(sg["geom"], FORENKLING_M))
        lon, lat = til_lonlat.transform(xy[:, 0], xy[:, 1])
        flat = []
        for x, y in zip(lon, lat):
            flat += [round(float(x), 5), round(float(y), 5)]
        ut.append({"veg": sg["veg"], "fra": sg["fra"], "til": sg["til"], "fart": fart,
                   "ferje": sg["ferje"], "vls": sg["vls"], "a": sg["a"], "b": sg["b"], "lonlat": flat})

    bom = hent_bomstasjoner(filt)

    km = sum(sg["geom"].length for sg in segmenter) / 1000
    km_ferje = sum(sg["geom"].length for sg in segmenter if sg["ferje"]) / 1000
    print(f"{len(ut)} segmenter, {km:.0f} km, {km_ferje:.0f} km ferje, "
          f"{uten_fart / 1000:.0f} km veg uten fartsgrense")
    UT.write_text(json.dumps({
        "laget": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "kilde": "NVDB API Les v4, Statens vegvesen (NLOD)",
        "katalogversjon": versjon,
        "rutetyper_i_katalogen": rutetyper,
        "typeveg": dict(typeveg),
        "bomstasjoner": bom,
        "segmenter": ut,
    }, separators=(",", ":"), ensure_ascii=False))
    print(f"Skrev {UT} ({UT.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
