#!/usr/bin/env python3
"""TASK-3166: a long-run upload is ONE tar.xz when the zip would need more than one part.

The hour zips (hours/YYYYMMDD-HH.zip) are already deflated, so xz cannot shrink them again: the old build packed them
into a tar.xz as stored blobs and still needed two parts. The new build expands every hour zip into hours/<hour>/<files>
inside the tar.xz (streamed, byte for byte), so xz sees the raw text and one file fits. --zip keeps the old build.
Synthetic data only: no tester capture, no unit.

    python tests/test_capture_longrun_tarxz.py
"""
import hashlib
import importlib.util
import random
import sys
import tarfile
import tempfile
import unittest
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "scripts"))
import otgw_capture as oc  # noqa: E402

_spec = importlib.util.spec_from_file_location(
    "capture_summary", REPO / ".claude" / "skills" / "analyze-capture" / "scripts" / "capture_summary.py")
cs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cs)

HOURS = [f"20261115-{h:02d}" for h in range(8, 14)]


def sha(b):
    return hashlib.sha256(b).hexdigest()


class LongRunTarXz(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.run = Path(self.tmp.name) / "20261115-080000"
        self.run.mkdir()
        self.cap = oc.Capture(self.run, echo=False, hourly=True)
        rnd = random.Random(3166)
        self.hour_files = {}
        hours_root = self.cap.store.hours_root
        hours_root.mkdir(parents=True, exist_ok=True)
        for hour in HOURS:
            d = Path(self.tmp.name) / f"src-{hour}"
            d.mkdir()
            telnet = "".join(
                f"{hour[-2:]}:{m:02d}:{s:02d}.{rnd.randint(0, 999999):06d} (  45{rnd.randint(0, 999):03d}| 21492) processOT   (6217): "
                f"Boiler B40192DBD  25 Read-Ack > Tboiler = {rnd.randint(300, 600) / 10:.2f} C\n"
                for m in range(60) for s in range(0, 60, 2) for _ in range(2))
            frames = "".join(f"# {hour}\n" + "".join(
                f"{hour[-2:]}:{m:02d}:{s:02d}.{rnd.randint(0, 999):03d}\tB\t{rnd.randint(0, 2**32 - 1):08X}\n"
                for m in range(60) for s in range(0, 60, 2)))
            files = {"telnet.log": telnet.encode(), "otframes.log": frames.encode(),
                     "mqtt.csv": b"time,topic,payload\n" + b"12:00:00,otgw/value/tboiler,45.5\n" * 400}
            for name, data in files.items():
                (d / name).write_bytes(data)
            oc.write_zip_verified(hours_root / f"{hour}.zip", [(d / n, n) for n in files])
            self.hour_files[hour] = files
        self.transcript = self.run.parent / "transcript-20261115-080000.txt"
        self.transcript.write_text("long-run transcript tail\n", encoding="utf-8")
        self.cap.summary("Capture started: test")
        self.cap.store.write("crashlog.log", "12:00:00  crashlog: available:false\n")
        (self.run / "gaps.log").write_text("no gaps\n", encoding="utf-8")
        (self.run / "index.csv").write_text("hour,lines\n", encoding="utf-8")
        (self.run / "device-state-start.txt").write_text("device/info {}\n", encoding="utf-8")
        self.cap.store.close()
        self.zip_bytes = oc.build_upload_zip(self.cap, self.transcript, True, limit=10 ** 9).stat().st_size
        oc.upload_zip_path(self.run).unlink()
        self.limit = int(self.zip_bytes * 0.7)         # the zip needs more than one part, as a real 24 h run does

    def build(self, **kw):
        return oc.build_upload_zip(self.cap, self.transcript, True, limit=self.limit, **kw)

    def test_new_build_gives_one_tar_xz_with_the_hours_expanded(self):
        target = self.build()
        self.assertTrue(target.name.endswith(".tar.xz"), target)
        self.assertFalse(oc.upload_part2_path(self.run).exists(), "one file, not two parts")
        self.assertLessEqual(target.stat().st_size, self.limit)
        self.assertFalse(oc.upload_zip_path(self.run).exists())

    def test_every_hour_file_is_byte_identical_after_unpacking(self):
        target = self.build()
        with tarfile.open(target, "r:xz") as t:
            got = {m.name: sha(t.extractfile(m).read()) for m in t.getmembers() if m.isfile()}
        for hour, files in self.hour_files.items():
            for name, data in files.items():
                self.assertEqual(got.get(f"hours/{hour}/{name}"), sha(data), f"{hour}/{name}")
        for name in (self.transcript.name, "summary.txt", "gaps.log", "index.csv"):
            self.assertIn(name, got)
        # the crash log of a long run lives in the hour it was written in (the store packs it there)
        self.assertTrue(any(n.endswith("crashlog.log") for n in got))

    def test_zip_flag_keeps_the_old_build_with_its_two_parts(self):
        target = self.build(zip_only=True)
        self.assertTrue(oc.upload_part2_path(self.run).exists())
        with tarfile.open(target, "r:xz") as t:
            self.assertNotIn(f"hours/{HOURS[0]}/telnet.log", t.getnames())

    def test_summary_names_the_one_file_and_the_xz_duration(self):
        self.build()
        text = (self.run / "summary.txt").read_text(encoding="utf-8")
        self.assertIn("one file", text)
        self.assertIn("about 2-3 minutes", text)
        self.assertIn("up to about 10 minutes on a slow or busy PC", text)

    def test_analyze_capture_reads_the_new_and_the_old_archive_alike(self):
        new = self.build()
        with tempfile.TemporaryDirectory() as w1, tempfile.TemporaryDirectory() as w2:
            r1 = cs.unpack(new, Path(w1))
            old = self.build(zip_only=True)
            part2 = oc.upload_part2_path(self.run)
            r2 = cs.unpack(old, Path(w2))
            f1 = [(p.name, sha(p.read_bytes())) for p in cs.frame_files(r1, Path(w1))]
            f2 = [(p.name, sha(p.read_bytes())) for p in cs.frame_files(r2, Path(w2))]
            self.assertEqual(len(f1), len(HOURS))
            self.assertEqual(f1, f2)
            self.assertTrue(part2.exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
