CREATE TEMPORARY VIEW ranked AS
SELECT *,
       ROW_NUMBER() OVER (PARTITION BY id ORDER BY revision DESC) AS rn,
       COUNT(*) OVER (PARTITION BY id, revision) AS copies
FROM bronze;

CREATE TEMPORARY VIEW checked AS
SELECT *, CASE
    WHEN id IS NULL OR TRIM(id) = '' THEN 'missing key'
    WHEN revision IS NULL OR revision < 1 THEN 'bad revision'
    WHEN copies > 1 THEN 'conflicting version'
    WHEN site IS NULL OR TRIM(site) = '' THEN 'missing site'
    WHEN days IS NULL OR days < 1 OR days > 14 THEN 'invalid stay'
    ELSE 'valid' END AS status
FROM ranked WHERE rn = 1;

CREATE TEMPORARY VIEW silver AS
SELECT id, site, days, revision FROM checked WHERE status = 'valid';

CREATE TEMPORARY VIEW exceptions AS
SELECT status, COUNT(*) AS rejected_keys FROM checked
WHERE status <> 'valid' GROUP BY status;

CREATE TEMPORARY VIEW gold AS
SELECT site, COUNT(*) AS stays, SUM(days) AS bed_days FROM silver GROUP BY site;
