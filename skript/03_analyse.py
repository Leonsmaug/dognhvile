# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "scipy>=1.11", "pyproj>=3.6", "shapely>=2"]
# ///
"""
Hullanalyse for døgnhvileplasser langs E- og riksvegnettet.

Kjør:   uv run skript/03_analyse.py [--terskel 2.5]

Steg:
 1. Graf fra data/segmenter.json (NVDB segmentert vegnett E+R, fase V, kjørende).
    Kjøretid for vogntog per segment = lengde / (faktor * min(fartsgrense, 80)).
    Tunge kjøretøy har 80 km/t som høyeste fart, så motorveg teller som 80.
    Ferjer gir ingen kjøretid (sjåføren kjører ikke på ferja), men de binder
    vegnettet sammen. Brudd i kryss lappes som i norge-krympet (60 m).
 2. Døgnhvileplassene (NVDB 809) kobles til vegnettet via stedfestingen
    (veglenkesekvens + posisjon). Ligger plassen ikke på E/R, kobles den til
    nærmeste E/R-segment med tilkomsttid (luftlinje / 30 km/t), maks 5 km.
 3. Dijkstra fra alle plassene samtidig gir kjøretid til nærmeste plass i hver
    node. For hver kant regnes den lengste tiden til nærmeste plass langs
    kanten: (d_i + d_j + t) / 2. Kravet i håndbok V136 er maks 2,5 t mellom to
    plasser, altså maks 1,25 t til nærmeste plass. Delen av kanten som ligger
    lenger unna, er i hull.
 4. Sammenhengende kanter i hull slås sammen til hull. For hvert hull: lengde,
    største tid til nærmeste plass, tungtrafikk (ÅDT lange kjøretøy, NVDB 540),
    fylke, og om hullet ender ved riksgrensen eller i en blindveg (randeffekt).
 5. Kandidater: rasteplasser (NVDB 39) dimensjonert for vogntog eller lastebil
    og ikke helt vinterstengt. Grådig maks-dekning: velg den kandidaten som
    fjerner flest vogntog-km i hull, legg den til, regn på nytt, gjenta.
 6. Skriver data/resultat.json og nettkart/data/*.geojson (EPSG:4326).
"""
import argparse, json, math
from collections import defaultdict, Counter
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree

ROT = Path(__file__).resolve().parent.parent
DATA = ROT / "data"
KART = ROT / "nettkart" / "data"
TIL_UTM = Transformer.from_crs(4326, 25833, always_xy=True)
TIL_LL = Transformer.from_crs(25833, 4326, always_xy=True)

SNAP_M = 60
SNAP_FART = 30
TUNG_MAKS = 80
TILKOMST_FART = 30
TILKOMST_MAKS_M = 5000


def faktor(fart):
    if fart >= 90: return 0.95
    if fart >= 80: return 0.88
    if fart >= 70: return 0.85
    if fart >= 60: return 0.8
    return 0.7


def vogntog_tid(L_km, fart):
    v = min(fart or 80, TUNG_MAKS)
    return L_km / (faktor(v) * v)


def bygg_graf():
    d = json.loads((DATA / "segmenter.json").read_text())
    nokkel, nxy, kanter = {}, [], []
    for s in d["segmenter"]:
        ll = np.asarray(s["lonlat"], float).reshape(-1, 2)
        if len(ll) < 2:
            continue
        x, y = TIL_UTM.transform(ll[:, 0], ll[:, 1])
        xy = np.column_stack([x, y])
        for k, p in ((s["fra"], xy[0]), (s["til"], xy[-1])):
            if k not in nokkel:
                nokkel[k] = len(nxy); nxy.append(p)
        i, j = nokkel[s["fra"]], nokkel[s["til"]]
        L = float(np.hypot(*np.diff(xy, axis=0).T).sum()) / 1000
        t = 0.0 if s["ferje"] else vogntog_tid(L, s.get("fart"))
        kanter.append(dict(i=i, j=j, L=L, t=t, fart=s.get("fart"), ferje=s["ferje"], veg=s["veg"],
                           vls=s["vls"], a=min(s["a"], s["b"]), b=max(s["a"], s["b"]),
                           okende=s["a"] <= s["b"], xy=xy))
    nxy = np.array(nxy)
    # lapp brudd
    tre = cKDTree(nxy)
    lapper = 0
    for _ in range(5):
        n = len(nxy)
        A = coo_matrix((np.ones(len(kanter)), ([k["i"] for k in kanter], [k["j"] for k in kanter])), shape=(n, n))
        nk, lab = connected_components(A, directed=False)
        stor = np.bincount(lab).argmax()
        nye = 0
        for p, q in tre.query_pairs(SNAP_M):
            if lab[p] != lab[q] and (lab[p] != stor or lab[q] != stor):
                L = float(np.hypot(*(nxy[p] - nxy[q]))) / 1000
                kanter.append(dict(i=p, j=q, L=L, t=L / SNAP_FART, fart=SNAP_FART, ferje=False, veg="lapp",
                                   vls=None, a=0, b=0, okende=True, xy=np.array([nxy[p], nxy[q]])))
                lab[q] = lab[p]; nye += 1
        lapper += nye
        if not nye:
            break
    n = len(nxy)
    A = coo_matrix((np.ones(len(kanter)), ([k["i"] for k in kanter], [k["j"] for k in kanter])), shape=(n, n))
    nk, lab = connected_components(A, directed=False)
    andel = np.bincount(lab).max() / n
    km = sum(k["L"] for k in kanter if k["veg"] != "lapp")
    print(f"Graf: {n} noder, {len(kanter)} kanter, {km:.0f} km, {lapper} lapper, "
          f"{nk} komponenter, største har {andel:.1%} av nodene")
    return nxy, kanter, lab, d


