"""TASK-3253 (Sergeant D entry 592, Q-COLD21b = B, 2026-12-04; ADR-322 Proposed, amends ADR-311 decision 3).

Underfloor: the cold cutoff has NO hysteresis, heating resumes as soon as the request is above the cold setpoint 22.0 (5.1.0
heating_control.py:90, const.py:41). Radiators keep the 0.5 C of entry 199 (cold 28.2, resume above 28.7). Entry 98 'at or
below' stays: exactly 22.0 idles, 22.1 heats.

The band of each heating system is read from the REAL src/OTGW-firmware/SATcontrol.ino (the constants and the helper
satGetColdHysteresis()), the rule is run through the REAL SATchEnable.h (satColdCutoffLatched, satChEnableDecide) compiled on the host.
Red on origin/dev before the change (no per-system helper, one 0.5 band for both: underfloor 22.1 from a cut stays off); green after.
Run: python tests/test_sat_cold_hysteresis_per_system_3253.py
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_curve_selftune as cc   # noqa: E402  (shared compile helper)

FW = HERE.parent / "src" / "OTGW-firmware"
SRC = (FW / "SATcontrol.ino").read_text(encoding="utf-8").replace("\r\n", "\n")

DRIVER = r'''
#include <cstdio>
#include <cstdlib>
#include "SATchEnable.h"
// argv: cold setpoint, band, then requested setpoints; each line: request, cut from heating, CH from heating, cut from cut state, CH from cut state
int main(int argc, char** argv) {
  const float cold = (float)atof(argv[1]), band = (float)atof(argv[2]);
  for (int i = 3; i < argc; i++) {
    const float req = (float)atof(argv[i]);
    const bool cutH = satColdCutoffLatched(req, cold, false, band);
    const bool cutC = satColdCutoffLatched(req, cold, true, band);
    const int chH = satChEnableDecide(req, cold + (cutH ? band : 0.0f), false, false, false, false);
    const int chC = satChEnableDecide(req, cold + (cutC ? band : 0.0f), false, false, false, false);
    printf("%.1f %d %d %d %d\n", req, (int)cutH, chH, (int)cutC, chC);
  }
  return 0;
}
'''


def constant(name):
    m = re.search(r"static const float %s\s*=\s*([\d.]+)f;" % name, SRC)
    return float(m.group(1)) if m else None


def helper_body():
    i = SRC.find("static float satGetColdHysteresis()")
    if i < 0:
        return None
    return SRC[i:SRC.index("\n}\n", i)]


def band_for(system):
    """The band the firmware uses for 'underfloor' or 'radiator', read from the real source; None when the source has no such rule."""
    body = helper_body()
    if body is None:
        return None
    m = re.search(r"SAT_HSYS_UNDERFLOOR\)\s*\?\s*(\w+)\s*:\s*(\w+)", body)
    if not m:
        return None
    name = m.group(1) if system == "underfloor" else m.group(2)
    return constant(name)


class PerSystemColdHysteresis(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cpp = d / "drv.cpp"
        hdr = str((FW / "SATchEnable.h").resolve()).replace("\\", "/")
        cpp.write_text(DRIVER.replace('#include "SATchEnable.h"', '#include "%s"' % hdr), encoding="utf-8")
        cls.exe = cc.compile_cpp(cpp, d / "drv.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_rule(self, cold, band, *reqs):
        out = subprocess.run([str(self.exe), str(cold), str(band)] + [str(r) for r in reqs],
                             capture_output=True, text=True, check=True).stdout
        return {float(l.split()[0]): tuple(int(x) for x in l.split()[1:]) for l in out.strip().splitlines()}

    # AC1: underfloor, cut state, 22.1 gives CH on (red on the single 0.5 band: stays cut)
    def test_underfloor_resumes_at_22_1_from_a_cut(self):
        band = band_for("underfloor")
        self.assertIsNotNone(band, "no per-system hysteresis helper for underfloor in SATcontrol.ino")
        self.assertEqual(band, 0.0)
        r = self.run_rule(constant("SAT_COLD_SETPOINT_FLOOR"), band, 22.0, 22.1, 22.4, 22.6)
        self.assertEqual(r[22.0][2], 1, "cut state, exactly 22.0: stays cut (entry 98)")
        self.assertEqual(r[22.0][3], 0, "cut state, exactly 22.0: CH off")
        self.assertEqual(r[22.1][2], 0, "cut state, 22.1: no longer cut")
        self.assertEqual(r[22.1][3], 1, "cut state, 22.1: CH on")

    # AC2: radiators, cut state, 28.6 stays cut, 28.8 heats (green before and after)
    def test_radiators_keep_the_half_degree(self):
        band = band_for("radiator")
        self.assertEqual(band, 0.5)
        r = self.run_rule(constant("SAT_COLD_SETPOINT_RAD"), band, 28.2, 28.6, 28.7, 28.8)
        self.assertEqual(r[28.6][3], 0, "cut state, 28.6: stays off")
        self.assertEqual(r[28.7][3], 0, "cut state, 28.7: stays off (at or below cold + 0.5)")
        self.assertEqual(r[28.8][3], 1, "cut state, 28.8: heats")

    # AC3: one helper, three call sites, no direct constant read left
    def test_helper_maps_underfloor_to_zero_and_radiators_to_half(self):
        self.assertIsNotNone(helper_body(), "satGetColdHysteresis() is missing")
        self.assertEqual(band_for("underfloor"), 0.0)
        self.assertEqual(band_for("radiator"), 0.5)

    def test_no_direct_hysteresis_constant_read_at_threshold_latch_or_narration(self):
        body = helper_body()
        outside = SRC.replace(body, "") if body else SRC
        uses = [m.start() for m in re.finditer(r"SAT_COLD_HYSTERESIS_C\b", outside)]
        # the constant definition itself is the only mention left outside the helper
        defs = [m.start() for m in re.finditer(r"static const float SAT_COLD_HYSTERESIS_C\b", outside)]
        self.assertEqual(len(uses), len(defs), "a direct SAT_COLD_HYSTERESIS_C read is left outside the helper")
        self.assertIn("satGetColdSetpoint() + (_sat_coldCut ? satGetColdHysteresis() : 0.0f)", SRC)
        self.assertIn("satColdCutoffLatched(pidOutput, satGetColdSetpoint(), _sat_coldCut, satGetColdHysteresis())", SRC)

    def test_narration_has_no_zero_hysteresis_text_for_underfloor(self):
        self.assertIn("Heating on: requested %.1f is above the cold setpoint %.1f\"", SRC)


if __name__ == "__main__":
    unittest.main(verbosity=2)
