# Kontroll av kjøretidsmodellen (grill-me Q12)

Modellen regner vogntogtid som lengde / (faktor × min(fartsgrense, 80 km/t)), med faktor 0,7–0,95 etter fartsgrense
(kalibrert mot personbil i Norge krympet, ±8 %). Den er **ikke** kontrollert for vogntog. Denne tabellen fyller du ut selv.

**Slik gjør du det:** søk opp strekningen mellom de to plassene i Google Maps (eller ORS, profil «driving-hgv» hvis du har nøkkel).
Noter km og tid for bil. Google har ingen lastebilmodus, så forvent at modellen er **langsommere** enn Google (vogntog maks 80 km/t).
Skriv ned forventningen din før du søker: blir avviket 5 %, 15 % eller 30 %?

| # | Fra (døgnhvileplass) | Til (nærmeste plass i modellen) | Luftlinje km | Modell km | Modell t | Google km | Google t (bil) | Avvik tid % |
|---|---|---|---|---|---|---|---|---|
| 1 | E6/E75 Tana Bru | E45 Skillemoen | 191 | 369 | 5,33 |  |  |  |
| 2 | E6 Buktamoen | E6 Storslett Circle K | 119 | 200 | 3,17 |  |  |  |
| 3 | E6 Brekkvasselv Best | E6 Mosjøen St1 | 114 | 131 | 1,93 |  |  |  |
| 4 | E6 Innhavet | E6 Fauske | 80 | 114 | 1,66 |  |  |  |
| 5 | E39 Digerneset | Rv. 70 Kristiansund | 88 | 115 | 1,64 |  |  |  |
| 6 | Rv. 7 Gol sambruksstasjon | E16 Steinklepp | 74 | 87 | 1,38 |  |  |  |

Avvik tid % = (modell − Google) / Google × 100. Km bør stemme innenfor noen prosent; gjør det ikke, er ruten forskjellig (sjekk ferjer).

Til rapporten (punkt 6 og 8): hvor stort er avviket, går det samme vei hver gang, og endrer det hvilke strekninger som blir hull?
En systematisk feil på 10 % flytter terskelen fra 2,5 t til ca. 2,25 eller 2,75 t. Se følsomheten i `ut/resultat_v2.json`.

Kilde: `ut/avstandsmaal.json` (skript 08). Merk at Tana Bru–Skillemoen (5,3 t) er lengste avstand mellom to nabo-plasser i hele landet.