def trafikk_per_kant(kanter, obj):
    """ÅDT total og ÅDT lange kjøretøy per kant fra NVDB 540 (stedfesting på vls)."""
    idx = defaultdict(list)
    for o in obj["trafikk"]:
        adt = o["eg"].get("ÅDT, total")
        andel = o["eg"].get("ÅDT, andel lange kjøretøy")
        if adt is None:
            continue
        lange = adt * (andel or 0) / 100
        for vls, p, q in o["steder"]:
            idx[vls].append((min(p, q), max(p, q), adt, lange, andel is not None))
    mangler = 0.0
    for k in kanter:
        k["adt"] = k["lange"] = None
        if k["vls"] is None:
            continue
        mid = (k["a"] + k["b"]) / 2
        hit = next((h for h in idx.get(k["vls"], ()) if h[0] <= mid <= h[1]), None)
        if hit:
            k["adt"], k["lange"] = hit[2], hit[3]
        elif not k["ferje"]:
            mangler += k["L"]
    print(f"Trafikk: {mangler:.0f} km E/R uten ÅDT")


def plasser_paa_graf(punkter, kanter, navn):
    """Kobler punkter (med stedfesting og xy) til kanter. Gir liste med
    (indeks, kant, andel langs kanten fra i, tilkomsttid_t, metode)."""
    per_vls = defaultdict(list)
    for e, k in enumerate(kanter):
        if k["vls"] is not None:
            per_vls[k["vls"]].append((k["a"], k["b"], e))
    # nærmeste kant via geometri
    mids, eid = [], []
    for e, k in enumerate(kanter):
        if k["ferje"] or k["veg"] == "lapp":
            continue
        for p in k["xy"]:
            mids.append(p); eid.append(e)
    tre = cKDTree(np.array(mids)); eid = np.array(eid)
    ut, metoder = [], Counter()
    for n, o in enumerate(punkter):
        treff = None
        for vls, p, q in o["steder"]:
            for a, b, e in per_vls.get(vls, ()):
                if a <= p <= b:
                    k = kanter[e]
                    f = (p - a) / (b - a) if b > a else 0.5
                    if not k["okende"]:
                        f = 1 - f
                    treff = (n, e, f, 0.0, "stedfesting"); break
            if treff: break
        if not treff and o.get("xy"):
            dist, ix = tre.query(o["xy"])
            if dist <= TILKOMST_MAKS_M:
                e = int(eid[ix]); k = kanter[e]
                # andel langs kanten etter nærmeste knekkpunkt
                kum = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(k["xy"], axis=0).T))])
                kp = int(np.argmin(np.hypot(*(k["xy"] - np.array(o["xy"])).T)))
                f = kum[kp] / kum[-1] if kum[-1] > 0 else 0.5
                treff = (n, e, f, dist / 1000 / TILKOMST_FART, "naermeste")
        if treff:
            ut.append(treff); metoder[treff[4]] += 1
        else:
            metoder["ikke_koblet"] += 1
    print(f"{navn}: {dict(metoder)}")
    return ut


def avstand_til_plass(n, kanter, koblinger):
    """Multi-kilde Dijkstra. Hver plass blir en virtuell node koblet til begge ender av kanten."""
    rader, kol, vekt = [], [], []
    for k in kanter:
        rader += [k["i"], k["j"]]; kol += [k["j"], k["i"]]; vekt += [k["t"] + 1e-9] * 2
    kilde = n
    for (_, e, f, tilk, _) in koblinger:
        k = kanter[e]
        rader += [kilde, kilde]; kol += [k["i"], k["j"]]
        vekt += [tilk + f * k["t"] + 1e-9, tilk + (1 - f) * k["t"] + 1e-9]
    G = csr_matrix((vekt, (rader, kol)), shape=(n + 1, n + 1))
    return dijkstra(G, directed=True, indices=kilde)[:n]


