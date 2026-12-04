# /// script
# requires-python = ">=3.10"
# dependencies = ["numpy>=1.26", "scipy>=1.11", "pyproj>=3.6", "shapely>=2",
#                 "geopandas>=1.0", "pyarrow>=17", "matplotlib>=3.8"]
# ///
"""
Tre avstandsmål for samme spørsmål (kompendiet 12.4: luftlinje ≠ veglengde ≠ reisetid).

Hvor ligger E/R-vegnettet «langt» fra nærmeste døgnhvileplass, målt som
  1. luftlinje (km)            – som en enkel buffer rundt plassene
  2. km langs vegnettet        – Dijkstra med lengde som vekt
  3. kjøretid for vogntog (t)  – Dijkstra med tid som vekt (hovedanalysen i 05)

For å sammenligne bruker vi samme terskel: 1,25 t, og for km-målene 1,25 t ganger
gjennomsnittsfarten for vogntog på hele E/R-nettet i modellen (km / t, uten ferjer).
Grenseovergangene regnes som plass i alle tre (som hovedvarianten i 05).

Skriver ut/avstandsmaal.json og ut/fig_avstandsmaal.png (tre kart side om side).
"""
import importlib.util, json
from pathlib import Path

import numpy as np
import geopandas as gpd
import shapely
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from scipy.spatial import cKDTree

ROT = Path(__file__).resolve().parent.parent
DATA, UT = ROT / "data", ROT / "ut"


def last(navn, fil):
    spec = importlib.util.spec_from_file_location(navn, ROT / "skript" / fil)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


a03 = last("a03", "03_analyse.py")
a05 = last("a05", "05_hullanalyse.py")


def multikilde(n, kanter, koblinger, vekt, kilder_noder):
    """Dijkstra fra alle plassene (virtuell node) og grensenodene, med valgfri vekt per kant."""
    r, c, w = [], [], []
    for k in kanter:
        r += [k["i"], k["j"]]; c += [k["j"], k["i"]]; w += [vekt(k) + 1e-9] * 2
    s = n
    for (_, e, f, tilk, _) in koblinger:
        k = kanter[e]
        r += [s, s]; c += [k["i"], k["j"]]
        w += [f * vekt(k) + 1e-9, (1 - f) * vekt(k) + 1e-9]
    for v in kilder_noder:
        r.append(s); c.append(v); w.append(1e-9)
    G = csr_matrix((w, (r, c)), shape=(n + 1, n + 1))
    return dijkstra(G, directed=True, indices=s)[:n]


def andel_kant(I, J, W, d, R):
    """Andel av hver kant som ligger lenger enn R fra nærmeste plass (additivt mål)."""
    di, dj = d[I], d[J]
    lo = np.maximum(0.0, R - di); hi = np.minimum(W, dj + W - R)
    a = np.where(W > 0, np.clip(hi - lo, 0, None) / np.where(W > 0, W, 1), (np.minimum(di, dj) > R).astype(float))
    return np.clip(np.where(np.isfinite(di) & np.isfinite(dj), a, 1.0), 0, 1)


