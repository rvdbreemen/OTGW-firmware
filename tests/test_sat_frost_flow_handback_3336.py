#!/usr/bin/env python3
"""TASK-3336 (ADR-334, register entries 608 and 609): the frost guard also acts during the flow hand-back of TASK-3036 (AC2, case 2), and the
time order of the guard while no boiler has answered since boot is pinned as a documented limit (AC10).

AC2 case 2: with SAT enabled, no thermostat on the bus and the room at 5.9 C or lower, a flow-temperature hand-back (state.sat.bFlowTempMissing,
ADR-333) opens the guard exactly like the outside-temperature hand-back does: CS=30.0 and CH=1 go to the boiler. The pure owner function is
tested in tests/test_sat_frost_guard.py; this file proves the GLUE on the real code (satFrostGuardService() feeds that function with both hand-back
flags): the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock, a water
model for the boiler), built by the helpers of tests/test_sat_pwm_pause_3255.py. Added here by text patch, never in src/: the driver commands
`noweather` (the outside temperature stays missing) and `extroom` (an external room temperature, the guard's room source), plus the commands of
tests/test_sat_flow_resume_3036.py (`mute25`, `runfor`, `fault`).
RED PROOF: the class OldCodeGoesRed compiles the same source with the glue as it was before this change (only the outside flag reaches the owner
function) and must fail case 2.

AC10 (time order, documented limit, not a bug): while no boiler has answered since boot, SAT counts as the owner of the setpoint and the guard stays
off. There is no timer; the limit ends at the first boiler reply. What the assertions pin: with an outside temperature SAT controls (the first CS= is
above 30.0 and the guard is not active at the next state read), with the outside temperature missing the guard enters within 6 s of the reply, inside
the first 5 s evaluation (SAT_FROST_EVAL_MS); the exact offset within that window is not pinned. The OpenTherm-loss hand-back (about 30 s after boot without a reply) is not part
of the owner input on purpose (ADR-334 open question 5: without a link a CS=30 cannot reach the boiler). The harness models the PIC board; OT-Direct
and a BLE room source are NOT covered here.
NOT COVERED: the real flash file, a real boiler, the bench narration, OT-Direct.
Run: python tests/test_sat_frost_flow_handback_3336.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_flow_resume_3036 as T  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

ENV = T.ENV
_BASE_DRIVER = T.driver
_exe = {}

GLUE_NEW = "satFrostOwnerInput(satOn, state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing || state.sat.bConfirmHandedBack || state.sat.bSafetyTripped)"
GLUE_OLD = "satFrostOwnerInput(satOn, state.sat.bOutsideTempMissing || state.sat.bSafetyTripped)"
OLD_GLUE = (GLUE_NEW, GLUE_OLD)     # the glue before this change: only the outside flag reaches the owner function


def driver():
    d = _BASE_DRIVER()
    old = "static bool g_fault = false;"
    assert d.count(old) == 1
    d = d.replace(old, old + "\nstatic bool g_noWeather = false;\nstatic float g_extRoom = NAN;")
    old = "  g_sent[0] = 0;\n  handleCommandQueue();\n"
    assert d.count(old) == 1
    d = d.replace(old, "  if (!isnan(g_extRoom)) { char b[16]; snprintf(b, sizeof b, \"%.2f\", g_extRoom); satHandleExternalTemp(b); }   // a sensor that repeats its value\n" + old)
    old = "static void weather() {"
    assert d.count(old) == 1
    d = d.replace(old, old + "\n  if (g_noWeather) { state.sat.weather.bValid = false; return; }")
    old = "    else return 2;"
    assert d.count(old) == 1
    cmds = (
        '    else if (!strcmp(cmd, "noweather")) g_noWeather = atoi(a) != 0;\n'
        '    else if (!strcmp(cmd, "extroom")) { settings.sat.bUseExternalTemp = true; g_extRoom = (float)v; }\n'
        '    else if (!strcmp(cmd, "froststate")) ev("FROST", "active=%d otLost=%d outMissing=%d flowMissing=%d", (int)_sat_frostActive, '
        '(int)state.sat.bOtLinkLost, (int)state.sat.bOutsideTempMissing, (int)state.sat.bFlowTempMissing);\n')
    return d.replace(old, cmds + old)


def exe(name="base", edits=()):
    if name not in _exe:
        P.driver = driver
        try:
            _exe[name] = P.build("frostflow3336_" + name, edits)
        finally:
            P.driver = T._BASE_DRIVER
    return _exe[name]


def cs_values(r, a, b):
    return [(t, float(x[3:])) for t, x in r.tx(a, b, "CS=")]


# ---- AC2 case 2: the flow hand-back opens the guard ------------------------------------------------------------------------------------
# outside temperature present, no thermostat, room 5 C (external source); the flow temperature stops at 100 s: the hand-back follows after 60 s
SC_FLOW = ["outside 12", "extroom 5", "run 100000", "mute25 1", "run 300000", "froststate", "mark resume", "mute25 0", "runfor 90000", "froststate", "mark end"]


def check_flow_handback_opens_the_guard(tc, r):
    hb = T.hand_back_at(r)
    tc.assertIsNotNone(hb, "setup: no flow hand-back\n" + r.dump(90000, 200000, 40))
    window = r.tx(hb, hb + 12000)
    tc.assertIn(30.0, [v for _, v in cs_values(r, hb, hb + 12000)],
                "no CS=30.0 within 12 s of the flow hand-back at %d ms: the frost guard did not open. TX: %r\n%s" % (hb, window, r.dump(hb - 1000, hb + 12000, 40)))
    tc.assertIn("CH=1", [x for _, x in window], "no CH=1 with the guard's CS=30.0: %r" % window)


class FlowHandBackOpensTheFrostGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = L.Run(exe(), SC_FLOW, env=ENV)

    def test_case2_flow_handback_without_thermostat_enters(self):          # TASK-3336 AC2
        check_flow_handback_opens_the_guard(self, self.r)

    def test_the_guard_state_follows_the_flag(self):
        fr = self.r.kind("FROST")
        self.assertEqual(len(fr), 2, fr)
        self.assertIn("active=1", fr[0][1])
        self.assertIn("flowMissing=1", fr[0][1])
        self.assertIn("outMissing=0", fr[0][1])            # it is the flow flag alone that opens the guard here

    def test_the_guard_keeps_its_state_when_the_flow_is_back(self):          # ADR-381 point 8: SAT asks for heat again (its own CS), so no CS=30 and no CS=0
        r = self.r
        resume, end = r.mark("resume"), r.mark("end")
        after = cs_values(r, resume + 15000, end)
        self.assertNotIn(30.0, [v for _, v in after], "the guard still sends CS=30.0 after the flow is back: %r" % after)
        self.assertNotIn(0.0, [v for _, v in cs_values(r, resume, end)], "a CS=0 went out when the flow came back (the guard drop sends none): %r" % cs_values(r, resume, end))
        self.assertIn("active=1", r.kind("FROST")[1][1])   # the room is still 5 C; before TASK-3780 the guard ended here


class OldCodeGoesRed(unittest.TestCase):
    """RED PROOF: the glue before this change (only the outside flag reaches the owner function) does not open the guard on a flow hand-back."""

    def test_without_the_flow_flag_in_the_glue_case2_fails(self):
        r = L.Run(exe("oldglue", (OLD_GLUE,)), SC_FLOW, env=ENV)
        hb = T.hand_back_at(r)
        self.assertIsNotNone(hb, "setup: no flow hand-back")
        self.assertNotIn(30.0, [v for _, v in cs_values(r, hb, r.mark("resume"))], "the old glue opened the guard, so the mutant is not the old code")
        with self.assertRaises(AssertionError):
            check_flow_handback_opens_the_guard(self, r)
        # The state is on (the room is cold), but the guard thinks SAT sends, so nobody sends CS=30: that is the fault (state 0 before TASK-3780)
        self.assertIn("active=1", r.kind("FROST")[0][1])


# ---- AC10: no boiler reply since boot ----------------------------------------------------------------------------------------------------
# link down from boot, no thermostat, room 5 C; the link comes up at 370 s. V1: outside temperature present. V2: outside temperature missing.
SC_NOREPLY = ["link 0", "extroom 5", "run 70000", "froststate", "run 100000", "froststate", "run 370000", "froststate", "mark up", "link 1",
              "run 385000", "froststate", "mark end"]


class FrostGapUntilTheFirstBoilerReply(unittest.TestCase):
    """AC10: documented limit, not a bug. No timer; it ends at the first boiler reply, on the first guard evaluation after it."""

    @classmethod
    def setUpClass(cls):
        cls.v1 = L.Run(exe(), ["outside 12"] + SC_NOREPLY, env=ENV)
        cls.v2 = L.Run(exe(), ["noweather 1"] + SC_NOREPLY, env=ENV)

    def test_no_cs30_while_no_boiler_has_answered(self):
        for name, r in (("outside present", self.v1), ("outside missing", self.v2)):
            up = r.mark("up")
            self.assertNotIn(30.0, [v for _, v in cs_values(r, 0, up)],
                             "%s: a CS=30.0 went out before the first boiler reply (the gap is a documented limit): %r" % (name, cs_values(r, 0, up)))

    def test_the_openTherm_loss_state_does_not_open_the_guard(self):         # ADR-334 OQ5
        for name, r in (("outside present", self.v1), ("outside missing", self.v2)):
            fr = r.kind("FROST")
            self.assertIn("otLost=1", fr[1][1], "%s: setup: the OpenTherm-loss state was not reached by 170 s: %r" % (name, fr))
            self.assertIn("active=0", fr[1][1], "%s: the guard opened during the OpenTherm-loss state: %r" % (name, fr))
            self.assertIn("active=0", fr[2][1])

    def test_first_reply_with_outside_temperature_sat_controls(self):
        r = self.v1
        up, end = r.mark("up"), r.mark("end")
        after = cs_values(r, up, end)
        self.assertTrue(after, "SAT sent no CS= after the first boiler reply")
        self.assertNotIn(30.0, [v for _, v in after], "the guard opened although SAT controls: %r" % after)
        self.assertGreater(after[0][1], 30.0, after)
        self.assertIn("active=1", r.kind("FROST")[3][1])   # ADR-381: the room is 5 C, so the state is on; SAT asks for heat and sends its own CS

    def test_first_reply_without_outside_temperature_the_guard_enters_within_the_first_evaluation(self):
        r = self.v2
        up, end = r.mark("up"), r.mark("end")
        first = [(t, v) for t, v in cs_values(r, up, end) if v == 30.0]
        self.assertTrue(first, "no CS=30.0 after the first boiler reply with the outside temperature missing: %r\n%s" % (cs_values(r, up, end), r.dump(up, up + 8000, 30)))
        self.assertLess(first[0][0] - up, 6000, "the guard entered %d ms after the link came up, later than the first 5 s evaluation" % (first[0][0] - up))
        self.assertIn("CH=1", [x for _, x in r.tx(up, end)])
        self.assertIn("active=1", r.kind("FROST")[3][1])
        self.assertIn("outMissing=1", r.kind("FROST")[3][1])


# ---- TASK-3424 AC2 (ADR-344, register entry 658): a boiler fault during the hand-back outranks the frost guard -------------------------------
# hand-back standing, no thermostat, room 5 C, so the guard is active; the fault bit comes on for 90 s and clears with the source still missing
SC_FAULT = ["runfor 60000", "froststate", "mark fault_on", "fault 1", "runfor 90000", "froststate", "mark fault_off", "fault 0", "runfor 60000", "froststate", "mark end"]
SC_FAULT_OUT = ["outside 12", "extroom 5", "run 100000", "noweather 1"] + SC_FAULT
SC_FAULT_FLOW = ["outside 12", "extroom 5", "run 100000", "mute25 1", "runfor 90000"] + SC_FAULT
OUT_OFF = ("} else if (OTcurrentSystemState.SlaveStatus & 0x01) {\n      // TASK-3386 (ADR-344", "} else if (false) {\n      // TASK-3386 (ADR-344")
FLOW_OFF = ("} else if (OTcurrentSystemState.SlaveStatus & 0x01) {\n        // TASK-3386 (ADR-344", "} else if (false) {\n        // TASK-3386 (ADR-344")


def check_fault_outranks_the_guard(tc, r, flag):
    on, off, end = r.mark("fault_on"), r.mark("fault_off"), r.mark("end")
    fr = [x for _, x in r.kind("FROST")]
    tc.assertIn("active=1", fr[0], "setup: the guard is not active in the hand-back before the fault: %r" % fr)
    tc.assertIn(flag + "=1", fr[0], "setup: not handed back before the fault: %r" % fr)
    stop = [t for t, v in cs_values(r, on, off) if v == 10.0]
    tc.assertTrue(stop, "no fault stop CS=10 while the bit was set: %r" % r.tx(on, off))
    tc.assertLess(stop[0] - on, 35000, "the fault stop came later than one control interval")
    tc.assertEqual([v for _, v in cs_values(r, stop[0], off) if v != 10.0], [], "another CS than 10 during the fault stop: %r" % r.tx(stop[0], off))
    ch = [x for _, x in r.tx(stop[0], off, "CH=")]
    tc.assertTrue(ch and set(ch) == {"CH=0"}, "the fault stop sends CH=0 only, the guard's CH=1 must not go out: %r" % ch)
    tc.assertIn("active=0", fr[1], "the guard is still active during the fault: %r" % fr)
    cs = [v for _, v in cs_values(r, off, end)]
    tc.assertIn(0.0, cs, "no new hand-back after the bit cleared: %r" % r.tx(off, end))
    tc.assertIn(30.0, cs[cs.index(0.0):], "the guard did not act again after the new hand-back: %r" % r.tx(off, end))
    tc.assertIn("active=1", fr[2], fr)
    tc.assertIn(flag + "=1", fr[2], fr)


class FaultDuringTheHandBackOutranksTheGuard(unittest.TestCase):
    def test_outside_temperature_hand_back(self):
        check_fault_outranks_the_guard(self, L.Run(exe(), SC_FAULT_OUT, env=ENV), "outMissing")

    def test_flow_hand_back(self):
        check_fault_outranks_the_guard(self, L.Run(exe(), SC_FAULT_FLOW, env=ENV), "flowMissing")

    def test_old_gates_go_red(self):
        """RED PROOF: both gates without the branch of e3e94c1fb: the guard keeps the boiler at CS=30 through the fault."""
        old = exe("oldgates", (OUT_OFF, FLOW_OFF))
        for sc, flag in ((SC_FAULT_OUT, "outMissing"), (SC_FAULT_FLOW, "flowMissing")):
            r = L.Run(old, sc, env=ENV)
            with self.assertRaises(AssertionError) as cm:
                check_fault_outranks_the_guard(self, r, flag)
            self.assertIn("no fault stop CS=10", str(cm.exception))
            self.assertIn("active=1", r.kind("FROST")[1][1], "the old code should leave the guard active during the fault")


if __name__ == "__main__":
    unittest.main()
