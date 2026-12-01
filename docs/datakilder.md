# Datakilder (punkt 2 i prosjektoppgaven, grill-me Q17)

Faktatabell til teksten din. Alt er åpne data. Felt merket **[sjekk]** har jeg ikke bekreftet i primærkilden.

| Datasett | Eier | Hva vi bruker | Dekning | Oppdatering / versjon | Oppløsning / nøyaktighet | CRS | Lisens | Kjente svakheter |
|---|---|---|---|---|---|---|---|---|
| NVDB 809 Døgnhvileplass | Statens vegvesen | 63 plasser med navn, oppstillingsplasser, lading, eier, etableringsår | Hele landet | Løpende; hentet 1.12.2026, datakatalog 2.46 (18.10.2026) | Punkt/flate, median 70 m fra E/R-senterlinja | EUREF89 UTM 33 + NN2000 (EPSG:5973) | NLOD 2.0 | E39 Sokn registrert to ganger; ladefelt mangler for 24 av 63; 11 plasser har under 10 oppstillingsplasser |
| NVDB 39 Rasteplass | Statens vegvesen | 1 095 rasteplasser; 148 hovedrasteplasser dimensjonert for vogntog/lastebil som kandidater | Hele landet | Som over | Punkt/flate | 5973 | NLOD 2.0 | Dimensjonerende kjøretøy mangler for mange; 348 ligger ikke ved E/R |
| NVDB segmentert vegnett (E og R, fase V) | Statens vegvesen | 74 952 segmenter, 10 911 km veg + 660 km ferje, med start- og sluttnoder | E- og riksveg | Hentet 1.12.2026 | Senterlinje (VT/VTKB), stort sett fotogrammetri/landmåling | 5973 | NLOD 2.0 | Brudd i kryss må lappes (655 lapper på 60 m); adskilte løp gir dobbel km på noen strekninger |
| NVDB 105 Fartsgrense | Statens vegvesen | Fartsgrense per segment → kjøretid | E/R | Hentet 1.12.2026 | Stedfestet på vegnettet | – | NLOD 2.0 | Fartsgrense ≠ faktisk fart; vogntog maks 80 km/t |
| NVDB 540 Trafikkmengde | Statens vegvesen | ÅDT total og andel lange kjøretøy (over 5,6 m) | E/R; 394 km mangler | År 2025 for 7 108 av 7 161 objekter | Strekning | – | NLOD 2.0 | Bare 1 219 fra kontinuerlig telling, resten estimater; «lange kjøretøy» er ikke det samme som vogntog |
| Overture Maps places | Overture Maps Foundation | Kontroll av fullstendighet (truck_stop, truck_gas_station, navn) | Global; 52 relevante ved E/R i Norge | Release 2026-11-18.0 | Punkt; confidence-felt | WGS84 (EPSG:4326) | CDLA-Permissive-2.0 **[sjekk]** | Kjenner bare 7 av 63 døgnhvileplasser; kildene er mest Meta og Microsoft **[sjekk]** |
| Kartverket Kommuner | Kartverket | Fylkesgrenser (sammenslått fra kommuner) til choropleth | Hele landet | Inndeling 2024; uttrekk 10.12.2025 | Generalisert til 500 m i figuren | EUREF89 UTM 33 (EPSG:25833) | NLOD 2.0 **[sjekk]** | Bare til visning |
| Natural Earth 10m riksgrenser | Natural Earth | Finne blindender ved riksgrensen (randeffekt) | Global | Versjon 5.x **[sjekk]** | 1:10 mill. (grov, derfor 3 km toleranse) | WGS84 | Offentlig eiendom | Grov; ikke egnet til annet enn klassifisering |
| Håndbok V136 | Statens vegvesen (Vegdirektoratet) | Avstandskravet: 2,5 t, 3–3,5 t ved lite trafikk, ned mot 1 t ved stor | – | 2014 (erstattet hb 279 fra 2010) | – | – | Offentlig dokument | 12 år gammel: sjekk om den fortsatt gjelder |

## Hva som må produseres (ikke finnes ferdig)
- Kjøretid for vogntog per vegsegment (fartsgrense, faktor, 80 km/t-tak).
- Sammenhengende vegnettgraf (lapping av brudd i kryss).
- Kobling av plasser og rasteplasser til vegnettet (stedfesting, ellers nærmeste veg).
- Klasse for blindvegender: ved riksgrensen eller ikke.
- Terskelklasser for tungtrafikk (egen antakelse, se README).

## API og formater (knytning til modul 1.5 og 2.4)
- NVDB API Les v4: REST/JSON, paginering med `start`-token, krever header `X-Client`.
- Overture: GeoParquet på S3, lest med radgruppefilter på `bbox` (cloud native, ingen full nedlasting).
- Geonorge nedlasting: bestilling via `POST /api/order`, zip med GeoJSON.
- Resultater: GeoParquet, FlatGeobuf (HTTP range requests) og GeoJSON.
