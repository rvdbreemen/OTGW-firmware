#!/usr/bin/env python3
"""TASK-3180 AC4: the summer cutoff behaves as before the Thermal comfort removal.

The real satUpdateSummerSimmer() (with its timer constants) is cut out of SATcontrol.ino and compiled with a host C++
compiler; only the settings, the state, millis() and satGetOutsideTemp() are stubs. The removal did not touch this
function (the diff of SATcontrol.ino has no hunk inside it); this test runs it, which the bench could not do in its
3 minutes (the cutoff needs 6 hours above the threshold, evaluated every 5 minutes).

  hot     outside 22 C, threshold 20 C, minimum 6 h, 5 min ticks: inactive until 6 h, active at 6 h (72 ticks)
  cold    outside 15 C: never active, the accumulator stays 0
  off     setting off: never active, the accumulator is reset
  decay   active, outside 17 C (< threshold - 2): decays, deactivates after 6 h of cold

OTGW_SAT_INO points at another copy of SATcontrol.ino (old-vs-fix). Run: python tests/test_sat_summer_cutoff_3180.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SAT_INO = Path(os.environ.get("OTGW_SAT_INO", REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"))

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define F(x) x
#define PSTR(x) x
#define SATDebugTf(...) ((void)0)
struct SatSettings { bool bSummerSimmer = true; float fSummerThreshold = 20.0f; uint8_t iSummerMinHours = 6; };
struct Settings { SatSettings sat; };
struct SatState { bool bSummerActive = false; float fSummerHoursAbove = 0.0f; };
struct State { SatState sat; };
static Settings settings; static State state;
static uint32_t g_ms = 1000;
static uint32_t millis() { return g_ms; }
static float g_outside = 22.0f;
static float satGetOutsideTemp() { return g_outside; }
@SUMMER@
int main(int argc, char** argv) {
  const char* sc = argv[1];
  if (!strcmp(sc, "hot"))   g_outside = 22.0f;
  if (!strcmp(sc, "cold"))  g_outside = 15.0f;
  if (!strcmp(sc, "off"))   { g_outside = 22.0f; settings.sat.bSummerSimmer = false; }
  if (!strcmp(sc, "decay")) { state.sat.bSummerActive = true; state.sat.fSummerHoursAbove = 6.0f; g_outside = 17.0f; }
  int firstActive = -1, firstInactive = -1;
  for (int tick = 0; tick <= 200; tick++) {
    satUpdateSummerSimmer();
    if (state.sat.bSummerActive && firstActive < 0) firstActive = tick;
    if (!state.sat.bSummerActive && firstInactive < 0) firstInactive = tick;
    g_ms += 300000UL;
  }
  printf("active=%d hours=%.2f firstActive=%d firstInactive=%d\n", state.sat.bSummerActive, state.sat.fSummerHoursAbove, firstActive, firstInactive);
  return 0;
}
"""


def build_cpp(src: str) -> str:
    a = src.index("static uint32_t _summer_lastCheckMs = 0;")
    b = src.index("\n}\n", src.index("static void satUpdateSummerSimmer()")) + 3
    return STUBS.replace("@SUMMER@", src[a:b])


class SummerCutoff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        cpp = d / "t.cpp"
        cpp.write_text(build_cpp(SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_sc(self, sc):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), sc], capture_output=True, text=True, check=True).stdout
        m = re.match(r"active=(\d) hours=([-\d.]+) firstActive=(-?\d+) firstInactive=(-?\d+)", out)
        return int(m.group(1)), float(m.group(2)), int(m.group(3)), int(m.group(4))

    def test_hot_activates_after_six_hours(self):
        active, hours, first_active, first_inactive = self.run_sc("hot")
        self.assertEqual(active, 1)
        # tick 0 only arms the timer; tick 72 has accumulated 72 x 5 min = 6 h, so the cutoff turns on at tick 72
        self.assertEqual(first_active, 72)
        self.assertEqual(first_inactive, 0, "inactive before the 6 hours are full")

    def test_cold_never_activates(self):
        active, hours, first_active, _ = self.run_sc("cold")
        self.assertEqual((active, hours, first_active), (0, 0.0, -1))

    def test_setting_off_never_activates(self):
        active, hours, first_active, _ = self.run_sc("off")
        self.assertEqual((active, hours, first_active), (0, 0.0, -1))

    def test_cold_snap_deactivates_after_six_hours(self):
        active, hours, _, first_inactive = self.run_sc("decay")
        self.assertEqual(active, 0)
        self.assertEqual(first_inactive, 72)


if __name__ == "__main__":
    unittest.main(verbosity=2)
