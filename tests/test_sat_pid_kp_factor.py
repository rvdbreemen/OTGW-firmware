#!/usr/bin/env python3
"""PID Kp from the heating curve value with a FIXED factor 2 instead of the user coefficient (Sergeant D: Kp = (2 x curve value) / divisor).

The REAL _pidCalculateGains() is cut out of SATpid.ino and compiled with a host C++ compiler (same harness as
test_sat_autogains_removed.py, same compile_cpp from test_sat_pwm_override.py). The driver sets settings.sat.fHeatingCurveCoeff,
a curve value and the heating system, calls the function and prints kp, ki, kd.

Expected: kp = round6((2.0 * curve) / divisor), ki = round6(kp / 8400), kd = round6(0.04 * 8400 * kp), all from the float32 inputs, stored
as float32. Divisor 3 for radiators (system 1), 4 for underfloor (system 2).

At coefficient 2.0 the old and the new formula give the same number (green on the old code). At coefficient 1.0 and 3.0 the old kp
scales with the coefficient (red on the old code, green after the change).

OTGW_FW_DIR points at another copy of src/OTGW-firmware (e.g. a patched copy) for the old-vs-fix run.

Run: python tests/test_sat_pid_kp_factor.py
"""
import os
import re
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
FW = Path(os.environ.get("OTGW_FW_DIR", REPO / "src" / "OTGW-firmware"))

