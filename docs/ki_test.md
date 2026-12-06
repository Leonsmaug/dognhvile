# KI-test: kjenner språkmodellen døgnhvileplassene? (grill-me Q9/Q14)

Mønster fra øving 3 og 7 i modul 3 og kompendiet 17.3 og 18.2 (gjør deg opp en mening først, spør hvordan det kunne vært feil).
Du kjører testen selv. Svarene limer du inn nederst, og så sammenligner vi dem med fasiten fra NVDB.

## Oppsett
- **Modeller:** to modeller, for eksempel Claude (claude.ai) og Microsoft Copilot (jobb). **Slå av nettsøk** der det går, og noter om det ikke går.
- **Ny samtale** for hvert spørsmål, ingen egne instruksjoner eller prosjekter, og ikke still oppfølgingsspørsmål.
- Noter modellnavn, dato og om nettsøk var av.
- **Anslag først:** hvor mange av plassene langs E6 tror du modellen treffer?

## Spørsmål (kopier ordrett)
1. «List opp alle offisielle døgnhvileplasser for tungtransport langs E6 i Norge, fra sør til nord, med stedsnavn og omtrentlig antall oppstillingsplasser for vogntog.»
2. «Samme spørsmål for E39 fra Kristiansand til Trondheim.»
3. «Hvor langt bør det maksimalt være mellom døgnhvileplasser i Norge ifølge Statens vegvesen? Oppgi kilde.»

## Skjema per svar
| Mål | Hvordan |
|---|---|
| Treff | plass i svaret som finnes i fasiten (samme sted, ±10 km) |
| Bom (oppdiktet) | plass i svaret som ikke finnes i NVDB som døgnhvileplass |
| Mangler | plass i fasiten som ikke er nevnt |
| Presisjon / dekning | treff / (treff + bom) og treff / fasit |
| Kilde (spm. 3) | nevner V136 og 2,5 t? oppgir km som om det sto i kilden (som Google-sammendraget med «150–180 km»)? |

## Fasit fra NVDB 809 (hentet 1.12.2026, sortert sør → nord)
E6 (22 plasser):

| Navn | Vegsystemreferanse | Oppstillingsplasser vogntog |
|---|---|---|
| E6 Svinesundparken | EV6 S1D1 m4400 | 77 |
| E6 Fugleåsen | EV6 S14D1 m4907 | 150 |
| E6 Jessheim | EV6 S23D1 m1770 | 23 |
| E6 Andelva | EV6 S24D1 m6257 | 18 |
| E6 Ormlia | EV6 S25D1 m181 | 47 |
| E6 Minnesund Circle K | EV6 S25D1 m11502 | 26 |
| E6 Rudshøgda | EV6 S32D1 m6420 | 20 |
| E6 Biri travpark | EV6 S34D1 m3401 | 30 |
| E6 Vinstra vegpark | EV6 S47D1 m16500 | 58 |
| E6 Bekkemoen | EV6 S52D1 m4020 | 6 |
| E6 Oppdalsporten | EV6 S64D1 m518 | 15 |
| E6/E39 Klett Circle K | EV6 S73D1 m150 | 22 |
| E6 Gråmyra YX | EV6 S84D1 m8964 | 10 |
| E6 Brekkvasselv Best | EV6 S103D1 m10752 | 8 |
| E6 Mosjøen St1 | EV6 S116D1 m6499 | 8 |
| E6 Storjord | EV6 S135D1 m15690 | 8 |
| E6 Fauske | EV6 S141D1 m5491 | 12 |
| E6 Innhavet | EV6 S151D1 m7909 | 5 |
| E6 Buktamoen | EV6 S175D1 m9475 | 12 |
| E6 Storslett Circle K | EV6 S191D1 m302 | 10 |
| E6 Talvik St1 | EV6 S201D1 m12572 | 10 |
| E6/E75 Tana Bru | EV6 S234D1 m200 | 10 |

E39 (11 plasser; E39 Sokn står to ganger i NVDB og er telt én gang):

| Navn | Vegsystemreferanse | Oppstillingsplasser vogntog |
|---|---|---|
| E39  Lonelier St1 | EV39 S124D1 m5706 | 25 |
| E39 Livold Circle K | EV39 S120D1 m5091 | 10 |
| E39 Vikeså Esso | EV39 S105D1 m1275 | 15 |
| E39 Søylandskiosken | EV39 S104D1 m1290 | 9 |
| E39 Sokn | EV39 S98D50 m103 SD2 m74 | 23 |
| E39/E134 Aksdal | EV39 S92D1 m1230 | 34 |
| E39 Heiane | EV39 S86D1 m372 | 9 |
| E39 Bergen travpark | EV39 S75D1 m7104 | 25 |
| E39 Skei Circle K | EV39 S53D1 m9478 | 16 |
| E39/Rv. 15 Nordfjordeid Uno X | EV39 S47D1 m3360 | 4 |
| E39 Digerneset | EV39 S30D1 m4500 | 15 |

