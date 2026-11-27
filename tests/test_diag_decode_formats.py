#!/usr/bin/env python3
"""TASK-2984 (ADR-268): scripts/diag_decode.py tells the two recording formats apart.

Firmware from TASK-2984 on serves the remote telemetry recorder's ring at GET /api/v2/diag/recording: an
"OTGWMIX1" file. diag_decode.py keeps decoding the old ADR-213 "OTGWREC" files (tests/test_diag_decode.py) and
hands an OTGWMIX1 file to tools/remote-telemetry/decode_all.py --file, which needs the firmware image:
  a  OTGWMIX1 without --image/--out: exit 3 and a hint that names decode_all.py; no traceback
  b  OTGWMIX1 with --image and --out: decode_all.py runs with --file <file> <out> --image <image> (subprocess faked)
  c  an unknown file: exit 2 with the format error, no traceback (a capture analysis goes on with the rest)

Before TASK-2984 an OTGWMIX1 file fails with exit 2 ("magic OTGWREC missing"), so a and b fail.
Run: python tests/test_diag_decode_formats.py
"""
import contextlib
import importlib.util
import io
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "diag_decode.py"


def load():
    spec = importlib.util.spec_from_file_location("diag_decode_under_test", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class Formats(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.mix = self.dir / "rec.bin"
        self.mix.write_bytes(b"OTGWMIX1" + b"\x01\x00\x0c\x00")
        self.bad = self.dir / "junk.bin"
        self.bad.write_bytes(b"NOTAREC!" + bytes(16))

    def tearDown(self):
        self.tmp.cleanup()

    def run_script(self, *args):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)

    def test_a_otgwmix1_without_image_gives_a_hint(self):
        r = self.run_script(self.mix)
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("OTGWMIX1", r.stderr)
        self.assertIn("decode_all.py", r.stderr)
        self.assertNotIn("Traceback", r.stderr)

    def test_b_otgwmix1_with_image_runs_decode_all(self):
        mod = load()
        calls = []

        class Done:
            returncode = 0

        def fake_run(cmd, *a, **k):
            calls.append(cmd)
            return Done()

        real = subprocess.run
        subprocess.run = fake_run
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                rc = mod.main([str(self.mix), "--image", "fw.bin", "--out", str(self.dir / "out")])
        finally:
            subprocess.run = real
        self.assertEqual(rc, 0)
        self.assertEqual(len(calls), 1)
        cmd = calls[0]
        self.assertTrue(str(cmd[1]).endswith("decode_all.py"), cmd)
        self.assertEqual(cmd[2:], ["--file", str(self.mix), str(self.dir / "out"), "--image", "fw.bin"])

    def test_c_unknown_file_is_a_format_error(self):
        r = self.run_script(self.bad)
        self.assertEqual(r.returncode, 2, r.stderr)
        self.assertIn("not a diagnostic recording", r.stderr)
        self.assertNotIn("Traceback", r.stderr)


if __name__ == "__main__":
    unittest.main()
