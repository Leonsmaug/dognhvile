# /// script
# requires-python = ">=3.10"
# dependencies = ["requests>=2.31", "geopandas>=1.0", "pyarrow>=17", "shapely>=2", "pyproj>=3.6"]
# ///
"""
Ladestasjoner fra NOBIL (Enova) koblet mot døgnhvileplassene (NVDB 809) og E/R-nettet.

NVDB 809 har to ladefelt («Antall oppstillingspl. med lading, store kjt.» og «Øvrig
tungbil-lading»), men de mangler for mange plasser. NOBIL er registeret over offentlige
ladestasjoner og brukes her som uavhengig kilde.

 1. Henter hele datadumpen for Norge (NOBIL API v3, datadump.php) til data/nobil_NOR.json.gz.
    Krever miljøvariabelen NOBIL_APIKEY (GitHub-hemmelighet). Uten nøkkel brukes fila som
    ligger fra før, slik at analysen kan kjøres i sandkassen (nobil.no er sperret der).
 2. Lager ladestasjoner som punkter i EPSG:25833 med maks effekt, antall hurtigpunkter
    (>= HURTIG_KW) og antall punkter merket for tunge kjøretøy, og avstand til nærmeste E/R.
 3. Kobler hver døgnhvileplass til NOBIL-stasjoner innen RADIUS_M og sammenligner med
    ladefeltene i NVDB.

Attributtkodene i NOBIL leses fra navnene i dataene (attrname), ikke fra faste id-er.
ut/nobil_attributter.json lister alle navn og verdier som finnes, så tolkningen kan sjekkes
mot API-dokumentasjonen (info.nobil.no/api).

Lisens: NOBIL av Enova, CC BY 4.0.

Kjør:  NOBIL_APIKEY=... uv run skript/13_nobil_lading.py     (henter og analyserer)
       uv run skript/13_nobil_lading.py                       (bare analyse av lagret fil)
"""
import gzip, json, os, re, sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import geopandas as gpd
import pandas as pd
import requests
import shapely

ROT = Path(__file__).resolve().parent.parent
RAA = ROT / "data" / "nobil_NOR.json.gz"
UT = ROT / "ut"
URL = "https://nobil.no/api/server/datadump.php"

RADIUS_M = 500      # NOBIL-stasjon regnes som «på plassen» innenfor denne avstanden
VED_ER_M = 500      # stasjon regnes som «ved E/R» innenfor denne avstanden
HURTIG_KW = 150     # grense for hurtiglading aktuell for tunge kjøretøy (AFIR: ladepunkt >= 350 kW,
                    # her lavere for å fange dagens anlegg; justeres ved behov)
TUNG_ORD = ("tung", "heavy", "lastebil", "truck", "buss", "bus")


def hent():
    nokkel = os.environ.get("NOBIL_APIKEY", "").strip()
    if not nokkel:
        if RAA.exists():
            print(f"Ingen NOBIL_APIKEY, bruker {RAA.relative_to(ROT)}")
            return
        sys.exit("Mangler NOBIL_APIKEY og data/nobil_NOR.json.gz finnes ikke.")
    params = {"apikey": nokkel, "countrycode": "NOR", "format": "json", "file": "false"}
    for forsok in range(4):
        try:
            r = requests.get(URL, params=params, timeout=300)
            r.raise_for_status()
            data = r.json()
            break
        except (requests.RequestException, ValueError) as e:
            # skriv ikke ut URL-en, den inneholder nøkkelen
            print(f"Forsøk {forsok + 1} feilet: {type(e).__name__}")
            if forsok == 3:
                sys.exit("Klarte ikke å hente NOBIL-datadumpen.")
    if not data.get("chargerstations"):
        sys.exit(f"Tomt svar fra NOBIL (nøkler i svaret: {list(data)[:5]}). Sjekk nøkkelen.")
    data["_hentet"] = date.today().isoformat()
    with gzip.open(RAA, "wt", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"Hentet {len(data['chargerstations'])} stasjoner til {RAA.relative_to(ROT)}")


def verdier(x):
    """NOBIL bruker objekt med nøkler «1», «2» ... eller tom liste. Gi alltid en liste."""
    if isinstance(x, dict):
        return list(x.values())
    return list(x) if isinstance(x, list) else []


def kw(tekst):
    """«150 kW DC», «7,4 kW - 230V 1-phase max 32A» -> 150.0, 7.4"""
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*kW", tekst or "", re.I)
    return float(m.group(1).replace(",", ".")) if m else None


def posisjon(p):
    """«(58.1467,7.9956)» -> (lon, lat)"""
    tall = re.findall(r"-?\d+(?:\.\d+)?", p or "")
    if len(tall) < 2:
        return None
    lat, lon = float(tall[0]), float(tall[1])
    return lon, lat


