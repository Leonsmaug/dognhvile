-- Tekniske kvalitetskontroller i DuckDB (pensum 2.4 spatial SQL og 2.7 datakvalitet).
-- Leser GeoParquet direkte fra ut/ (kolonnebasert, ingen import). Kjøres av skript/12_kvalitet_duckdb.py.
-- Hver spørring har et navn i kommentaren «-- name: ...».

-- name: antall_og_crs
SELECT 'dognhvileplasser' AS fil, count(*) AS antall, any_value(ST_GeometryType(geometry)) AS geometritype
FROM 'ut/dognhvileplasser.parquet'
UNION ALL
SELECT 'vegnett_hull', count(*), any_value(ST_GeometryType(geometry)) FROM 'ut/vegnett_hull.parquet';

-- name: tom_eller_ugyldig_geometri
SELECT 'dognhvileplasser' AS fil,
       count(*) FILTER (WHERE geometry IS NULL) AS geom_null,
       count(*) FILTER (WHERE NOT ST_IsValid(geometry)) AS ugyldig
FROM 'ut/dognhvileplasser.parquet'
UNION ALL
SELECT 'vegnett_hull', count(*) FILTER (WHERE geometry IS NULL), count(*) FILTER (WHERE NOT ST_IsValid(geometry))
FROM 'ut/vegnett_hull.parquet';

-- name: utstrekning_utm33
-- Skal ligge innenfor Norge i EPSG:25833 (ca. x -80 000…1 120 000, y 6 440 000…7 960 000)
SELECT min(ST_XMin(geometry))::INT AS min_x, max(ST_XMax(geometry))::INT AS max_x,
       min(ST_YMin(geometry))::INT AS min_y, max(ST_YMax(geometry))::INT AS max_y
FROM 'ut/dognhvileplasser.parquet';

-- name: duplikat_id
SELECT nvdb_id, count(*) AS n FROM 'ut/dognhvileplasser.parquet' GROUP BY nvdb_id HAVING count(*) > 1;

-- name: dobbeltregistrering_innen_500_m
-- Samme sted registrert to ganger. Funn 1.12.2026: E39 Sokn er en ekte dobbeltregistrering (0 m).
-- E18 Lillesand YX / Circle K (473 m) er to ulike plasser på hver sin side av vegen (sjekket av Ole i Vegkart).
SELECT a.navn AS navn_a, b.navn AS navn_b, a.nvdb_id AS id_a, b.nvdb_id AS id_b,
       round(ST_Distance(a.geometry, b.geometry))::INT AS avstand_m
FROM 'ut/dognhvileplasser.parquet' a
JOIN 'ut/dognhvileplasser.parquet' b ON a.nvdb_id < b.nvdb_id AND ST_DWithin(a.geometry, b.geometry, 500);

-- name: manglende_verdier
SELECT count(*) AS plasser,
       count(*) FILTER (WHERE lading_store IS NULL AND lading_ovrig IS NULL) AS mangler_lading,
       count(*) FILTER (WHERE plasser_vogntog IS NULL) AS mangler_oppstillingsplasser,
       count(*) FILTER (WHERE plasser_vogntog < 10) AS under_10_plasser
FROM 'ut/dognhvileplasser.parquet';

-- name: km_i_hull_per_fylke
-- Samme tall som 05_hullanalyse.py regner i Python (kontroll av koden med et annet verktøy)
SELECT fylke, round(sum(lengde_km))::INT AS km,
       round(sum(lengde_km * hull_andel))::INT AS km_hull,
       round(100 * sum(lengde_km * hull_andel) / sum(lengde_km), 1) AS prosent
FROM 'ut/vegnett_hull.parquet' WHERE NOT ferje
GROUP BY fylke ORDER BY prosent DESC;

-- name: km_i_hull_totalt
SELECT round(sum(lengde_km))::INT AS km_er, round(sum(lengde_km * hull_andel))::INT AS km_hull,
       round(100 * sum(lengde_km * hull_andel) / sum(lengde_km), 1) AS prosent
FROM 'ut/vegnett_hull.parquet' WHERE NOT ferje;
