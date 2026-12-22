#!/usr/bin/env python3
"""TASK-3563 (register entry 680, SD-AUTO-20261218-01, Q-MINSP4 option A, coordinator decision under the 24 h rule):
the cold setpoint floor also acts on the two no-return start-up situations before the flame lights
(entry 681: Robert accepted ADR-359 with interpretation 2, 2026-12-18).

The two situations (SATcontrol.ino at origin/dev a8c046adc):
  PWM   satApplyPWM(): ON phase, protection on, flame off, no return temperature, boiler not yet a no-return boiler (entry 263):
        old code returns prevCS, the fix returns satPreFlameCarryFloor(prevCS, max setpoint).
  CONT  satContinuousSetpoint(): same state in continuous mode: old code returns satApplyContinuous() (the PID output with the flame off),
        the fix floors that value.
The floor is the one of entries 640/672 (interpretation 2 of entry 680): the higher of the cold setpoint of the heating system and the user's
minimum start setpoint, capped at the maximum setpoint, only raising. It ends at flame-on (entry 596): the value before the lift is the
previous CS the tick stores (_sat_carryUnfloored).

Unchanged and pinned here: flame on, the PWM OFF phase (10), hot water, a previous CS at or above the floor, the 20 s hold after flame-on.
The cold cutoff and the fault stop (CS 10) are decided in the tick before these two functions (tests/test_sat_min_start_setpoint_3269.py
ColdCutoffLoop, tests/test_sat_fault_after_handback_3386.py); they are not touched by this change.

Red on the old SATcontrol.ino (OTGW_SAT_INO points at another copy), green on the fix. The harnesses compile the REAL functions with g++
(no host compiler on the Windows laptop: run in WSL, TASK-3538).
Run: python tests/test_sat_cold_floor_no_return_3563.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_pwm_override as po  # noqa: E402
import test_sat_continuous_startup as csu  # noqa: E402

PWM_MAIN = r"""
int main(int argc, char** argv) {
  // argv: scenario user cold prev [pid]
  if (argc < 5) return 2;
  reset();
  const char* sc = argv[1];
  settings.sat.fMinStartSetpoint = (float)atof(argv[2]);
  g_cold = (float)atof(argv[3]);
  const float prev = (float)atof(argv[4]);
  const float pid = (argc > 5) ? (float)atof(argv[5]) : 40.0f;
  state.sat.fPidOutput = pid; SETREQ(pid);
  settings.sat.bOvershootProtection = true;
  setPrev(prev);
  g_flame = false; g_ret = 0.0f;                   // no return temperature: the entry-263 start-up window (satNoReturnTemp() is false in the stub)
  state.sat.bPwmFlameRequested = true;
  if (!strcmp(sc, "nr")) {                         // the situation of the change
  } else if (!strcmp(sc, "nr_off")) {              // PWM OFF phase: 10 whatever the floor
    state.sat.bPwmFlameRequested = false;
  } else if (!strcmp(sc, "nr_dhw")) {              // hot water: keeps the previous CS
    state.sat.bDhwActive = true;
  } else if (!strcmp(sc, "nr_flame")) {            // flame lit, inside the hold window, no recorded hold: keeps the previous CS, no floor
    g_flame = true; g_flameOnStart = g_ms - 5000UL; _pwm_flameOnMs = g_flameOnStart;
  } else return 2;
  { const float r = satApplyPWM(pid, true); printf("cs=%.1f carry=%.1f\n", r, _sat_carryUnfloored); }   // call first: argument order is unspecified
  return 0;
}
"""


def build_pwm(workdir: Path):
    saved = (po.STUBS, po.MAIN)
    try:
        carry = "" if "_sat_carryUnfloored" in po.SAT_INO.read_text(encoding="utf-8") else "static float _sat_carryUnfloored = 0.0f;\n"
        po.MAIN = po.MAIN[:po.MAIN.index("int main(")] + carry + PWM_MAIN
        return po.build(workdir)
    finally:
        po.STUBS, po.MAIN = saved


class PwmNoReturn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build_pwm(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (run in WSL, TASK-3538)")

    def run_sc(self, sc, user, cold, prev, pid=40.0):
        out = subprocess.run([str(self.exe), sc, str(user), str(cold), str(prev), str(pid)],
                             capture_output=True, text=True, check=True).stdout
        return {k: float(v) for k, v in (kv.split("=") for kv in out.split())}

    # ---- the change: a previous CS below the floor is lifted before the flame (entry 680) ----
    def test_boot_with_previous_cs_18_radiators_the_cold_setpoint_is_sent(self):
        self.assertEqual(self.run_sc("nr", 22.0, 28.2, 18.0)["cs"], 28.2)

    def test_boot_with_previous_cs_18_underfloor_the_cold_setpoint_is_sent(self):
        self.assertEqual(self.run_sc("nr", 22.0, 22.0, 18.0)["cs"], 22.0)

    def test_a_user_minimum_start_of_30_raises_the_floor_on_both_systems(self):
        self.assertEqual(self.run_sc("nr", 30.0, 28.2, 18.0)["cs"], 30.0)
        self.assertEqual(self.run_sc("nr", 30.0, 22.0, 18.0)["cs"], 30.0)

    def test_the_default_user_value_22_leaves_a_previous_cs_between_22_and_cold_lifted_to_cold_on_radiators(self):
        self.assertEqual(self.run_sc("nr", 22.0, 28.2, 28.0)["cs"], 28.2)

    def test_the_floor_never_exceeds_the_maximum_setpoint(self):
        self.assertEqual(self.run_sc("nr", 80.0, 28.2, 18.0)["cs"], 62.0)     # harness ceiling 62.0

    def test_the_value_before_the_lift_is_the_previous_cs_of_the_next_tick(self):
        # entry 596: the floor ends at flame-on, so it is not carried; the tick stores the unfloored value (SATcontrol.ino:9263-9269)
        self.assertEqual(self.run_sc("nr", 22.0, 28.2, 18.0)["carry"], 18.0)

    # ---- unchanged ----
    def test_a_previous_cs_at_or_above_the_floor_is_kept_and_nothing_is_carried(self):
        for prev, user, cold in ((40.0, 22.0, 28.2), (35.0, 22.0, 22.0), (28.2, 22.0, 28.2), (30.0, 30.0, 22.0)):
            r = self.run_sc("nr", user, cold, prev)
            self.assertEqual(r["cs"], prev, (prev, user, cold))
            self.assertEqual(r["carry"], 0.0, (prev, user, cold))

    def test_the_pwm_off_phase_still_sends_10(self):
        for user in (22.0, 35.0):
            for cold in (28.2, 22.0):
                self.assertEqual(self.run_sc("nr_off", user, cold, 18.0)["cs"], 10.0, (user, cold))

    def test_hot_water_keeps_the_previous_cs(self):
        for user in (22.0, 35.0):
            r = self.run_sc("nr_dhw", user, 28.2, 18.0)
            self.assertEqual(r["cs"], 18.0, user)
            self.assertEqual(r["carry"], 0.0, user)

    def test_after_flame_on_no_floor_acts(self):
        for user in (22.0, 35.0):
            r = self.run_sc("nr_flame", user, 28.2, 18.0)
            self.assertEqual(r["cs"], 18.0, user)
            self.assertEqual(r["carry"], 0.0, user)

    def test_the_request_at_or_below_the_cold_setpoint_keeps_the_previous_cs(self):
        # the branch is never reached at or below the cold setpoint (SATcontrol.ino:1767): no floor, no carry
        r = self.run_sc("nr", 22.0, 28.2, 18.0, pid=28.0)
        self.assertEqual(r["cs"], 18.0)
        self.assertEqual(r["carry"], 0.0)


class ContinuousNoReturn(unittest.TestCase):
    """Mode 7 of the continuous start harness: protection on, no return temperature, not a no-return boiler, request 50, flame lights at t = 30 s."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        src = csu.SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cpp = csu.build_cpp(src)
        anchor = "  const bool late = mode >= 3;"
        assert cpp.count(anchor) == 1
        cpp = cpp.replace(anchor, "  settings.sat.fMinStartSetpoint = argc > 3 ? (float)atof(argv[3]) : 22.0f;\n" + anchor)
        # the control tick stores the value BEFORE the pre-flame lift as the previous CS (SATcontrol.ino, _sat_carryUnfloored after the final clamp);
        # the harness feeds the returned value back instead, so mirror the tick: otherwise the lifted value would look carried after flame-on
        shown = 'printf("%lu:%.1f ", (unsigned long)t, prev);'
        assert cpp.count(shown) == 1
        cpp = cpp.replace(shown, shown + " if (_sat_carryUnfloored > 0.0f) prev = _sat_carryUnfloored;")
        (d / "t.cpp").write_text(cpp, encoding="utf-8")
        cls.exe = csu.compile_cpp(d / "t.cpp", d / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_cs(self, user, mode=7):
        if not self.exe:
            self.skipTest("no host C++ compiler (run in WSL, TASK-3538)")
        out = subprocess.run([str(self.exe), "100000", str(mode), str(user)], capture_output=True, text=True, check=True).stdout
        return {int(k): float(v) for k, v in (p.split(":") for p in out.split())}

    def test_a_user_minimum_start_above_the_request_floors_the_cs_before_the_flame(self):
        for user, want in ((22.0, 50.0), (55.0, 55.0), (80.0, 75.0)):      # harness ceiling 75, cold setpoint 28.2 is below the request
            cs = self.run_cs(user)
            self.assertEqual(cs[0], want, user)
            self.assertEqual(cs[25], want, user)

    def test_the_default_22_changes_nothing(self):
        self.assertEqual(self.run_cs(22.0)[0], 50.0)

    def test_after_flame_on_no_user_value_is_kept(self):
        # flame lights at t = 30 s: the value after it is the same whatever the user value (the floor ends at flame-on, entry 596)
        base = self.run_cs(22.0)[35]
        for user in (55.0, 80.0):
            self.assertEqual(self.run_cs(user)[35], base, user)

    def test_hot_water_keeps_the_request(self):
        for user in (22.0, 55.0):
            self.assertEqual(self.run_cs(user, 6)[0], 50.0, user)


if __name__ == "__main__":
    sys.exit(unittest.main())