def les():
    with gzip.open(RAA, "rt", encoding="utf-8") as f:
        data = json.load(f)
    navn_verdier = defaultdict(Counter)
    rader = []
    for s in data["chargerstations"]:
        cs = s.get("csmd", {})
        pos = posisjon(cs.get("Position"))
        if not pos:
            continue
        attr = s.get("attr", {})
        st = {a.get("attrname", ""): a.get("trans") or a.get("attrval") for a in verdier(attr.get("st"))}
        for k, v in st.items():
            navn_verdier["st: " + k][str(v)] += 1
        maks, n_hurtig, n_tung, n_punkt, kontakter = None, 0, 0, 0, Counter()
        for punkt in verdier(attr.get("conn")):
            n_punkt += 1
            ca = {a.get("attrname", ""): a.get("trans") or a.get("attrval") for a in verdier(punkt)}
            for k, v in ca.items():
                navn_verdier["conn: " + k][str(v)] += 1
            effekt = next((kw(v) for k, v in ca.items() if "capacity" in k.lower() or "effekt" in k.lower()), None)
            if effekt is not None:
                maks = max(maks or 0, effekt)
                n_hurtig += effekt >= HURTIG_KW
            kjt = " ".join(str(v) for k, v in ca.items() if "vehicle" in k.lower() or "kjøretøy" in k.lower())
            kontakt_tekst = str(ca.get("Connector") or "")
            n_tung += any(o in kjt.lower() for o in TUNG_ORD) or kontakt_tekst == "MCS"
            kontakt = next((v for k, v in ca.items() if k.lower() in ("connector", "kontakt")), None)
            if kontakt:
                kontakter[str(kontakt)] += 1
        rader.append({
            "nobil_id": cs.get("International_id") or cs.get("id"),
            "navn": cs.get("name"), "kommune": cs.get("Municipality"), "fylke": cs.get("County"),
            "eier": cs.get("Owned_by"), "punkter": n_punkt, "maks_kw": maks,
            "hurtig_punkter": n_hurtig, "tung_punkter": n_tung,
            "kontakter": "; ".join(f"{k} ({n})" for k, n in kontakter.most_common()),
            "tilgjengelighet": st.get("Availability"), "oppdatert": cs.get("Updated"),
            "geometry": shapely.Point(*pos),
        })
    attributter = {k: dict(v.most_common(25)) for k, v in sorted(navn_verdier.items())}
    gdf = gpd.GeoDataFrame(rader, crs=4326).to_crs(25833)
    return gdf, attributter, data


def main():
    hent()
    lad, attributter, data = les()
    (UT / "nobil_attributter.json").write_text(json.dumps(attributter, ensure_ascii=False, indent=1))

    # avstand til nærmeste E/R-kant
    veg = gpd.read_parquet(UT / "vegnett_hull.parquet")[["veg", "geometry"]]
    n = gpd.sjoin_nearest(lad, veg, how="left", distance_col="avstand_er_m")
    n = n[~n.index.duplicated()]
    lad["naermeste_veg"] = n["veg"]
    lad["avstand_er_m"] = n["avstand_er_m"].round(0)
    lad["ved_er"] = lad["avstand_er_m"] <= VED_ER_M
    lad.to_parquet(UT / "nobil_ladestasjoner.parquet")

    # kobling mot døgnhvileplassene
    dhp = gpd.read_parquet(UT / "dognhvileplasser.parquet")
    nabo = gpd.sjoin_nearest(dhp, lad, how="left", max_distance=RADIUS_M,
                             distance_col="avstand_m", lsuffix="dhp", rsuffix="nobil")
    rader = []
    for nid, g in nabo.groupby("nvdb_id", sort=False):
        p = g.iloc[0]
        innen = lad[lad.distance(p.geometry) <= RADIUS_M]
        nobil = len(innen) > 0
        nvdb_mangler = pd.isna(p["lading_store"]) and pd.isna(p["lading_ovrig"])
        nvdb = (p["lading_store"] or 0) > 0 or p["lading_ovrig"] == "Ja"
        # bare punkter merket for lastebil/buss (Vehicle type) eller MCS teller som tungbil-lading;
        # hurtiglading for personbil (>= HURTIG_KW) står som egen kolonne
        tung_nobil = nobil and innen["tung_punkter"].sum() > 0
        if nvdb_mangler:
            status = "NVDB mangler felt, NOBIL har tungbil-lading" if tung_nobil else (
                "NVDB mangler felt, NOBIL har annen lading" if nobil else "NVDB mangler felt, ingen i NOBIL")
        elif nvdb and tung_nobil:
            status = "begge"
        elif nvdb:
            status = "bare NVDB"
        elif tung_nobil:
            status = "bare NOBIL"
        else:
            status = "ingen"
        rader.append({
            "nvdb_id": nid, "navn": p["navn_dhp"], "veg": p["veg"], "fylke": p["fylke_dhp"],
            "nvdb_lading_store": p["lading_store"], "nvdb_lading_ovrig": p["lading_ovrig"],
            "nobil_stasjoner": len(innen), "nobil_maks_kw": innen["maks_kw"].max() if nobil else None,
            "nobil_hurtig_punkter": int(innen["hurtig_punkter"].sum()),
            "nobil_tung_punkter": int(innen["tung_punkter"].sum()),
            "naermeste_nobil": p["navn_nobil"] if nobil else None,
            "avstand_m": round(p["avstand_m"]) if nobil else None, "status": status,
        })
    tab = pd.DataFrame(rader)
    tab.to_csv(UT / "lading_ved_plasser.csv", index=False)

    er = lad[lad["ved_er"]]
    sammendrag = {
        "kilde": "NOBIL av Enova, CC BY 4.0 (nobil.no)", "hentet": data.get("_hentet"),
        "stasjoner_norge": len(lad), "stasjoner_ved_er": int(len(er)),
        "stasjoner_ved_er_med_hurtig": int((er["hurtig_punkter"] > 0).sum()),
        "stasjoner_ved_er_merket_tung": int((er["tung_punkter"] > 0).sum()),
        "parametre": {"RADIUS_M": RADIUS_M, "VED_ER_M": VED_ER_M, "HURTIG_KW": HURTIG_KW},
        "dognhvileplasser": len(tab),
        "status": tab["status"].value_counts().to_dict(),
    }
    (UT / "nobil_lading.json").write_text(json.dumps(sammendrag, ensure_ascii=False, indent=1))
    print(json.dumps(sammendrag, ensure_ascii=False, indent=1))
    if not any("capacity" in k.lower() or "effekt" in k.lower() for k in attributter):
        print("ADVARSEL: fant ikke effekt-attributt. Se ut/nobil_attributter.json og juster les().")


if __name__ == "__main__":
    main()
