"""Transactional, idempotent local ingestion of versioned full-row changes."""
import json
import sqlite3
from time import perf_counter

DDL = """CREATE TABLE IF NOT EXISTS current_stays(
 id TEXT PRIMARY KEY, site TEXT NOT NULL, days INTEGER NOT NULL, revision INTEGER NOT NULL
) STRICT"""
UPSERT = """INSERT INTO current_stays VALUES (?,?,?,?)
ON CONFLICT(id) DO UPDATE SET site=excluded.site, days=excluded.days, revision=excluded.revision
WHERE excluded.revision > current_stays.revision"""


def load(db, rows):
    db.execute(DDL)
    before = db.total_changes
    with db:
        db.execute("BEGIN IMMEDIATE")
        for key, site, days, revision in rows:
            if (not isinstance(key, str) or not key.strip() or not isinstance(site, str)
                    or not site.strip() or type(days) != int or not 1 <= days <= 14
                    or type(revision) != int or revision < 1):
                raise ValueError("Invalid change")
            existing = db.execute("SELECT site, days FROM current_stays WHERE id=? AND revision=?",
                                  (key, revision)).fetchone()
            if existing is not None and existing != (site, days):
                raise ValueError("Conflicting current revision")
            db.execute(UPSERT, (key, site, days, revision))
    return db.total_changes - before


if __name__ == "__main__":
    db = sqlite3.connect(":memory:")
    rows = [(str(i), ["North","South","East","West"][i%4], 1+i%14, 1) for i in range(100000)]
    changes = [(str(i), "East", 4, 2) for i in range(0, 100000, 10)]
    report = {}
    for label, batch in [("Initial",rows), ("Corrections",changes), ("Replay",changes), ("Late arrivals",rows[:1000])]:
        start = perf_counter()
        writes = load(db, batch)
        report[label] = dict(records=len(batch), writes=writes, seconds=round(perf_counter()-start, 4))
    assert db.execute("SELECT COUNT(*) FROM current_stays").fetchone()[0] == len(rows)
    print(json.dumps(report, indent=2))
