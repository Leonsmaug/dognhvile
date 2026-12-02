# Valgene som styrer svaret (kompendiet 12.4)

Pensum 3.2: «Nærhet, tetthet og dekning er enkle i prinsippet, men svaret avhenger av avstandsmål,
aggregeringsenhet og terskler.» Tabellen viser hvor mye hvert valg flytter hovedtallet
(andel av 10 911 km E/R-veg i hull, hovedvariant 10,6 %). Alle tall er fra skriptene i `skript/`.

| Valg | Hovedvalg i oppgaven | Alternativ | Hovedtall → alternativ | Hvorfor hovedvalget | Kilde |
|---|---|---|---|---|---|
| **Avstandsmål** | Kjøretid for vogntog | Luftlinje (78 km) / km langs vegen (78 km) | 10,6 % → 2,9 % / 13,2 % | V136 oppgir kravet i tid. Luftlinje undervurderer kraftig (omvegsfaktor median 1,27; fjorder, ferjer) | 08, `ut/avstandsmaal.json` |
| **Terskel** | 2,5 t mellom plasser (1,25 t til nærmeste) | V136-spennet etter trafikk: 1 / 2,5 / 3,5 t | 10,6 % → 9,1 % (men 4,7 % → 6,4 % av vogntog-km) | Hovedkravet i V136 4.1. ÅDT-grensene 200/2 500 i alternativet er egne antakelser | 05, `ut/resultat_v2.json` |
| **Randeffekt** (hva skjer ved grensen) | Grenseovergang = plass i nabolandet | Ingen plasser utenfor Norge | 10,6 % → 17,5 % | Svenske og finske plasser finnes, men er ikke i NVDB | 05 |
| **Hvem som telles** | Km E/R-veg i hull | Km kjørt av lange kjøretøy i hull (vogntog-km) | 10,6 % → 4,7 % | Begge rapporteres: hullene ligger mest der det er lite tungtrafikk | 05 |
| **Hvem som telles** (trafikkmål) | NVDB «lange kjøretøy» ≥ 5,6 m | V136 dimensjonerer etter vogntog > 16 m | ikke kvantifisert | NVDB har ikke > 16 m; ≥ 5,6 m overvurderer vogntogtrafikken | 540, V136 |
| **Aggregeringsenhet** | Fylke (15) | Kommune / korridor (riksvegrute) | ikke kjørt | Fylke er nok for å vise nord–sør-mønsteret; små fylker (Oslo, Vestfold) gir ustabile rater | 09 |
| **Normalisering** | Oppstillingsplasser per 100 000 vogntog-km/døgn | Antall plasser per fylke | Oslo 0, Buskerud 6,2, Troms 7,3 … Akershus 24,5 | Pensum: «normaliser, aldri bare antall» | 09, `ut/tilbud_etterspoersel.csv` |
| **Fart** | min(fartsgrense, 80) × faktor 0,7–0,95; ferje = 0 t | Fartsgrense uten faktor / ferjetid med | ikke kjørt | Kontrolleres mot Google/ORS i `docs/kontroll_kjoretid.md` | 03 |
| **Kandidater** til nye plasser | Hovedrasteplass for vogntog/lastebil, ikke vinterstengt (148) | Alle rasteplasser / bare fri plassering | 21 nye (14 på rasteplass) / 20 nye (fri) | Hovedrasteplass er døgnåpen og dimensjonert for tunge kjøretøy (V273) | 05 |
| **Datakildens dekning** | NVDB 809 (63 plasser) | Overture places | NVDB 63, Overture kjenner 7 | NVDB er autoritativ; Overture er for tynn for dette temaet i Norge | 06, `ut/kvalitet.json` |

**Til teksten (forslag til poeng, ikke ferdig tekst):**
- Det største spranget kommer av *randeffekten* og *avstandsmålet*, ikke av terskelen.
- Luftlinje og kjøretid er uenige om 922 km veg: det er nettopp fjord- og ferjestrekningene.
- Km-andel og vogntog-km-andel forteller ulike historier: 10,6 % av vegen, men bare 4,7 % av kjøringen.
- «Metoden og parameterne må følge med kartet» (kompendiet 12, kort sagt): nettkartet viser tre varianter av samme spørsmål.
