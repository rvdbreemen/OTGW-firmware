#!/usr/bin/env python3
"""TASK-3269 (Sergeant D entries 561, 595, 596, 618, 619): the SAT minimum start setpoint.

Units U1-U3 of the plan:
  U1/U2  host tests on the REAL control code (satApplyPWM(), satPwmFlameOffHold() cut out of SATcontrol.ino by
         tests/test_sat_pwm_override.py's extract(), and the whole real control loop of tests/sat_loop_build.py for the cold cutoff).
  U3     the setting plumbing: field, default, clamp, persistence key, REST, MQTT, status JSON, settings help, web UI, i18n.

U4 (the control change itself, decided by the coordinator on 2026-12-16, option A): the floor max(hold, user value) acts at exactly two pre-flame
call sites: the PWM ON hold before the flame (satApplyPWM) and the continuous start hold before the flame (satContinuousSetpoint). It is
never applied inside satPwmFlameOffHold() and never stored in the hold variables, so the floor ends at flame-on (entries 596, 619, 640).
The PWM ON phase with overshoot protection off got the floor with entry 672 (TASK-3269). The entry-263 no-return start-up window in PWM
and in continuous mode was NOT floored here until TASK-3563 (entry 680, 2026-12-18): those assertions changed on purpose, see the
three tests below marked TASK-3563; tests/test_sat_cold_floor_no_return_3563.py is the full test of that change.

Guards that must keep holding: the PWM OFF phase sends 10, hot water keeps the previous CS, the cold cutoff sends 10, after flame-on SAT
sends its own value, and a user value of 22 (the default) leaves every CS as on origin/dev.

OTGW_SAT_INO points at another copy of SATcontrol.ino (old-vs-fix runs), as in test_sat_pwm_override.py.
Run: python tests/test_sat_min_start_setpoint_3269.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_pwm_override as po  # noqa: E402  (the real-code PWM harness)
import sat_loop_build as B  # noqa: E402  (the whole-loop harness)

REPO = po.REPO
FW = REPO / "src" / "OTGW-firmware"

def rd(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


# --------------------------------------------------------------------------------------------------------------------------------------
# U1/U2: the real PWM block
# --------------------------------------------------------------------------------------------------------------------------------------
PWM_MAIN = r"""
int main(int argc, char** argv) {
  // argv: scenario user cold ret [pid]
  if (argc < 5) return 2;
  reset();
  const char* sc = argv[1];
  settings.sat.fMinStartSetpoint = (float)atof(argv[2]);
  g_cold = (float)atof(argv[3]); g_ret = (float)atof(argv[4]);
  const float pid = (argc > 5) ? (float)atof(argv[5]) : 40.0f;
  state.sat.fPidOutput = pid; SETREQ(pid);
  settings.sat.bOvershootProtection = true;
  setPrev(28.0f);                                  // the previous CS the branches without an override keep
  if (argc > 6) setPrev((float)atof(argv[6]));
  g_flame = false;
  if (!strcmp(sc, "pwmon")) {                      // PWM ON phase, flame not lit: the flame-off hold
    state.sat.bPwmFlameRequested = true;
    printf("cs=%.1f\n", satApplyPWM(pid, true));
  } else if (!strcmp(sc, "pwmon_flame")) {         // the hold, then the flame lights: inside the hold window, then after it
    state.sat.bPwmFlameRequested = true;
    const float pre = satApplyPWM(pid, true);
    g_flame = true; g_flameOnStart = g_ms - 5000UL; _pwm_flameOnMs = g_flameOnStart;
    const float inWindow = satApplyPWM(pid, true);
    g_flameOnStart = g_ms - 60000UL; _pwm_flameOnMs = g_flameOnStart;
    const float after = satApplyPWM(pid, true);
    printf("pre=%.1f window=%.1f after=%.1f\n", pre, inWindow, after);
  } else if (!strcmp(sc, "noos_flame")) {          // entry 672 / 596: overshoot protection off, the flame is lit: the floor is gone, prevCS stays
    settings.sat.bOvershootProtection = false;
    state.sat.bPwmFlameRequested = true; g_flame = true;
    { const float r = satApplyPWM(pid, true); printf("cs=%.1f carry=%.1f\n", r, _sat_carryUnfloored); }   // call first: printf argument order is unspecified
  } else if (!strcmp(sc, "pwmoff")) {              // PWM OFF phase
    state.sat.bPwmFlameRequested = false;
    printf("cs=%.1f\n", satApplyPWM(pid, true));
  } else if (!strcmp(sc, "dhw")) {                 // hot water active
    state.sat.bPwmFlameRequested = true; state.sat.bDhwActive = true;
    printf("cs=%.1f\n", satApplyPWM(pid, true));
  } else if (!strcmp(sc, "noos")) {                // ON phase without overshoot protection, flame not lit: entry 672 floor on the previous CS
    settings.sat.bOvershootProtection = false;
    state.sat.bPwmFlameRequested = true;
    { const float r = satApplyPWM(pid, true); printf("cs=%.1f carry=%.1f\n", r, _sat_carryUnfloored); }   // call first: printf argument order is unspecified
  } else if (!strcmp(sc, "noreturn")) {            // entry 263: no return temperature yet, not a no-return boiler yet: keeps the previous CS
    state.sat.bPwmFlameRequested = true; g_ret = 0.0f;
    printf("cs=%.1f\n", satApplyPWM(pid, true));
  } else if (!strcmp(sc, "noflow_low")) {          // entry 672 branch 1: the continuous hand-over returns 20, below the floor
    state.sat.bPwmFlameRequested = true; g_flow = 0.0f; g_contRet = 20.0f;
    { const float r = satApplyPWM(pid, true); printf("cs=%.1f carry=%.1f\n", r, _sat_carryUnfloored); }   // call first: printf argument order is unspecified
  } else if (!strcmp(sc, "noflow_low_flame")) {    // same, flame lit: no floor
    state.sat.bPwmFlameRequested = true; g_flow = 0.0f; g_contRet = 20.0f; g_flame = true;
    { const float r = satApplyPWM(pid, true); printf("cs=%.1f carry=%.1f\n", r, _sat_carryUnfloored); }   // call first: printf argument order is unspecified
  } else if (!strcmp(sc, "noflow")) {              // branch 1: PWM idle without a flow temperature -> satApplyContinuous() (stubbed: 1000 + request)
    state.sat.bPwmFlameRequested = true; g_flow = 0.0f;
    printf("cs=%.1f\n", satApplyPWM(pid, true));
  } else return 2;
  return 0;
}
"""


def _build_pwm(workdir: Path):
    saved = (po.STUBS, po.MAIN)
    try:
        # the shared stub (po.STUBS) carries the field; the old source ignores it
        # a source from before TASK-3269 (old-vs-fix runs through OTGW_SAT_INO) has no carry variable: declare it so the harness compiles
        carry = "" if "_sat_carryUnfloored" in po.SAT_INO.read_text(encoding="utf-8") else "static float _sat_carryUnfloored = 0.0f;\n"
        po.MAIN = po.MAIN[:po.MAIN.index("int main(")] + carry + PWM_MAIN
        return po.build(workdir)
    finally:
        po.STUBS, po.MAIN = saved


class PwmPreFlame(unittest.TestCase):
    """AC2 / AC3 / AC4 on the real satApplyPWM() and satPwmFlameOffHold()."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = _build_pwm(Path(cls.tmp.name))

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def run_sc(self, sc, user, cold, ret, pid=40.0, prev=28.0):
        out = subprocess.run([str(self.exe), sc, str(user), str(cold), str(ret), str(pid), str(prev)],
                             capture_output=True, text=True, check=True).stdout
        return {k: float(v) for k, v in (kv.split("=") for kv in out.split())}

    # radiators: cold setpoint 28.2, return 10 -> the hold is 10 + 18 = 28 -> floored to 28.2 (SATcontrol.ino satPwmFlameOffHold)
    # underfloor: cold setpoint 22.0, return 2 -> the hold is 20 -> floored to 22.0
    RAD = dict(cold=28.2, ret=10.0)
    UF = dict(cold=22.0, ret=2.0)

    # ---- AC4 (1): a user value above the cold setpoint floors the pre-flame CS (U4) ----
    def test_pwm_on_before_flame_a_user_value_of_35_floors_the_cs(self):
        self.assertGreaterEqual(self.run_sc("pwmon", 35.0, **self.RAD)["cs"], 35.0)

    def test_pwm_on_before_flame_the_floor_is_the_user_value_on_underfloor_too(self):
        self.assertGreaterEqual(self.run_sc("pwmon", 35.0, **self.UF)["cs"], 35.0)

    def test_pwm_on_without_overshoot_protection_before_flame_is_floored_by_max_of_cold_setpoint_and_user_value(self):
        # entry 672 (Q-MINSP3 answered A, coordinator entry 677): the branch "no overshoot protection -> keep prevCS" (SATcontrol.ino
        # heating_control.py:385) gets the floor max(cold setpoint, user value) before the flame. Previous CS 28.0, cold setpoint 28.2.
        self.assertEqual(self.run_sc("noos", 22.0, **self.RAD)["cs"], 28.2)      # default: the cold setpoint lifts 28.0
        self.assertEqual(self.run_sc("noos", 35.0, **self.RAD)["cs"], 35.0)
        self.assertEqual(self.run_sc("noos", 22.0, **self.UF)["cs"], 28.0)       # underfloor: cold 22.0, prev 28.0 stays (a floor only raises)
        self.assertEqual(self.run_sc("noos", 35.0, **self.UF)["cs"], 35.0)

    def test_pwm_on_without_overshoot_protection_never_floors_above_the_maximum_setpoint(self):
        self.assertEqual(self.run_sc("noos", 80.0, **self.RAD)["cs"], 62.0)       # harness ceiling 62.0

    def test_pwm_on_without_overshoot_protection_after_flame_on_keeps_the_previous_cs(self):
        # the floor ends at flame-on (entry 596): prevCS comes back untouched
        self.assertEqual(self.run_sc("noos_flame", 35.0, **self.RAD)["cs"], 28.0)

    def test_the_floor_is_not_carried_as_the_previous_cs(self):
        # the tick stores the value before the lift as previous CS: floor 35 on prev 28.0 -> carry 28.0
        self.assertEqual(self.run_sc("noos", 35.0, **self.RAD)["carry"], 28.0)
        self.assertEqual(self.run_sc("noos", 22.0, **self.UF)["carry"], 0.0)       # nothing lifted

    # ---- AC4 (2): after the flame lights SAT sends its own value again ----
    def test_after_flame_on_the_cs_is_sats_own_value_and_no_floor_stays(self):
        r = self.run_sc("pwmon_flame", 35.0, **self.RAD)
        # inside the fModSupDelay window the OLD hold stays (entry 619: "steps back to the old hold for 20 s"), after it flow - fModSupOffset
        self.assertEqual(r["window"], 28.2, "inside the hold window the old hold is sent, not the user value: %r" % r)
        self.assertEqual(r["after"], 32.0, "after the hold SAT sends flow 33 - 1.0 (suppression), not the user value: %r" % r)

    # ---- AC3: never lifted ----
    def test_pwm_off_phase_sends_10_whatever_the_user_value(self):
        for user in (22.0, 35.0, 80.0):
            for sysd in (self.RAD, self.UF):
                self.assertEqual(self.run_sc("pwmoff", user, **sysd)["cs"], 10.0, (user, sysd))

    def test_hot_water_keeps_the_previous_cs_whatever_the_user_value(self):
        for user in (22.0, 35.0):
            self.assertEqual(self.run_sc("dhw", user, **self.RAD)["cs"], 28.0, user)

    def test_the_no_return_start_up_window_is_floored_by_the_cold_setpoint_and_the_user_value(self):
        # TASK-3563 (entry 680) CHANGED this test. Before: entry 263 kept the previous CS 28.0 for every user value (TASK-3269 AC7).
        # Now: the previous CS 28.0 is lifted to max(cold setpoint 28.2, user value), capped at the harness ceiling 62.0.
        for user, want in ((22.0, 28.2), (35.0, 35.0), (80.0, 62.0)):
            self.assertEqual(self.run_sc("noreturn", user, **self.RAD)["cs"], want, user)

    # ---- AC4 (5): the default 22 leaves every CS as on origin/dev ----
    def test_default_22_radiators_pre_flame_hold_is_the_cold_setpoint_as_before(self):
        self.assertEqual(self.run_sc("pwmon", 22.0, **self.RAD)["cs"], 28.2)

    def test_default_22_underfloor_pre_flame_hold_is_the_cold_setpoint_as_before(self):
        self.assertEqual(self.run_sc("pwmon", 22.0, **self.UF)["cs"], 22.0)

    def test_default_22_a_hold_above_both_floors_is_unchanged(self):
        # return 30 + 18 = 48 is above the cold setpoint and above 22
        self.assertEqual(self.run_sc("pwmon", 22.0, cold=28.2, ret=30.0)["cs"], 48.0)

    def test_pwm_idle_without_a_flow_temperature_is_floored_before_the_flame(self):
        # branch 1 (entry 672): PWM idle without a flow temperature hands over to the continuous path. The stub returns 20 (below the floor):
        # the floor is max(cold setpoint 28.2, user value), the value above the floor is never lowered (stub default 1000 + request = 1040)
        self.assertEqual(self.run_sc("noflow_low", 22.0, **self.RAD)["cs"], 28.2)
        self.assertEqual(self.run_sc("noflow_low", 35.0, **self.RAD)["cs"], 35.0)
        self.assertEqual(self.run_sc("noflow_low", 22.0, **self.UF)["cs"], 22.0)
        self.assertEqual(self.run_sc("noflow_low", 35.0, **self.RAD)["carry"], 20.0)
        for user in (22.0, 35.0, 80.0):
            self.assertEqual(self.run_sc("noflow", user, **self.RAD)["cs"], 1040.0, user)   # above the floor: passed on unchanged (the tick clamps)

    def test_pwm_idle_without_a_flow_temperature_after_flame_on_has_no_floor(self):
        self.assertEqual(self.run_sc("noflow_low_flame", 35.0, **self.RAD)["cs"], 20.0)

    def test_the_no_return_start_up_window_lifts_a_previous_cs_below_the_floor(self):
        # TASK-3563 (entry 680) CHANGED this test. Before (entries 672/676/677): the situation was open and a previous CS 20 came back unchanged.
        # Now: 20 is below cold 28.2 and below the user value 35, so the floor max(28.2, user) is sent
        for user, want in ((22.0, 28.2), (35.0, 35.0)):
            self.assertEqual(self.run_sc("noreturn", user, prev=20.0, **self.RAD)["cs"], want, user)

    def test_pwm_on_without_overshoot_protection_lifts_a_previous_cs_below_the_floor(self):
        # previous CS 20 is below the cold setpoint 28.2 and the user value 35: floored to max(28.2, user)
        self.assertEqual(self.run_sc("noos", 22.0, prev=20.0, **self.RAD)["cs"], 28.2)
        self.assertEqual(self.run_sc("noos", 35.0, prev=20.0, **self.RAD)["cs"], 35.0)


