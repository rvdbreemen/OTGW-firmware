#!/usr/bin/env python3
"""TASK-3312 (ADR-338 Accepted; register entries 622, 626, 628 and 638): after an outside-temperature hand-back SAT continues in the PWM it had.

Before: satDisable() ends PWM (mode OFF, satPwmReset()); the takeover then writes CONTINUOUS. After (ADR-338 decision points 1 and 3): the
hand-back pauses PWM the way a full heating-off does (ADR-323): an ON phase becomes OFF with its anchor at the hand-back, an OFF phase keeps
its anchor, the mode stays PWM, the saved flag goes to off (a restart in the hand-back comes back in continuous, entry 628). The hand-back
commands are unchanged (CS=0, CH=1, MM=T once) and SAT sends nothing while handed back. When the outside temperature is back the first
tick with heating ends the pause and the normal schedule decides (off time since the anchor, per-hour limit, 180 s minimum ON).

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub
clock, a water model for the boiler), built by the helpers of tests/test_sat_pwm_pause_3255.py. Added here by text patch, never in src/:
the driver commands `wxexpire` (the weather source goes stale: older than the 1 h limit, no refresh), `wxon` (it is refreshed again) and
`expireon` / `expireoff` (run until a PWM ON / OFF phase is on, then expire).
Also covered (ADR-338 Verification): the flame-lit sub-case, option A of entry 638 (a flame the thermostat lit that still burns at the
resume does not move the paused cycle: CS=10 and CH=0 at the resume), and the OpenTherm-loss hand-back from PWM, which stays as it was (mode OFF,
resume in continuous; a mutant that gives it keepPwm is caught).
NOT COVERED: the flow hand-back (TASK-3036 code, other lane), the real flash file, a real boiler, the bench narration.
Run: python tests/test_sat_pwm_handback_3312.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

ENV = P.ENV


_BASE_DRIVER = P.driver


def driver():
    d = _BASE_DRIVER()
    old = "static void weather() {"
    assert d.count(old) == 1
    d = d.replace(old, "static bool g_wxOff = false;\nstatic void weather() { if (g_wxOff) return;", 1)
    old = "    else return 2;"
    assert d.count(old) == 1
    cmds = (
        '    else if (!strcmp(cmd, "wxexpire")) { g_wxOff = true; state.sat.weather.iLastUpdateMs = 1; }\n'
        '    else if (!strcmp(cmd, "wxon")) g_wxOff = false;\n'
        '    else if (!strcmp(cmd, "untilon")) { for (int i = 0; i < 400000 && !state.sat.bPwmFlameRequested; i++) loopOnce(); }\n'
        '    else if (!strcmp(cmd, "forcecont")) satSetControlMode(SAT_MODE_CONTINUOUS);\n'
        '    else if (!strcmp(cmd, "runfor")) run((uint32_t)(g_ms - g_t0) + (uint32_t)atoi(a));\n'
        '    else if (!strcmp(cmd, "wxsrc")) { float vv; uint32_t mm; const bool ok = satResolveOutsideTemp(&vv, &mm); ev("SRC", "%d %c ot=%lu ext=%d rest=%d bm=%d", (int)ok, _sat_outsideSrc, (unsigned long)state.otBus.iToutsideBoilerMs, (int)state.sat.bExternalOutdoorValid, (int)state.sat.bRestoredOutdoorValid, (int)state.sat.bOutsideTempMissing); }\n'
        '    else if (!strcmp(cmd, "expireon"))  { for (int i = 0; i < 400000 && !state.sat.bPwmFlameRequested; i++) loopOnce(); g_wxOff = true; state.sat.weather.iLastUpdateMs = 1; }\n'
        '    else if (!strcmp(cmd, "expireoff")) { for (int i = 0; i < 400000 && (state.sat.bPwmFlameRequested || state.sat.eControlMode != SAT_MODE_PWM); i++) loopOnce(); g_wxOff = true; state.sat.weather.iLastUpdateMs = 1; }\n')
    return d.replace(old, cmds + old)


_exe = {}


def exe():
    if "x" not in _exe:
        P.driver = driver
        try:
            _exe["x"] = P.build("handback")
        finally:
            P.driver = _BASE_DRIVER
    return _exe["x"]


def exe_variant(name, edits):
    """The same driver, the real SATcontrol.ino with (old, new) edits, each old exactly once: used for mutants."""
    key = "v:" + name
    if key not in _exe:
        P.driver = driver
        try:
            _exe[key] = P.build(name, edits)
        finally:
            P.driver = _BASE_DRIVER
    return _exe[key]


def handback_at(r, a=0):
    """Time of the hand-back: the first CS=0 after a."""
    t = [t for t, x in r.tx(a, 10 ** 12, "CS=") if x == "CS=0"]
    return t[0] if t else None


class OutsideHandBackFromPwm(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def run_script(self, script, env=ENV):
        return L.Run(self.exe, script, env=env)

    def test_on_phase_pauses_and_resumes_in_pwm_after_the_off_time(self):
        r = self.run_script(["outside 12", "run 3700000", "expireon", "runfor 30000", "mark back", "wxon", "runfor 1500000", "saves"])
        back = r.mark("back")
        hb = handback_at(r)
        self.assertIsNotNone(hb, "setup: no hand-back\n" + r.dump(back - 40000, back + 5000, 40))
        # the hand-back commands, once
        sec = [x for t, x in r.tx(hb, hb + 1000)]
        self.assertEqual(sec[:3], ["CS=0", "CH=1", "MM=T"], sec)
        # the mode stays PWM: no MODE event after the restore
        self.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed during the hand-back:\n" + r.dump(hb - 2000, back + 400000, 50))
        # nothing of SAT's own while handed back
        self.assertFalse(r.tx(hb + 1000, back, "CS=") or r.tx(hb + 1000, back, "MM=") or r.tx(hb + 1000, back, "CH="),
                         "SAT sent while handed back: " + repr(r.tx(hb + 1000, back)))
        # the ON phase became OFF at the hand-back (anchor), the next ON only after the off time since the anchor
        ph = P.phases(r)
        anchor = [t for t, x in ph if x == "OFF" and t >= hb - 100][0]
        ons = [t for t, x in ph if x == "ON" and t > anchor]
        self.assertTrue(ons, "PWM never resumed: %r\n%s" % (ph[-6:], r.dump(back, back + 400000, 40)))
        off_time = P.offt_at(r, ons[0])
        self.assertGreaterEqual(ons[0] - anchor, off_time - 100, "ON came before the off time since the anchor (%d ms < %d)" % (ons[0] - anchor, off_time))
        # the saved flag was off during the hand-back
        sv = P.saves(r)
        self.assertEqual(sv[-2][0], 0, "flag not saved off during the hand-back: %r" % sv)

    def test_off_phase_keeps_its_anchor(self):
        r = self.run_script(["outside 12", "run 3700000", "expireoff", "runfor 30000", "mark back", "wxon", "runfor 1500000"])
        hb = handback_at(r)
        self.assertIsNotNone(hb)
        self.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed during the hand-back")
        ph = P.phases(r)
        last_off = [t for t, x in ph if x == "OFF" and t < hb][-1]
        ons = [t for t, x in ph if x == "ON" and t > hb]
        self.assertTrue(ons, "PWM never resumed")
        self.assertGreaterEqual(ons[0] - last_off, P.offt_at(r, ons[0]) - 100, "the off wait since the kept anchor was skipped")

    def test_continuous_before_stays_continuous_after(self):
        r = self.run_script(["outside 12", "run 3700000", "forcecont", "wxexpire", "runfor 30000", "wxon", "runfor 60000"], env={})
        hb = handback_at(r)
        self.assertIsNotNone(hb)
        after = [m for t, m in P.modes(r) if t >= hb - 1000]
        self.assertEqual(after[:2], [0, 1], "continuous before the hand-back resumes in continuous (a later 2 would be the overshoot auto-switch): %r" % P.modes(r))
        self.assertTrue(r.tx(hb + 1000, 10 ** 12, "CS="), "SAT did not resume")

    def test_restart_during_the_hand_back_comes_back_in_continuous(self):
        r = self.run_script(["outside 12", "run 3700000", "expireon", "runfor 30000", "saves"])
        flag = P.saves(r)[-1][0]
        self.assertEqual(flag, 0, "the saved flag during the hand-back must be off (entry 628): %r" % P.saves(r))


# a flame the thermostat lit during the hand-back, still burning when the outside temperature is back, before the off time since the anchor is over
SC_FLAME = ["outside 12", "run 3700000", "expireon", "runfor 30000", "burn", "snap flame_at_resume", "mark back", "wxon", "runfor 30000"]
# an OpenTherm link loss while PWM runs: the hand-back of satDisable() without keepPwm, then the link is back
SC_OT_LOSS = ["outside 12", "run 3700000", "untilon", "link 0", "runfor 120000", "link 1", "runfor 120000"]
OT_LOSS_KEEPS_PWM = ("    satDisable(persistPid);                // the one hand-back: CS=0, CH=1, MM=T, cache reset\n",
                     "    satDisable(persistPid, true);                // the one hand-back: CS=0, CH=1, MM=T, cache reset\n")


def check_flame_option_a(tc, r):
    """ADR-338 point 5, option A (entry 638): the paused cycle decides. The OFF phase still applies at the resume: CS=10 (no relight) and CH=0,
    no ON-phase setpoint until the off time since the anchor is over."""
    back = r.mark("back")
    hb = handback_at(r)
    tc.assertIsNotNone(hb, "setup: no hand-back\n" + r.dump(back - 40000, back + 5000, 40))
    snap, _ = r.snap("flame_at_resume")
    tc.assertEqual(snap["flame"], "1", "setup: the thermostat's flame is not burning when the outside temperature comes back: %r" % snap)
    cs = [x for t, x in r.tx(back, back + 30000, "CS=")]
    tc.assertTrue(cs, "SAT sent no CS= after the outside temperature came back\n" + r.dump(back - 2000, back + 30000, 40))
    tc.assertEqual(float(cs[0][3:]), 10.0, "the flame the thermostat lit did not leave the OFF phase in charge: %r" % cs[:5])
    tc.assertFalse([x for x in cs if float(x[3:]) > 10.05], "an ON-phase setpoint went out within the off time: %r" % cs)
    ch = [x for t, x in r.tx(back, back + 30000, "CH=")]
    tc.assertEqual(ch[:1], ["CH=0"], "the resume in the OFF phase did not send CH=0: %r" % ch)
    offs = [t for t, x in P.phases(r) if x == "OFF" and t >= hb - 100]
    tc.assertTrue(offs, "the hand-back did not pause PWM: no OFF phase at the hand-back")
    anchor = offs[0]
    off_time = int([x for t, x in r.kind("OFFT") if t >= anchor][0])
    tc.assertGreater(off_time, back + 30000 - anchor, "the off time (%d ms) was over inside the window: the scenario proves nothing" % off_time)
    tc.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed")


def check_ot_loss_ends_pwm(tc, r):
    """ADR-338 Must Not: the OpenTherm-loss hand-back is not changed. The mode goes OFF at the hand-back, the resume starts in continuous."""
    hb = handback_at(r)
    tc.assertIsNotNone(hb, "setup: no hand-back\n" + r.dump(0, 10 ** 12, 40))
    after = [m for t, m in P.modes(r) if t >= hb - 1000]
    tc.assertEqual(after[:2], [0, 1], "OpenTherm loss from PWM must end PWM (mode OFF) and resume in continuous: %r" % P.modes(r)[-6:])


class SubCasesAndUnchangedHandBacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_flame_lit_during_the_hand_back_follows_option_a(self):
        check_flame_option_a(self, L.Run(self.exe, SC_FLAME, env=ENV))

    def test_ot_loss_hand_back_from_pwm_is_unchanged(self):
        check_ot_loss_ends_pwm(self, L.Run(self.exe, SC_OT_LOSS, env=ENV))

    def test_mutant_ot_loss_with_keep_pwm_is_caught(self):
        r = L.Run(exe_variant("ot_keeps_pwm", [OT_LOSS_KEEPS_PWM]), SC_OT_LOSS, env=ENV)
        with self.assertRaises(AssertionError):
            check_ot_loss_ends_pwm(self, r)


if __name__ == "__main__":
    unittest.main(verbosity=1)
