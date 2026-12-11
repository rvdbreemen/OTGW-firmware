#!/usr/bin/env python3
"""TASK-3402 (follow-up of TASK-3328; register entries 606, 623, 625, 629): a boiler fault wins over the outside-temperature hand-back, and
once the fault is gone the hand-back goes out on the wire.

The defect (found by the independent second read of the TASK-3036 lane, finding F1; the same pattern sits in the outside gate of origin/dev):
after a restart without a valid restored state SAT hands the boiler back at boot and sets _sat_quietHandedBack ("SAT sent nothing of its own
since"). If the boiler fault bit is set while the outside temperature is still missing, the outside gate returns to the fault stop, which sends
CS=10 and CH=0 every tick. The flag is not cleared there, so when the fault clears and the outside temperature is still missing the gate skips
satDisable(): no CS=0, CH=1, MM=T goes out, the boiler stays on SAT's CS=10 and CH=0, and the narration claims "handed back".

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock,
a water model for the boiler), built by the helpers of tests/test_sat_pwm_pause_3255.py. Added here by text patch, never in src/: the driver
commands `fault` (MsgID 0 fault bit on or off), `noweather` (the outside temperature stays missing: the weather stub stops answering) and
`runfor`.
NOT COVERED: a real boiler, the PIC or OT-Direct dropping a CS= override by itself (ADR-085, ADR-179 say a release needs CS=0), a fault that
starts DURING a running hand-back (Q-FAULTORDER2, not decided).
Run: python tests/test_sat_outside_fault_handback_3402.py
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
_exe = {}


def driver():
    d = _BASE_DRIVER()
    # the fault bit of the boiler status (MsgID 0 slave status bit 0), OR'd into the status frame on top of flame, CH and DHW
    old = "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_dhw ? 0x04 : 0);\n"
    assert d.count(old) == 1
    d = d.replace(old, "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_dhw ? 0x04 : 0) | (g_fault ? 0x01 : 0);\n")
    old = "static bool g_dhw = false;"
    assert d.count(old) == 1
    d = d.replace(old, old + "\nstatic bool g_fault = false;\nstatic bool g_noWeather = false;")
    # the weather stub is the only outside temperature source of the harness: when it stops answering, the outside temperature is missing
    old = "static void weather() {"
    assert d.count(old) == 1
    d = d.replace(old, old + "\n  if (g_noWeather) return;")
    old = "    else return 2;"
    assert d.count(old) == 1
    cmds = (
        '    else if (!strcmp(cmd, "fault")) g_fault = atoi(a) != 0;\n'
        '    else if (!strcmp(cmd, "noweather")) { g_noWeather = atoi(a) != 0; if (g_noWeather) state.sat.weather.bValid = false; }\n'
        '    else if (!strcmp(cmd, "runfor")) run((uint32_t)(g_ms - g_t0) + (uint32_t)atoi(a));\n')
    return d.replace(old, cmds + old)


def exe(name="base", edits=()):
    if name not in _exe:
        P.driver = driver
        try:
            _exe[name] = P.build("outfault3402_" + name, edits)
        finally:
            P.driver = _BASE_DRIVER
    return _exe[name]


# the one line of the fix taken out: the origin/dev code, line for line
NO_FIX = ("      _sat_quietHandedBack = false;   // TASK-3402: SAT sent something of its own, the boot hand-back no longer stands on the bus; the next hand-back (outside temperature, flow) must go out\n", "")


def float_tx(r, a, b, prefix):
    return [(t, float(x[len(prefix):])) for t, x in r.tx(a, b, prefix)]


# The outside temperature is missing from power-up; the fault bit is set at power-up and cleared at 110 s; the outside temperature stays missing.
SC_FAULT_THEN_CLEAR = ["noweather 1", "fault 1", "run 110000", "mark fault_off", "fault 0", "runfor 180000", "mark end", "snap end"]
# the same without any fault: the boot hand-back stays quiet (SAT sent nothing of its own), so nothing is sent a second time
SC_NO_FAULT = ["noweather 1", "run 290000", "mark end", "snap end"]


class OutsideGateFaultWins(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.r = L.Run(exe(), SC_FAULT_THEN_CLEAR, env=ENV)
        cls.off = cls.r.mark("fault_off")
        cls.end = cls.r.mark("end")

    def test_the_fault_stop_ran_while_the_bit_was_set(self):
        """Precondition: with the fault bit set SAT stops the boiler (entry 623): CS=10 and CH=0 on the wire, no hand-back commands."""
        r = self.r
        cs = float_tx(r, 0, self.off, "CS=")
        self.assertIn(10.0, [v for _, v in cs], "no fault stop CS=10 before the fault cleared:\n" + r.dump(0, self.off, 40))
        self.assertIn("CH=0", [x for _, x in r.tx(0, self.off)], "no fault stop CH=0 before the fault cleared:\n" + r.dump(0, self.off, 40))
        self.assertNotIn(1, [int(x[3:]) for _, x in r.tx(60000, self.off, "CH=")], "CH=1 went out while the fault bit was set")

    def test_the_hand_back_goes_out_when_the_fault_is_gone(self):
        """Entries 606, 623, 625, 629: fault wins, then the boiler is handed back when the fault is gone: CS=0, CH=1, MM=T on the wire."""
        r = self.r
        after = r.tx(self.off, self.end)
        self.assertIn(0.0, [v for _, v in float_tx(r, self.off, self.end, "CS=")],
                      "no CS=0 after the fault cleared; the boiler stays on the fault stop values. TX: %r\n%s" % (after, r.dump(self.off - 2000, self.off + 20000, 30)))
        self.assertIn("CH=1", [x for _, x in after], "no CH=1 after the fault cleared: %r" % after)
        self.assertIn("MM=T", [x for _, x in after], "no MM=T after the fault cleared: %r" % after)
        first = [t for t, v in float_tx(r, self.off, self.end, "CS=") if v == 0.0][0]
        self.assertLess(first - self.off, 2000, "CS=0 came %d ms after the fault cleared, not within one control pass (TASK-3402 AC1)" % (first - self.off))

    def test_the_state_says_handed_back_only_because_it_is(self):
        """The narration and the flag say 'handed back'; the wire must agree: the last CS, CH and MM that SAT sent are the hand-back values
        (a hand-back keeps fLastSentCS/iLastSentCH and only marks the cache invalid, so the wire is the proof, not those fields)."""
        r = self.r
        s, _ = r.snap("end")
        self.assertEqual(s["outMissing"], "1", s)
        last = {k: [x for _, x in r.tx(0, self.end, k + "=")][-1] for k in ("CS", "CH", "MM")}
        self.assertEqual((float(last["CS"][3:]), last["CH"], last["MM"]), (0.0, "CH=1", "MM=T"),
                         "flag says handed back but the last values SAT sent are %r" % last)
        self.assertEqual(float(s["cs"]), 0.0, "the boiler model still holds CS=%s" % s["cs"])

    def test_one_hand_back_not_a_stream(self):
        """After the hand-back SAT sends nothing until the outside temperature is back."""
        r = self.r
        hb = [t for t, v in float_tx(r, self.off, self.end, "CS=") if v == 0.0]
        self.assertTrue(hb, "no hand-back")
        later = [(t, x) for t, x in r.tx(hb[0] + 2000, self.end) if x.split("=")[0] in ("CS", "CH", "MM")]
        self.assertEqual(later, [], "SAT sent while handed back: %r" % later)


class QuietStaysQuietWithoutFault(unittest.TestCase):
    def test_nothing_is_sent_a_second_time_when_no_fault_stop_ran(self):
        """The fix must not break the quiet contract: no fault stop sent anything, so the boot hand-back is the only one on the wire."""
        r = L.Run(exe(), SC_NO_FAULT, env=ENV)
        end = r.mark("end")
        cs0 = [t for t, v in float_tx(r, 0, end, "CS=") if v == 0.0]
        self.assertLessEqual(len(cs0), 1, "more than the boot hand-back: %r\n%s" % (cs0, r.dump(0, end, 40)))
        self.assertEqual([x for t, x in r.tx(70000, end) if x.split("=")[0] in ("CS", "CH", "MM")], [],
                         "SAT sent after its boot hand-back although nothing changed:\n" + r.dump(0, end, 40))


class OldCodeGoesRed(unittest.TestCase):
    """RED PROOF: the same scenario on the code without the fix line (the origin/dev code) fails the same checks."""

    def test_without_the_fix_the_hand_back_never_goes_out(self):
        r = L.Run(exe("nofix", (NO_FIX,)), SC_FAULT_THEN_CLEAR, env=ENV)
        off, end = r.mark("fault_off"), r.mark("end")
        self.assertEqual([x for _, x in r.tx(off, end) if x.split("=")[0] in ("CS", "CH", "MM")], [],
                         "the mutant sent something after the fault cleared, so it is not the old code")
        s, _ = r.snap("end")
        self.assertEqual((s["outMissing"], float(s["lastCS"]), s["lastCH"]), ("1", 10.0, "0"),
                         "the flag says handed back while the last values on the wire are the fault stop values: %r" % s)


if __name__ == "__main__":
    unittest.main()
