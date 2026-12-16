#!/usr/bin/env python3
"""TASK-3386 (ADR-344 Accepted; register entries 656 and 658; entries 623 and 629 for the fault BEFORE a hand-back): a boiler fault that starts
DURING a standing outside-temperature or flow hand-back ends it.

The defect: satRestartStep() returned true while a hand-back stood (the gate saw the source still missing and the flag set), so the pass never reached the
fault stop in satControlLoopRun() (CS=10, CH=0); a fault bit that came on during the hand-back was never seen. After (ADR-344 decision): in both gates the flag
is cleared when the fault bit is set, the pass goes on to the fault stop, and when the bit clears while the source is still missing the existing hand-back
branch sends CS=0, CH=1, MM=T again (a new hand-back; for the flow gate the counter goes up).

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock, a water
model for the boiler), built by the helpers of tests/test_sat_pwm_pause_3255.py and tests/test_sat_flow_resume_3036.py. Added here by text patch, never in
src/: the driver commands `wxexpire` / `wxon` (the weather source goes stale / is refreshed) and `gates` (an event with both hand-back flags and the flow
hand-back counter).
RED PROOF: class MutantsGoRed compiles the same source with the new branch of one gate switched off (`else if (false)`): that is the old behaviour, and the
same scenario then shows no fault stop during the fault.
NOT COVERED: the PWM variant of the hand-back (the gates are the same code), a real boiler or PIC, the frost guard (TASK-3336, the next commit of this lane:
its own test tests/test_sat_frost_flow_handback_3336.py covers the guard in a flow hand-back), the narration text (the harness stubs it: the commands on the
wire and the flags are the proof), both flags set at once (only possible after a quiet boot hand-back).
Run: python tests/test_sat_fault_after_handback_3386.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_flow_resume_3036 as T  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

_BASE_DRIVER = T.driver
_exe = {}

# the new branch of one gate switched off: the code before TASK-3386
OUT_OFF = ("} else if (OTcurrentSystemState.SlaveStatus & 0x01) {\n      // TASK-3386 (ADR-344, entries 656 and 658): a boiler fault that starts DURING this hand-back",
           "} else if (false) {\n      // TASK-3386 (ADR-344, entries 656 and 658): a boiler fault that starts DURING this hand-back")
FLOW_OFF = ("} else if (OTcurrentSystemState.SlaveStatus & 0x01) {\n        // TASK-3386 (ADR-344, entries 656 and 658): the same for the flow hand-back",
            "} else if (false) {\n        // TASK-3386 (ADR-344, entries 656 and 658): the same for the flow hand-back")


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
        '    else if (!strcmp(cmd, "gates")) ev("GATES", "out=%d flow=%d hb=%lu", (int)state.sat.bOutsideTempMissing, (int)state.sat.bFlowTempMissing, '
        '(unsigned long)state.sat.iFlowHandBacks);\n')
    return d.replace(old, cmds + old)


def exe(name="base", edits=()):
    if name not in _exe:
        P.driver = driver
        try:
            _exe[name] = P.build("faultafter3386_" + name, edits)
        finally:
            P.driver = _BASE_DRIVER
    return _exe[name]


def wire(r, a, b):
    return [(t, x) for t, x in r.tx(a, b) if x.split("=")[0] in ("CS", "CH", "MM")]


def gates(r, i):
    return r.kind("GATES")[i][1]


# Outside gate: continuous mode, the weather source expires, the hand-back goes out, the fault bit comes on 30 s later, clears 60 s after that.
SC_OUT = ["outside 12", "run 3700000", "forcecont", "wxexpire", "runfor 30000", "gates", "mark fault_on", "fault 1", "runfor 60000", "gates",
          "mark fault_off", "fault 0", "runfor 30000", "gates", "mark end"]
# The same, but the outside temperature is back before the fault clears: no new hand-back, SAT resumes.
SC_OUT_BACK = ["outside 12", "run 3700000", "forcecont", "wxexpire", "runfor 30000", "mark fault_on", "fault 1", "runfor 30000", "wxon", "runfor 30000",
               "mark fault_off", "fault 0", "runfor 30000", "gates", "mark end"]
# Flow gate: the boiler stops answering MsgID 25, the 60 s validity runs out, the hand-back goes out, then the same fault.
SC_FLOW = ["outside 12", "run 100000", "forcecont", "mute25 1", "runfor 90000", "gates", "mark fault_on", "fault 1", "runfor 60000", "gates",
           "mark fault_off", "fault 0", "runfor 30000", "gates", "mark end"]
# No fault at all: the hand-back stays quiet (the control for the checks above).
SC_NO_FAULT = ["outside 12", "run 100000", "forcecont", "mute25 1", "runfor 90000", "mark quiet", "runfor 90000", "gates", "mark end"]


def fault_stop_during(tc, r):
    on, off = r.mark("fault_on"), r.mark("fault_off")
    seen = [x for _, x in wire(r, on, off)]
    tc.assertIn("CS=10.0", seen, "no fault stop CS=10 while the fault bit was set after the hand-back: %r\n%s" % (seen, r.dump(on, on + 15000, 40)))
    tc.assertIn("CH=0", seen, "no CH=0 of the fault stop: %r" % seen)
    tc.assertNotIn("CH=1", seen, "the hand-back CH=1 went out while the bit was set: %r" % seen)
    tc.assertLess([t for t, x in wire(r, on, off) if x == "CS=10.0"][0] - on, 15000, "the fault stop took more than 15 s after the bit came on")


def hand_back_again(tc, r):
    off, end = r.mark("fault_off"), r.mark("end")
    after = wire(r, off, end)
    cs0 = [t for t, x in after if x.startswith("CS=") and float(x[3:]) == 0.0]
    tc.assertTrue(cs0, "no hand-back CS=0 after the bit cleared with the source still missing: %r\n%s" % (after, r.dump(off - 1000, off + 20000, 40)))
    sets = [x for _, x in after]
    tc.assertEqual(sets.count("MM=T"), 1, "not exactly one hand-back after the bit cleared: %r" % sets)
    tc.assertIn("CH=1", sets)
    tc.assertEqual(wire(r, cs0[0] + 3000, end), [], "SAT sent while handed back again: %r" % wire(r, cs0[0] + 3000, end))


class OutsideGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = L.Run(exe(), SC_OUT, env={})

    def test_hand_back_went_out_first_and_was_quiet(self):
        """Setup: the hand-back stood before the fault (CS=0, CH=1, MM=T), and the flag says so."""
        r = self.r
        on = r.mark("fault_on")
        self.assertTrue([1 for t, x in wire(r, 0, on) if x.startswith("CS=") and float(x[3:]) == 0.0], "setup: no hand-back before the fault\n" + r.dump(on - 40000, on, 40))
        self.assertIn("out=1", gates(r, 0), "setup: the flag does not say handed back: %r" % gates(r, 0))
        self.assertEqual(wire(r, on - 20000, on), [], "setup: SAT sent while handed back")

    def test_fault_stop_runs_and_the_flag_is_gone(self):
        """Entries 656, 658: the fault ends the hand-back: CS=10 and CH=0 on the wire, bOutsideTempMissing false while the bit is set."""
        fault_stop_during(self, self.r)
        self.assertIn("out=0", gates(self.r, 1), "the flag still says handed back during the fault: %r" % gates(self.r, 1))

    def test_hand_back_again_when_the_bit_clears(self):
        """The source is still missing: one new hand-back, then quiet."""
        hand_back_again(self, self.r)
        self.assertIn("out=1", gates(self.r, 2))


class OutsideGateSourceBackDuringFault(unittest.TestCase):
    def test_no_hand_back_when_the_source_is_back_before_the_bit_clears(self):
        """ADR-344 scenario 4: the bit clears and the outside temperature is back: SAT resumes, no new hand-back."""
        r = L.Run(exe(), SC_OUT_BACK, env={})
        off, end = r.mark("fault_off"), r.mark("end")
        self.assertFalse([1 for t, x in wire(r, off, end) if x.startswith("CS=") and float(x[3:]) == 0.0 or x == "MM=T"],
                         "a hand-back went out although the outside temperature was back: %r" % wire(r, off, end))
        self.assertIn("out=0", gates(r, 0))
        self.assertTrue([1 for t, x in wire(r, off, end) if x.startswith("CS=")], "SAT sent no CS= after the bit cleared with the source back")


class FlowGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = L.Run(exe(), SC_FLOW, env={})

    def test_hand_back_went_out_first(self):
        r = self.r
        self.assertIn("flow=1", gates(r, 0), "setup: the flow flag does not say handed back: %r" % gates(r, 0))
        self.assertIn("hb=1", gates(r, 0))

    def test_fault_stop_runs_and_the_flag_is_gone(self):
        fault_stop_during(self, self.r)
        self.assertIn("flow=0", gates(self.r, 1), "the flag still says handed back during the fault: %r" % gates(self.r, 1))

    def test_hand_back_again_when_the_bit_clears_and_it_is_counted(self):
        hand_back_again(self, self.r)
        self.assertIn("flow=1", gates(self.r, 2))
        self.assertIn("hb=2", gates(self.r, 2), "the second hand-back is not counted: %r" % gates(self.r, 2))


class Controls(unittest.TestCase):
    def test_without_a_fault_the_flow_hand_back_stays_quiet(self):
        """Control: the new branch needs the fault bit. No bit: one hand-back, nothing else on the wire."""
        r = L.Run(exe(), SC_NO_FAULT, env={})
        q, end = r.mark("quiet"), r.mark("end")
        self.assertEqual(wire(r, q, end), [], "SAT sent while handed back without a fault: %r" % wire(r, q, end))
        self.assertIn("flow=1", gates(r, 0))
        self.assertIn("hb=1", gates(r, 0))


class MutantsGoRed(unittest.TestCase):
    """RED PROOF: the same scenarios on the code with one gate's new branch switched off show the old behaviour."""

    def test_outside_gate_without_the_branch_never_sees_the_fault(self):
        r = L.Run(exe("noout", (OUT_OFF,)), SC_OUT, env={})
        on, off = r.mark("fault_on"), r.mark("fault_off")
        seen = [x for _, x in wire(r, on, off)]
        self.assertEqual(seen, [], "the mutant sent something during the fault, so it is not the old code: %r" % seen)
        self.assertIn("out=1", gates(r, 1), "the flag should still stand during the fault on the old code: %r" % gates(r, 1))

    def test_flow_gate_without_the_branch_never_sees_the_fault(self):
        r = L.Run(exe("noflow", (FLOW_OFF,)), SC_FLOW, env={})
        on, off = r.mark("fault_on"), r.mark("fault_off")
        seen = [x for _, x in wire(r, on, off)]
        self.assertEqual(seen, [], "the mutant sent something during the fault, so it is not the old code: %r" % seen)
        self.assertIn("flow=1", gates(r, 1))
        self.assertIn("hb=1", gates(r, 1))


if __name__ == "__main__":
    unittest.main()