# --------------------------------------------------------------------------------------------------------------------------------------
# AC2 / entry 619: the continuous start hold, on the real satContinuousSetpoint() (tests/test_sat_continuous_startup.py harness, mode 3:
# return 30 known, flame off until t = 30 s, request 50, so the old hold is 30 + 18 = 48)
# --------------------------------------------------------------------------------------------------------------------------------------
import test_sat_continuous_startup as csu  # noqa: E402


class ContinuousPreFlame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        src = csu.SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cpp = csu.build_cpp(src)
        anchor = "  const bool late = mode >= 3;"
        assert cpp.count(anchor) == 1
        cpp = cpp.replace(anchor, "  settings.sat.fMinStartSetpoint = argc > 3 ? (float)atof(argv[3]) : 22.0f;\n" + anchor)
        (d / "t.cpp").write_text(cpp, encoding="utf-8")
        cls.exe = csu.compile_cpp(d / "t.cpp", d / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_cs(self, user, mode=3):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), "100000", str(mode), str(user)], capture_output=True, text=True, check=True).stdout
        return {int(k): float(v) for k, v in (p.split(":") for p in out.split())}

    def test_continuous_start_hold_before_flame_a_user_value_of_55_floors_the_cs(self):
        # entry 619 (Q-MINSP2b A): the user value also applies to the continuous start hold before the flame lights
        cs = self.run_cs(55.0)
        self.assertGreaterEqual(cs[0], 55.0)
        self.assertGreaterEqual(cs[25], 55.0)

    def test_continuous_start_hold_default_22_is_the_old_hold(self):
        cs = self.run_cs(22.0)
        self.assertEqual(cs[0], 48.0)
        self.assertEqual(cs[25], 48.0)

    def test_continuous_without_overshoot_protection_is_floored_before_the_flame(self):
        # entry 672 (Q-MINSP3 A): mode 5: protection off, return known, no start rule and no hold: before the flame the request (50) is floored by
        # max(cold setpoint 28.2, user value); the harness ceiling is 75, and the floor only raises
        expect = {22.0: 50.0, 55.0: 55.0, 80.0: 75.0}
        for user, want in expect.items():
            cs = self.run_cs(user, 5)
            self.assertEqual(cs[0], want, user)
            self.assertEqual(cs[25], want, user)

    def test_continuous_without_overshoot_protection_has_no_floor_after_flame_on(self):
        # the flame lights at t = 30 s: the request (50) is sent again, the user value 80 is gone (entry 596)
        for user in (22.0, 55.0, 80.0):
            self.assertEqual(self.run_cs(user, 5)[35], 50.0, user)

    def test_continuous_no_return_start_up_window_is_floored_before_the_flame(self):
        # TASK-3563 (entry 680) CHANGED this test. Before (option A, entry 263): the request 50 came back for every user value, as the proof that
        # it was not floored. Now: the pre-flame floor max(cold setpoint, user value) applies; the request 50 is lifted by 55, and 80 is capped
        # at the harness ceiling 75; the default 22 changes nothing.
        for user, want in ((22.0, 50.0), (55.0, 55.0), (80.0, 75.0)):
            cs = self.run_cs(user, 7)
            self.assertEqual(cs[0], want, user)
            self.assertEqual(cs[25], want, user)

    def test_continuous_hot_water_keeps_the_request_whatever_the_user_value(self):
        for user in (22.0, 55.0):
            self.assertEqual(self.run_cs(user, 6)[0], 50.0, user)

    def test_continuous_start_after_flame_on_does_not_keep_a_user_value(self):
        # flame lights at t = 30: inside the 20 s window the old hold (48), never the user value (entry 596, 619); guard for U4
        cs = self.run_cs(55.0)
        self.assertEqual(cs[35], 48.0, "inside the hold window after flame-on the old hold is sent: %r" % cs)


