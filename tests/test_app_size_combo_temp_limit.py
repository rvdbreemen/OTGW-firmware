#!/usr/bin/env python3
"""TASK-2983 (Robert 2026-11-20, option A1): esp32-combo fails above 99.5 % of the app slot up to and including
2026-11-29 (2.0.0 stable) and falls back to 98 % from 2026-11-30 without a code change; every other target keeps 98 %
(the never-published esp32-combo-tlsdyn PoC env keeps 99 %). The trim back below 98 % is TASK-2980.

The test loads the real app_size_fail_limit() from build.py and feeds its result to the real scripts/check_app_size.py
on fake images. Before TASK-2983 build.py has no app_size_fail_limit() and a 98.8 % combo image fails.

Run: python tests/test_app_size_combo_temp_limit.py
"""
import datetime
import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SCRIPT = REPO / "scripts" / "check_app_size.py"
SLOT = 2359296   # app0 in partitions_otgw_esp32.csv (0x240000)


def load_build():
    spec = importlib.util.spec_from_file_location("otgw_build_under_test", REPO / "build.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check(size, extra):
    with tempfile.TemporaryDirectory() as d:
        img = Path(d) / "fake.ino.bin"
        with open(img, "wb") as f:
            f.truncate(size)
        return subprocess.run([sys.executable, str(SCRIPT), str(img), str(SLOT)] + list(extra),
                              capture_output=True, text=True).returncode


class ComboTempLimit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.build = load_build()
        cls.assertTrue(cls, hasattr(cls.build, "app_size_fail_limit"), "build.py has no app_size_fail_limit()")

    def limit(self, target, day):
        return self.build.app_size_fail_limit(target, today=day)

    def test_combo_until_and_including_end_date_is_99_5(self):
        for day in (datetime.date(2026, 11, 21), datetime.date(2026, 11, 29)):
            self.assertEqual(self.limit("esp32-combo", day), ["99.5"], day)

    def test_combo_after_end_date_falls_back_to_98(self):
        for day in (datetime.date(2026, 11, 30), datetime.date(2027, 1, 1)):
            self.assertEqual(self.limit("esp32-combo", day), [], day)

    def test_other_targets_keep_their_limit(self):
        day = datetime.date(2026, 11, 21)
        self.assertEqual(self.limit("esp32", day), [])
        self.assertEqual(self.limit("esp32-classic", day), [])
        self.assertEqual(self.limit("esp32-combo-tlsdyn", day), ["99"])

    def test_measured_combo_image_passes_before_and_fails_after(self):
        size = int(SLOT * 0.988)   # 98.8 % of the slot (beta.404 with the recorder was 2,266,576 B of the old 2240K slot)
        self.assertEqual(check(size, self.limit("esp32-combo", datetime.date(2026, 11, 29))), 0)
        self.assertNotEqual(check(size, self.limit("esp32-combo", datetime.date(2026, 11, 30))), 0)

    def test_99_6_percent_combo_fails_even_before_end_date(self):
        size = int(SLOT * 99.6 / 100)
        self.assertNotEqual(check(size, self.limit("esp32-combo", datetime.date(2026, 11, 21))), 0)

    def test_build_py_uses_the_function_at_the_gate(self):
        src = (REPO / "build.py").read_text(encoding="utf-8")
        self.assertIn("limit = app_size_fail_limit(target)", src)
        self.assertIn("TASK-2980", src)


if __name__ == "__main__":
    unittest.main()
