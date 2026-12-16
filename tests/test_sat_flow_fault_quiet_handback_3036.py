#!/usr/bin/env python3
"""TASK-3036, finding F1 of the architect's second read (register entries 623, 626, 629): a boiler fault that clears during a quiet boot hand-back
must not leave the flow gate silent.

The defect (flow gate, TASK-3036 lane; the same pattern in the outside-temperature gate is TASK-3402): after a restart without valid restored state
SAT hands the boiler back at boot and sets _sat_quietHandedBack ("SAT sent nothing of its own since"). When the boiler then answers MsgID 25 with
Unknown-DataID from boot (class Unsupported: no 360 s boot grace, which only the class NeverReceived gets) and the boiler fault bit is set, the flow
gate returns to the fault stop, which sends CS=10 and CH=0 every tick and left the flag set. When the fault cleared and the flow was still not
fresh, the flow gate skipped satDisable(): no CS=0, CH=1, MM=T went out, bFlowTempMissing and the hand-back counter said "handed back", and the
boiler stayed on the stale fault stop values.

The fix is one line in the fault stop (it clears the flag where it sends); it is the same line as TASK-3402's, in the same words, so the lane and
TASK-3402 merge without a conflict in that hunk.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock,
a water model for the boiler), built by the helpers of tests/test_sat_pwm_pause_3255.py and tests/test_sat_flow_resume_3036.py. Added here by text
patch, never in src/: the driver commands `f25unk` (the boiler answers MsgID 25 with Unknown-DataID) and `flowstate` (an event with the flow flag, the
hand-back counter and the quiet flag).
RED PROOF: class OldCodeGoesRed compiles the same source with that one line taken out and must show the old behaviour.
NOT COVERED: a real boiler or PIC, a fault that starts DURING a hand-back (TASK-3386, tests/test_sat_fault_after_handback_3386.py), the narration text (the harness stubs it:
the commands on the wire and the counter are the proof).
Run: python tests/test_sat_flow_fault_quiet_handback_3036.py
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

# the one line of the fix taken out: the code of this lane before F1
NO_FIX = ("      _sat_quietHandedBack = false;   // TASK-3402: SAT sent something of its own, the boot hand-back no longer stands on the bus; the next hand-back (outside temperature, flow) must go out\n", "")


def driver():
    d = _BASE_DRIVER()
    old = "frame(25, OT_READ_ACK, bo.flow);"
    assert d.count(old) == 1, d.count(old)
    d = d.replace(old, "if (g_f25unk) frame(25, OT_UNKNOWN_DATA_ID, 0); else frame(25, OT_READ_ACK, bo.flow);")
    old = "static bool g_fault = false;"
    assert d.count(old) == 1
    d = d.replace(old, old + "\nstatic bool g_f25unk = false;")
    old = "    else return 2;"
    assert d.count(old) == 1
    cmds = (
        '    else if (!strcmp(cmd, "f25unk")) g_f25unk = atoi(a) != 0;\n'
        '    else if (!strcmp(cmd, "flowstate")) ev("FLOWSTATE", "missing=%d handbacks=%lu quiet=%d", (int)state.sat.bFlowTempMissing, '
        '(unsigned long)state.sat.iFlowHandBacks, (int)_sat_quietHandedBack);\n')
    return d.replace(old, cmds + old)


def exe(name="base", edits=()):
    if name not in _exe:
        P.driver = driver
        try:
            _exe[name] = P.build("flowquiet3036_" + name, edits)
        finally:
            P.driver = T._BASE_DRIVER
    return _exe[name]


def wire(r, a, b):
    return [(t, x) for t, x in r.tx(a, b) if x.split("=")[0] in ("CS", "CH", "MM")]


# The boiler answers MsgID 25 with Unknown-DataID from boot; the fault bit is set at power-up and cleared at 110 s; the flow stays not fresh.
SC_FAULT = ["outside 12", "f25unk 1", "fault 1", "run 110000", "flowstate", "mark fault_off", "fault 0", "runfor 180000", "mark end", "flowstate"]
# the same without any fault: the boot hand-back is the only one on the wire
SC_NO_FAULT = ["outside 12", "f25unk 1", "run 290000", "mark end", "flowstate"]


class FlowGateFaultClearsDuringQuietBootHandBack(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = L.Run(exe(), SC_FAULT, env=ENV)
        cls.off = cls.r.mark("fault_off")
        cls.end = cls.r.mark("end")

    def test_the_fault_stop_ran_and_the_hand_back_waited(self):
        """Entry 623: while the bit is set SAT stops the boiler (CS=10, CH=0) and the flow hand-back does not go out."""
        r = self.r
        seen = [x for _, x in wire(r, 0, self.off)]
        self.assertIn("CS=10.0", seen, "no fault stop CS=10 before the fault cleared: %r" % seen)
        self.assertIn("CH=0", seen, "no fault stop CH=0 before the fault cleared: %r" % seen)
        self.assertNotIn("CH=1", [x for _, x in wire(r, 70000, self.off)], "CH=1 went out while the fault bit was set")
        fs = r.kind("FLOWSTATE")
        self.assertIn("missing=0", fs[0][1], "the flow hand-back counted while the fault bit was set: %r" % fs)

    def test_the_hand_back_goes_out_when_the_fault_is_gone(self):
        """Entries 623, 626, 629: fault wins, then the boiler is handed back: CS=0, CH=1, MM=T on the wire within one control pass."""
        r = self.r
        after = wire(r, self.off, self.end)
        cs0 = [t for t, x in after if x.startswith("CS=") and float(x[3:]) == 0.0]
        self.assertTrue(cs0, "no CS=0 after the fault cleared; the boiler stays on the fault stop values. Wire: %r\n%s" % (after, r.dump(self.off - 1000, self.off + 8000, 30)))
        self.assertLess(cs0[0] - self.off, 2000, "CS=0 came %d ms after the fault cleared" % (cs0[0] - self.off))
        self.assertIn("CH=1", [x for _, x in after])
        self.assertIn("MM=T", [x for _, x in after])

    def test_the_counter_says_handed_back_only_because_it_is(self):
        """bFlowTempMissing and the counter (the narration's source) go together with the commands on the wire: one hand-back, one set of commands."""
        r = self.r
        fs = r.kind("FLOWSTATE")[1][1]
        self.assertIn("missing=1", fs)
        self.assertIn("handbacks=1", fs)
        self.assertIn("quiet=0", fs, "the quiet flag still says SAT sent nothing of its own although the fault stop sent CS=10 and CH=0")
        sets = [x for t, x in wire(r, self.off, self.end)]
        self.assertEqual(sets.count("MM=T"), 1, "more than one hand-back after the fault cleared: %r" % sets)
        later = [x for t, x in wire(r, self.off + 3000, self.end)]
        self.assertEqual(later, [], "SAT sent while handed back: %r" % later)


class QuietStaysQuietWithoutFault(unittest.TestCase):
    def test_no_second_hand_back_when_no_fault_stop_sent_anything(self):
        """The fix must keep the quiet contract: without a fault stop the boot hand-back is the only one on the wire and the flow gate sends none."""
        r = L.Run(exe(), SC_NO_FAULT, env=ENV)
        end = r.mark("end")
        fs = r.kind("FLOWSTATE")[0][1]
        self.assertIn("missing=1", fs, "setup: the flow gate never handed back: %r" % fs)
        self.assertIn("quiet=1", fs, "the quiet flag was cleared although nothing was sent: %r" % fs)
        self.assertEqual(wire(r, 70000, end), [], "SAT sent after its boot hand-back although nothing changed: %r" % wire(r, 70000, end))


class OldCodeGoesRed(unittest.TestCase):
    """RED PROOF: the same scenario on the code without the one-line fix shows the old behaviour: nothing after the fault clears, the counter and the
    quiet flag disagree with the wire."""

    def test_without_the_fix_the_flow_hand_back_never_goes_out(self):
        r = L.Run(exe("nofix", (NO_FIX,)), SC_FAULT, env=ENV)
        off, end = r.mark("fault_off"), r.mark("end")
        self.assertEqual(wire(r, off, end), [], "the mutant sent something after the fault cleared, so it is not the old code: %r" % wire(r, off, end))
        fs = r.kind("FLOWSTATE")[1][1]
        self.assertIn("missing=1", fs)
        self.assertIn("handbacks=1", fs)
        self.assertIn("quiet=1", fs)


if __name__ == "__main__":
    unittest.main()