# --------------------------------------------------------------------------------------------------------------------------------------
# AC3: the cold cutoff, through the whole real control loop (tests/sat_loop_build.py)
# --------------------------------------------------------------------------------------------------------------------------------------
class ColdCutoffLoop(unittest.TestCase):
    """The room is above the target: the request is at or below the cold setpoint, SAT cuts off with CS=10 (entry 12), also with a user value of 35."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = B.rd(HERE / "sat_loop_driver.inc")
        old = "    else return 2;"
        assert d.count(old) == 1
        # the test command `minstart <v>` sets the new setting when the firmware has it; before U3 it is a no-op
        has = "fMinStartSetpoint" in (FW / "SATtypes.h").read_text(encoding="utf-8")
        cmd = '    else if (!strcmp(cmd, "minstart")) { settings.sat.fMinStartSetpoint = (float)v; }\n' if has else \
              '    else if (!strcmp(cmd, "minstart")) { }\n'
        cmd += '    else if (!strcmp(cmd, "saton")) { settings.sat.bEnabled = atoi(a) != 0; ev("SAT", "%d", atoi(a)); }\n'
        # the frost guard reads only a BLE or an external sensor, and only with no thermostat on the bus
        # through the function that REST and MQTT call: the guard keeps its own copy of the value, and only that function writes it (TASK-3771)
        cmd += '    else if (!strcmp(cmd, "extroom")) { settings.sat.bUseExternalTemp = true; if (!satHandleExternalTemp(a)) return 2; ' \
               'state.otBus.bThermostatState = false; }\n'
        cls.driver = d.replace(old, cmd + old)
        cls.exe = cls.build("t")

    @classmethod
    def build(cls, tag, overrides=None):
        cpp = Path(cls.tmp.name) / (tag + ".cpp")
        cpp.write_text(B.assemble(driver=cls.driver, overrides=overrides), encoding="utf-8")
        rc, out = B.cl_compile(cpp, Path(cls.tmp.name) / (tag + ".exe"))
        if rc is None:
            return None
        if rc != 0:
            raise RuntimeError("host compile failed:\n" + out[-3000:])
        return Path(cls.tmp.name) / (tag + ".exe")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_loop(self, script, exe=None):
        if not self.exe:
            self.skipTest("no host C++ compiler (MSVC)")
        out = subprocess.run([str(exe or self.exe)], input="\n".join(script) + "\n", capture_output=True, text=True, check=True).stdout
        return [(int(m.group(1)), m.group(2), m.group(3)) for m in (re.match(r"EV (\d+) (\w+) ?(.*)", l) for l in out.splitlines()) if m]

    def cs_after_boot_silence(self, ev):
        return [x for t, k, x in ev if k == "TX" and t >= 60000 and x.startswith("CS=")]

    def test_cold_cutoff_sends_cs_10_with_the_default_and_with_a_user_value_of_35(self):
        for user in ("22", "35", "80"):
            ev = self.run_loop(["minstart " + user, "room 25", "run 130000"])
            cs = self.cs_after_boot_silence(ev)
            self.assertTrue(cs, "no CS on the wire after the boot silence (user %s)" % user)
            self.assertEqual(set(cs), {"CS=10.0"}, "the cold cutoff must send CS=10.0 only (user %s): %r" % (user, cs))

    def test_sat_off_sends_no_control_setpoint_whatever_the_user_value(self):
        for user in ("22", "35", "80"):
            ev = self.run_loop(["minstart " + user, "saton 0", "room 15", "run 400000"])
            cs = [x for t, k, x in ev if k == "TX" and x.startswith("CS=") and float(x[3:]) != 0.0]
            self.assertEqual(cs, [], "SAT off must not send a control setpoint (user %s)" % user)

    FROST = ["saton 0", "extroom 5", "run 300000"]

    def test_the_frost_guard_sends_30_whatever_the_user_value(self):   # entries 460, 461
        for user in ("22", "35", "80"):
            tx = [x for t, k, x in self.run_loop(["minstart " + user] + self.FROST) if k == "TX" and x[:3] in ("CS=", "CH=")]
            self.assertEqual({x for x in tx if float(x[3:]) != 0.0}, {"CS=30.0", "CH=1"}, "user %s: %r" % (user, tx))

    def test_a_floor_on_the_frost_guard_or_with_sat_off_is_noticed(self):
        sat = (FW / "SATcontrol.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        old = 'satFrostSend("CS=30.0")'                          # one place since TASK-3772: satFrostSendHeat()
        self.assertEqual(sat.count(old), 1)
        exe = self.build("frost", {"SATcontrol.ino": sat.replace(old, 'satFrostSend(settings.sat.fMinStartSetpoint > 30.0f ? "CS=35.0" : "CS=30.0")')})
        cs = {x for t, k, x in self.run_loop(["minstart 35"] + self.FROST, exe) if k == "TX" and x.startswith("CS=")}
        self.assertIn("CS=35.0", cs)
        old = 'bool ok = satEnqueueOwnCS("CS=0");'
        self.assertEqual(sat.count(old), 1)
        exe = self.build("release", {"SATcontrol.ino": sat.replace(old, 'bool ok = satEnqueueOwnCS("CS=35.0");')})
        after = self.after_the_switch_off(exe)[1]
        self.assertIn(35.0, after)

    def after_the_switch_off(self, exe=None):
        ev = self.run_loop(["minstart 35", "room 15", "run 90000", "saton 0", "run 400000"], exe)
        off = [t for t, k, x in ev if k == "SAT" and x == "0"][0]
        cs = [(t, float(x[3:])) for t, k, x in ev if k == "TX" and x.startswith("CS=")]
        return [v for t, v in cs if t <= off], [v for t, v in cs if t > off]

    def test_switching_sat_off_gives_the_boiler_back_and_no_floor_stays(self):
        before, after = self.after_the_switch_off()
        self.assertTrue(before and max(before) >= 35.0, "control: SAT must command the boiler before the switch-off: %r" % before)
        self.assertTrue(after, "the switch-off must give the boiler back with CS=0")
        self.assertEqual(set(after), {0.0}, "after the switch-off only CS=0 may go out: %r" % after)


# --------------------------------------------------------------------------------------------------------------------------------------
# U3: the setting plumbing
# --------------------------------------------------------------------------------------------------------------------------------------
CLAMP_MAIN = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cmath>
using std::isfinite;
#define PSTR(x) x
#define F(x) x
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
template <typename T> static T constrain(T v, T lo, T hi) { return v < lo ? lo : (v > hi ? hi : v); }
@MACROS@
struct SatSettings { float fMinStartSetpoint = SAT_MINSTART_DEFAULT; };
struct Settings { SatSettings sat; };
static Settings settings;
@CLAMP@
int main(int argc, char** argv) {
  settings.sat.fMinStartSetpoint = (float)atof(argv[1]);
  const char* newValue = argv[2];
  @STMT@
  printf("%.2f\n", settings.sat.fMinStartSetpoint);
  return 0;
}
"""


