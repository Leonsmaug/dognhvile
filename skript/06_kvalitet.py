# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "shapely>=2", "geopandas>=1.0", "pyarrow>=17", "pyproj>=3.6"]
# ///
"""
Datakvalitet etter ISO 19157 for hullanalysen. Leser data/objekter.json, rådata for 809
(med metadata), ut/vegnett_hull.parquet fra 05 og data/overture_steder.parquet fra 04.

Elementer:
  Fullstendighet       Overture (places) mot NVDB 809: finnes plassene i Overture, og finnes
                       steder i Overture som ser ut som oppstillingsplasser for vogntog, men
                       som mangler i NVDB? Ligger noen av dem i et hull?
  Logisk konsistens    dobbeltregistreringer (nær hverandre eller likt navn), plasser som ikke
                       ligger på E/R, rasteplasser uten kobling til vegnettet
  Stedfesting          avstand fra punktet til E/R-senterlinja
  Tidsmessig kvalitet  hvor gamle ÅDT-tallene er (År, gjelder for), grunnlag for ÅDT,
                       sist endret og etableringsår for døgnhvileplassene
  Tematisk/egenskaper  hvor mange av plassene som har verdi i felt analysen og kartet bruker
Skriver ut/kvalitet.json og ut/overture_kontroll.geojson.
"""
import json, re
from collections import Counter
from pathlib import Path

import numpy as np
import shapely
import geopandas as gpd
import pyarrow.parquet as pq

ROT = Path(__file__).resolve().parent.parent
DATA, UT = ROT / "data", ROT / "ut"
RELEVANT_KAT = {"truck_stop", "truck_gas_station", "rest_area", "rest_stop", "parking"}
NAVN_RE = re.compile(r"døgnhvile|hvileplass|rasteplass|truck ?stop|trucker|vogntog", re.I)


