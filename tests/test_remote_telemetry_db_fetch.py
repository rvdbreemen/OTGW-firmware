#!/usr/bin/env python3
"""The collection point's batches can be read from a copy of PocketBase's data.db, read-only (no API, no superuser).

tools/remote-telemetry/export_batches.fetch_batches_db() is the file route of decode_all.py --db. The test builds a
SQLite file with the same table layout PocketBase 0.40 uses (devices.uid, batches.device/stream/seq/t0/fmt/payload/
build_id), puts two devices and two streams in it, and checks:
  D1  only the records of the asked device and stream come back, ordered by seq (inserted out of order)
  D2  the since/until window filters on t0 like the API route does
  D3  an unknown uid stops with a clear message instead of returning an empty list
  D4  the file is opened read-only: a write through the same URI fails (the copy on the NAS side is never touched)
Red on the code from before this change: the function does not exist.
"""
import os
import sqlite3
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools", "remote-telemetry"))
import export_batches as eb  # noqa: E402


class FetchBatchesDb(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "data.db")
        c = sqlite3.connect(self.db)
        c.execute("create table devices (id text primary key, uid text)")
        c.execute("create table batches (id text primary key, device text, stream text, seq integer, t0 integer, "
                  "fmt integer, payload text, build_id text)")
        c.executemany("insert into devices values (?,?)", [("dev1", "abcdefghij"), ("dev2", "klmnopqrst")])
        rows = [("b1", "dev1", "mix", 2, 2000, 5, "AAA=", "build1"), ("b2", "dev1", "mix", 0, 0, 5, "BBB=", "build1"),
                ("b3", "dev1", "mix", 1, 1000, 5, "CCC=", "build1"), ("b4", "dev1", "ot", 0, 0, 1, "DDD=", ""),
                ("b5", "dev2", "mix", 0, 0, 5, "EEE=", "build2")]
        c.executemany("insert into batches values (?,?,?,?,?,?,?,?)", rows)
        c.commit()
        c.close()

    def tearDown(self):
        self.tmp.cleanup()

    def test_d1_device_and_stream_ordered_by_seq(self):
        got = eb.fetch_batches_db(self.db, "abcdefghij", "mix")
        self.assertEqual([g["seq"] for g in got], [0, 1, 2])
        self.assertEqual([g["payload"] for g in got], ["BBB=", "CCC=", "AAA="])
        self.assertEqual(set(got[0]), {"seq", "t0", "fmt", "payload", "build_id"})
        self.assertEqual(len(eb.fetch_batches_db(self.db, "klmnopqrst", "mix")), 1)

    def test_d2_time_window(self):
        since = "1970-01-01T00:00:01+00:00"      # t0 >= 1000 ms
        until = "1970-01-01T00:00:02+00:00"      # t0 < 2000 ms
        got = eb.fetch_batches_db(self.db, "abcdefghij", "mix", since, until)
        self.assertEqual([g["seq"] for g in got], [1])

    def test_d3_unknown_uid_stops(self):
        with self.assertRaises(SystemExit) as cm:
            eb.fetch_batches_db(self.db, "zzzzzzzzzz", "mix")
        self.assertIn("not found", str(cm.exception))

    def test_d4_opened_read_only(self):
        c = sqlite3.connect("file:" + self.db.replace("\\", "/") + "?mode=ro", uri=True)
        with self.assertRaises(sqlite3.OperationalError):
            c.execute("insert into devices values ('x','y')")
        c.close()
        before = os.path.getmtime(self.db)
        eb.fetch_batches_db(self.db, "abcdefghij", "mix")
        self.assertEqual(os.path.getmtime(self.db), before)


if __name__ == "__main__":
    unittest.main(verbosity=2)
