# CLAUDE.md – Døgnhvileplasser (IS-930)

Oles prosjektoppgave i IS-930 (frist 6.12.2026): hvor på E- og riksvegnettet er det mer enn 2,5 t kjøretid
mellom døgnhvileplasser (V136), og hvor bør nye ligge? Svar, kommentarer og commit-meldinger på norsk.
Ole skriver rapporten selv: lag struktur, tabeller og figurer, ikke ferdig tekst.

## Data og CRS
- Rådata i `data/`. Ikke last ned andre data uten å spørre. Bare åpne data, ingen interne data fra arbeidsgiver.
- NVDB API Les v4 krever header `X-Client`. Vegobjekttyper: 809 døgnhvileplass, 39 rasteplass, 105 fartsgrense,
  540 trafikkmengde, 826 TEN-T veg. Les kolonne- og egenskapsnavn fra dataene, ikke fra hukommelsen.
- All analyse i EUREF89 UTM 33 (EPSG:25833). Avstand og areal i meter eller km, aldri grader.
- Overture leses direkte fra S3 med pyarrow + s3fs (kolonnen heter `taxonomy`, ikke `categories`).

## Kjøring
- Python med `uv run skript/…` (PEP 723-hode i hvert skript). Aldri `pip install`.
- Analysen er skript i `skript/` (00–12) og SQL i `sql/`. Utdata i `ut/`, nettkartdata i `nettkart/data/`.
- Endrer du terskler eller kandidatfilter i `05_hullanalyse.py`: kjør 05, 08, 09, 11 og 12, og oppdater
  `docs/valg_som_styrer_svaret.md`.

## Metode (ikke endre uten å spørre)
- Ett avstandskrav: døgnhvileplass maks 2,5 t kjøretid (V136 4.1). Hull = mer enn 1,25 t til nærmeste plass.
- Kjøretid vogntog = lengde / (faktor × min(fartsgrense, 80)); ferje = 0 t.
- Grenseovergang = plass i nabolandet (hovedvariant). Følsomhet: uten grenseantakelse, og 1 / 2,5 / 3,5 t etter trafikk.
- AFIR (lading, km, bare TEN-T) og hovedrasteplass (1 t) er bare kontekst i kart og drøfting.

## Nettkart
- `nettkart/` er statiske filer på Cloudflare (`wrangler.jsonc`). OpenLayers, proj4 og flatgeobuf fra `nettkart/vendor/`,
  ingen CDN. Hver fil < 25 MB. Escape all tekst fra datafilene med `esc()` i `app.js`.
- Test med Playwright (Chromium i `/opt/pw-browsers`, `--use-angle=swiftshader`) mot en server som støtter Range.
  Kartverkets fliser er sperret i sandkassen: avbryt dem i testen.

## Arbeidsmåte
- Lag plan og få godkjenning før større endringer. Si fra ved usikkerhet.
- Verifiser: sjekk antall objekter, km og CRS etter hvert steg; sammenlign med Oles anslag i `docs/ANSLAG.md`.
- Spør før commit og push. Slett ingenting.