def main():
    obj = json.loads((DATA / "objekter.json").read_text())
    dh = obj["dognhvile"]
    veg = gpd.read_parquet(UT / "vegnett_hull.parquet")
    veg = veg[~veg["ferje"]]
    q = {}

    # ---------------- logisk konsistens
    pkt = gpd.GeoDataFrame([{"id": o["id"], "navn": o["eg"].get("Navn"), "vsr": (o["vsr"] or [""])[0],
                             "geometry": shapely.Point(o["xy"])} for o in dh], crs=25833)
    par = []
    for i in range(len(pkt)):
        for j in range(i + 1, len(pkt)):
            dist = pkt.geometry[i].distance(pkt.geometry[j])
            if dist < 1000 or (pkt.navn[i] and pkt.navn[i] == pkt.navn[j]):
                par.append({"a": pkt.navn[i], "b": pkt.navn[j], "id_a": int(pkt.id[i]), "id_b": int(pkt.id[j]),
                            "avstand_m": round(dist)})
    ikke_er = [{"navn": r.navn, "vsr": r.vsr} for r in pkt.itertuples() if not re.match(r"^(EV|RV)", r.vsr or "")]
    q["logisk_konsistens"] = {"mulige_dobbeltregistreringer": par, "plasser_ikke_stedfestet_paa_E_R": ikke_er}

    # ---------------- stedfesting: avstand til E/R-linja
    tre = shapely.STRtree(veg.geometry.values)
    idx = tre.query_nearest(pkt.geometry.values, return_distance=True, all_matches=False)
    avst = idx[1]
    pkt["avstand_er_m"] = np.round(avst, 1)
    q["stedfesting"] = {"median_m": round(float(np.median(avst)), 1), "maks_m": round(float(avst.max())),
                        "over_200_m": [{"navn": r.navn, "m": round(r.avstand_er_m)} for r in pkt.itertuples()
                                       if r.avstand_er_m > 200]}

    # ---------------- egenskaper (tematisk fullstendighet)
    felt = ["Antall oppstillingsplasser vogntog", "Antall oppstillingspl. med lading, store kjt.",
            "Øvrig tungbil-lading", "Etableringsår", "Toalett", "Dusj", "Belysning", "Eier", "Lokalisert ved"]
    q["egenskaper_utfylt"] = {f: f"{sum(1 for o in dh if o['eg'].get(f) is not None)}/{len(dh)}" for f in felt}
    pv = [o["eg"].get("Antall oppstillingsplasser vogntog") for o in dh]
    q["under_10_oppstillingsplasser"] = sum(1 for v in pv if v is not None and v < 10)

    # ---------------- tidsmessig
    raa = {}
    rf = ROT.parent / "data" / "dhp_809.jsonl"
    if rf.exists():
        for l in rf.open():
            o = json.loads(l); raa[o["id"]] = o.get("metadata", {})
    sist = [raa.get(o["id"], {}).get("sist_modifisert", "")[:4] for o in dh]
    etab = [o["eg"].get("Etableringsår") for o in dh]
    aar = Counter(t["eg"].get("År, gjelder for") for t in obj["trafikk"])
    grunnlag = Counter(t["eg"].get("Grunnlag for ÅDT") for t in obj["trafikk"])
    q["tidsmessig"] = {
        "adt_aar_gjelder_for": dict(sorted(((str(k), v) for k, v in aar.items()), key=lambda x: x[0])),
        "adt_grunnlag": dict(grunnlag.most_common()),
        "dhp_sist_endret_aar": dict(sorted(Counter(sist).items())),
        "dhp_etableringsaar": dict(sorted(Counter(str(e) for e in etab).items())),
        "kravkilde": "Håndbok V136 er fra 2014. Sjekk om den fortsatt gjelder (Statens vegvesen).",
    }
    q["vegnett_uten_adt_km"] = round(float(veg.loc[veg["adt_lange"].isna(), "lengde_km"].sum()))

    # ---------------- fullstendighet mot Overture
    t = pq.read_table(DATA / "overture_steder.parquet").to_pandas()
    t["geometry"] = shapely.from_wkb(t["geometry"])
    ov = gpd.GeoDataFrame(t, geometry="geometry", crs=4326).to_crs(25833)
    ov["relevant"] = ov["kategori"].isin(RELEVANT_KAT) | ov["navn"].fillna("").str.contains(NAVN_RE)
    ov = ov[ov["relevant"]].copy()
    oi, od = tre.query_nearest(ov.geometry.values, return_distance=True, all_matches=False)
    ov["avstand_er_m"] = od
    ov["hull_id"] = veg["hull_id"].values[oi[1]]
    ov = ov[ov["avstand_er_m"] <= 500].copy()            # ved E/R (og dermed i Norge)
    # nærmeste NVDB-plass
    pt = shapely.STRtree(pkt.geometry.values)
    pi, pd_ = pt.query_nearest(ov.geometry.values, return_distance=True, all_matches=False)
    ov["avstand_dhp_m"] = np.round(pd_)
    ov["nvdb_plass"] = pkt["navn"].values[pi[1]]
    mangler_nvdb = ov[ov["avstand_dhp_m"] > 2000]
    oi2, od2 = shapely.STRtree(ov.geometry.values).query_nearest(pkt.geometry.values, return_distance=True, all_matches=False) \
        if len(ov) else (None, np.full(len(pkt), np.inf))
    pkt["overture_innen_1km"] = od2 <= 1000
    q["fullstendighet_overture"] = {
        "release": "2026-11-18.0",
        "overture_relevante_ved_er": int(len(ov)),
        "kategorier": dict(Counter(ov["kategori"].fillna("ingen")).most_common()),
        "nvdb_plasser_med_overture_innen_1km": f"{int(pkt['overture_innen_1km'].sum())}/{len(pkt)}",
        "overture_uten_nvdb_plass_innen_2km": int(len(mangler_nvdb)),
        "overture_uten_nvdb_i_hull": [
            {"navn": r.navn, "kategori": r.kategori, "hull_id": int(r.hull_id), "confidence": round(float(r.confidence), 2)}
            for r in mangler_nvdb.itertuples() if r.hull_id > 0],
    }
    ut = ov[["id", "navn", "kategori", "confidence", "avstand_er_m", "avstand_dhp_m", "nvdb_plass", "hull_id", "geometry"]]
    ut.to_parquet(UT / "overture_kontroll.parquet")
    ut.to_crs(4326).to_file(UT / "overture_kontroll.geojson", driver="GeoJSON")
    pkt.drop(columns="geometry").to_csv(UT / "dognhvileplasser_kvalitet.csv", index=False)
    (UT / "kvalitet.json").write_text(json.dumps(q, ensure_ascii=False, indent=1, default=str))
    print(json.dumps(q, ensure_ascii=False, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