def main():
    nxy, kanter, lab, _ = a03.bygg_graf()
    obj = json.loads((DATA / "objekter.json").read_text())
    n = len(nxy)
    gnoder, bnoder, grad = a05.grense_noder(nxy, kanter)
    k_dh = a03.plasser_paa_graf(obj["dognhvile"], kanter, "Døgnhvileplasser")

    I = np.array([k["i"] for k in kanter]); J = np.array([k["j"] for k in kanter])
    L = np.array([k["L"] for k in kanter]); T = np.array([k["t"] for k in kanter])
    vei = np.array([(k["veg"] != "lapp") and not k["ferje"] for k in kanter])
    fart = L[vei].sum() / T[vei].sum()
    R_t = 1.25
    R_km = R_t * fart
    print(f"Gjennomsnittsfart vogntog i modellen: {fart:.1f} km/t -> terskel {R_km:.0f} km")

    d_t = multikilde(n, kanter, k_dh, lambda k: k["t"], sorted(gnoder))
    # ferjer: 0 kjøretid, men lengde i km teller i km-målet (de er en del av reisen)
    d_km = multikilde(n, kanter, k_dh, lambda k: k["L"], sorted(gnoder))
    # luftlinje til nærmeste plass eller grensenode
    kilder = np.array([o["xy"] for o in obj["dognhvile"] if o.get("xy")] + [nxy[v] for v in sorted(gnoder)])
    d_luft = cKDTree(kilder).query(nxy)[0] / 1000

    a_t = andel_kant(I, J, T, d_t, R_t)
    a_km = andel_kant(I, J, L, d_km, R_km)
    a_luft = ((d_luft[I] > R_km).astype(float) + (d_luft[J] > R_km).astype(float)) / 2

    km_tot = L[vei].sum()
    res = {"fart_kmt": round(float(fart), 1), "terskel_t": R_t, "terskel_km": round(float(R_km), 1), "km_er": round(float(km_tot))}
    for navn, a in (("luftlinje", a_luft), ("veg_km", a_km), ("kjoretid", a_t)):
        km = float((L * a)[vei].sum())
        res[navn] = {"km_i_hull": round(km), "andel": round(km / km_tot, 4)}
        print(f"  {navn:>9}: {km:6.0f} km ({km / km_tot:.1%})")
    # samsvar: km som er i hull etter ett mål men ikke et annet
    def km(mask): return round(float(L[vei & mask].sum()))
    ht, hk, hl = a_t > 0.5, a_km > 0.5, a_luft > 0.5
    res["bare_kjoretid_ikke_luftlinje_km"] = km(ht & ~hl)
    res["bare_luftlinje_ikke_kjoretid_km"] = km(hl & ~ht)
    res["bare_kjoretid_ikke_vegkm_km"] = km(ht & ~hk)
    res["bare_vegkm_ikke_kjoretid_km"] = km(hk & ~ht)
    # omvegsfaktor for nærmeste nabo-plass (vegkm / luftlinje) mellom døgnhvileplassene
    pxy = np.array([o["xy"] for o in obj["dognhvile"]])
    nabo = []
    def ved_plass(d, c):
        k = kanter[c[1]]
        return min(d[k["i"]] + c[2] * W(k), d[k["j"]] + (1 - c[2]) * W(k))
    for i, c in enumerate(k_dh):
        res_i = {}
        for navn_v, W in (("t", lambda k: k["t"]), ("km", lambda k: k["L"])):
            d = multikilde(n, kanter, [c], W, [])
            res_i[navn_v] = [ved_plass(d, x) if j != i else np.inf for j, x in enumerate(k_dh)]
        j = int(np.argmin(res_i["t"]))
        o, oj = obj["dognhvile"][c[0]], obj["dognhvile"][k_dh[j][0]]
        luft = float(np.hypot(*(pxy[c[0]] - pxy[k_dh[j][0]]))) / 1000
        t_, km_ = res_i["t"][j], res_i["km"][j]
        nabo.append({"navn": o["eg"].get("Navn"), "naermeste": oj["eg"].get("Navn"), "luft_km": round(luft, 1),
                     "veg_km": round(float(km_), 1) if np.isfinite(km_) else None,
                     "tid_t": round(float(t_), 2) if np.isfinite(t_) else None})
    ok = [x for x in nabo if x["veg_km"] and x["luft_km"] > 1]
    res["omvegsfaktor_median"] = round(float(np.median([x["veg_km"] / x["luft_km"] for x in ok])), 2)
    res["naermeste_nabo"] = sorted(nabo, key=lambda x: -(x["tid_t"] or 0))
    (UT / "avstandsmaal.json").write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print("omvegsfaktor median", res["omvegsfaktor_median"])

    # figur: tre kart
    BLAA, ORANSJE, GRAA = "#257de0", "#f47230", "#c8c8c8"
    geo = [shapely.LineString(k["xy"]) for k in kanter]
    g = gpd.GeoDataFrame({"vei": vei, "a_luft": a_luft, "a_km": a_km, "a_t": a_t}, geometry=geo, crs=25833)
    g = g[g.vei]
    pk = gpd.GeoDataFrame(geometry=[shapely.Point(o["xy"]) for o in obj["dognhvile"]], crs=25833)
    fig, axes = plt.subplots(1, 3, figsize=(12, 9))
    titler = [("a_luft", f"Luftlinje > {R_km:.0f} km", "luftlinje"),
              ("a_km", f"Langs vegen > {R_km:.0f} km", "veg_km"),
              ("a_t", f"Kjøretid > {R_t:.2f} t".replace(".", ","), "kjoretid")]
    for ax, (kol, tittel, nk) in zip(axes, titler):
        g.plot(ax=ax, color=GRAA, linewidth=0.5)
        g[g[kol] > 0].plot(ax=ax, color=ORANSJE, linewidth=1.8)
        pk.plot(ax=ax, color=BLAA, markersize=8, zorder=5)
        ax.set_axis_off(); ax.set_aspect("equal")
        ax.set_title(f"{tittel}\n{res[nk]['andel'] * 100:.1f} % av E/R-km".replace(".", ","), fontsize=10, loc="left")
    fig.legend(handles=[Line2D([], [], color=GRAA, lw=1.5, label="E- og riksveg"),
                        Line2D([], [], color=ORANSJE, lw=3, label="Lenger unna nærmeste plass enn terskelen"),
                        Line2D([], [], marker="o", ls="", color=BLAA, ms=5, label="Døgnhvileplass")],
               loc="lower center", bbox_to_anchor=(0.5, 0.035), ncol=3, frameon=False, fontsize=9)
    fig.subplots_adjust(left=0.01, right=0.99, top=0.92, bottom=0.08, wspace=0.0)
    # Tittel og kilde står som figurtekst i rapporten, ikke i bildet.
    if False: fig.text(0.01, 0.01, f"Terskel 1,25 t til nærmeste plass (2,5 t mellom to). Km-terskelen = 1,25 t × {fart:.0f} km/t "
             "(snittfart vogntog i modellen). Grenseoverganger regnet som plass. Kilde: NVDB (NLOD).".replace(".0f", ""),
             fontsize=7, color="#555")
    fig.savefig(UT / "fig_avstandsmaal.png", dpi=200, bbox_inches="tight")
    print("Skrev ut/avstandsmaal.json og ut/fig_avstandsmaal.png")


if __name__ == "__main__":
    main()
