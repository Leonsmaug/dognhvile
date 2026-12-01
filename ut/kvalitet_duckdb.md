# Kvalitetskontroller i DuckDB

Laget av `skript/12_kvalitet_duckdb.py` fra `sql/kvalitet.sql`.

## antall_og_crs

| fil | antall | geometritype |
|---|---|---|
| dognhvileplasser | 63 | POINT |
| vegnett_hull | 74952 | LINESTRING |

## tom_eller_ugyldig_geometri

| fil | geom_null | ugyldig |
|---|---|---|
| dognhvileplasser | 0 | 0 |
| vegnett_hull | 0 | 1 |

## utstrekning_utm33

| min_x | max_x | min_y | max_y |
|---|---|---|---|
| -40888 | 995169 | 6463127 | 7842216 |

## duplikat_id

| nvdb_id | n |
|---|---|
| (ingen rader) |

## dobbeltregistrering_innen_500_m

| navn_a | navn_b | id_a | id_b | avstand_m |
|---|---|---|---|---|
| E18 Lillesand YX | E18 Lillesand Circle K | 628556737 | 741429134 | 473 |
| E39 Sokn | E39 Sokn | 1027710246 | 1027840766 | 0 |

## manglende_verdier

| plasser | mangler_lading | mangler_oppstillingsplasser | under_10_plasser |
|---|---|---|---|
| 63 | 22 | 0 | 11 |

## km_i_hull_per_fylke

| fylke | km | km_hull | prosent |
|---|---|---|---|
| Finnmark | 1296 | 407 | 31.4 |
| Troms | 642 | 120 | 18.7 |
| Buskerud | 564 | 75 | 13.2 |
| Nordland | 1220 | 138 | 11.3 |
| Vestland | 1505 | 159 | 10.5 |
| Agder | 701 | 68 | 9.7 |
| Møre og Romsdal | 518 | 45 | 8.6 |
| Rogaland | 534 | 43 | 8.1 |
| Innlandet | 1433 | 74 | 5.2 |
| Trøndelag | 848 | 23 | 2.8 |
| Telemark | 446 | 3 | 0.6 |
| Vestfold | 170 | 0 | 0.1 |
| Akershus | 544 | 0 | 0.0 |
| Østfold | 289 | 0 | 0.0 |
| Oslo | 201 | 0 | 0.0 |

## km_i_hull_totalt

| km_er | km_hull | prosent |
|---|---|---|
| 10912 | 1155 | 10.6 |

Tolkning av dobbeltregistrering: E39 Sokn er registrert to ganger (0 m). E18 Lillesand YX og Circle K
(473 m) er to ulike plasser på hver sin side av vegen (kontrollert i Vegkart 1.12.2026), ikke en feil.

## Kontroll mot 05_hullanalyse.py

Km i hull: DuckDB 1155, Python 1155, avvik 0 km.
