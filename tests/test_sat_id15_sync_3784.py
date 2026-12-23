#!/usr/bin/env python3
"""TASK-3784: MsgID 15 overwrites the boiler power settings once it is stable.

Robert, 2026-12-23: "En als er na de onboarding dus msgid 15 voorkomt, en dat is anders dan het ingestelde, dan pas je het
aan aan wat de ketel zelf via ID15 kenbaar maakt." (choice: overwrite the setting). The test cuts
satSyncBoilerLimitsFromId15() out of the real SATcontrol.ino, compiles it with small stubs and drives it with a
scripted sequence of (MsgID 15 value, time) readings.
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SAT_INO = REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
#define PSTR(s) s
static int g_dirty = 0;
static void settingsMarkDirty() { g_dirty++; }
#define DebugTf(...) ((void)0)
struct SatSettings { float fBoilerCapacity = 24.0f; float fBoilerMinPower = 0.0f; };
struct Settings { SatSettings sat; };
static Settings settings;
"""

MAIN = r"""
// argv: capacity minPower then pairs "hb,lb,seconds"
int main(int argc, char** argv) {
  settings.sat.fBoilerCapacity = (float)atof(argv[1]);
  settings.sat.fBoilerMinPower = (float)atof(argv[2]);
  for (int i = 3; i < argc; i++) {
    int hb = 0, lb = 0, sec = 0;
    if (sscanf(argv[i], "%d,%d,%d", &hb, &lb, &sec) != 3) return 2;
    satSyncBoilerLimitsFromId15((uint16_t)((hb << 8) | lb), (uint32_t)sec * 1000u);
  }
  printf("%.2f %.2f %d\n", settings.sat.fBoilerCapacity, settings.sat.fBoilerMinPower, g_dirty);
  return 0;
}
"""


def extract() -> str:
    src = SAT_INO.read_text(encoding="utf-8")
    consts = re.findall(r"^static const \w+\s+SAT_ID15_SYNC_\w+\s*=[^\n]*$", src, re.M)
    m = re.search(r"^static bool satSyncBoilerLimitsFromId15\(uint16_t id15, uint32_t nowMs\)\s*\{.*?^\}\s*$", src, re.S | re.M)
    if not m:
        return ""
    return "\n".join(consts + [m.group(0)])


class SatId15Sync(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.code = extract()
        cls.cc = shutil.which("g++") or shutil.which("clang++")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = None
        if cls.code and cls.cc:
            cpp = Path(cls.tmp.name) / "t.cpp"
            cpp.write_text(STUBS + cls.code + MAIN, encoding="utf-8")
            cls.exe = Path(cls.tmp.name) / "t"
            subprocess.run([cls.cc, "-std=c++17", "-Wall", "-o", str(cls.exe), str(cpp)], check=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.code:
            self.fail("satSyncBoilerLimitsFromId15() not found in SATcontrol.ino (TASK-3784)")
        if not self.exe:
            self.skipTest("no host C++ compiler")

    def run_seq(self, cap, min_kw, readings):
        args = [str(self.exe), str(cap), str(min_kw)] + [f"{hb},{lb},{t}" for hb, lb, t in readings]
        out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.split()
        return float(out[0]), float(out[1]), int(out[2])

    def stable(self, hb, lb, n=3, t0=0):
        return [(hb, lb, t0 + 60 * i) for i in range(n)]

    def test_stable_id15_overwrites_both_settings(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(35, 25)), (35.0, 8.75, 1))

    def test_onboarding_estimate_is_replaced(self):
        # 'I don't know' wrote 20 % of 28 kW = 5.6 kW; the boiler reports 28 kW / 30 %
        self.assertEqual(self.run_seq(28, 5.6, self.stable(28, 30)), (28.0, 8.4, 1))

    def test_two_readings_are_not_enough(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(35, 25, n=2)), (24.0, 0.0, 0))

    def test_readings_closer_than_60_s_do_not_count(self):
        self.assertEqual(self.run_seq(24, 0, [(35, 25, 0), (35, 25, 10), (35, 25, 20), (35, 25, 59)]), (24.0, 0.0, 0))

    def test_a_changed_value_starts_the_count_again(self):
        seq = [(35, 25, 0), (35, 25, 60), (30, 25, 120), (35, 25, 180), (35, 25, 240)]
        self.assertEqual(self.run_seq(24, 0, seq), (24.0, 0.0, 0))

    def test_equal_values_write_nothing(self):
        self.assertEqual(self.run_seq(35, 8.75, self.stable(35, 25, n=5)), (35.0, 8.75, 0))

    def test_difference_below_half_a_kw_writes_nothing(self):
        self.assertEqual(self.run_seq(35.3, 8.5, self.stable(35, 25)), (35.3, 8.5, 0))

    def test_per_byte_not_zero(self):
        self.assertEqual(self.run_seq(28, 5, self.stable(0, 10)), (28.0, 2.8, 1))    # only the minimum, % of the typed maximum
        self.assertEqual(self.run_seq(28, 3, self.stable(30, 0)), (30.0, 3.0, 1))    # only the maximum
        self.assertEqual(self.run_seq(28, 3, self.stable(0, 0)), (28.0, 3.0, 0))     # nothing reported

    def test_impossible_minimum_and_large_maximum(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(30, 150)), (30.0, 0.0, 1))
        self.assertEqual(self.run_seq(24, 0, self.stable(200, 10)), (100.0, 20.0, 1))

    def test_one_write_per_change(self):
        self.assertEqual(self.run_seq(24, 0, self.stable(35, 25, n=10)), (35.0, 8.75, 1))


if __name__ == "__main__":
    sys.exit(0 if unittest.main(exit=False).result.wasSuccessful() else 1)
