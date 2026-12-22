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
resume does not move the paused cycle: CS=10 and CH=0 at the resume).
TASK-3426 (ADR-371 Accepted; register entry 657): the OpenTherm-loss hand-back follows the same rule since then; class OtLossFromPwm. The mutant
there takes the keepPwm argument out again, which is the code of before.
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
        '    else if (!strcmp(cmd, "switchoff")) { settings.sat.bEnabled = false; satDisable(); }\n'   # what updateSetting() does for a user switch-off
        '    else if (!strcmp(cmd, "switchon")) settings.sat.bEnabled = true;\n'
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
# an OpenTherm link loss that starts in a PWM ON phase; the link is back long before the off time since the hand-back is over
SC_OT_LOSS = ["outside 12", "run 3700000", "untilon", "mark lost", "link 0", "runfor 60000", "mark back", "link 1", "runfor 1500000", "saves"]
# the outside temperature goes missing first, then the link is lost as well; the link is back first, then the outside temperature
SC_OUT_THEN_LOSS = ["outside 12", "run 3700000", "mark lost", "expireon", "runfor 20000", "link 0", "runfor 60000", "mark linkback", "link 1", "runfor 20000",
                    "mark back", "wxon", "runfor 1500000", "saves"]
# the link is lost and the flow temperature frames stop; the link is back first, the flow is missing for another 90 s
SC_LOSS_THEN_FLOW = ["outside 12", "run 3700000", "untilon", "mark lost", "mute25 1", "link 0", "runfor 60000", "mark linkback", "link 1", "runfor 90000",
                     "mark back", "mute25 0", "runfor 1500000", "saves"]
OT_LOSS_OLD = ("satDisable(persistPid, true);          // the one hand-back of a loss", "satDisable(persistPid);          // the one hand-back of a loss")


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


def check_ot_loss_pauses_pwm(tc, r):
    """ADR-371: the mode stays PWM through the loss, the ON phase becomes OFF at the hand-back, the next ON follows after the off time since then."""
    back = r.mark("back")
    hb = handback_at(r, r.mark("lost"))
    tc.assertIsNotNone(hb, "setup: no hand-back\n" + r.dump(0, 10 ** 12, 40))
    tc.assertEqual([x for _, x in r.tx(hb, hb + 1000)][:3], ["CS=0", "CH=1", "MM=T"], "the hand-back commands")
    tc.assertEqual([m for m in P.modes(r) if 20 < m[0] <= back + 1000], [], "the mode changed through the loss: %r" % P.modes(r)[-6:])
    ph = P.phases(r)
    offs = [t for t, x in ph if x == "OFF" and t >= hb - 100]
    tc.assertTrue(offs and offs[0] <= hb + 100, "the ON phase did not become OFF at the hand-back (%d): %r" % (hb, ph[-6:]))
    ons = [t for t, x in ph if x == "ON" and t > offs[0]]
    tc.assertTrue(ons, "PWM never resumed: %r\n%s" % (ph[-6:], r.dump(back, back + 400000, 40)))
    off_time = P.offt_at(r, ons[0])
    tc.assertGreater(off_time, back - offs[0], "setup: the off time was over before the resume, the wait is not tested")
    tc.assertGreaterEqual(ons[0] - offs[0], off_time - 100, "ON came before the off time since the hand-back")
    tc.assertEqual([m for m in P.modes(r) if 20 < m[0] <= ons[0]], [], "the mode changed before the next ON phase")
    during = [v for v, t in P.saves(r) if t <= back][-1]
    tc.assertEqual(during, 0, "the saved flag during the loss must be off (entry 628): %r" % P.saves(r))


class SubCasesAndUnchangedHandBacks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_flame_lit_during_the_hand_back_follows_option_a(self):
        check_flame_option_a(self, L.Run(self.exe, SC_FLAME, env=ENV))


