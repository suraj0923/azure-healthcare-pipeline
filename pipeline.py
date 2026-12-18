"""Reference batch runner for the shared Spark and SQLite transformations."""
import json
import sqlite3
from pathlib import Path

ROOT = Path(__file__).parent


def transform(rows):
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE bronze(id TEXT, site TEXT, days INTEGER, revision INTEGER)")
        db.executemany("INSERT INTO bronze VALUES (:id,:site,:days,:revision)", rows)
        db.executescript((ROOT/"transform.sql").read_text())
        return {name: [dict(zip([c[0] for c in cursor.description], row)) for row in cursor]
                for name in ("gold", "exceptions")
                for cursor in [db.execute("SELECT * FROM "+name+" ORDER BY 1")]}


if __name__ == "__main__":
    print(json.dumps(transform(json.loads((ROOT/"batch.json").read_text())), indent=2))
