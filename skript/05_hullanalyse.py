# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "scipy>=1.11", "pyproj>=3.6", "shapely>=2",
#                 "geopandas>=1.0", "pyarrow>=17"]
# ///
"""
Hullanalyse, versjon 2. Bygger på 03_analyse.py (graf, kjøretid, kobling av plasser)
og legger til det som manglet etter første kjøring:

 A. Randeffekt skilles ut. Blindender nær riksgrensen (Natural Earth 10m) regnes som
    «plass i nabolandet» i hovedvarianten, fordi svenske og finske plasser ikke er med
    i NVDB. Hull klassifiseres som «mellom plasser», «blindveg» eller «ved grensen».
 B. Terskel: fast 2,5 t (hovedvariant) og differensiert etter tungtrafikk
    (ÅDT lange kjøretøy < 200: 3,5 t, >= 2 500: 1,0 t, ellers 2,5 t). Timetallene er
    endepunktene i V136 4.1 («3–3,5 t i områder med lite trafikk», «ned mot 1 t ved
    høy trafikk»). V136 gir ingen ÅDT-grenser; 200 og 2 500 er våre egne (ca. nedre
    kvartil og øvre tidel av ÅDT lange på E/R) og må stå som antakelse. V136 bruker
    ÅDT for kjøretøy > 16 m; NVDB har bare andel >= 5,6 m, så det er en tilnærming.
 C. Fylke per hull og andel av hvert fylkes E/R-km i hull.
 D. Lokalisering, to grådige varianter som tetter alle hull (mål: km i hull):
      fri      kandidater er alle noder i eller nær hull (gir minste antall)
      raste    rasteplasser (NVDB 39) på E/R først, deretter fri plassering for resten
    Rangert liste over rasteplasser etter vogntog-km fjernet (som i 03).
 E. GeoParquet (EPSG:25833) og GeoJSON (EPSG:4326) til nettkart, resultat_v2.json.

Kjør:  uv run skript/05_hullanalyse.py
"""
import importlib.util, json, math, sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import shapely
import geopandas as gpd
from scipy.sparse import coo_matrix, csr_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree
from pyproj import Transformer

ROT = Path(__file__).resolve().parent.parent
DATA, UT = ROT / "data", ROT / "ut"
spec = importlib.util.spec_from_file_location("a03", ROT / "skript" / "03_analyse.py")
a03 = importlib.util.module_from_spec(spec); spec.loader.exec_module(a03)

GRENSE_M = 3000          # blindende nærmere riksgrensen enn dette = grenseovergang
TERSKEL_FAST = 2.5
LITE, STOR = 200, 2500   # ÅDT lange kjøretøy (egen antakelse)
T_LITE, T_STOR = 3.5, 1.0   # V136 4.1, endepunktene i intervallene
FYLKER = {3: "Oslo", 11: "Rogaland", 15: "Møre og Romsdal", 18: "Nordland", 31: "Østfold",
          32: "Akershus", 33: "Buskerud", 34: "Innlandet", 39: "Vestfold", 40: "Telemark",
          42: "Agder", 46: "Vestland", 50: "Trøndelag", 55: "Troms", 56: "Finnmark"}
TIL_LL = Transformer.from_crs(25833, 4326, always_xy=True)
TIL_UTM = Transformer.from_crs(4326, 25833, always_xy=True)


def terskel(lange, diff):
    if not diff:
        return TERSKEL_FAST
    if lange is None:
        return TERSKEL_FAST
    if lange < LITE:
        return T_LITE
    if lange >= STOR:
        return T_STOR
    return 2.5


