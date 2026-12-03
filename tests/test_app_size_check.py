#!/usr/bin/env python3
"""TASK-1993 (TASK-1955 AC2, option A): every esp32 build logs the app image size against the ota_0 slot, warns above
95 % and fails above 98 %.

The test runs the real scripts/check_app_size.py on fake images of a chosen size (no firmware build needed) and checks
at source level that build.py runs it on the collected .ino.bin with the ota_0 size from partitions_otgw_esp32.csv.
Before TASK-1993 the script and the call do not exist and every case fails.

Run: python tests/test_app_size_check.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_app_size.py"
BUILD_PY = REPO / "build.py"
SLOT = 2424832   # ota_0 in partitions_otgw_esp32.csv (0x250000)


class AppSizeCheck(unittest.TestCase):
    def run_check(self, percent, *extra):
        self.assertTrue(SCRIPT.exists(), "scripts/check_app_size.py is missing")
        size = int(SLOT * percent / 100)
        with tempfile.TemporaryDirectory() as d:
            img = Path(d) / "fake.ino.bin"
            with open(img, "wb") as f:
                f.truncate(size)
            r = subprocess.run([sys.executable, str(SCRIPT), str(img), str(SLOT)] + list(extra), capture_output=True, text=True)
        return size, r.returncode, r.stdout + r.stderr

    def test_94_percent_passes_and_logs_the_numbers(self):
        size, rc, out = self.run_check(94)
        self.assertEqual(rc, 0, out)
        self.assertIn("%d B of %d B" % (size, SLOT), out)
        self.assertIn("free %d B" % (SLOT - size), out)
        self.assertNotIn("WARN", out)
        self.assertNotIn("FAIL", out)

    def test_above_the_old_2240k_slot_warns_about_unmigrated_units(self):
        # F1 of the ADR-316 review: 94.7 % of 2368K is 2,296,000 B, above the 0x230000 of the ADR-191 table but under 95 %
        size, rc, out = self.run_check(94.7)
        self.assertEqual(rc, 0, out)
        self.assertGreater(size, 0x230000)
        self.assertIn("2240K slot", out)
        self.assertIn("flash_otgw --migrate", out)
        size, rc, out = self.run_check(94)
        self.assertNotIn("2240K slot", out)

    def test_96_percent_warns_and_continues(self):
        _, rc, out = self.run_check(96)
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN", out)

    def test_99_percent_fails(self):
        _, rc, out = self.run_check(99)
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL", out)

    def test_exactly_98_percent_still_passes_with_a_warning(self):
        # "above 98 %" fails; 98.0 % itself warns
        _, rc, out = self.run_check(98)
        self.assertEqual(rc, 0, out)
        self.assertIn("WARN", out)


    def test_poc_limit_99_passes_98_3_and_fails_99_5(self):
        # TASK-2901: build.py passes 99 for the PoC env only; the default stays 98.
        _, rc, out = self.run_check(98.3, "99")
        self.assertEqual(rc, 0, out)
        _, rc, out = self.run_check(98.3)
        self.assertEqual(rc, 1, out)
        _, rc, out = self.run_check(99.5, "99")
        self.assertEqual(rc, 1, out)

    def test_build_py_raises_the_limit_only_for_the_poc_target(self):
        src = BUILD_PY.read_text(encoding="utf-8")
        # TASK-2983 moved the per-target choice into app_size_fail_limit(); its behaviour per target and date is
        # tested in tests/test_app_size_combo_temp_limit.py.
        self.assertRegex(src, r'if target == TLS_POC_TARGET:\s+return \["99"\]')
        self.assertIn("limit = app_size_fail_limit(target)", src)

class BuildPyCallsTheCheck(unittest.TestCase):
    def test_build_py_runs_the_check_on_the_app_image_with_the_ota0_slot(self):
        src = BUILD_PY.read_text(encoding="utf-8")
        self.assertIn('"check_app_size.py"', src)
        call = src[src.index('"check_app_size.py"') - 1500:src.index('"check_app_size.py"') + 600]
        self.assertIn("fw_dest", call, "the check runs on the collected .ino.bin")
        self.assertRegex(call, r"read_partition_table\(project_dir\)\.get\(\"app0\"", "slot size from the CSV (app0 = ota_0)")
        self.assertRegex(call, r"sys\.exit\(1\)", "a FAIL stops the build")


if __name__ == "__main__":
    unittest.main(verbosity=2)
