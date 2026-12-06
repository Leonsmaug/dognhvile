# Kontroll av kjøretidsmodellen (grill-me Q12)

Modellen regner vogntogtid som lengde / (faktor × min(fartsgrense, 80 km/t)), med faktor 0,7–0,95 etter fartsgrense
(kalibrert mot personbil i Norge krympet, ±8 %). Den er **ikke** kontrollert for vogntog. Tabellen under er fylt ut av Ole 1.12.2026.

**Slik gjør du det:** søk opp strekningen mellom de to plassene i Google Maps (eller ORS, profil «driving-hgv» hvis du har nøkkel).
Noter km og tid for bil. Google har ingen lastebilmodus, så forvent at modellen er **langsommere** enn Google (vogntog maks 80 km/t).
Skriv ned forventningen din før du søker: blir avviket 5 %, 15 % eller 30 %?

| # | Fra (døgnhvileplass) | Til (nærmeste plass i modellen) | Luftlinje km | Modell km | Modell t | Google km | Google t (bil) | Avvik tid % |
|---|---|---|---|---|---|---|---|---|
| 1 | E6/E75 Tana Bru | E45 Skillemoen | 191 | 369 | 5,33 | 371 | 4,88 (4 t 53) | +9 |
| 2 | E6 Buktamoen | E6 Storslett Circle K | 119 | 200 | 3,17 | 201 | 2,88 (2 t 53) | +10 |
| 3 | E6 Brekkvasselv Best | E6 Mosjøen St1 | 114 | 131 | 1,93 | 132 | 1,72 (1 t 43) | +12 |
| 4 | E6 Innhavet | E6 Fauske | 80 | 114 | 1,66 | 115 | 1,63 (1 t 38) | +2 |
| 5 | E39 Digerneset | Rv. 70 Kristiansund | 88 | 115 | 1,64 | 116 | 1,98 (1 t 59), med ferje Vestnes–Molde | −17 (se merknad) |
| 6 | Rv. 7 Gol sambruksstasjon | E16 Steinklepp | 74 | 87 | 1,38 | 159 | 2,32 (2 t 19), annen rute | ikke sammenlignbar |

Avvik tid % = (modell − Google) / Google × 100. Km bør stemme innenfor noen prosent; gjør det ikke, er ruten forskjellig (sjekk ferjer).

Til rapporten (punkt 6 og 8): hvor stort er avviket, går det samme vei hver gang, og endrer det hvilke strekninger som blir hull?
En systematisk feil på 10 % flytter terskelen fra 2,5 t til ca. 2,25 eller 2,75 t. Se følsomheten i `ut/resultat_v2.json`.

## Resultat (Ole, Google Maps 1.12.2026 kl. 22)

- **Km stemmer** innenfor 1 % på nr. 1–5, så modellen og Google kjører samme veg.
- **Nr. 1–4 (ren veg, ingen ferje):** modellen er 2–12 % tregere enn Google, i snitt ca. +8 %. Avviket går samme vei
  hver gang, som ventet: modellen regner vogntog med høyst 80 km/t, Google regner personbil.
- **Nr. 5 (ferje Vestnes–Molde):** Google er tregere fordi den regner med overfart og ventetid. Modellen setter
  ferjer til 0 kjøretid med vilje, fordi sjåføren kan ta pause om bord. Trekker man fra overfarten (ca. 35 min, ikke kontrollert),
  blir modellen igjen tregere enn Google, omtrent +15–20 %.
- **Nr. 6:** Google valgte Fv. 51/E16 via Fagernes fordi Rv. 52 Hemsedalsfjellet var stengt. Modellen kjører Rv. 52
  og vet ikke om vinterstengte fjelloverganger. Det betyr at hull kan være **større om vinteren** enn kartet viser.
  Det er en reell begrensning å nevne i punkt 6 eller 8, men ikke noe vi skal modellere.
- **Konsekvens for terskelen:** +8 % mot personbil er rimelig for vogntog og ikke en feil som må rettes. Hadde
  modellen i stedet vært 8 % for treg mot ekte vogntog, ville terskelen 2,5 t i praksis tilsvart ca. 2,3 t.

Kilde: `ut/avstandsmaal.json` (skript 08). Merk at Tana Bru–Skillemoen (5,3 t) er lengste avstand mellom to nabo-plasser i hele landet.