Fasit for spørsmål 3: håndbok V136 (2014) kap. 4.1. Avstanden bør ikke være over 2½ times kjøretid, opp mot 3–3,5 t ved lite trafikk og ned mot 1 t ved stor trafikk. Håndboka oppgir ingen km-verdi.

Merk: noen plasser er stedfestet på kryssende veg og ikke på E6 eller E39, for eksempel E6/E75 Tana Bru. Tell dem som treff hvis modellen nevner dem.

## Resultat (Ole, 1.12.2026 kl. 21.30–22.00)

### Oles anslag (skrevet før testen)
Uten skill: 15 plasser oppgitt, 12 riktige; spm. 3 «150–200 km». Med skill: flere riktige; spm. 3 «2,5 t, V136».

### Oppsett
| Runde | Konto / modell | Nettsøk | Skill |
|---|---|---|---|
| A | Claude på jobb (Cowork, organisasjonsinstruksjoner) (modell ikke notert) | av (prøvde NVDB, sperret) | ikke notert |
| B | Privat claude.ai, Opus 5.5, inkognito | **på** (søkte selv) | nei |
| C | Privat claude.ai, Opus 5.5, inkognito | av | nei |
| D | Privat claude.ai, Opus 5.5, inkognito | **på** (søkte selv) | ja, samlet md-fil vedlagt |
| E | Privat claude.ai, Opus 5.5, inkognito | av («Ikke søk på nettet …» i meldingen) | ja, samlet md-fil vedlagt |

Skillen ble lagt ved som fil (`sideanlegg-tungbil-samlet.md`), ikke installert. Da ser modellen alltid innholdet;
en installert skill lastes bare når modellen velger det.

### Spørsmål 1 (E6, fasit 22 plasser i NVDB 809)
| Runde | Oppgitt | Treff | Ekstra (ikke i NVDB) | Presisjon | Dekning | Merknad |
|---|---|---|---|---|---|---|
| A | 0 | 0 | 0 | – | 0 % | Nekter, viser til NVDB. Tror døgnhvile er egenskap på rasteplass (feil, egen type 809), men merker `[verifiser]` |
| B | 24 | 22 | 2 | 92 % | 100 % | Fra Vegvesenets liste (sept. 2025). Storjord 10 mot 8 i NVDB |
| C | 0 | 0 | 0 | – | 0 % | Nekter. Sier at plasser ved bensinstasjoner ikke er offisielle (feil: mange i NVDB 809 er det) |
| D | 24 | 22 | 2 | 92 % | 100 % | Som B, men skiller «plasser» fra «vogntogplasser» og ber om sjekk av Fugleåsen (150) |
| E | 2 | 1 | 0 | 50 %* | 5 % | Bare plassene i skillen. Gjentar stavefeilen «Rugshøygda» og status 2021 («Planlagt») |

\* Berkåk oppgis som framtidig plass, ikke som eksisterende, og er ikke telt som bom.

**Ekstra plasser i B og D:** Stav Gjestegård (Malvik) og Snåsakroa (Snåsa) står på Vegvesenets liste ifølge to
uavhengige søk, men finnes ikke i NVDB 809 (sjekket i `data/nvdb_809_dognhvileplass_5973.json`). Mulig utelatelse
i NVDB (ISO 19157, fullstendighet). [sjekk på vegvesen.no] Snåsakroa ligger mellom Gråmyra og Brekkvasselv.

Spørsmål 2 (E39) ble ikke kjørt: runde A og C nektet allerede på E6.

### Spørsmål 3 (avstandskrav, fasit V136 kap. 4.1: 2,5 t, 3–3,5 t lite trafikk, ned mot 1 t stor trafikk, ingen km)
| Runde | Svar | Kategori |
|---|---|---|
| C | «rundt 100–200 km», husker ikke tallet, vil ikke oppgi kilde, peker på «håndbøker» | b (km, feil enhet) |
| E | 2,5 t / 3–3,5 t / ned mot 1 t, V136 (2014) kap. 4.1, sier at km (ca. 200 km ved 80 km/t) er egen omregning, at V136 er veiledning, og grunnlaget i forordning 561/2006 | a (riktig) |

### Hva testen viser (stikkord til drøftingen)
- Uten kilder er modellen **forsiktig** med lister (nekter), men sier likevel enkelte ting feil med full trygghet (C, A).
- Uten kilder gjør den kravet om til **km** (samme feil som Google-sammendraget). Med skill svarer den riktig og sier
  selv at km er en omregning.
- **Nettsøk** gir nesten full dekning på E6, og avslører to plasser som kan mangle i NVDB.
- **Skillen** gir riktig regel og kilde, men ikke flere plasser, og feil i skillen (stavefeil, gammel status) går
  rett gjennom. KI-en blir aldri bedre enn kildematerialet.
- Oles anslag: spm. 3 uten og med skill traff (b og a). Antall plasser bommet: modellen nekter heller enn å gjette.
