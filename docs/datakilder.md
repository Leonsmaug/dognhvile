# Datakilder (punkt 2 i prosjektoppgaven, grill-me Q17)

Faktatabell til teksten din. Alt er åpne data. Felt merket *(ikke bekreftet)* er ikke kontrollert mot primærkilden.

| Datasett | Eier | Hva vi bruker | Dekning | Oppdatering / versjon | Oppløsning / nøyaktighet | CRS | Lisens | Kjente svakheter |
|---|---|---|---|---|---|---|---|---|
| NVDB 809 Døgnhvileplass | Statens vegvesen | 63 plasser med navn, oppstillingsplasser, lading, eier, etableringsår | Hele landet | Løpende; hentet 1.12.2026, datakatalog 2.46 (18.10.2026) | Punkt/flate, median 70 m fra E/R-senterlinja | EUREF89 UTM 33 + NN2000 (EPSG:5973) | NLOD 2.0 | E39 Sokn registrert to ganger; ladefelt mangler for 24 av 63; 11 plasser har under 10 oppstillingsplasser |
| NOBIL ladestasjoner | Enova | Ladestasjoner med effekt og kjøretøytype per ladepunkt, som uavhengig kontroll av ladefeltene i 809 (innen 500 m) | Offentlige ladestasjoner i Norge | Datadump via API v3, hentes av `.github/workflows/nobil.yml` hentet 2.12.2026 | Punkt (WGS84, «(lat,lon)»), registrert av operatørene | EPSG:4326 → 25833 | CC BY 4.0, «NOBIL av Enova» | Krever API-nøkkel; nobil.no er sperret i sandkassen; attributtnavn tolkes fra dataene *(ikke kontrollert mot API-dokumentasjonen)* |
| NVDB 39 Rasteplass | Statens vegvesen | 1 095 rasteplasser; 148 hovedrasteplasser dimensjonert for vogntog/lastebil som kandidater | Hele landet | Som over | Punkt/flate | 5973 | NLOD 2.0 | Dimensjonerende kjøretøy mangler for mange; 348 ligger ikke ved E/R |
| NVDB 826 TEN-T veg | Statens vegvesen | Bare som kartlag (kontekst for AFIR); hovednett avledet fra Prop. 71 LS (2025–2026), resten = samlet nett | TEN-T i Norge (E/R-delen: 272 km hovednett, 4 613 km samlet nett, sum av løp) | Hentet 1.12.2026; forordning 1315/2013 | Strekning, eget geometrifelt | 5973 | NLOD 2.0 | Ingen egenskap skiller hovednett og samlet nett; sideanlegg er ikke med |
| NVDB segmentert vegnett (E og R, fase V) | Statens vegvesen | 74 952 segmenter, 10 911 km veg + 660 km ferje, med start- og sluttnoder | E- og riksveg | Hentet 1.12.2026 | Senterlinje (VT/VTKB), stort sett fotogrammetri/landmåling | 5973 | NLOD 2.0 | Brudd i kryss må lappes (655 lapper på 60 m); adskilte løp gir dobbel km på noen strekninger |
| NVDB 105 Fartsgrense | Statens vegvesen | Fartsgrense per segment → kjøretid | E/R | Hentet 1.12.2026 | Stedfestet på vegnettet | – | NLOD 2.0 | Fartsgrense ≠ faktisk fart; vogntog maks 80 km/t |
| NVDB 540 Trafikkmengde | Statens vegvesen | ÅDT total og andel lange kjøretøy (over 5,6 m) | E/R; 394 km mangler | År 2025 for 7 108 av 7 161 objekter | Strekning | – | NLOD 2.0 | Bare 1 219 fra kontinuerlig telling, resten estimater; «lange kjøretøy» er ikke det samme som vogntog |
| Overture Maps places | Overture Maps Foundation | Kontroll av fullstendighet (truck_stop, truck_gas_station, navn) | Global; 52 relevante ved E/R i Norge | Release 2026-11-18.0 | Punkt; confidence-felt | WGS84 (EPSG:4326) | CDLA-Permissive-2.0 *(ikke bekreftet)* | Kjenner bare 7 av 63 døgnhvileplasser; kildene er mest Meta og Microsoft *(ikke bekreftet)* |
| Kartverket Kommuner | Kartverket | Fylkesgrenser (sammenslått fra kommuner) til choropleth | Hele landet | Inndeling 2024; uttrekk 10.12.2025 | Generalisert til 500 m i figuren | EUREF89 UTM 33 (EPSG:25833) | NLOD 2.0 *(ikke bekreftet)* | Bare til visning |
| Natural Earth 10m riksgrenser | Natural Earth | Finne blindender ved riksgrensen (randeffekt) | Global | Versjon 5.x *(ikke bekreftet)* | 1:10 mill. (grov, derfor 3 km toleranse) | WGS84 | Offentlig eiendom | Grov; ikke egnet til annet enn klassifisering |
| Håndbok V136 | Statens vegvesen (Vegdirektoratet) | Avstandskravet: 2,5 t; følsomhetsvariant med endepunktene 3,5 t (lite trafikk) og 1 t (mye trafikk) | – | 2014 (erstattet hb 279 fra 2010) | – | – | Offentlig dokument | 12 år gammel: sjekk om den fortsatt gjelder |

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

## Avstandskrav (grill-me Q6)
Oppgaven analyserer **ett** krav: døgnhvileplass maks 2,5 t kjøretid (V136 4.1, veiledning). Andre krav har egen enhet
og nevnes bare i drøftingen og som kartlag:

| Krav | Enhet | Verdi | Status | Kilde |
|---|---|---|---|---|
| Døgnhvileplass | tid | ≤ 2,5 t; 3–3,5 t ved lite trafikk; ned mot 1 t ved mye trafikk | Veiledning | V136 4.1 |
| Hovedrasteplass | tid (km) | ca. 1 t, vanligvis 50–70 km, opp mot 100 km | Strategi | V273 / rasteplasstrategi 2020 |
| Ladepark tunge kjøretøy | km per kjøreretning | TEN-T hovednett 60 km (100 km ved ÅDT tunge < 800), samlet nett 100 km, innen 31.12.2030 | Bindende, bare på TEN-T | AFIR (EU) 2023/1804 art. 4 |

V136 dimensjonerer etter ÅDT for kjøretøy over 16 m. NVDB har bare andel over 5,6 m, så ÅDT-grensene i
følsomhetsvarianten (200 og 2 500) er en tilnærming og egne antakelser.
