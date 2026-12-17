import copy
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from sdd import generate as G  # noqa: E402
from sdd import run as R  # noqa: E402
from sdd import spec as S  # noqa: E402

SPECS = os.path.join(os.path.dirname(__file__), "..", "specs")
inc = lambda: S.load(os.path.join(SPECS, "customer_incremental.json"))
full = lambda: S.load(os.path.join(SPECS, "customer_full_load.json"))


class SpecTests(unittest.TestCase):
    def test_valid_specs(self):
        self.assertEqual(S.validate(inc()), [])
        self.assertEqual(S.validate(full()), [])

    def test_invalid_example_reports_field_paths(self):
        paths = {e["path"] for e in S.validate(S.load(os.path.join(SPECS, "invalid_example.json")))}
        self.assertTrue({"pipeline.name", "pipeline.owner", "target.key",
                         "incremental.watermark_column"} <= paths)

    def test_full_load_rejects_incremental_block(self):
        s = full()
        s["incremental"] = {"watermark_column": "id"}
        self.assertIn("incremental", {e["path"] for e in S.validate(s)})


class GenerateTests(unittest.TestCase):
    def test_deterministic(self):
        self.assertEqual(G.build(inc()), G.build(inc()))

    def test_spec_change_changes_version(self):
        s2 = copy.deepcopy(inc())
        s2["quality"].pop()
        v = lambda s: G.build(s)["manifest.json"]
        self.assertNotEqual(v(inc()), v(s2))

    def test_verify_detects_hand_edit(self):
        with tempfile.TemporaryDirectory() as d:
            G.write(G.build(inc()), d)
            self.assertEqual(G.verify(d), [])
            with open(os.path.join(d, "sql", "load.sql"), "a", newline="\n") as f:
                f.write("-- sneaky edit\n")
            self.assertTrue(any("load.sql" in p for p in G.verify(d)))


class RunTests(unittest.TestCase):
    def test_incremental_only_processes_new_rows(self):
        with tempfile.TemporaryDirectory() as d:
            G.write(G.build(inc()), d)
            conn = R.connect()
            R.seed(conn, [(1, "Ada", "a@x", "2026-01-01"), (2, "Bob", "b@x", "2026-01-02")])
            self.assertTrue(all(n == 0 for _, n in R.run(d, conn)))
            # tamper with target; an old, unchanged source row must NOT overwrite it
            conn.execute("UPDATE tgt_customer SET name='LOCAL' WHERE id=1")
            conn.execute("INSERT INTO src_customer VALUES (2,'Bob B.','b@x','2026-02-01')")
            conn.execute("INSERT INTO src_customer VALUES (3,'Cy','c@x','2026-02-02')")
            R.run(d, conn)
            rows = dict(conn.execute("SELECT id, name FROM tgt_customer"))
            self.assertEqual(rows, {1: "LOCAL", 2: "Bob B.", 3: "Cy"})

    def test_quality_check_catches_nulls(self):
        s = full()
        s["quality"] = [{"rule": "not_null", "column": "name"}]
        with tempfile.TemporaryDirectory() as d:
            G.write(G.build(s), d)
            conn = R.connect()
            conn.executescript("CREATE TABLE src_customer (id INTEGER, name TEXT);")
            conn.execute("INSERT INTO src_customer VALUES (1, NULL)")
            self.assertEqual(R.run(d, conn), [("not_null(name)", 1)])


if __name__ == "__main__":
    unittest.main()
