import unittest
from pipeline import transform


class RefreshTests(unittest.TestCase):
    def test_latest_revision(self):
        a = dict(id="A", site="N", days=2, revision=1)
        batch = [dict(a, days=5, revision=2), a]
        self.assertEqual(transform(batch)["gold"][0]["bed_days"], 5)
        self.assertEqual(transform(batch), transform(batch[::-1]))

    def test_conflict(self):
        a = dict(id="A", site="N", days=2, revision=1)
        self.assertEqual(transform([a, a])["exceptions"][0]["status"], "conflicting version")

    def test_rollback_and_replay(self):
        import sqlite3
        from incremental import load
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        self.assertEqual(load(db, [("A","N",3,2)]), 1)
        self.assertEqual(load(db, [("A","N",3,2),("A","N",2,1)]), 0)
        with self.assertRaises(ValueError):
            load(db, [("B","N",1,1), ("A","N",4,2)])
        self.assertEqual(db.execute("SELECT COUNT(*) FROM current_stays").fetchone()[0], 1)
