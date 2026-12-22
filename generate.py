"""Seeded, entirely fictional change batches with deliberate defects."""
import json
import random
from pathlib import Path

SITES = ["North", "South", "East", "West"]


def generate(stays=5000, batches=5, seed=7):
    """Return a list of batches. Each event is a full-row upsert or a delete."""
    rng = random.Random(seed)
    latest = {}  # id -> latest clean event
    out = []
    per_batch = stays // batches
    for number in range(batches):
        events = []
        for i in range(number * per_batch, (number + 1) * per_batch):
            event = dict(id=f"S{i:06d}", op="upsert", site=rng.choice(SITES),
                         days=rng.randint(1, 14), revision=1)
            latest[event["id"]] = event
            events.append(event)
        older = [k for k, v in latest.items() if int(k[1:]) < number * per_batch and v["op"] == "upsert"]
        for key in rng.sample(older, min(len(older), per_batch // 10)):  # corrections
            event = dict(latest[key], days=rng.randint(1, 14), revision=latest[key]["revision"] + 1)
            latest[key] = event
            events.append(event)
        live = [k for k, v in latest.items() if v["op"] == "upsert" and k in older]
        for key in rng.sample(live, min(len(live), per_batch // 50)):  # deletions
            event = dict(id=key, op="delete", site=None, days=None,
                         revision=latest[key]["revision"] + 1)
            latest[key] = event
            events.append(event)
        clean = list(events)
        events += [dict(e) for e in rng.sample(clean, len(clean) // 100)]  # exact retries
        for n in range(len(clean) // 100):  # defects
            bad = dict(id=f"BAD{number}-{n}", op="upsert", site="North", days=3, revision=1)
            field, value = rng.choice([("id", " "), ("site", "Atlantis"), ("days", 40),
                                       ("days", None), ("revision", 0), ("op", "merge")])
            bad[field] = value
            events.append(bad)
        rng.shuffle(events)
        out.append(events)
    return out


if __name__ == "__main__":
    folder = Path("changes")
    folder.mkdir(exist_ok=True)
    for i, batch in enumerate(generate(), 1):
        (folder / f"batch-{i:03d}.json").write_text(json.dumps(batch))
    print("Wrote fictional batches to changes/")