class Nett:
    """Vektoriserte arrays for raske beregninger av hull."""
    def __init__(self, kanter, n, diff):
        self.n = n
        self.I = np.array([k["i"] for k in kanter]); self.J = np.array([k["j"] for k in kanter])
        self.T = np.array([k["t"] for k in kanter]); self.L = np.array([k["L"] for k in kanter])
        self.vei = np.array([(k["veg"] != "lapp") and not k["ferje"] for k in kanter])
        self.lange = np.array([k["lange"] if k["lange"] is not None else 0.0 for k in kanter])
        self.R = np.array([terskel(k["lange"], diff) / 2 for k in kanter])
        r = np.concatenate([self.I, self.J]); c = np.concatenate([self.J, self.I])
        w = np.concatenate([self.T, self.T]) + 1e-9
        self.G = csr_matrix((w, (r, c)), shape=(n, n))
        self.Rmax = float(self.R.max())

    def andel(self, d):
        di, dj, t, R = d[self.I], d[self.J], self.T, self.R
        with np.errstate(invalid="ignore"):
            lo = np.maximum(0.0, R - di); hi = np.minimum(t, dj + t - R)
            a = np.where(t > 0, np.clip(hi - lo, 0, None) / np.where(t > 0, t, 1),
                         (np.minimum(di, dj) > R).astype(float))
        a = np.where(np.isfinite(di) & np.isfinite(dj), a, 1.0)
        return np.clip(a, 0, 1)

    def km(self, d):
        return float((self.L * self.andel(d))[self.vei].sum())

    def vtkm(self, d):
        return float((self.L * self.lange * self.andel(d))[self.vei].sum())

    def fra_node(self, v):
        return dijkstra(self.G, directed=False, indices=v, limit=self.Rmax + 0.01)

    def fra_kobling(self, c, kanter):
        _, e, f, tilk, _ = c
        k = kanter[e]
        di = self.fra_node(k["i"]) + tilk + f * k["t"]
        dj = self.fra_node(k["j"]) + tilk + (1 - f) * k["t"]
        return np.minimum(di, dj)


def grense_noder(nxy, kanter):
    gj = json.loads((DATA / "ne_grenser.geojson").read_text())
    linjer = []
    for f in gj["features"]:
        p = f["properties"]
        land = {p.get("ADM0_A3_L") or p.get("adm0_a3_l"), p.get("ADM0_A3_R") or p.get("adm0_a3_r")}
        if "NOR" not in land:
            continue
        g = shapely.geometry.shape(f["geometry"])
        for ls in getattr(g, "geoms", [g]):
            xy = np.asarray(ls.coords)
            x, y = TIL_UTM.transform(xy[:, 0], xy[:, 1])
            linjer.append(shapely.LineString(np.column_stack([x, y])))
    grense = shapely.union_all(linjer)
    grad = np.bincount([k["i"] for k in kanter] + [k["j"] for k in kanter], minlength=len(nxy))
    blind = np.where(grad == 1)[0]
    d = shapely.distance(shapely.points(nxy[blind]), grense)
    return set(blind[d <= GRENSE_M].tolist()), set(blind[d > GRENSE_M].tolist()), grad


def kjor(diff, grense_som_plass, nxy, kanter, k_dh, gnoder):
    n = len(nxy)
    N = Nett(kanter, n, diff)
    d = a03.avstand_til_plass(n, kanter, k_dh)
    if grense_som_plass and gnoder:
        dg = dijkstra(N.G, directed=False, indices=sorted(gnoder), min_only=True)
        d = np.minimum(d, dg)
    return N, d


