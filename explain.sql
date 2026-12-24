-- Compares the search query with and without the index, on 200,000 made-up tasks.
-- It uses a temporary table, so your real tasks aren't touched.
--   Mac/Linux:   docker compose exec -T db psql -U tasks tasks < explain.sql
--   PowerShell:  Get-Content explain.sql | docker compose exec -T db psql -U tasks tasks
CREATE TEMP TABLE demo AS
SELECT n AS id,
       CASE WHEN n % 10000 = 0 THEN 'Buy milk ' ELSE 'Some other task ' END || n AS title,
       n % 2 = 0 AS done
FROM generate_series(1, 200000) AS n;
ANALYZE demo;

\echo BEFORE
EXPLAIN ANALYZE SELECT id, title, done FROM demo WHERE title ILIKE '%milk%' ORDER BY id;

CREATE INDEX demo_title_search ON demo USING gin (title gin_trgm_ops);
ANALYZE demo;

\echo AFTER
EXPLAIN ANALYZE SELECT id, title, done FROM demo WHERE title ILIKE '%milk%' ORDER BY id;