class OtLossFromPwm(unittest.TestCase):
    """TASK-3426 (ADR-371, entry 657): an OpenTherm-loss hand-back pauses PWM like the other two."""
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_pwm_is_paused_and_resumes_after_the_off_time(self):
        r = L.Run(self.exe, SC_OT_LOSS, env=ENV)
        check_ot_loss_pauses_pwm(self, r)
        hb, back = handback_at(r, r.mark("lost")), r.mark("back")
        self.assertEqual([x for _, x in r.tx(hb + 1000, back) if x[:3] in ("CS=", "CH=", "MM=")], [], "SAT sent while the link was lost")

    def test_restart_during_the_loss_comes_back_in_continuous(self):
        r = L.Run(self.exe, ["outside 12", "run 3700000", "untilon", "link 0", "runfor 60000", "saves"], env=ENV)
        flag = P.saves(r)[-1][0]
        self.assertEqual(flag, 0, "the saved flag during the loss must be off (entries 628 and 657): %r" % P.saves(r))
        r2 = L.Run(self.exe, ["run 70000"], env={} if flag == 0 else ENV)
        self.assertEqual(P.modes(r2)[:1], [(10, 1)], "a restart during the loss must come back in continuous")

    def test_outside_missing_then_link_lost_keeps_the_pause(self):
        check_ot_loss_pauses_pwm(self, L.Run(self.exe, SC_OUT_THEN_LOSS, env=ENV))

    def test_link_back_with_the_flow_still_missing_keeps_the_pause(self):
        r = L.Run(self.exe, SC_LOSS_THEN_FLOW, env=ENV)
        check_ot_loss_pauses_pwm(self, r)
        self.assertEqual(len([x for t, x in r.tx(r.mark("linkback"), r.mark("back"), "CS=") if x == "CS=0"]), 1, "one second hand-back, for the flow")

    def test_continuous_before_the_loss_is_continuous_after(self):
        r = L.Run(self.exe, ["outside 12", "run 3700000", "forcecont", "mark lost", "link 0", "runfor 60000", "link 1", "runfor 30000"], env={})
        after = [m for t, m in P.modes(r) if t > r.mark("lost") + 1000]
        self.assertEqual(after[:2], [0, 1], "continuous, handed back, continuous: %r" % P.modes(r))

    def test_switched_off_during_the_loss_ends_pwm(self):
        r = L.Run(self.exe, ["outside 12", "run 3700000", "untilon", "mark lost", "link 0", "runfor 40000", "switchoff", "runfor 10000", "switchon", "link 1",
                             "runfor 40000"], env=ENV)
        after = [m for t, m in P.modes(r) if t > r.mark("lost")]
        self.assertEqual(after[:2], [0, 1], "a user switch-off ends PWM, the next start is continuous: %r" % P.modes(r))

    def test_mutant_without_keep_pwm_is_caught(self):
        r = L.Run(exe_variant("ot_ends_pwm", [OT_LOSS_OLD]), SC_OT_LOSS, env=ENV)
        with self.assertRaises(AssertionError) as cm:
            check_ot_loss_pauses_pwm(self, r)
        print("    red because: " + str(cm.exception).splitlines()[0][:170])


def underheat_driver():
    """driver() plus: `chbit` keeps the CH-enable bit of MsgID 0 set (the shared harness never sets it, so every cycle there is of unknown kind
    and UNCERTAIN), `weak` makes the boiler model 1 kW with water at 33 C, `cls` prints the verdict of the last cycle."""
    d = driver()
    old = "  OTcurrentSystemState.SlaveStatus = (bo.flame"
    assert d.count(old) == 1
    d = d.replace(old, "  if (g_chbit) OTcurrentSystemState.Statusflags |= 0x0100;\n" + old)
    old = "static bool g_dhw = false;"
    assert d.count(old) == 1
    d = d.replace(old, old + "\nstatic bool g_chbit = false;")
    old = "    else return 2;"
    cmds = ('    else if (!strcmp(cmd, "chbit")) g_chbit = true;\n'
            '    else if (!strcmp(cmd, "weak")) { bo.qMax = 1.0f; bo.flow = 33.0f; }\n'
            '    else if (!strcmp(cmd, "cls")) ev("CLS", "%d %d", (int)state.sat.eLastCycleClass, (int)SAT_CYCLE_UNDERHEAT_PWM);\n')
    return d.replace(old, cmds + old)


class UnderheatVerdictEndsThePause(unittest.TestCase):
    """ADR-371, Consequences: the burn that ran at the loss is closed at the first pass after the resume; an UNDERHEAT_PWM verdict then switches to
    continuous. The same as after the outside-temperature hand-back (ADR-338)."""

    def check(self, lose, back):
        P.driver = underheat_driver
        try:
            e = P.build("underheat")
        finally:
            P.driver = _BASE_DRIVER
        r = L.Run(e, ["outside -5", "chbit", "run 3500000", "untilon", "weak", "runfor 240000", "cls", "mark lost", lose, "runfor 60000", "mark back", back,
                      "runfor 1000", "cls", "mark end"], env=ENV)
        lost, bk, end = r.mark("lost"), r.mark("back"), r.mark("end")
        before, after = [x.split() for _, x in r.kind("CLS")]
        self.assertNotEqual(before[0], before[1], "setup: the verdict was there before the loss")
        self.assertEqual([m for t, m in P.modes(r) if lost - 240000 <= t < bk], [], "the mode changed before the source was back: %r" % P.modes(r))
        self.assertEqual(after[0], after[1], "setup: the burn did not end as UNDERHEAT_PWM: %r" % after)
        self.assertEqual([m for t, m in P.modes(r) if bk <= t <= end], [1], "the verdict did not switch PWM to continuous: %r" % P.modes(r))

    def test_after_an_opentherm_loss(self):
        self.check("link 0", "link 1")

    def test_after_an_outside_temperature_hand_back(self):
        self.check("wxexpire", "wxon")


if __name__ == "__main__":
    unittest.main(verbosity=1)
