"""TASK-3167 (Sergeant D entry 560, Q-COLD21a = B, 2026-11-28): for underfloor heating a request of exactly 22 idles, as in SAT 5.1.0
(heating_control.py:90 heater ON only when requested > COLD_SETPOINT 22, :310 CH on only when the control setpoint > 22, const.py:41).

The cold setpoints are read from the REAL src/OTGW-firmware/SATcontrol.ino (SAT_COLD_SETPOINT_FLOOR and SAT_COLD_SETPOINT_RAD, and the mapping in
satGetColdSetpoint()); the rule is run through the REAL SATchEnable.h (satColdCutoffLatched, satChEnableDecide) compiled on the host.
Red on the code before TASK-3167 (underfloor 21.0: a request of 22.0 heats with CH=1); green after (22.0 idles with CH=0, 22.1 heats).
Entry 98 'at or below' stays, radiators stay 28.2. The 0.5 hysteresis of entry 199 applies to radiators only since entry 592
(TASK-3253): underfloor resumes above 22.0 (tests/test_sat_cold_hysteresis_per_system_3253.py).
Run: python tests/test_sat_cold_setpoint_underfloor.py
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
// argv: cold setpoint, band, then requested setpoints; each line: request, latched cut from heating, CH from heating, cut from cut state, CH from cut state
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
    assert m, name
    return float(m.group(1))


class UnderfloorColdSetpoint(unittest.TestCase):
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

    def run_rule(self, cold, *reqs, band=0.0):
        out = subprocess.run([str(self.exe), str(cold), str(band)] + [str(r) for r in reqs], capture_output=True, text=True, check=True).stdout
        return {float(l.split()[0]): tuple(int(x) for x in l.split()[1:]) for l in out.strip().splitlines()}

    def test_the_underfloor_constant_is_22_and_the_radiator_constant_stays_28_2(self):
        self.assertEqual(constant("SAT_COLD_SETPOINT_FLOOR"), 22.0)
        self.assertEqual(constant("SAT_COLD_SETPOINT_RAD"), 28.2)

    def test_the_mapping_uses_the_floor_constant_for_underfloor_only(self):
        body = SRC[SRC.index("static float satGetColdSetpoint()"):]
        body = body[:body.index("\n}\n")]
        self.assertRegex(body, r"SAT_HSYS_UNDERFLOOR\)\s*\?\s*SAT_COLD_SETPOINT_FLOOR\s*:\s*SAT_COLD_SETPOINT_RAD")

    def test_a_request_of_exactly_22_idles_and_22_1_heats_for_underfloor(self):
        r = self.run_rule(constant("SAT_COLD_SETPOINT_FLOOR"), 21.5, 22.0, 22.1, 22.4, 22.5, 22.6)
        cutH, chH, cutC, chC = 0, 1, 2, 3
        self.assertEqual(r[22.0][cutH], 1, "exactly 22: cut (entry 98 'at or below')")
        self.assertEqual(r[22.0][chH], 0, "exactly 22: CH off")
        self.assertEqual(r[21.5][chH], 0, "below 22: CH off")
        self.assertEqual(r[22.1][cutH], 0, "22.1 from heating: heats")
        self.assertEqual(r[22.1][chH], 1, "22.1 from heating: CH on")

    def test_after_a_cut_underfloor_heating_resumes_above_22_0_no_hysteresis(self):
        r = self.run_rule(constant("SAT_COLD_SETPOINT_FLOOR"), 22.0, 22.1, 22.4, 22.6, band=constant("SAT_COLD_HYSTERESIS_FLOOR_C"))
        self.assertEqual(r[22.0][3], 0, "cut state, exactly 22.0: stays off (entry 98)")
        self.assertEqual(r[22.1][3], 1, "cut state, 22.1: heats again (entry 592)")
        self.assertEqual(r[22.4][3], 1, "cut state, 22.4: heats")

    def test_radiators_keep_28_2(self):
        r = self.run_rule(constant("SAT_COLD_SETPOINT_RAD"), 28.2, 28.3, band=constant("SAT_COLD_HYSTERESIS_C"))
        self.assertEqual(r[28.2][1], 0)
        self.assertEqual(r[28.3][1], 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
