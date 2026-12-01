# Døgnhvileplasser – hull på E- og riksvegnettet

IS-930 (UiA), prosjektoppgave. **Hvor på E- og riksvegnettet er avstanden mellom
døgnhvileplasser lengre enn håndbok V136 anbefaler, og hvor bør nye plasser ligge?**

Krav: Statens vegvesen, håndbok V136 *Døgnhvileplasser for tungtransporten* (2014), kap. 4.1:
avstanden bør ikke være over 2½ times kjøretid (opp mot 3–3,5 t ved lite trafikk, ned mot 1 t ved stor trafikk).

## Kjøring (uv, ingen lokal installasjon utover uv)
| Steg | Skript | Hva |
|---|---|---|
| 0 | `skript/00_hent_nvdb_raa.py` | Rådata fra NVDB (809, 39, 540, 105, segmentert vegnett) til `data/*.jsonl` (ikke i git) |
| 1 | `skript/01_hent_vegnett.py` | Segmentert E/R-vegnett med fartsgrense og ferjer → `data/segmenter.json` |
| 2 | `skript/02_hent_objekter.py` | Døgnhvileplasser, rasteplasser, trafikkmengde → `data/objekter.json` |
| 3 | `skript/03_analyse.py` | Første versjon av hullanalysen (graf, kjøretid, kobling av plasser) |
| 4 | `skript/04_hent_overture.py` | Overture places fra S3 (GeoParquet, bbox-filter) → `data/overture_steder.parquet` |
| 5 | `skript/05_hullanalyse.py` | Hovedanalysen: tre varianter, hull per fylke, grådig lokalisering → `ut/` |
| 6 | `skript/06_kvalitet.py` | ISO 19157: konsistens, stedfesting, egenskaper, tid, fullstendighet mot Overture |
| 7 | `skript/07_figurer.py` | Figurer (`ut/fig_*.png`) |

`uv run skript/05_hullanalyse.py` osv. `data/vls_fylke.json` er laget fra rådataene i steg 0.

## Utdata (`ut/`)
- `vegnett_hull.parquet` (GeoParquet, EPSG:25833), `.fgb` (FlatGeobuf) og `.geojson` (EPSG:4326)
- `dognhvileplasser.*`, `kandidater_*.*`, `overture_kontroll.*`
- `resultat_v2.json` (alle tall og varianter), `kvalitet.json`

## Metode i korte trekk
Kjøretid for vogntog = lengde / (faktor × min(fartsgrense, 80)); ferjer gir 0 kjøretid.
Multi-kilde Dijkstra fra alle plassene; et punkt er i hull når det er mer enn 1,25 t til nærmeste plass.
Blindender ved riksgrensen regnes som plass i nabolandet (hovedvariant). Se docstring i `05_hullanalyse.py`.

## Kilder og lisens
NVDB API Les v4, Statens vegvesen (NLOD) · Overture Maps places 2026-11-18.0 (CDLA-Permissive-2.0 / ODbL) ·
Natural Earth 10m (offentlig eiendom) · Håndbok V136 (Statens vegvesen). Anslag før resultater: `docs/ANSLAG.md`.
