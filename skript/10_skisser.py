# /// script
# requires-python = ">=3.10"
# dependencies = ["matplotlib>=3.8", "pillow"]
# ///
"""
Utkast til tre skisser for punkt 4 (løsningsskisse): konsept, arkitektur og flyt.
Tegnet med matplotlib, så teksten er lett å endre her. Skriver ut/skisse_*.png.
"""
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from PIL import Image, ImageChops

UT = Path(__file__).resolve().parent.parent / "ut"
TEKST, KANT, FYLL, AKSENT, AKSENT_FYLL = "#222222", "#888888", "#f4f4f4", "#1b64be", "#e3effc"
plt.rcParams.update({"font.family": "DejaVu Sans"})


def boks(ax, x, y, b, h, tittel, tekst="", aksent=False):
    ax.add_patch(FancyBboxPatch((x, y), b, h, boxstyle="round,pad=0.02,rounding_size=0.08",
                                fc=AKSENT_FYLL if aksent else FYLL, ec=AKSENT if aksent else KANT, lw=1.2))
    ax.text(x + b / 2, y + h - 0.18, tittel, ha="center", va="top", fontsize=10, weight="bold", color=TEKST)
    if tekst:
        ax.text(x + b / 2, y + h - 0.5, tekst, ha="center", va="top", fontsize=8, color=TEKST, linespacing=1.4)


def pil(ax, x1, y1, x2, y2, tekst=""):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color=KANT, lw=1.3))
    if tekst:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.12, tekst, ha="center", fontsize=7.5, color="#555")


def lagre(fig, navn):
    """Lagrer og klipper bort hvit kant (tittel og tekst står i figurteksten i rapporten)."""
    fig.savefig(UT / navn, dpi=200, bbox_inches="tight"); plt.close(fig)
    im = Image.open(UT / navn).convert("RGB")
    boks_ = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    if boks_:
        m = 30
        im.crop((max(boks_[0] - m, 0), max(boks_[1] - m, 0), min(boks_[2] + m, im.width), min(boks_[3] + m, im.height))).save(UT / navn)


def lerret(b, h):
    fig, ax = plt.subplots(figsize=(b, h))
    ax.set_xlim(0, b); ax.set_ylim(0, h); ax.set_axis_off()
    return fig, ax


# 1 Konsept: behov -> data -> analyse -> beslutning
fig, ax = lerret(12, 2.9)
bokser = [
    ("Behov", "Sjåfører må ta 11 t\ndøgnhvile; V136: maks\n2,5 t mellom plassene"),
    ("Åpne data", "NVDB: vegnett, fart,\ntrafikk, døgnhvile- og\nrasteplasser; Overture"),
    ("Analyse", "Kjøretid langs vegen,\nhull > 2,5 t, tungtrafikk,\ngrådig lokalisering"),
    ("Kvalitet", "ISO 19157 i Python og\nDuckDB, kjøretid mot\nGoogle, Overture"),
    ("Beslutning", "Planlegger i SVV/NV\n(NTP): hvor bør\nnye plasser ligge?\nNeste: areal og kraft"),
]
for i, (t, s) in enumerate(bokser):
    boks(ax, 0.2 + i * 2.35, 0.3, 2.0, 1.9, t, s, aksent=(t == "Analyse"))
    if i:
        pil(ax, 0.2 + i * 2.35 - 0.33, 1.25, 0.2 + i * 2.35 - 0.02, 1.25)
TITLER = False  # Tittel og kilde står som figurtekst i rapporten, ikke i bildet.
if TITLER: ax.text(0.2, 2.8, "Konseptskisse: fra behov til beslutning", fontsize=11, color=TEKST, va="top")
lagre(fig, "skisse_konsept.png")