STUBS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#define SAT_HSYS_UNDERFLOOR 2
struct SatSettings { float fHeatingCurveCoeff = 2.0f; };
struct Settings { SatSettings sat; };
struct SatState { float fKp = 0, fKi = 0, fKd = 0; };
struct State { SatState sat; };
static Settings settings; static State state;
static int g_system = 1;
static int satGetEffectiveHeatingSystem() { return g_system; }
#include <cmath>
@CODE@
int main(int argc, char** argv) {
  // argv: coefficient curveValue heatingSystem
  settings.sat.fHeatingCurveCoeff = (float)atof(argv[1]);
  g_system = atoi(argv[3]);
  _pidCalculateGains((float)atof(argv[2]));
  printf("%.9g %.9g %.9g\n", state.sat.fKp, state.sat.fKi, state.sat.fKd);
  return 0;
}
"""

KD_FACTOR = 0.04      # entry 477
KP_FACTOR = 2.0       # Sergeant D: Kp = (2 x curve value) / divisor


def f32(x):
    return struct.unpack("f", struct.pack("f", x))[0]


def extract_gain_code(src: str) -> str:
    """The gain constants (including SAT_PID_KP_FACTOR when the file has it) and the real _pidCalculateGains() body, verbatim."""
    consts = [m.group(0) for m in re.finditer(
        r"^static const (?:float|double) SAT_PID_(?:AGGRESSION_V3|KD_FACTOR|KP_DIVISOR_FLOOR|KP_DIVISOR_RAD)\s*=.*;", src, re.M)]
    types = (FW / "SATtypes.h").read_text(encoding="utf-8").replace("\r\n", "\n")
    factor = re.search(r"^static const float SAT_PID_KP_FACTOR\s*=.*;", types, re.M)
    consts += [factor.group(0)] if factor else []   # the real value, from SATtypes.h
    a = src.index("static void _pidCalculateGains(float curveValue)")
    b = src.index("\n}\n", a) + 3
    r = src.index("//=== PID rounding")
    return "\n".join(consts) + "\n" + src[r:src.index("//=== Restore PID internal state")] + "\n" + src[a:b]


def expected_gains(curve: float, system: int):
    """kp = round(2.0 * curve / divisor, 6), ki and kd from the rounded kp, as float32 (what the state holds)."""
    divisor = 4.0 if system == 2 else 3.0
    kp = round(KP_FACTOR * f32(curve) / divisor, 6)
    return f32(kp), f32(round(kp / 8400.0, 6)), f32(round(KD_FACTOR * 8400.0 * kp, 6))


class KpFactor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from test_sat_pwm_override import compile_cpp
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        code = extract_gain_code((FW / "SATpid.ino").read_text(encoding="utf-8").replace("\r\n", "\n"))
        cpp = d / "gains.cpp"
        cpp.write_text(STUBS.replace("@CODE@", code), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "gains.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def gains(self, coeff, curve, system):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), str(coeff), str(curve), str(system)], capture_output=True, text=True, check=True).stdout.split()
        return [f32(float(x)) for x in out]   # %.9g round-trips a float32

    def check_grid(self, coeff):
        n = 0
        for system in (1, 2):                      # 1 radiators (divisor 3), 2 underfloor (divisor 4)
            for curve in (25.0, 38.7, 40.0, 55.0):
                with self.subTest(coeff=coeff, curve=curve, system=system):
                    self.assertEqual(self.gains(coeff, curve, system), list(expected_gains(curve, system)))
                n += 1
        self.assertEqual(n, 8)

    def test_coefficient_2_0_same_number_as_the_old_formula(self):
        self.check_grid(2.0)

    def test_coefficient_3_0_does_not_change_kp(self):
        self.check_grid(3.0)

    def test_coefficient_1_0_does_not_change_kp(self):
        self.check_grid(1.0)

    def test_named_case_radiators_and_underfloor(self):
        # curve 40.0: radiators kp = 2*40/3 = 26.666667, underfloor kp = 2*40/4 = 20.0, whatever the coefficient is
        for coeff in (1.0, 2.0, 3.0):
            with self.subTest(coeff=coeff):
                self.assertEqual(self.gains(coeff, 40.0, 1)[0], f32(26.666667))
                self.assertEqual(self.gains(coeff, 40.0, 2)[0], f32(20.0))


ZONE_STUBS = r"""
#include <cstdio>
#include <cstdlib>
#include <cmath>
#define SAT_HSYS_UNDERFLOOR 2
struct SatSettings { float fHeatingCurveCoeff = 2.0f; };
struct Settings { SatSettings sat; };
static Settings settings;
static int g_system = 1;
static int satGetEffectiveHeatingSystem() { return g_system; }
@CODE@
int main(int argc, char** argv) {
  settings.sat.fHeatingCurveCoeff = (float)atof(argv[1]);
  g_system = atoi(argv[3]);
  printf("%.9g\n", satZoneKp((float)atof(argv[2])));
  return 0;
}
"""


class ZoneKpFactor(unittest.TestCase):
    """Entry 668 (Robert): the room zone PIDs use the same fixed factor 2 as the main PID. The REAL satZoneKp() from SATcontrol.ino."""

    @classmethod
    def setUpClass(cls):
        from test_sat_pwm_override import compile_cpp
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        src = (FW / "SATcontrol.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        a = src.index("static float satZoneKp(float curveValue)")
        b = src.index("\n}\n", a) + 3
        types = (FW / "SATtypes.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        factor = re.search(r"^static const float SAT_PID_KP_FACTOR\s*=.*;", types, re.M)
        pid = (FW / "SATpid.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        ra = pid.index("double satRoundHalfEvenDecimals(double v, int decimals)")
        rb = pid.index("\n}\n", ra) + 3
        code = (factor.group(0) if factor else "") + "\n" + pid[ra:rb] + "\n" + src[a:b]   # the real rounding helper and the real satZoneKp
        cpp = d / "zone.cpp"
        cpp.write_text(ZONE_STUBS.replace("@CODE@", code), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "zone.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def kp(self, coeff, curve, system):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), str(coeff), str(curve), str(system)], capture_output=True, text=True, check=True).stdout.split()
        return f32(float(out[0]))

    def test_zone_kp_is_the_fixed_factor_whatever_the_coefficient(self):
        for coeff in (1.0, 2.0, 3.0):
            for system, divisor in ((1, 3.0), (2, 4.0)):
                for curve in (25.0, 38.7, 40.0, 55.0):
                    with self.subTest(coeff=coeff, system=system, curve=curve):
                        self.assertEqual(self.kp(coeff, curve, system), f32(round(KP_FACTOR * f32(curve) / divisor, 6)))

    def test_zone_kp_is_rounded_to_6_decimals_like_the_main_kp(self):
        # Robert, interactive 21:07 on 2026-12-12 (entry 670): the zone Kp rounds half-even to 6 decimals, as the main Kp does.
        # Radiators (divisor 3): 2 x curve / 3 has more than 6 decimals and the stored float32 differs between rounded and unrounded
        # for these curve values (found by scanning 20.00 to 55.00; at 2 x curve / 4 no 0.01 step separates them in float32).
        for curve in (20.03, 20.08, 20.1, 20.21):
            raw = f32(KP_FACTOR * f32(curve) / 3.0)
            want = f32(round(KP_FACTOR * f32(curve) / 3.0, 6))
            with self.subTest(system=1, curve=curve):
                self.assertNotEqual(raw, want, "the case must separate rounded from unrounded")
                self.assertEqual(self.kp(2.0, curve, 1), want)


if __name__ == "__main__":
    unittest.main(verbosity=2)
