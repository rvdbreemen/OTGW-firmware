#!/usr/bin/env python3
"""TASK-3807 (register entries 47, 121, 220, 623, 629, 643, 656): SAT's own MM= must not stay in force after a boiler fault during hot water that
follows a quiet restart.

The defect: after a restart without a valid restored state SAT hands the boiler back at boot (CS=0, CH=1, MM=T) and sets _sat_quietHandedBack ("SAT
sent nothing of its own since"). When the outside temperature or the flow temperature is missing, a boiler fault lets the pass through to the control
tick (entries 623, 629, 656). With hot water running that tick sends MM= at the configured maximum (entry 220) and returns before the fault stop (entry
643), and only the fault stop clears the flag. When fault and draw are gone before the next tick, the gate believes that the boot hand-back still
stands and skips satDisable(): no CS=0, CH=1, MM=T, so SAT's MM= limit stays on the boiler while SAT is quiet. Visible with a maximum below 100.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock, a
water model for the boiler), with the driver of tests/test_sat_flow_fault_quiet_handback_3036.py. Added here by text patch, never in src/: the driver
commands `noweather` (the outside temperature stays missing), `maxmod` (the maximum modulation setting) and `quietstate`.
RED PROOF: class OldCodeGoesRed compiles the same source without the fix and must show the old behaviour.
NOT COVERED: a real boiler or PIC, and whether a boiler reports a fault and hot water at the same time (entry 643 leaves that open).
Run: python tests/test_sat_dhw_fault_quiet_handback_3807.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_flow_fault_quiet_handback_3036 as Q  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

_exe = {}
MAXMOD = 60


def driver():
    d = Q.driver()
    old = "static bool g_f25unk = false;"
    assert d.count(old) == 1, d.count(old)
    d = d.replace(old, old + "\nstatic bool g_noWeather = false;")
    old = "static void weather() {"
    assert d.count(old) == 1, d.count(old)
    d = d.replace(old, old + "\n  if (g_noWeather) return;")
    old = "    else return 2;"
    assert d.count(old) == 1, d.count(old)
    cmds = (
        '    else if (!strcmp(cmd, "noweather")) { g_noWeather = atoi(a) != 0; if (g_noWeather) state.sat.weather.bValid = false; }\n'
        '    else if (!strcmp(cmd, "maxmod")) settings.sat.iMaxRelModulation = (uint8_t)atoi(a);\n'
        '    else if (!strcmp(cmd, "quietstate")) ev("QUIET", "quiet=%d active=%d out=%d flow=%d", (int)_sat_quietHandedBack, '
        '(int)state.sat.bActive, (int)state.sat.bOutsideTempMissing, (int)state.sat.bFlowTempMissing);\n')
    return d.replace(old, cmds + old)


def exe(name="base", edits=()):
    if name not in _exe:
        saved = P.driver
        P.driver = driver
        try:
            _exe[name] = P.build("dhwfault3807_" + name, edits)
        finally:
            P.driver = saved
    return _exe[name]


# the fix taken out: the code of beta.813
NO_FIX = ('    if (hasOTCommandInterface()) _sat_quietHandedBack = false;   // TASK-3807 (entry 656): SAT sent something of its own, so the next hand-back must go out\n', "")

# What is missing from power-up: the outside temperature, or the flow temperature (the boiler answers MsgID 25 with Unknown-DataID)
GATES = {"outside": ["noweather 1"], "flow": ["outside 12", "f25unk 1"]}
ON, OFF = ["dhw 1", "fault 1"], ["mark off", "fault 0", "dhw 0"]
END = ["quietstate", "runfor 180000", "mark end", "quietstate"]


def scenario(gate, start):
    pre = ["maxmod %d" % MAXMOD] + GATES[gate]
    if start == "boot":          # fault and draw from power-up: the first control tick after the 60 s silence is a hot-water tick
        return pre + ["mark on"] + ON + ["run 110000"] + OFF + END
    ms = {"quiet": 70000, "short": 1000}[start]          # they start while SAT is quiet; the control timer is overdue then, so 1 s is enough
    return pre + ["run 110000", "quietstate", "mark on"] + ON + ["runfor %d" % ms] + OFF + END


def wire(r, a, b):
    return [(t, x) for t, x in r.tx(a, b) if x.split("=")[0] in ("CS", "CH", "MM")]


def norm(x):
    return "CS=0" if x.startswith("CS=") and float(x[3:]) == 0.0 else x


class HandBackAfterFaultDuringHotWater(unittest.TestCase):
    def check(self, gate, start):
        r = L.Run(exe(), scenario(gate, start), env=Q.ENV)
        on, off, end = r.mark("on"), r.mark("off"), r.mark("end")
        during = [x for t, x in wire(r, max(on, 60000), off)]   # 60 s: end of the boot silence, the boot hand-back and the first tick
        self.assertIn("MM=%d" % MAXMOD, during, "setup: no hot-water tick sent SAT's MM: %r\n%s" % (during, r.dump(0, off, 40)))
        self.assertNotIn("CH=0", during, "setup: the fault stop ran, so this is not the path of TASK-3807: %r" % during)
        after = wire(r, off, end)
        self.assertEqual(sorted(norm(x) for _, x in after), ["CH=1", "CS=0", "MM=T"],
                         "gate %s, start %s: the hand-back after the fault must go out exactly once; last MM on the wire is %r; state %r\n%s"
                         % (gate, start, [x for _, x in r.tx(0, end, "MM=")][-1], r.kind("QUIET"), r.dump(off - 1000, off + 5000, 30)))
        self.assertLess(max(t for t, _ in after) - off, 2000, "the hand-back came late: %r" % after)
        self.assertIn("active=0", r.kind("QUIET")[-1][1], "SAT still counts as active while it is quiet: %r" % r.kind("QUIET"))

    def test_outside_missing_fault_and_draw_from_power_up(self):
        self.check("outside", "boot")

    def test_outside_missing_fault_and_draw_during_the_quiet_time(self):
        self.check("outside", "quiet")

    def test_outside_missing_one_short_fault_during_the_quiet_time(self):
        self.check("outside", "short")

    def test_flow_missing_one_short_fault_during_the_quiet_time(self):
        self.check("flow", "short")

    def test_flow_missing_fault_and_draw_from_power_up(self):
        self.check("flow", "boot")

    def test_flow_missing_fault_and_draw_during_the_quiet_time(self):
        self.check("flow", "quiet")


class OneHandBackWhenFaultAndDrawEndApart(unittest.TestCase):
    """Entries 656, 47 and 121: fault and draw do not end together. The boiler is handed back once after the fault, and then SAT is quiet for ten
    minutes, whether the draw goes on or not."""

    def run_(self, gate, tail):
        r = L.Run(exe(), ["maxmod %d" % MAXMOD] + GATES[gate] + ["run 110000"] + ON + ["runfor 70000"] + tail + ["runfor 600000", "mark end", "quietstate"], env=Q.ENV)
        return r, r.mark("off"), r.mark("end")

    def once(self, gate, tail):
        r, off, end = self.run_(gate, tail)
        after = wire(r, off, end)
        self.assertEqual(sorted(norm(x) for _, x in after), ["CH=1", "CS=0", "MM=T"], "gate %s: not one hand-back and then quiet: %r\n%s" % (gate, after, r.dump(off - 1000, off + 5000, 30)))
        self.assertLess(max(t for t, _ in after) - off, 2000, "the hand-back came late: %r" % after)

    # the fault ends first, the draw goes on for 100 s and ends while the temperature is still missing
    FAULT_FIRST = ["mark off", "fault 0", "runfor 100000", "dhw 0"]
    # the draw ends first; the fault stop runs for 70 s (entry 643) and the hand-back comes after the fault
    DRAW_FIRST = ["dhw 0", "runfor 70000", "mark off", "fault 0"]

    def test_outside_missing_fault_ends_first(self):
        self.once("outside", self.FAULT_FIRST)

    def test_flow_missing_fault_ends_first(self):
        self.once("flow", self.FAULT_FIRST)

    def test_outside_missing_draw_ends_first(self):
        self.once("outside", self.DRAW_FIRST)

    def test_flow_missing_draw_ends_first(self):
        self.once("flow", self.DRAW_FIRST)

    def test_a_second_fault_gives_a_second_hand_back(self):
        """Each fault with hot water gets its own single hand-back."""
        for gate in GATES:
            with self.subTest(gate=gate):
                r, off, end = self.run_(gate, ["mark off", "fault 0", "dhw 0", "runfor 120000"] + ON + ["runfor 70000", "fault 0", "dhw 0"])
                got = [norm(x) for _, x in wire(r, off, end)]
                self.assertEqual([got.count(x) for x in ("CS=0", "CH=1", "MM=T")], [2, 2, 2], "gate %s: %r" % (gate, got))


class LongFaultDuringHotWater(unittest.TestCase):
    """ADR-207: satSendMM() sends on a change, with a repair repeat every 60 s, so most hot-water ticks send nothing. A fault of ten minutes must not give
    a repeated hand-back: none while the fault bit is set (entries 623, 629), one after it (entry 656), then quiet (entries 47, 121)."""

    def test_ten_minutes_of_fault_give_one_hand_back(self):
        for gate in GATES:
            with self.subTest(gate=gate):
                r = L.Run(exe(), ["maxmod %d" % MAXMOD] + GATES[gate] + ["run 110000", "mark on"] + ON + ["runfor 600000"] + OFF
                          + ["runfor 600000", "mark end", "quietstate"], env=Q.ENV)
                on, off, end = r.mark("on"), r.mark("off"), r.mark("end")
                during = [x for _, x in wire(r, on, off)]
                self.assertEqual(set(during), {"MM=%d" % MAXMOD}, "gate %s: something else than SAT's MM went out during the fault: %r" % (gate, during))
                self.assertLessEqual(len(during), 11, "gate %s: MM went out more often than once a minute: %r" % (gate, wire(r, on, off)))
                self.assertEqual(sorted(norm(x) for _, x in wire(r, off, end)), ["CH=1", "CS=0", "MM=T"], "gate %s: not exactly one hand-back" % gate)


class OldCodeGoesRed(unittest.TestCase):
    """RED PROOF: without the fix nothing goes out after the fault, and SAT's MM is the last one on the wire."""

    def test_without_the_fix_the_limit_stays(self):
        for gate in GATES:
            for start in ("boot", "quiet", "short"):
                with self.subTest(gate=gate, start=start):
                    r = L.Run(exe("nofix", (NO_FIX,)), scenario(gate, start), env=Q.ENV)
                    off, end = r.mark("off"), r.mark("end")
                    self.assertEqual(wire(r, off, end), [], "the mutant sent something after the fault, so it is not the old code")
                    self.assertEqual([x for _, x in r.tx(0, end, "MM=")][-1], "MM=%d" % MAXMOD)


class QuietStaysQuiet(unittest.TestCase):
    """Entry 121: without a fault the boot hand-back is the only one, also when hot water runs in the quiet time."""

    def check(self, gate):
        r = L.Run(exe(), ["maxmod %d" % MAXMOD] + GATES[gate] + ["run 110000", "dhw 1", "runfor 70000", "dhw 0", "runfor 100000", "mark end", "quietstate"], env=Q.ENV)
        end = r.mark("end")
        self.assertEqual([norm(x) for _, x in wire(r, 0, end)].count("MM=T"), 1, "not exactly the boot hand-back:\n" + r.dump(0, end, 40))
        self.assertEqual(wire(r, 70000, end), [], "SAT sent after its boot hand-back:\n" + r.dump(0, end, 40))
        self.assertIn("quiet=1", r.kind("QUIET")[-1][1])

    def test_outside_missing_draw_without_fault(self):
        self.check("outside")

    def test_flow_missing_draw_without_fault(self):
        self.check("flow")


if __name__ == "__main__":
    unittest.main()
