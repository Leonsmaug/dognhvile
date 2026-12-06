# Anslag mot resultat, pre-mortem og andres ståsted (kompendiet 18.2)

Pensum 3.3, de tre vanene: (1) gjør deg opp en mening før du ser svaret, (2) spør hvordan det kunne vært feil,
(3) se det fra en annens ståsted. Anslagene står i `docs/ANSLAG.md` (skrevet 1.12.2026 kl. 01:05, før resultatene).

## 1. Anslag mot resultat (hovedvariant: 2,5 t, grenseovergang = plass)

| # | Spørsmål | Oles anslag | Resultat | Treff? |
|---|---|---|---|---|
| 1 | Andel av E/R-km i hull | 15 % (mest nordpå) | 10,6 % (17,5 % uten grenseantakelsen); mest nordpå stemmer | Retning ja, nivå litt høyt |
| 2 | Antall hull | 25 | 20 på minst 10 km (22 på minst 1 km) | Nær |
| 3 | Største hull | E6 i Nordland | E69/E6/Rv94 i Finnmark (314 km, blindveg mot Nordkapp/Hammerfest). Største i Nordland: E10 Lofoten (120 km) | Nei |
| 4 | Fylke med størst andel i hull | Nordland | Finnmark 31 %; Nordland 11 % (nr. 4 etter Troms og Buskerud) | Nei |
| 5 | Andel plasser med tungbillading | 50 % | 19 % (12 av 63); feltet mangler for 24 plasser | Nei, for høyt |
| 6 | Nye plasser som trengs | 6 | 20 (fri plassering), 21 (rasteplass først) | Nei, for lavt |
| 7 | Andel av de nye på eksisterende rasteplass | 95 % | 67 % (14 av 21). Med alle rasteplasser som kandidater var det 95 % (19 av 20) | Avhenger av kandidatfilteret |

Lærdom (Ole, rapporten kap. 4): bommene pekte på det modellen er følsom for, blindveger og riksgrense i Finnmark og definisjoner (kandidatfilter, ladefelt).

Mønster: anslagene treffer *hvor* (nord, mange hull), men bommer på *hvor mye* der det er lange
blindveger og grenser (Finnmark), og på tall som avhenger av en definisjon (lading, kandidater).

## 2. Pre-mortem: hvordan kan resultatet være feil?

| Kilde | Mulig feil | Retning på feilen | Hva er gjort / hva kan gjøres |
|---|---|---|---|
| Data | Døgnhvileplasser som finnes, men ikke er i NVDB (private, nye etter 2021) | For mange hull | Kontroll mot Overture (7 av 63 kjent der); Nasjonal plan for døgnhvileplasser (rev. 2024) |
| Data | Plasser i Sverige/Finland mangler | For mange hull ved grensen | Variant med grenseovergang = plass |
| Data | ÅDT lange ≥ 5,6 m ≠ vogntog > 16 m | Feil vekting i vogntog-km og differensiert terskel | Står som tilnærming |
| Metode | Fartsmodellen (faktor, 80 km/t, ferje = 0 t) | Begge veier | `docs/kontroll_kjoretid.md`: seks strekninger mot Google/ORS |
| Metode | Hull klassifisert per sammenhengende strekning; blindveger telles med 2,5 t tur-retur | Blindveger kan se større ut enn de er | Egen klasse «blindveg» i kartet |
| Metode | Grådig lokalisering er ikke optimal | Kan gi 1–2 plasser for mye | Godt nok for et planforslag; nevnes som begrensning |
| Kode | Brudd i kryss lappet på 60 m; plasser koblet til nærmeste veg | Enkelte plasser på feil side/veg | 99,8 % av nettet henger sammen; 63/63 plasser koblet |
| Spørsmål | V136 er en veiledning fra 2014 (faglig 2010) | Kravet kan være utdatert | Si det; AFIR og V273 nevnt i drøftingen |

## 3. Se det fra en annens ståsted

| Hvem | Hva de ville spurt om | Svar eller begrensning |
|---|---|---|
| Vogntogsjåfør | Er plassen åpen, har den toalett og dusj, er den full om kvelden? | Analysen ser bare om plassen finnes, ikke kapasitet eller beleggsgrad |
| Planlegger i Statens vegvesen | Hvilke tre plasser gir mest? Er tomten regulert? | Rangert liste (forslag 1–21), men ingen sjekk mot reguleringsplan eller eierskap |
| Kommune langs E6 i Finnmark | Hvorfor her? Hva med trafikkmengden? | Variant rangert etter vogntog-km i `resultat_v2.json` (`rangert_etter_vogntogkm`) |
| Den uenige kollegaen | «2,5 t er for strengt i Finnmark med lite trafikk» | V136 selv åpner for 3–3,5 t ved lite trafikk: se følsomhetsvarianten |
