#!/usr/bin/env python3
"""TASK-3423 P3: clampSettingFloat() does not print the current value (or the posted text) when it ignores a non-finite value.

The function parses SATweatherlat and SATweatherlon too. REST postSettings has no numeric check, so {"SATweatherlat": "nan"} reached the line
"Ignoring non-finite value [nan], keeping 52.05" with the CURRENT latitude at two decimals; the debug text goes into the remote telemetry
stream, where a location is recorded at 0.1 degree only (ADR-302). HOST evidence: the REAL function, compiled and called.
NOT run here: updateSetting() around it and the recorder behind the debug sink.
Red/green: OTGW_SETTING_INO points at an older copy of settingStuff.ino; the old function must show the current value.
Run: python tests/test_clamp_setting_float_line.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "test" / "host"))
from test_ot_reserved_range import host_cxx_build  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
CPP = HERE / "clamp_setting_float_line.cpp"
SETTING = Path(os.environ.get("OTGW_SETTING_INO", FW / "settingStuff.ino"))


def read(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end_marker="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end_marker, i) + len(end_marker)]


def run_harness(setting):
    out = Path(tempfile.mkdtemp(prefix="clamp_float_"))
    (out / "real_pieces.inc").write_text(cut(setting, "static float clampSettingFloat("), encoding="utf-8")
    exe = out / ("clamp.exe" if sys.platform.startswith("win") else "clamp")
    ok, log = host_cxx_build([CPP], exe, includes=[out], workdir=out)
    if not ok:
        return None, log
    p = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60)
    rows = {}
    for line in p.stdout.splitlines():
        name, _, rest = line.partition(" ")
        rows[name] = rest
    return rows, p.stdout


class NonFiniteLineKeepsTheValuesOut(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.log = run_harness(read(SETTING))
        if cls.rows is None:
            raise AssertionError("the harness does not build (a failure, not a skip):\n" + cls.log[-1500:])

    def check(self, *names):
        for n in names:
            self.assertEqual(self.rows[n], "ok", "%s: %s\n%s" % (n, self.rows[n], self.log))

    def test_control_the_harness_sees_the_line_and_the_value_is_kept(self):
        self.check("CONTROL_LINE_PRINTED_AND_CURRENT_KEPT")

    def test_the_current_value_is_not_in_the_line(self):
        self.check("NO_CURRENT_VALUE_AT_TWO_DECIMALS", "NO_CURRENT_VALUE_AT_ANY_PRECISION")

    def test_the_posted_text_is_not_echoed_either(self):
        self.check("POSTED_TEXT_WITH_DIGITS_NOT_ECHOED")

    def test_behaviour_is_unchanged(self):
        self.check("OTHER_SETTING_KEEPS_CURRENT", "FINITE_VALUE_PASSES_SILENTLY", "FINITE_VALUE_IS_CLAMPED")


class Mutants(unittest.TestCase):
    def test_printing_the_current_value_again_is_caught(self):
        s = read(SETTING)
        bad = s.replace('DebugTln(F("[Settings] Ignoring a value that is not a number, keeping the current one"));',
                        'DebugTf(PSTR("[Settings] Ignoring non-finite value [%s], keeping %.2f\\r\\n"), newValue, current);', 1)
        self.assertNotEqual(bad, s, "the mutation did not apply")
        rows, log = run_harness(bad)
        self.assertIsNotNone(rows, log)
        self.assertNotEqual(rows["NO_CURRENT_VALUE_AT_TWO_DECIMALS"], "ok")


if __name__ == "__main__":
    unittest.main(verbosity=2)
