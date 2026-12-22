import unittest

from generate import generate
from medallion import BatchRejected, connect, load, summary


def up(key="A", days=3, revision=1, site="North"):
    return dict(id=key, op="upsert", site=site, days=days, revision=revision)


def delete(key="A", revision=2):
    return dict(id=key, op="delete", revision=revision)


class MedallionTests(unittest.TestCase):
    def setUp(self):
        self.db = connect()
        self.addCleanup(self.db.close)

    def all(self, sql):
        return self.db.execute(sql).fetchall()

    def test_history_keeps_each_version(self):
        load(self.db, "1", [up()])
        load(self.db, "2", [up(days=5, revision=2)])
        self.assertEqual(self.all("SELECT revision,days,valid_from_batch,valid_to_batch,is_current "
                                  "FROM stay_history ORDER BY revision"),
                         [(1, 3, "1", "2", 0), (2, 5, "2", None, 1)])

    def test_delete_is_not_undone_by_late_data(self):
        load(self.db, "1", [up()])
        load(self.db, "2", [delete()])
        result = load(self.db, "3", [up()])
        self.assertEqual((result["stale"], self.all("SELECT * FROM silver")), (1, []))

    def test_reload_is_a_no_op_and_changed_reload_fails(self):
        load(self.db, "1", [up()])
        self.assertIsNone(load(self.db, "1", [up()]))
        with self.assertRaises(BatchRejected):
            load(self.db, "1", [up(days=9)])

    def test_quarantine_records_reasons(self):
        good = [up(f"G{i}") for i in range(30)]
        load(self.db, "1", good + [up("B", days=40), up("C", days=2), up("C", days=4)])
        self.assertEqual(dict(self.all("SELECT reason,COUNT(*) FROM quarantine GROUP BY reason")),
                         {"invalid stay": 1, "conflicting versions in batch": 2})
        later = load(self.db, "2", good[:9] + [up("G0", days=8)])
        self.assertEqual(later["quarantined"], 2)  # both G0 rows share a revision and disagree

    def test_conflict_with_stored_revision(self):
        load(self.db, "1", [up(f"G{i}") for i in range(10)])
        result = load(self.db, "2", [up("G0", days=9)] + [up(f"N{i}") for i in range(9)])
        self.assertEqual(result["quarantined"], 1)
        self.assertEqual(self.all("SELECT days FROM silver WHERE id='G0'"), [(3,)])

    def test_bad_batch_rolls_back_completely(self):
        load(self.db, "1", [up()])
        with self.assertRaises(BatchRejected):
            load(self.db, "2", [up("B"), up("C", days=99)])
        for table in ("bronze", "stay_history", "run_log"):
            self.assertEqual(self.all(f"SELECT COUNT(*) FROM {table}"), [(1,)])

    def test_matches_independent_calculation_on_generated_data(self):
        batches = generate(stays=1000)
        latest = {}
        for number, batch in enumerate(batches):
            load(self.db, str(number), batch)
            for e in batch:
                usable = (e["id"].startswith("S"))
                if usable and e["revision"] >= latest.get(e["id"], {"revision": 0})["revision"]:
                    latest[e["id"]] = e
        expected = sorted((k, e["site"], e["days"], e["revision"])
                          for k, e in latest.items() if e["op"] == "upsert")
        self.assertEqual(self.all("SELECT * FROM silver ORDER BY id"), expected)
        report = summary(self.db)
        for run in report["runs"]:
            self.assertEqual(run["received"], sum(run[k] for k in (
                "inserted", "updated", "deleted", "stale", "duplicate", "quarantined")))
        self.assertTrue(report["history"]["deleted_stays"] > 0 and report["quarantine"])
