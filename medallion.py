"""Local bronze, silver and gold loader for versioned change batches (Python 3.11+)."""
import hashlib
import json
import sqlite3
from collections import Counter, defaultdict
from pathlib import Path

from generate import SITES, generate

ROOT = Path(__file__).parent
MAX_BAD_SHARE = 0.2  # above this the source is probably broken, so load nothing
OUTCOMES = ("inserted", "updated", "deleted", "stale", "duplicate", "quarantined")


class BatchRejected(ValueError):
    pass


def connect(path=":memory:"):
    db = sqlite3.connect(path)
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript((ROOT / "medallion.sql").read_text())
    return db


def problem(event):
    """Reason a single event is unusable, or None."""
    if not isinstance(event, dict):
        return "not an object"
    if not isinstance(event.get("id"), str) or not event["id"].strip():
        return "missing key"
    if event.get("op") not in ("upsert", "delete"):
        return "unknown operation"
    if type(event.get("revision")) is not int or not 1 <= event["revision"] < 2**63:
        return "bad revision"
    if event["op"] == "upsert":
        if event.get("site") not in SITES:
            return "unknown site"
        if type(event.get("days")) is not int or not 1 <= event["days"] <= 14:
            return "invalid stay"
    return None


def content(event):
    if event["op"] == "delete":
        return (None, None, 1)
    return (event["site"], event["days"], 0)


def load(db, batch_id, events):
    """Apply one batch atomically. Reloading the same batch does nothing."""
    if not isinstance(events, list) or not events:
        raise BatchRejected("A batch must be a non-empty list")
    payloads = [json.dumps(e, sort_keys=True) for e in events]
    digest = hashlib.sha256("\n".join(payloads).encode()).hexdigest()
    seen = db.execute("SELECT sha256 FROM run_log WHERE batch_id=?", (batch_id,)).fetchone()
    if seen:
        if seen[0] != digest:
            raise BatchRejected(f"{batch_id} was already loaded with different content")
        return None

    reasons = {i: r for i, e in enumerate(events) if (r := problem(e))}
    versions = defaultdict(set)
    for i, e in enumerate(events):
        if i not in reasons:
            versions[e["id"], e["revision"]].add(content(e))
    for i, e in enumerate(events):
        if i not in reasons and len(versions[e["id"], e["revision"]]) > 1:
            reasons[i] = "conflicting versions in batch"

    counts = Counter()
    with db:
        db.execute("BEGIN IMMEDIATE")
        db.executemany("INSERT INTO bronze VALUES (?,?,?)",
                       [(batch_id, i, p) for i, p in enumerate(payloads)])
        good = sorted((i for i in range(len(events)) if i not in reasons),
                      key=lambda i: (events[i]["id"], events[i]["revision"], i))
        for i in good:
            e = events[i]
            key, revision, new = e["id"], e["revision"], content(e)
            current = db.execute("SELECT revision, site, days, is_deleted FROM stay_history "
                                 "WHERE id=? AND is_current=1", (key,)).fetchone()
            if current and revision < current[0]:
                counts["stale"] += 1
                continue
            if current and revision == current[0]:
                if current[1:] == new:
                    counts["duplicate"] += 1
                else:
                    reasons[i] = "conflicts with stored revision"
                continue
            if current:
                db.execute("UPDATE stay_history SET is_current=0, valid_to_batch=? "
                           "WHERE id=? AND is_current=1", (batch_id, key))
            db.execute("INSERT INTO stay_history VALUES (?,?,?,?,?,?,NULL,1)",
                       (key, revision, new[0], new[1], new[2], batch_id))
            counts["deleted" if new[2] else "updated" if current else "inserted"] += 1
        counts["quarantined"] = len(reasons)
        if len(reasons) > MAX_BAD_SHARE * len(events):
            raise BatchRejected(f"{len(reasons)} of {len(events)} rows are bad; nothing was loaded")
        db.executemany("INSERT INTO quarantine VALUES (?,?,?)",
                       [(batch_id, i, r) for i, r in sorted(reasons.items())])
        row = dict(batch_id=batch_id, sha256=digest, received=len(events),
                   **{k: counts[k] for k in OUTCOMES})
        db.execute(f"INSERT INTO run_log VALUES ({','.join(':' + k for k in row)})", row)
    return row


def rows(db, sql):
    cursor = db.execute(sql)
    names = [c[0] for c in cursor.description]
    return [dict(zip(names, r)) for r in cursor]


def summary(db):
    return dict(
        runs=rows(db, "SELECT batch_id, received, " + ", ".join(OUTCOMES)
                      + " FROM run_log ORDER BY batch_id"),
        quarantine=rows(db, "SELECT reason, COUNT(*) AS rows FROM quarantine "
                            "GROUP BY reason ORDER BY rows DESC, reason"),
        gold=rows(db, "SELECT * FROM gold ORDER BY site"),
        history=rows(db, "SELECT COUNT(*) AS versions, COUNT(DISTINCT id) AS stays, "
                         "SUM(is_current AND is_deleted) AS deleted_stays FROM stay_history")[0])


if __name__ == "__main__":
    target = ROOT / "pipeline.db"
    target.unlink(missing_ok=True)  # demo database, rebuilt from the seeded generator
    db = connect(target)
    for number, batch in enumerate(generate(), 1):
        load(db, f"batch-{number:03d}", batch)
    report = summary(db)
    db.close()
    (ROOT / "run_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