def hull_grupper(N, d, kanter, gnoder, bnoder, fylke):
    a = N.andel(d)
    hk = np.where((a > 0) & N.vei)[0]
    H = coo_matrix((np.ones(len(hk)), (N.I[hk], N.J[hk])), shape=(N.n, N.n))
    _, lab = connected_components(H, directed=False)
    grp = defaultdict(list)
    for e in hk:
        grp[lab[N.I[e]]].append(e)
    hull = []
    for es in grp.values():
        es = np.array(es)
        km = float((N.L[es] * a[es]).sum())
        if km < 1:
            continue
        topp = np.max((d[N.I[es]] + d[N.J[es]] + N.T[es]) / 2)
        veger, fy = Counter(), Counter()
        for e in es:
            veger[kanter[e]["veg"]] += N.L[e] * a[e]
            fy[fylke[e]] += N.L[e] * a[e]
        noder = set(N.I[es]) | set(N.J[es])
        # Klasse etter hvor det fjerneste punktet ligger: i en blindende (blindveg / riksgrense)
        # eller inne på strekningen (ekte hull mellom to plasser).
        nl = np.array(sorted(noder)); dn = d[nl]
        if not np.isfinite(topp):
            klasse = "uten plass"
        else:
            v = int(nl[np.argmax(np.where(np.isfinite(dn), dn, -1))])
            if d[v] >= topp - 0.05 and v in gnoder:
                klasse = "ved grensen"
            elif d[v] >= topp - 0.05 and v in bnoder:
                klasse = "blindveg"
            else:
                klasse = "mellom plasser"
        # midtpunkt: kanten med størst avstand til nærmeste plass
        emax = es[np.argmax((d[N.I[es]] + d[N.J[es]] + N.T[es]) / 2)]
        mx, my = kanter[emax]["xy"][len(kanter[emax]["xy"]) // 2]
        lon, lat = TIL_LL.transform(mx, my)
        hull.append(dict(km=round(km, 1), spenn_t=round(float(2 * topp), 2) if np.isfinite(topp) else None,
                         veger=[v for v, _ in veger.most_common(3)],
                         fylke=FYLKER.get(fy.most_common(1)[0][0], str(fy.most_common(1)[0][0])),
                         klasse=klasse, lange_snitt=round(float(np.average(N.lange[es], weights=N.L[es] * a[es] + 1e-9))),
                         vtkm=round(float((N.L[es] * a[es] * N.lange[es]).sum())),
                         midt=[round(lon, 4), round(lat, 4)], kanter=es.tolist()))
    hull.sort(key=lambda h: -h["km"])
    for i, h in enumerate(hull, 1):
        h["id"] = i
    return hull, a


def _sparse(dc):
    ix = np.where(np.isfinite(dc))[0]
    return ix, dc[ix]


def _bruk(d, sp):
    d2 = d.copy(); ix, v = sp
    d2[ix] = np.minimum(d2[ix], v)
    return d2


def grady(N, d, kandidater, maal="km", maks=80, min_gevinst=1.0):
    """Lat grådig maks-dekning. kandidater = liste av (nøkkel, funksjon som gir avstand fra kandidaten).
    Avstandene lagres glisne (bare noder innen Rmax), så minnet holder."""
    import heapq
    f = N.km if maal == "km" else N.vtkm
    naa = f(d)
    cache, hp = {}, []
    for i, (_, fn) in enumerate(kandidater):
        cache[i] = _sparse(fn())
        hp.append((-(naa - f(_bruk(d, cache[i]))), i))
    heapq.heapify(hp)
    valgt = []
    while hp and len(valgt) < maks and naa > 0.5:
        _, i = heapq.heappop(hp)
        ny = naa - f(_bruk(d, cache[i]))
        if hp and ny < -hp[0][0] - 1e-9:
            heapq.heappush(hp, (-ny, i)); continue
        if ny < min_gevinst:
            break
        d = _bruk(d, cache[i]); naa -= ny
        valgt.append((kandidater[i][0], round(ny, 1), round(naa, 1)))
    return valgt, d


def main():
    nxy, kanter, lab, seg = a03.bygg_graf()
    obj = json.loads((DATA / "objekter.json").read_text())
    a03.trafikk_per_kant(kanter, obj)
    n = len(nxy)

    # fylke per kant
    vf = json.loads((DATA / "vls_fylke.json").read_text())
    fylke = []
    for k in kanter:
        f = None
        if k["vls"] is not None:
            mid = (k["a"] + k["b"]) / 2
            f = next((x[2] for x in vf.get(str(k["vls"]), ()) if min(x[0], x[1]) <= mid <= max(x[0], x[1])), None)
            if f is None and vf.get(str(k["vls"])):
                f = vf[str(k["vls"])][0][2]
        fylke.append(f)

    gnoder, bnoder, grad = grense_noder(nxy, kanter)
    print(f"Blindender: {len(gnoder)} ved riksgrensen, {len(bnoder)} andre")

    dh = obj["dognhvile"]
    k_dh = a03.plasser_paa_graf(dh, kanter, "Døgnhvileplasser")

    # rasteplasser på (eller ved) E/R, ikke helt vinterstengt
    # Kandidater (Oles valg i grill-me 1.12.): hovedrasteplasser dimensjonert for tungbil
    # (vogntog eller lastebil), ikke helt vinterstengt.
    ras_alle = [r for r in obj["rasteplass"]
                if r["eg"].get("Type") == "Hovedrasteplass"
                and r["eg"].get("Kjøretøytype, dimensjonerende") in ("Vogntog", "Lastebil")
                and r["eg"].get("Vinterstengning") != "Helt vinterstengt"]
    print(f"{len(ras_alle)} hovedrasteplasser dimensjonert for tungbil")
    k_ras = [c for c in a03.plasser_paa_graf(ras_alle, kanter, "Rasteplasser") if c[3] <= 1 / 30]  # maks 1 km tilkomst
    print(f"{len(k_ras)} rasteplasser innen 1 km fra E/R")

    resultater = {}
    varianter = [("fast_2.5_grense", False, True), ("fast_2.5_uten_grense", False, False),
                 ("diff_grense", True, True)]
    km_tot = None
    andeler, hullklasse, hull_ider = {}, {}, {}
    for navn, diff, gsp in varianter:
        N, d = kjor(diff, gsp, nxy, kanter, k_dh, gnoder)
        km_tot = float(N.L[N.vei].sum()); vt_tot = float((N.L * N.lange)[N.vei].sum())
        hull, a = hull_grupper(N, d, kanter, gnoder, bnoder, fylke)
        km_h = N.km(d)
        per_fylke = defaultdict(lambda: [0.0, 0.0])
        for e in np.where(N.vei)[0]:
            per_fylke[fylke[e]][0] += N.L[e]; per_fylke[fylke[e]][1] += N.L[e] * a[e]
        pf = sorted(({"fylke": FYLKER.get(f, str(f)), "km": round(v[0]), "km_hull": round(v[1]),
                      "andel": round(v[1] / v[0], 3)} for f, v in per_fylke.items() if v[0] > 0),
                    key=lambda x: -x["andel"])
        h10 = [h for h in hull if h["km"] >= 10]
        print(f"\n== {navn}: {km_h:.0f} av {km_tot:.0f} km i hull ({km_h / km_tot:.1%}), "
              f"vogntog-km {N.vtkm(d) / vt_tot:.1%}; {len(hull)} hull >1 km, {len(h10)} >=10 km "
              f"({Counter(h['klasse'] for h in h10)})")
        for h in hull[:10]:
            print(f"   {h['id']:>3} {h['km']:>6.0f} km spenn {h['spenn_t']} t {h['veger']} {h['fylke']} [{h['klasse']}] lange {h['lange_snitt']}")
        print("   fylker:", [(x["fylke"], x["andel"]) for x in pf[:6]])

        # lokalisering
        nodekand = sorted({int(v) for h in hull for e in h["kanter"] for v in (N.I[e], N.J[e]) if grad[v] >= 2})
        if len(nodekand) > 2500:
            nodekand = nodekand[:: math.ceil(len(nodekand) / 2500)]
        fri = [(("node", v), (lambda v=v: N.fra_node(v))) for v in nodekand]
        def naer_hull(c):
            k = kanter[c[1]]; e = c[1]
            t = (d[k["i"]] + d[k["j"]] + k["t"]) / 2
            return (not np.isfinite(t)) or t > N.R[e] - 0.5
        rk = [(("raste", c[0]), (lambda c=c: N.fra_kobling(c, kanter))) for c in k_ras if naer_hull(c)]
        print(f"   kandidater: {len(fri)} noder, {len(rk)} rasteplasser")
        v_fri, _ = grady(N, d, fri)
        v_r1, d1 = grady(N, d, rk)
        v_r2, _ = grady(N, d1, fri)
        v_vt, _ = grady(N, d, rk, maal="vtkm", maks=15, min_gevinst=10)
        print(f"   fri plassering: {len(v_fri)} nye plasser tetter hullene (rest {v_fri[-1][2] if v_fri else km_h:.0f} km)")
        print(f"   rasteplass først: {len(v_r1)} rasteplasser + {len(v_r2)} nye steder (rest {(v_r2 or v_r1)[-1][2] if (v_r2 or v_r1) else 0:.0f} km)")

        def beskriv(v):
            if v[0][0] == "raste":
                o = ras_alle[v[0][1]]
                return {"type": "rasteplass", "navn": o["eg"].get("Navn"), "veg": (o["vsr"] or [""])[0],
                        "nvdb_id": o["id"], "store_kjt": o["eg"].get("Antall oppstillingspl. store kjt."),
                        "xy": o["xy"], "km_fjernet": v[1], "km_igjen": v[2]}
            x, y = nxy[v[0][1]]
            ks = [k for k in kanter if k["i"] == v[0][1] or k["j"] == v[0][1]]
            return {"type": "ny", "navn": None, "veg": ks[0]["veg"] if ks else None, "xy": [float(x), float(y)],
                    "km_fjernet": v[1], "km_igjen": v[2]}

        resultater[navn] = {
            "terskel": "differensiert" if diff else "2,5 t", "grense_som_plass": gsp,
            "km_er": round(km_tot), "km_hull": round(km_h), "andel_hull": round(km_h / km_tot, 4),
            "vtkm_andel_hull": round(N.vtkm(d) / vt_tot, 4), "antall_hull_1km": len(hull),
            "antall_hull_10km": len(h10), "klasser_10km": dict(Counter(h["klasse"] for h in h10)),
            "per_fylke": pf,
            "hull": [{k: v for k, v in h.items() if k != "kanter"} for h in hull],
            "fri_plassering": [beskriv(v) for v in v_fri],
            "rasteplass_forst": [beskriv(v) for v in v_r1] + [beskriv(v) for v in v_r2],
            "rangert_etter_vogntogkm": [dict(beskriv(v), vtkm_fjernet=v[1]) for v in v_vt],
        }
        if navn == "fast_2.5_grense":
            hoved = (N, d, a, hull)
        andeler[navn] = a
        hullklasse[navn] = {h["id"]: h["klasse"] for h in hull}
        hull_id_v = np.zeros(len(kanter), int)
        for h in hull:
            hull_id_v[h["kanter"]] = h["id"]
        hull_ider[navn] = hull_id_v

    # ---- lagre kart- og analysedata (hovedvariant)
    N, d, a, hull = hoved
    UT.mkdir(exist_ok=True)
    hull_id = np.zeros(len(kanter), int)
    for h in hull:
        hull_id[h["kanter"]] = h["id"]
    rows = []
    for e, k in enumerate(kanter):
        if k["veg"] == "lapp":
            continue
        rows.append({"veg": k["veg"], "fylke": FYLKER.get(fylke[e]), "fart": k["fart"], "ferje": k["ferje"],
                     "lengde_km": round(k["L"], 3), "kjoretid_min": round(k["t"] * 60, 2),
                     "adt_lange": None if k["lange"] is None else round(k["lange"]),
                     "t_til_plass": None if not np.isfinite((d[k["i"]] + d[k["j"]] + k["t"]) / 2)
                     else round(float((d[k["i"]] + d[k["j"]] + k["t"]) / 2), 3),
                     "hull_andel": round(float(a[e]), 3), "hull_id": int(hull_id[e]),
                     "hull_klasse": hullklasse["fast_2.5_grense"].get(int(hull_id[e])),
                     "hull_andel_uten_grense": round(float(andeler["fast_2.5_uten_grense"][e]), 3),
                     "hull_klasse_uten_grense": hullklasse["fast_2.5_uten_grense"].get(int(hull_ider["fast_2.5_uten_grense"][e])),
                     "hull_andel_diff": round(float(andeler["diff_grense"][e]), 3),
                     "geometry": shapely.LineString(k["xy"])})
    gv = gpd.GeoDataFrame(rows, crs=25833)
    gv.to_parquet(UT / "vegnett_hull.parquet")
    gs = gv.copy(); gs["geometry"] = gs.geometry.simplify(80)
    gs.to_crs(4326).to_file(UT / "vegnett_hull.geojson", driver="GeoJSON", COORDINATE_PRECISION=5)

    pl = []
    for o in dh:
        e = o["eg"]
        pl.append({"nvdb_id": o["id"], "navn": e.get("Navn"), "veg": (o["vsr"] or [""])[0],
                   "fylke": FYLKER.get(o.get("fylke")), "plasser_vogntog": e.get("Antall oppstillingsplasser vogntog"),
                   "lading_store": e.get("Antall oppstillingspl. med lading, store kjt."),
                   "lading_ovrig": e.get("Øvrig tungbil-lading"), "eier": e.get("Eier"),
                   "lokalisert_ved": e.get("Lokalisert ved"), "etablert": e.get("Etableringsår"),
                   "geometry": shapely.Point(o["xy"]) if o.get("xy") else None})
    gp = gpd.GeoDataFrame(pl, crs=25833)
    gp.to_parquet(UT / "dognhvileplasser.parquet")
    gp.to_crs(4326).to_file(UT / "dognhvileplasser.geojson", driver="GeoJSON")

    for nokkel in ("fri_plassering", "rasteplass_forst"):
        kk = resultater["fast_2.5_grense"][nokkel]
        gk = gpd.GeoDataFrame([{**{k: v for k, v in x.items() if k != "xy"}, "rang": i + 1,
                                "geometry": shapely.Point(x["xy"])} for i, x in enumerate(kk)], crs=25833)
        gk.to_parquet(UT / f"kandidater_{nokkel}.parquet")
        gk.to_crs(4326).to_file(UT / f"kandidater_{nokkel}.geojson", driver="GeoJSON")

    lading = sum(1 for o in dh if (o["eg"].get("Antall oppstillingspl. med lading, store kjt.") or 0) > 0
                 or o["eg"].get("Øvrig tungbil-lading") == "Ja")
    meta = {"laget": __import__("datetime").datetime.now().isoformat(timespec="minutes"),
            "kilder": "NVDB API Les v4 (NLOD), Natural Earth 10m riksgrenser",
            "dognhvileplasser": len(dh), "med_lading_tunge": lading,
            "lading_oppstillingsplasser": sum(1 for o in dh if (o["eg"].get("Antall oppstillingspl. med lading, store kjt.") or 0) > 0),
            "lading_ovrig_ja": sum(1 for o in dh if o["eg"].get("Øvrig tungbil-lading") == "Ja"),
            "antakelser": {"terskel_fast_t": TERSKEL_FAST, "diff_lite_lange_lt": LITE, "diff_stor_lange_ge": STOR, "diff_t_lite": T_LITE, "diff_t_stor": T_STOR,
                           "grense_m": GRENSE_M, "vogntog_maks_kmt": a03.TUNG_MAKS, "ferje_kjoretid": 0,
                           "tilkomst_maks_m": a03.TILKOMST_MAKS_M, "rasteplass_tilkomst_maks_m": 1000},
            "varianter": resultater}
    (UT / "resultat_v2.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    print(f"\nLading: {lading} av {len(dh)} plasser")
    print("Skrev", UT)


if __name__ == "__main__":
    main()