def hull_per_kant(kanter, dist, R):
    """Andel av hver kant (km) som ligger mer enn R timer fra nærmeste plass, og toppverdi."""
    for k in kanter:
        di, dj, t = dist[k["i"]], dist[k["j"]], k["t"]
        if not np.isfinite(di) or not np.isfinite(dj):
            k["topp"] = math.inf; k["hull_andel"] = 1.0; continue
        k["topp"] = (di + dj + t) / 2
        if t <= 0:
            k["hull_andel"] = 1.0 if min(di, dj) > R else 0.0; continue
        lo, hi = max(0.0, R - di), min(t, dj + t - R)
        k["hull_andel"] = max(0.0, hi - lo) / t


def vogntogkm_i_hull(kanter):
    return sum(k["L"] * k["hull_andel"] * (k["lange"] or 0) for k in kanter)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--terskel", type=float, default=2.5, help="maks timer mellom to plasser")
    a = ap.parse_args()
    R = a.terskel / 2

    nxy, kanter, lab, seg = bygg_graf()
    obj = json.loads((DATA / "objekter.json").read_text())
    trafikk_per_kant(kanter, obj)
    n = len(nxy)

    dh = obj["dognhvile"]
    k_dh = plasser_paa_graf(dh, kanter, "Døgnhvileplasser")
    dist = avstand_til_plass(n, kanter, k_dh)
    hull_per_kant(kanter, dist, R)

    vei = [k for k in kanter if k["veg"] != "lapp"]
    km = sum(k["L"] for k in vei if not k["ferje"])
    km_hull = sum(k["L"] * k["hull_andel"] for k in vei if not k["ferje"])
    vtkm = sum(k["L"] * (k["lange"] or 0) for k in vei if not k["ferje"])
    vtkm_hull = vogntogkm_i_hull([k for k in vei if not k["ferje"]])
    print(f"Terskel {a.terskel} t: {km_hull:.0f} av {km:.0f} km ({km_hull / km:.1%}) i hull, "
          f"vogntog-km i hull {vtkm_hull / vtkm:.1%}")

    # sammenhengende hull
    hk = [e for e, k in enumerate(kanter) if k["hull_andel"] > 0 and not k["ferje"]]
    rad = [kanter[e]["i"] for e in hk]; kol = [kanter[e]["j"] for e in hk]
    H = coo_matrix((np.ones(len(hk)), (rad, kol)), shape=(n, n))
    _, hlab = connected_components(H, directed=False)
    grupper = defaultdict(list)
    for e in hk:
        grupper[hlab[kanter[e]["i"]]].append(e)
    grad = np.bincount([k["i"] for k in kanter] + [k["j"] for k in kanter], minlength=n)
    hull = []
    for g, es in grupper.items():
        L = sum(kanter[e]["L"] * kanter[e]["hull_andel"] for e in es)
        if L < 1:
            continue
        topp = max(kanter[e]["topp"] for e in es)
        veger = Counter()
        for e in es:
            veger[kanter[e]["veg"]] += kanter[e]["L"] * kanter[e]["hull_andel"]
        lange = [kanter[e]["lange"] for e in es if kanter[e]["lange"] is not None]
        noder = {kanter[e]["i"] for e in es} | {kanter[e]["j"] for e in es}
        blind = sum(1 for v in noder if grad[v] == 1)
        hull.append(dict(id=0, km=round(L, 1), topp_t=round(float(topp), 2) if np.isfinite(topp) else None,
                         spenn_t=round(float(2 * topp), 2) if np.isfinite(topp) else None,
                         veger=[v for v, _ in veger.most_common(4)],
                         lange_maks=round(max(lange)) if lange else None,
                         lange_snitt=round(float(np.mean(lange))) if lange else None,
                         vtkm=round(sum(kanter[e]["L"] * kanter[e]["hull_andel"] * (kanter[e]["lange"] or 0) for e in es)),
                         blindender=blind, kanter=es))
    hull.sort(key=lambda h: -h["km"])
    for i, h in enumerate(hull, 1):
        h["id"] = i
    print(f"{len(hull)} hull over 1 km. Største:")
    for h in hull[:12]:
        print(f"  {h['id']:>3} {h['km']:>6.0f} km  spenn {h['spenn_t']} t  {h['veger']}  lange snitt {h['lange_snitt']}  blindender {h['blindender']}")

    # kandidater
    ras = [r for r in obj["rasteplass"]
           if r["eg"].get("Kjøretøytype, dimensjonerende") in ("Vogntog", "Lastebil")
           and r["eg"].get("Vinterstengning") != "Helt vinterstengt"]
    k_ras = plasser_paa_graf(ras, kanter, "Kandidat-rasteplasser")
    # bare kandidater som ligger i eller ved hull (kant med hull_andel > 0 eller topp > R - 0.25)
    k_ras = [c for c in k_ras if kanter[c[1]]["topp"] > R - 0.25]
    print(f"{len(k_ras)} kandidater i eller nær hull")
    valgt, naa = [], list(k_dh)
    vt0 = vogntogkm_i_hull(vei)
    km0 = km_hull
    for runde in range(25):
        best = None
        for c in k_ras:
            if c in valgt:
                continue
            dd = avstand_til_plass(n, kanter, naa + [c])
            hull_per_kant(kanter, dd, R)
            v = vogntogkm_i_hull(vei)
            if best is None or v < best[0]:
                best = (v, c, sum(k["L"] * k["hull_andel"] for k in vei if not k["ferje"]))
        if best is None or vt0 - best[0] < 1:
            break
        valgt.append(best[1]); naa.append(best[1])
        r = ras[best[1][0]]
        print(f"  {runde + 1:>2}. {r['eg'].get('Navn')} {r['vsr'][:1]}: vogntog-km i hull {vt0:.0f} -> {best[0]:.0f}, km {km0:.0f} -> {best[2]:.0f}")
        vt0, km0 = best[0], best[2]
    # sluttilstand med alle valgte
    dist2 = avstand_til_plass(n, kanter, naa)

    # resultater og kartdata
    hull_per_kant(kanter, dist, R)
    KART.mkdir(parents=True, exist_ok=True)

    def ll(xy):
        lon, lat = TIL_LL.transform(xy[:, 0], xy[:, 1])
        return [[round(float(x), 5), round(float(y), 5)] for x, y in zip(lon, lat)]

    feats = []
    for e, k in enumerate(kanter):
        if k["veg"] == "lapp":
            continue
        g = shapely.simplify(shapely.LineString(k["xy"]), 60)
        feats.append({"type": "Feature", "geometry": {"type": "LineString", "coordinates": ll(np.asarray(g.coords))},
                      "properties": {"veg": k["veg"], "t_naermest": round(float(k["topp"]), 2) if np.isfinite(k["topp"]) else None,
                                     "hull": round(k["hull_andel"], 2), "ferje": k["ferje"],
                                     "lange": round(k["lange"]) if k["lange"] is not None else None,
                                     "fart": k["fart"]}})
    (KART / "vegnett.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")))

    def punkt(xy):
        lon, lat = TIL_LL.transform(*xy)
        return {"type": "Point", "coordinates": [round(lon, 5), round(lat, 5)]}

    fd = []
    for o in dh:
        e = o["eg"]
        fd.append({"type": "Feature", "geometry": punkt(o["xy"]), "properties": {
            "navn": e.get("Navn"), "veg": (o["vsr"] or [""])[0], "plasser": e.get("Antall oppstillingsplasser vogntog"),
            "lading": e.get("Antall oppstillingspl. med lading, store kjt."), "lading_ovrig": e.get("Øvrig tungbil-lading"),
            "eier": e.get("Eier"), "toalett": e.get("Toalett"), "dusj": e.get("Dusj"), "id": o["id"]}})
    (KART / "dognhvile.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": fd}, ensure_ascii=False))
    fk = []
    for rang, c in enumerate(valgt, 1):
        o = ras[c[0]]; e = o["eg"]
        fk.append({"type": "Feature", "geometry": punkt(o["xy"]), "properties": {
            "rang": rang, "navn": e.get("Navn"), "veg": (o["vsr"] or [""])[0], "type": e.get("Type"),
            "store_kjt": e.get("Antall oppstillingspl. store kjt."), "id": o["id"]}})
    (KART / "kandidater.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": fk}, ensure_ascii=False))

    res = {"terskel_t": a.terskel, "km_er": round(km), "km_hull": round(km_hull), "andel_hull": round(km_hull / km, 4),
           "vtkm_andel_hull": round(vtkm_hull / vtkm, 4), "antall_hull": len(hull),
           "hull": [{k: v for k, v in h.items() if k != "kanter"} for h in hull],
           "kandidater": [f["properties"] for f in fk]}
    (DATA / f"resultat_{a.terskel}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("Skrev resultat og kartdata")


if __name__ == "__main__":
    main()
