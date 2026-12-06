# Døgnhvileplasser – hull på E- og riksvegnettet

IS-930 (UiA), prosjektoppgave. **Hvor på E- og riksvegnettet er avstanden mellom
døgnhvileplasser lengre enn håndbok V136 anbefaler, og hvor bør nye plasser ligge?**

Krav: Statens vegvesen, håndbok V136 *Døgnhvileplasser for tungtransporten* (2014), kap. 4.1:
avstanden bør ikke være over 2½ times kjøretid (opp mot 3–3,5 t ved lite trafikk, ned mot 1 t ved stor trafikk).

**Prototype (nettkart):** https://dognhvile.leonsmaug.workers.dev ·
**Kontroll i Colab:** se under · **Versjon ved levering 6.12.2026:** commit `8cff1b9` og senere ryddecommit på `main`.

Hovedresultat (hovedvariant): 10,6 % av 10 911 km E- og riksveg ligger i hull (1 155 km). 21 nye plasser
(14 på eksisterende hovedrasteplasser) tetter nesten alt (6,4 km igjen), gitt modellens forutsetninger.

## Kontroller resultatene selv i Colab

[![Åpne i Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/Leonsmaug/dognhvile/blob/main/notebooks/kontroll_colab.ipynb)

`notebooks/kontroll_colab.ipynb` henter de ferdige GeoParquet-filene fra repoet, kjører kvalitetskontrollene i
`sql/kvalitet.sql` med DuckDB, regner km i hull på nytt i SQL (skal gi samme tall som Python-analysen: 1 155 km, 10,6 %)
og tegner et enkelt kart. «Kjøretid → Kjør alle», ingen innlogging. Selve hullanalysen kjøres som skript (under).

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
| 8 | `skript/08_avstandsmaal.py` | Tre avstandsmål: luftlinje, veg-km og kjøretid → `ut/avstandsmaal.json`, `fig_avstandsmaal.png` |
| 9 | `skript/09_tilbud_etterspoersel.py` | Oppstillingsplasser mot kjøring med lange kjøretøy per fylke (fylker fra Geonorge) |
| 10 | `skript/10_skisser.py` | Utkast til konsept-, arkitektur- og flytskisse (`ut/skisse_*.png`) |
| 11 | `skript/11_nettkart_data.py` | Data til nettkartet: FlatGeobuf med romlig indeks, GeoJSON og `meta.json` → `nettkart/data/` |
| 12 | `skript/12_kvalitet_duckdb.py` | Tekniske kvalitetskontroller med spatial SQL (`sql/kvalitet.sql`) mot GeoParquet → `ut/kvalitet_duckdb.md` |
| 13 | `skript/13_nobil_lading.py` | Ladestasjoner fra NOBIL (Enova) koblet mot døgnhvileplassene og E/R → `ut/lading_ved_plasser.csv`, `ut/nobil_*`. Henting krever `NOBIL_APIKEY` og kjøres i Actions (`.github/workflows/nobil.yml`) |

`uv run skript/05_hullanalyse.py` osv. `data/vls_fylke.json` er laget fra rådataene i steg 0.

## Utdata (`ut/`)
- `vegnett_hull.parquet` (GeoParquet, EPSG:25833), `.fgb` (FlatGeobuf) og `.geojson` (EPSG:4326)
- `dognhvileplasser.*`, `kandidater_*.*`, `overture_kontroll.*`
- `resultat_v2.json` (alle tall og varianter), `kvalitet.json`

## Nettkart (Cloudflare)
`nettkart/` er et statisk OpenLayers-kart i EUREF89 UTM 33 med Kartverkets gråtonekart. Vegnett og hull
leses som FlatGeobuf med HTTP range requests, så bare utsnittet hentes. Ingen server og ingen database.

Publisering: Cloudflare → Workers & Pages → *Create* → *Import a repository* → velg `dognhvile`.
`wrangler.jsonc` sier at filene i `nettkart/` skal serveres. Ingen byggekommando trengs.

Reserve hvis lenken ikke virker: `ut/nettkart_reserve.pdf` og skjermbildene i `ut/nettkart_reserve/`.

## Dokumenter (`docs/`)
- `ANSLAG.md`: anslagene før resultatene
- `kontroll_kjoretid.md`: seks strekninger å sjekke mot Google Maps / OpenRouteService
- `ki_test.md`: tre spørsmål til en KI-modell, med fasit fra NVDB
- `datakilder.md`: faktatabell per datasett (lisens, oppdatering, kvalitet) og avstandskravene
- `valg_som_styrer_svaret.md`: hvor mye avstandsmål, terskel, randeffekt og mer flytter hovedtallet (kompendiet 12.4)
- `anslag_mot_resultat.md`: anslag mot resultat, pre-mortem og andres ståsted (kompendiet 18.2)

## Metode i korte trekk
Kjøretid for vogntog = lengde / (faktor × min(fartsgrense, 80)); ferjer gir 0 kjøretid.
Multi-kilde Dijkstra fra alle plassene; et punkt er i hull når det er mer enn 1,25 t til nærmeste plass.
Blindender ved riksgrensen regnes som plass i nabolandet (hovedvariant).
Kandidater til nye plasser: hovedrasteplasser dimensjonert for vogntog eller lastebil som ikke er helt
vinterstengt (148 i NVDB, 119 av dem ved E/R), ellers fritt plassert på vegnettet.
Følsomhetsvariant for terskelen: 1 t ved ÅDT lange ≥ 2 500, 3,5 t ved < 200, ellers 2,5 t (timetall fra V136, ÅDT-grenser egne).
Hovedrasteplasser (NVDB 39) og TEN-T (NVDB 826) er bare kartlag; avstandskravene for dem står i `docs/datakilder.md`. Se docstring i `05_hullanalyse.py`.

## Kilder og lisens
NVDB API Les v4, Statens vegvesen (NLOD) · Overture Maps places 2026-11-18.0 (CDLA-Permissive-2.0 / ODbL) ·
Natural Earth 10m (offentlig eiendom) · Håndbok V136 (Statens vegvesen). Anslag før resultater: `docs/ANSLAG.md`.