# 2 Arkitektur: kilder -> prosessering -> filer -> statisk kart (mønster 1b)
fig, ax = lerret(12, 5.4)
boks(ax, 0.2, 2.9, 2.6, 1.7, "NVDB API Les v4", "REST/JSON, paginering\nvegnett, 105, 540,\n809, 39, 826 (TEN-T)")
boks(ax, 0.2, 0.9, 2.6, 1.7, "Andre åpne kilder", "Overture places (S3)\nNatural Earth (grensen)\nNOBIL (Actions, nøkkel)")
boks(ax, 3.5, 1.6, 2.8, 2.4, "Python med uv", "skript 00–13 (GitHub)\ngraf + Dijkstra (scipy)\nISO 19157-kontroller\nkjøres lokalt eller i Actions", aksent=True)
boks(ax, 7.0, 2.3, 2.2, 2.0, "Statiske filer", "GeoParquet (analyse)\nFlatGeobuf (kart)\nGeoJSON, PNG, JSON")
boks(ax, 7.0, 0.55, 2.2, 1.3, "Kontroll i Colab", "DuckDB-SQL mot\nGeoParquet fra GitHub")
pil(ax, 8.1, 2.25, 8.1, 1.9)
boks(ax, 9.8, 2.9, 2.0, 1.7, "Cloudflare", "Workers static assets\n(CDN, ingen egen kode)\nHTTP range requests")
boks(ax, 9.8, 0.9, 2.0, 1.7, "Nettleser", "OpenLayers + flatgeobuf;\nbakgrunnskart og klikk-\ninfo fra Kartverket/\nGeonorge (åpne API)")
pil(ax, 2.85, 3.7, 3.45, 3.2); pil(ax, 2.85, 1.8, 3.45, 2.4)
pil(ax, 6.35, 3.0, 6.95, 3.2, "skriver"); pil(ax, 9.25, 3.3, 9.75, 3.6)
ax.text(9.5, 3.05, "publiseres", ha="center", fontsize=7.5, color="#555")
pil(ax, 10.8, 2.85, 10.8, 2.65, "")
if TITLER: ax.text(0.2, 5.3, "Arkitektur: mønster 1b (frontend-only med egne statiske skyfiler)", fontsize=11, color=TEKST, va="top")
if TITLER: ax.text(0.2, 0.1, "Ingen hemmeligheter i nettleseren (NOBIL-nøkkelen bare i GitHub Actions), ingen skriving fra brukeren, åpne data. PDF ligger ved som reserve.",
        fontsize=8, color="#555")
lagre(fig, "skisse_arkitektur.png")

# 3 Flyt: skriptene
fig, ax = lerret(13.2, 3.6)
steg = [("00–02", "Hent NVDB"), ("03 + 05", "Graf, kjøretid,\nhull, plassering"), ("04 + 06", "Overture og\nISO 19157"),
        ("08 + 09", "Avstandsmål og\ntilbud/behov"), ("13", "Lading\n(NOBIL)"), ("11", "Nettkartdata\n(FlatGeobuf)"),
        ("12", "DuckDB-kontroll\n+ Colab"), ("07 + 10", "Figurer og\nskisser")]
for i, (nr, t) in enumerate(steg):
    x = 0.2 + i * 1.63
    boks(ax, x, 1.3, 1.38, 1.3, nr, t, aksent=(nr == "03 + 05"))
    if i:
        pil(ax, x - 0.28, 1.95, x - 0.02, 1.95)
if TITLER: ax.text(0.2, 3.5, "Flyt: fra rådata til resultat (uv run skript/…)", fontsize=11, color=TEKST, va="top")
if TITLER: ax.text(0.2, 0.9, "Kontrollpunkter underveis: antall objekter og km etter henting · andel av nettet som henger sammen (99,8 %) · "
        "plasser koblet til vegnettet (63/63)\n· km i hull lik i Python og DuckDB (1 155 km, også i Colab) · kjøretider mot Google (+8 %, docs/kontroll_kjoretid.md)"
        " · resultatet mot anslagene (docs/ANSLAG.md)",
        fontsize=8, color="#555", va="top")
lagre(fig, "skisse_flyt.png")
print("ok")
