#!/usr/bin/env python3
"""TASK-3036 (ADR-333, ADR-338 Proposed; register entries 471, 472, 622 to 624, 626, 628): the flow hand-back and what SAT does after it.

Two deviations of the first lane code are closed here, each proven on the REAL control loop:

(a) Entry 623 (boiler fault wins): while the MsgID 0 fault bit is set and the flow temperature is stale, SAT does NOT hand the boiler back
    (no CS=0, CH=1, MM=T); the fault stop runs (CS=10 and CH=0 on the wire). The hand-back follows once the bit is clear and the flow is
    still stale. The restart-harness test in test_sat_flow_missing_handback_3036.py only proves "no hand-back and the flag stays off"; this
    one proves the commands that reach the boiler.
(b) Entries 622, 624, 626, 628 (resume in the mode SAT had): the flow hand-back from PWM pauses PWM like a full heating-off (ADR-323, ADR-338):
    an ON phase becomes OFF with its anchor at the hand-back, an OFF phase keeps its anchor, the mode stays PWM, the saved flag goes off (a
    restart during the hand-back comes back in continuous), and when the flow is fresh again the first tick with heating ends the pause and the
    normal schedule decides (off time since the anchor). From continuous the resume stays the normal start.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub
clock, a water model for the boiler), built by the helpers of tests/test_sat_pwm_pause_3255.py. Added here by text patch, never in src/:
the driver commands `fault` (MsgID 0 fault bit on or off), `muteon` / `muteoff` (run until a PWM ON / OFF phase is on, then stop the flow
temperature frames), `forcecont`, `runfor`.
RED PROOF: the two mutants at the bottom compile the same source with the fix of one deviation taken out (one line each) and must fail the
same check; that is the old code of this lane, line for line.
OQ6 (a flame the thermostat lit during the hand-back, ADR-338 open question 6, option A): pinned by test_flame_lit_during_hand_back_follows_option_a
and by satFlowResumeWithFlame(), which narrates it (Q-HANDBACK5 answered A, entry 638).
NOT COVERED: the real flash file, a real boiler, the bench narration, a fault that starts DURING a hand-back (TASK-3386, tests/test_sat_fault_after_handback_3386.py),
the outside-temperature hand-back (tests/test_sat_pwm_handback_3312.py).
Run: python tests/test_sat_flow_resume_3036.py
"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

ENV = P.ENV
FW = B.FW

_BASE_DRIVER = P.driver


def driver():
    d = _BASE_DRIVER()
    # the fault bit of the boiler status (MsgID 0 slave status bit 0), OR'd into the status frame on top of flame, CH and DHW
    old = "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_dhw ? 0x04 : 0);\n"
    assert d.count(old) == 1
    d = d.replace(old, "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_dhw ? 0x04 : 0) | (g_fault ? 0x01 : 0);\n")
    d = d.replace("static bool g_dhw = false;", "static bool g_dhw = false;\nstatic bool g_fault = false;", 1)
    old = "    else return 2;"
    assert d.count(old) == 1
    cmds = (
        '    else if (!strcmp(cmd, "fault")) g_fault = atoi(a) != 0;\n'
        '    else if (!strcmp(cmd, "forcecont")) satSetControlMode(SAT_MODE_CONTINUOUS);\n'
        '    else if (!strcmp(cmd, "runfor")) run((uint32_t)(g_ms - g_t0) + (uint32_t)atoi(a));\n'
        '    else if (!strcmp(cmd, "muteon"))  { for (int i = 0; i < 400000 && !state.sat.bPwmFlameRequested; i++) loopOnce(); g_mute25 = true; ev("MUTE", "on-phase"); }\n'
        '    else if (!strcmp(cmd, "muteoff")) { for (int i = 0; i < 400000 && (state.sat.bPwmFlameRequested || state.sat.eControlMode != SAT_MODE_PWM); i++) loopOnce(); g_mute25 = true; ev("MUTE", "off-phase"); }\n')
    return d.replace(old, cmds + old)


_exe = {}

# one line of the fix taken out: the old code of this lane
# The anchor is the comment of the flow call: since TASK-3312 the outside-temperature gate has its own satDisable(persistPid, true), so the bare call text occurs twice.
NO_KEEP = ("satDisable(persistPid, true);      // the one hand-back: CS=0, CH=1, MM=T, cache reset; PWM is paused, not ended (ADR-338",
           "satDisable(persistPid);      // the one hand-back: CS=0, CH=1, MM=T, cache reset; PWM is paused, not ended (ADR-338")   # (b) the flow hand-back ends PWM again
NO_FAULT = ("the branch below).\n        if (OTcurrentSystemState.SlaveStatus & 0x01) return false;\n", "the branch below).\n")   # (a) the fault pass-through of the flow gate


def exe(name="base", edits=()):
    if name not in _exe:
        P.driver = driver
        try:
            _exe[name] = P.build("flow3036_" + name, edits)
        finally:
            P.driver = _BASE_DRIVER
    return _exe[name]


def hand_back_at(r, a=0):
    """Time of the hand-back: the first CS=0 after a (the wire text is CS=0.0 or CS=0)."""
    t = [t for t, x in r.tx(a, 10 ** 12, "CS=") if float(x[3:]) == 0.0]
    return t[0] if t else None


# ---- (b) scenarios --------------------------------------------------------------------------------------------------------------------
SC_ON = ["outside 12", "run 100000", "muteon", "runfor 90000", "mark back", "mute25 0", "runfor 1500000", "saves"]
SC_OFF = ["outside 12", "run 100000", "muteoff", "runfor 90000", "mark back", "mute25 0", "runfor 1500000"]
SC_CONT = ["outside 12", "run 100000", "forcecont", "mute25 1", "runfor 90000", "mark back", "mute25 0", "runfor 60000"]
SC_FLAME = ["outside 12", "run 100000", "muteon", "runfor 70000", "burn", "snap flame_at_resume", "mark back", "mute25 0", "runfor 30000"]
# the flame goes OUT during the hand-back (the thermostat or the boiler ends it), then the flow is back: the cycle tracker sees that edge only
# at the first pass after the resume (the gate returns before the flame-edge code during the hand-back)
SC_FLAME_OFF = ["outside 12", "run 100000", "muteon", "runfor 70000", "cool 30", "mark back", "mute25 0", "runfor 600000"]


def check_on_phase_pauses_and_resumes_in_pwm(tc, r):
    back = r.mark("back")
    hb = hand_back_at(r)
    tc.assertIsNotNone(hb, "setup: no hand-back\n" + r.dump(back - 100000, back + 5000, 40))
    sec = [x for t, x in r.tx(hb, hb + 1000)]
    tc.assertEqual([float(sec[0][3:])] + sec[1:3], [0.0, "CH=1", "MM=T"], sec)         # the hand-back commands, once
    tc.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed during the hand-back (PWM must be paused, not ended):\n" + r.dump(hb - 2000, back + 400000, 50))
    tc.assertFalse(r.tx(hb + 1000, back, "CS=") or r.tx(hb + 1000, back, "MM=") or r.tx(hb + 1000, back, "CH="),
                   "SAT sent while handed back: " + repr(r.tx(hb + 1000, back)))
    ph = P.phases(r)
    anchor = [t for t, x in ph if x == "OFF" and t >= hb - 100][0]                   # the ON phase became OFF at the hand-back
    ons = [t for t, x in ph if x == "ON" and t > anchor]
    tc.assertTrue(ons, "PWM never resumed: %r\n%s" % (ph[-6:], r.dump(back, back + 400000, 40)))
    off_time = P.offt_at(r, ons[0])
    tc.assertGreaterEqual(ons[0] - anchor, off_time - 100, "ON came before the off time since the anchor (%d ms < %d)" % (ons[0] - anchor, off_time))
    tc.assertTrue(r.tx(back, ons[0], "CS="), "SAT sent no CS= after the flow came back")   # SAT resumed (the OFF phase holds CS=10)
    sv = P.saves(r)
    tc.assertEqual(sv[-2][0], 0, "flag not saved off during the hand-back: %r" % sv)    # a restart during the hand-back comes back in continuous (entry 628)


def check_off_phase_keeps_its_anchor(tc, r):
    hb = hand_back_at(r)
    tc.assertIsNotNone(hb)
    tc.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed during the hand-back")
    ph = P.phases(r)
    last_off = [t for t, x in ph if x == "OFF" and t < hb][-1]
    ons = [t for t, x in ph if x == "ON" and t > hb]
    tc.assertTrue(ons, "PWM never resumed")
    tc.assertGreaterEqual(ons[0] - last_off, P.offt_at(r, ons[0]) - 100, "the off wait since the kept anchor was skipped")


def check_continuous_stays_continuous(tc, r):
    hb = hand_back_at(r)
    tc.assertIsNotNone(hb)
    after = [m for t, m in P.modes(r) if t >= hb - 1000]
    tc.assertEqual(after[:2], [0, 1], "continuous before the hand-back resumes in continuous: %r" % P.modes(r))
    tc.assertTrue(r.tx(hb + 1000, 10 ** 12, "CS="), "SAT did not resume")


def check_flag_off_during_hand_back(tc, r):
    tc.assertEqual(P.saves(r)[-1][0], 0, "the saved flag during the hand-back must be off (entry 628): %r" % P.saves(r))


def check_flame_option_a(tc, r):
    """ADR-338 OQ6, option A: the thermostat's flame does not move the paused cycle. The OFF phase still applies (CS=10, no ON phase) until
    the off time since the anchor is over."""
    back = r.mark("back")
    hb = hand_back_at(r)
    tc.assertIsNotNone(hb, "setup: no hand-back")
    snap, _ = r.snap("flame_at_resume")
    tc.assertEqual(snap["flame"], "1", "setup: the thermostat's flame is not burning when the flow comes back: %r" % snap)
    ph = P.phases(r)
    anchor = [t for t, x in ph if x == "OFF" and t >= hb - 100][0]
    ons = [t for t, x in ph if x == "ON" and t > anchor]
    off_time = P.offt_at(r, ons[0]) if ons else None
    # the scenario must be meaningful: the off time was not over when the flow came back
    cs = [x for t, x in r.tx(back, back + 30000, "CS=")]
    tc.assertTrue(cs, "SAT sent no CS= after the flow came back\n" + r.dump(back - 2000, back + 30000, 40))
    tc.assertEqual(float(cs[0][3:]), 10.0, "the flame the thermostat lit did not leave the OFF phase in charge: %r" % cs[:5])
    tc.assertFalse([x for x in cs if float(x[3:]) > 10.05], "an ON-phase setpoint went out within the off time: %r" % cs)
    ch = [x for t, x in r.tx(back, back + 30000, "CH=")]       # ADR-338 Verification: the resume in the OFF phase asks CS 10 and CH 0
    tc.assertEqual(ch[:1], ["CH=0"], "the resume in the OFF phase did not send CH=0: %r" % ch)
    if off_time is not None:
        tc.assertGreater(off_time, back + 30000 - anchor, "the off time (%d ms) was over inside the window: the scenario proves nothing" % off_time)
    tc.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed")


def check_flame_off_during_hand_back_keeps_the_pause(tc, r):
    """ADR-338 Consequences (the ADR-323 verdict risk): in this scenario the flame-off edge after the hand-back does not end the pause: the mode
    stays PWM and the schedule continues after the off time since the anchor. Scenario-specific: one flame length, one load."""
    back = r.mark("back")
    hb = hand_back_at(r)
    tc.assertIsNotNone(hb, "setup: no hand-back")
    tc.assertEqual([m for m in P.modes(r) if m[0] > 20], [], "the mode changed: a verdict ended the pause\n" + r.dump(back - 2000, back + 300000, 40))
    ph = P.phases(r)
    anchor = [t for t, x in ph if x == "OFF" and t >= hb - 100][0]
    ons = [t for t, x in ph if x == "ON" and t > anchor]
    tc.assertTrue(ons, "PWM never resumed after the flame went out during the hand-back")
    tc.assertGreaterEqual(ons[0] - anchor, P.offt_at(r, ons[0]) - 100, "ON came before the off time since the anchor")


# ---- (a) scenario ---------------------------------------------------------------------------------------------------------------------
# the fault bit comes on at the same moment the flow goes stale and stays 120 s; then it clears while the flow is still stale
SC_FAULT = ["outside 12", "run 100000", "muteon", "fault 1", "mark fault_on", "runfor 120000", "mark fault_off", "fault 0", "runfor 40000", "mark end"]


def check_fault_wins(tc, r):
    on, off, end = r.mark("fault_on"), r.mark("fault_off"), r.mark("end")
    during = [x for t, x in r.tx(on, off)]
    tc.assertFalse([x for x in during if x in ("CH=1", "MM=T") or (x.startswith("CS=") and float(x[3:]) == 0.0)],
                   "a flow hand-back (or a CH=1) went out while the fault bit was set: %r\n%s" % (during, r.dump(on, off + 2000, 40)))
    tc.assertIn(10.0, [float(x[3:]) for x in during if x.startswith("CS=")], "no CS=10 of the fault stop while the bit was set: %r" % during)
    tc.assertIn("CH=0", during, "no CH=0 of the fault stop while the bit was set: %r" % during)
    hb = hand_back_at(r, off)
    tc.assertIsNotNone(hb, "no hand-back after the fault cleared with the flow still stale\n" + r.dump(off - 2000, end, 40))
    sec = [x for t, x in r.tx(hb, hb + 1000)]
    tc.assertEqual([float(sec[0][3:])] + sec[1:3], [0.0, "CH=1", "MM=T"], sec)
    tc.assertEqual(len([1 for t, x in r.tx(off, end, "CS=") if float(x[3:]) == 0.0]), 1, "more than one hand-back after the fault cleared")
    tc.assertFalse(r.tx(hb + 1000, end, "CS=") or r.tx(hb + 1000, end, "MM="), "SAT sent while handed back: " + repr(r.tx(hb + 1000, end)))


class FlowHandBackResume(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def run_script(self, script, env=ENV):
        return L.Run(self.exe, script, env=env)

    def test_on_phase_pauses_and_resumes_in_pwm_after_the_off_time(self):
        check_on_phase_pauses_and_resumes_in_pwm(self, self.run_script(SC_ON))

    def test_off_phase_keeps_its_anchor(self):
        check_off_phase_keeps_its_anchor(self, self.run_script(SC_OFF))

    def test_continuous_before_stays_continuous_after(self):
        check_continuous_stays_continuous(self, self.run_script(SC_CONT, env={}))

    def test_restart_during_the_hand_back_comes_back_in_continuous(self):
        check_flag_off_during_hand_back(self, self.run_script(["outside 12", "run 100000", "muteon", "runfor 90000", "saves"]))

    def test_flame_lit_during_hand_back_follows_option_a(self):
        check_flame_option_a(self, self.run_script(SC_FLAME))

    def test_flame_off_during_hand_back_keeps_the_pause(self):
        check_flame_off_during_hand_back_keeps_the_pause(self, self.run_script(SC_FLAME_OFF))


class FaultWinsOverFlowHandBack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = exe()

    def test_fault_stop_runs_and_hand_back_follows_when_the_bit_clears(self):
        check_fault_wins(self, L.Run(self.exe, SC_FAULT, env=ENV))


class SourceShape(unittest.TestCase):
    """The shape of the mechanism, so the one-place rules hold: only the hand-back sites keep PWM; the OQ6 sub-case has one function."""

    @classmethod
    def setUpClass(cls):
        cls.src = B.rd(FW / "SATcontrol.ino")

    def test_only_the_hand_back_sites_pass_keep_pwm(self):
        """Entry 626 and ADR-333 (covers both hand-backs): satDisable(..., true) is called by the flow gate and, once TASK-3312 lands, the outside-
        temperature gate, and by nothing else. Each caller is followed within 600 characters by the setter of its own hand-back flag; the flow caller
        sits after the flow-gate header; no gate has two callers. Green on this lane (one caller) and after the mechanism commit of TASK-3312 (two)."""
        flow_set, out_set = "state.sat.bFlowTempMissing = true;", "state.sat.bOutsideTempMissing = true;"
        keep = [m.start() for m in re.finditer(r"satDisable\([^)]*,\s*true\)", self.src)]
        self.assertIn(len(keep), (1, 2), "satDisable(..., true) callers: %d" % len(keep))
        kinds = []
        for k in keep:
            tail = self.src[k:k + 600]
            found = sorted((tail.index(x), x) for x in (flow_set, out_set) if x in tail)
            self.assertTrue(found, "the keepPwm call at offset %d is not followed by a hand-back flag setter: not a hand-back site" % k)
            kinds.append(found[0][1])
        self.assertEqual(len(set(kinds)), len(kinds), "two keepPwm callers belong to the same gate: %r" % kinds)
        self.assertIn(flow_set, kinds, "the flow gate does not keep PWM")
        gate = self.src.index("// Flow temperature gate (ADR-333")
        self.assertGreater(keep[kinds.index(flow_set)], gate, "the flow keepPwm call is not inside the flow gate")

    def test_flame_sub_case_is_one_function_called_at_the_flow_resume(self):
        self.assertEqual(self.src.count("satFlowResumeWithFlame();"), 1)
        resume = self.src[self.src.index("if (state.sat.bFlowTempMissing) {"):]
        self.assertIn("satFlowResumeWithFlame();", resume[:900])


class OldCodeGoesRed(unittest.TestCase):
    """The same checks on the code with the fix of one deviation taken out: they must fail (a green run on the fix alone proves nothing)."""

    def test_without_keep_pwm_the_flow_hand_back_ends_pwm(self):
        x = exe("nokeep", [NO_KEEP])
        with self.assertRaises(AssertionError):
            check_on_phase_pauses_and_resumes_in_pwm(self, L.Run(x, SC_ON, env=ENV))
        with self.assertRaises(AssertionError):
            check_off_phase_keeps_its_anchor(self, L.Run(x, SC_OFF, env=ENV))

    def test_without_the_fault_pass_through_the_hand_back_beats_the_fault_stop(self):
        r = L.Run(exe("nofault", [NO_FAULT]), SC_FAULT, env=ENV)
        with self.assertRaises(AssertionError):
            check_fault_wins(self, r)


if __name__ == "__main__":
    unittest.main(verbosity=1)
