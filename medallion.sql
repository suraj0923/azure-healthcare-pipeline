CREATE TABLE IF NOT EXISTS bronze (
    batch_id TEXT NOT NULL, row_num INTEGER NOT NULL, payload TEXT NOT NULL,
    PRIMARY KEY (batch_id, row_num)
) STRICT;

CREATE TABLE IF NOT EXISTS quarantine (
    batch_id TEXT NOT NULL, row_num INTEGER NOT NULL, reason TEXT NOT NULL,
    PRIMARY KEY (batch_id, row_num),
    FOREIGN KEY (batch_id, row_num) REFERENCES bronze
) STRICT;

-- Slowly changing dimension, type 2. A delete is a version too (tombstone),
-- so a late, older upsert cannot bring a deleted stay back.
CREATE TABLE IF NOT EXISTS stay_history (
    id TEXT NOT NULL, revision INTEGER NOT NULL, site TEXT, days INTEGER,
    is_deleted INTEGER NOT NULL CHECK (is_deleted IN (0,1)),
    valid_from_batch TEXT NOT NULL, valid_to_batch TEXT,
    is_current INTEGER NOT NULL CHECK (is_current IN (0,1)),
    PRIMARY KEY (id, revision)
) STRICT;
CREATE UNIQUE INDEX IF NOT EXISTS one_current ON stay_history(id) WHERE is_current = 1;

CREATE TABLE IF NOT EXISTS run_log (
    batch_id TEXT PRIMARY KEY, sha256 TEXT NOT NULL,
    received INTEGER NOT NULL, inserted INTEGER NOT NULL, updated INTEGER NOT NULL,
    deleted INTEGER NOT NULL, stale INTEGER NOT NULL, duplicate INTEGER NOT NULL,
    quarantined INTEGER NOT NULL,
    CHECK (received = inserted + updated + deleted + stale + duplicate + quarantined)
) STRICT;

CREATE VIEW IF NOT EXISTS silver AS
SELECT id, site, days, revision FROM stay_history WHERE is_current = 1 AND is_deleted = 0;

CREATE VIEW IF NOT EXISTS gold AS
SELECT site, COUNT(*) AS stays, SUM(days) AS bed_days, ROUND(AVG(days), 2) AS mean_days
FROM silver GROUP BY site;