class SettingPlumbing(unittest.TestCase):
    types = rd(FW / "SATtypes.h")
    settings_ino = rd(FW / "settingStuff.ino")
    rest = rd(FW / "restAPI.ino")
    mqtt = rd(FW / "MQTTstuff.ino")
    sat = rd(FW / "SATcontrol.ino")
    help_h = rd(FW / "settingsHelp.h")
    v2 = rd(FW / "data" / "v2.js")

    def test_default_is_22_and_the_range_is_10_to_80(self):
        self.assertRegex(self.types, r"#define SAT_MINSTART_DEFAULT 22\.0f")
        self.assertRegex(self.types, r"#define SAT_MINSTART_MIN 10\b")
        self.assertRegex(self.types, r"#define SAT_MINSTART_MAX SAT_MAXTSET_MAX\b")
        self.assertRegex(self.types, r"#define SAT_MAXTSET_MAX 80\b")
        self.assertRegex(self.types, r"float\s+fMinStartSetpoint\s*=\s*SAT_MINSTART_DEFAULT;")

    def test_the_lower_bound_is_the_control_minimum_setpoint(self):
        m = re.search(r"SAT_MIN_SETPOINT\s*=\s*([\d.]+)f;", self.sat)
        self.assertTrue(m)
        self.assertEqual(float(m.group(1)), 10.0)
        self.assertEqual(int(re.search(r"#define SAT_MINSTART_MIN (\d+)", self.types).group(1)), 10)

    def test_written_and_read_under_one_key(self):
        self.assertIn('writeJsonFloatKV(file, F("SATminstartsetpoint"), settings.sat.fMinStartSetpoint)', self.settings_ino)
        self.assertRegex(self.settings_ino, r'strcasecmp_P\(field, PSTR\("SATminstartsetpoint"\)\) == 0\)\s+settings\.sat\.fMinStartSetpoint = clampSettingFloat\(')

    def test_clamp_keeps_the_value_in_10_to_80_and_ignores_non_finite_input(self):
        # the REAL clampSettingFloat() and the REAL updateSetting() statement, compiled on the host
        clamp = re.search(r"^static float clampSettingFloat\(.*?^\}", self.settings_ino, re.S | re.M).group(0)
        stmt = re.search(r'strcasecmp_P\(field, PSTR\("SATminstartsetpoint"\)\) == 0\)\s+(settings\.sat\.fMinStartSetpoint = [^;]+;)', self.settings_ino).group(1)
        macros = "\n".join(re.findall(r"^#define (?:SAT_MAXTSET_MAX|SAT_MINSTART_\w+) .*$", self.types, re.M))
        macros = "\n".join("#define " + l[len("#define "):] for l in macros.split("\n"))
        src = CLAMP_MAIN.replace("@MACROS@", macros).replace("@CLAMP@", clamp).replace("@STMT@", stmt)
        with tempfile.TemporaryDirectory() as td:
            cpp = Path(td) / "c.cpp"
            cpp.write_text(src, encoding="utf-8")
            exe = po.compile_cpp(cpp, Path(td) / "c.exe")
            if exe is None:
                self.skipTest("no host C++ compiler")

            def run(cur, new):
                return float(subprocess.run([str(exe), str(cur), new], capture_output=True, text=True, check=True).stdout)
            self.assertEqual(run(22, "35"), 35.0)
            self.assertEqual(run(22, "35.5"), 35.5)
            self.assertEqual(run(22, "10"), 10.0)
            self.assertEqual(run(22, "80"), 80.0)
            self.assertEqual(run(22, "5"), 10.0, "below the range is cut at 10")
            self.assertEqual(run(22, "95"), 80.0, "above the range is cut at 80")
            self.assertEqual(run(35, "nan"), 35.0, "a non-finite input keeps the current value")
            self.assertEqual(run(35, "inf"), 35.0)

    def test_rest_setting_validates_and_lists_the_setting(self):
        self.assertTrue(re.search(r'PSTR\("min_start_setpoint"\)\) == 0\) \{', self.rest), "min_start_setpoint dispatch missing")
        self.assertIn('min_start_setpoint must be 10 to 80', self.rest)
        self.assertIn('updateSetting("SATminstartsetpoint", val)', self.rest)
        self.assertIn('addNum(F("satminstartsetpoint"), tmpBuf, "f", SAT_MINSTART_MIN, SAT_MINSTART_MAX)', self.rest)
        block = self.rest[self.rest.index("knownSettings[] = {"):]
        self.assertIn('"satminstartsetpoint"', block[:block.index("\n};")], "satminstartsetpoint missing in knownSettings[]")
        self.assertIn('je.field(F("settings.sat.min_start_setpoint"), settings.sat.fMinStartSetpoint)', self.rest)

    def test_mqtt_command_and_retained_state_topic(self):
        self.assertRegex(self.mqtt, r'\{ "min_start_setpoint",\s+"SATminstartsetpoint",\s+nullptr \}')
        self.assertRegex(self.sat, r'publishIfChangedF\(F\("sat/min_start_setpoint"\),\s+settings\.sat\.fMinStartSetpoint,\s+s_min_start_setpoint,[^;]*, true\);')

    def test_status_json_carries_the_value(self):
        self.assertIn('je.field(F("min_start_setpoint"),   settings.sat.fMinStartSetpoint);', self.sat)

    def test_help_text_and_web_ui_row(self):
        self.assertIn('"satminstartsetpoint":"', self.help_h)
        self.assertRegex(self.v2, r"satminstartsetpoint:\s*\{ cat: 'sat', label: 'Minimum start setpoint'")
        self.assertIn("'satmaxsetpoint', 'satminstartsetpoint', 'satminpressure'", self.v2)

    def test_every_language_pack_has_the_three_texts(self):
        for lang in ("nl", "de", "el", "it"):
            txt = rd(REPO / "i18n" / ("%s.json" % lang))
            self.assertEqual(len(re.findall(r'^\s+"satminstartsetpoint": ', txt, re.M)), 3, lang)

    def test_the_control_reads_the_setting_only_through_the_pre_flame_helper(self):
        # Option A: besides the status/MQTT plumbing the setting is read in exactly one place, satMinStartFloor(), and that helper is
        # called at exactly two sites (the PWM ON pre-flame hold, the continuous start hold). Never inside satPwmFlameOffHold().
        body = re.sub(r"//[^\n]*", "", self.sat)
        text_lines = body.split("\n")
        reads = sorted({body.count("\n", 0, m.start()) for m in re.finditer(r"fMinStartSetpoint", body)})
        non_plumbing = [text_lines[i] for i in reads if "je.field" not in text_lines[i] and "publishIfChangedF" not in text_lines[i]]
        # entry 672: a second reader, satPreFlameCarryFloor(), floors the three branches without a hold (the PWM idle hand-over, PWM ON and
        # continuous with overshoot protection off); satMinStartFloor() stays the hold floor
        self.assertEqual(len(non_plumbing), 2, non_plumbing)
        self.assertIn("const float user = settings.sat.fMinStartSetpoint;", non_plumbing[0])
        self.assertIn("if (floorCs < settings.sat.fMinStartSetpoint) floorCs = settings.sat.fMinStartSetpoint;", non_plumbing[1])
        calls = re.findall(r"satMinStartFloor\(", body)
        self.assertEqual(len(calls), 3, "one definition and two call sites expected")
        # TASK-3563 (entry 680) CHANGED the count from 4 to 6: the two no-return start-up situations (PWM ON, continuous) are two more call sites
        self.assertEqual(len(re.findall(r"satPreFlameCarryFloor\(", body)), 6, "one definition and five call sites expected")
        self.assertNotIn("satPreFlameCarryFloor", body[body.index("static float satPwmFlameOffHold("):][:body[body.index("static float satPwmFlameOffHold("):].index("\n}\n")])
        hold = body[body.index("static float satPwmFlameOffHold("):]
        hold = hold[:hold.index("\n}\n")]
        self.assertNotIn("satMinStartFloor", hold)
        self.assertNotIn("fMinStartSetpoint", hold)

    def test_the_stored_holds_stay_unfloored(self):
        # the floor ends at flame-on (entries 596, 619): the variables the after-flame-on hold reads never carry the floored value
        body = re.sub(r"//[^\n]*", "", self.sat)
        self.assertRegex(body, r"_pwm_flameOffHoldSetpoint = satPwmFlameOffHold\(maxSetpoint\);\s*return satMinStartFloor\(_pwm_flameOffHoldSetpoint")
        self.assertRegex(body, r"_sat_contFlameOffHold = satPwmFlameOffHold\(satGetMaxSetpoint\(\)\);\s*return satMinStartFloor\(_sat_contFlameOffHold")

    def test_the_limitation_is_in_every_help_text_and_the_manuals(self):
        # coordinator condition (1): no silent gap
        self.assertIn("Not applied before the flame: in the first minutes after boot, with PWM overshoot protection off, or while the flow temperature is unknown", self.help_h)
        for lang, key in (("nl", "Geldt vóór de vlam niet: in de eerste minuten na opstarten, met PWM-overshootbeveiliging uit, of zolang de aanvoertemperatuur onbekend is"), ("de", "Vor der Flamme nicht aktiv: in den ersten Minuten nach dem Start, ohne PWM-Überschwingschutz oder bei unbekannter Vorlauftemperatur"),
                          ("el", "Δεν ισχύει πριν τη φλόγα: στα πρώτα λεπτά μετά την εκκίνηση, με ανενεργή προστασία υπέρβασης PWM ή άγνωστη προσαγωγή")):
            txt = rd(REPO / "i18n" / ("%s.json" % lang))
            line = [l for l in txt.split("\n") if l.strip().startswith('"satminstartsetpoint": "') and "°C" in l and len(l) > 120]
            self.assertEqual(len(line), 1, lang)
            self.assertIn(key, line[0], lang)
        for rel, key in (("docs/MANUAL.md", "does not act in three cases"), ("docs/manuals/en/ch05-sat-thermostat.md", "does not act in three cases"),
                         ("docs/api/MQTT.md", "does not act in three cases"),
                         ("docs/manuals/nl/h05-sat-thermostaat.md", "werkt het niet in drie gevallen")):
            self.assertIn(key.lower(), rd(REPO / rel).lower(), rel)

if __name__ == "__main__":
    unittest.main(verbosity=2)
