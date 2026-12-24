#!/usr/bin/env python3
"""TASK-3813 (register entries 220, 221, 232, 643, 656; ADR-344 Verification 6): after a hand-back SAT must not repeat the CS= from before it.

The defect, PIC boards only: SAT heats (CS=62), a temperature goes missing and SAT hands the boiler back (CS=0, CH=1, MM=T). The hand-back made the
shared cache invalid but kept the old CS in it. When control ticks run again while hot water runs, the tick sends MM= (entry 220), that makes the
cache valid, and satPicCSKeepalive() sends the old CS=62 about every 31 s until the draw ends. Two ways in:
- a boiler fault ends the hand-back while hot water runs (entry 656; hot water goes first, entry 643);
- the missing value comes back during a draw, without any fault.
The fix: satDisable() forgets the old CS=. A draw without a hand-back keeps its keepalive (entry 232), also after a PIC restart.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock, a
water model for the boiler), with the driver of tests/test_sat_flow_fault_quiet_handback_3036.py. Added here by text patch, never in src/: the driver
commands `noweather`, `maxmod`, `picrestart` and `quietstate`.
RED PROOF: class OldCodeGoesRed compiles the same source without the fix and must show the old CS= in every case.
NOT COVERED: a real boiler or PIC, and whether a boiler reports a fault and hot water at the same time (entry 643 leaves that open).
Run: python tests/test_sat_old_cs_after_handback_3813.py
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
NO_FIX = ("  state.sat.fLastSentCS = 0.0f;\n  if (handedBack) {\n", "  if (handedBack) {\n")   # the code before this task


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
        '    else if (!strcmp(cmd, "picrestart")) satNotifyPicRestart();\n'
        '    else if (!strcmp(cmd, "quietstate")) ev("QUIET", "quiet=%d active=%d out=%d flow=%d link=%d", (int)_sat_quietHandedBack, '
        '(int)state.sat.bActive, (int)state.sat.bOutsideTempMissing, (int)state.sat.bFlowTempMissing, (int)state.sat.bOtLinkLost);\n')
    return d.replace(old, cmds + old)


def exe(name="base", edits=()):
    if name not in _exe:
        saved = P.driver
        P.driver = driver
        try:
            _exe[name] = P.build("oldcs3813_" + name, edits)
        finally:
            P.driver = saved
    return _exe[name]


def wire(r, a, b):
    return [(t, x) for t, x in r.tx(a, b) if x.split("=")[0] in ("CS", "CH", "MM")]


def cs(r, a, b):
    return [(t, float(x[3:])) for t, x in r.tx(a, b, "CS=")]


HEAT = ["maxmod %d" % MAXMOD, "outside 2", "room 18", "run 900000", "mark lost"]      # SAT heats, about CS=62
# gate: how the value goes missing, how it comes back, how long until SAT has handed the boiler back (the outside temperature is valid for 1 h),
# and the flag of `quietstate` that is set then
GATES = {"flow": ("f25unk 1", "f25unk 0", 200000, "flow=1"), "outside": ("noweather 1", "noweather 0", 4000000, "out=1"),
         "link": ("link 0", "link 1", 120000, "link=1")}


def run_fault(name, edits, gate):
    """Heating, hand-back, then 100 s of fault and hot water together."""
    lose, _, wait, _ = GATES[gate]
    return L.Run(exe(name, edits), HEAT + [lose, "runfor %d" % wait, "quietstate", "mark on", "dhw 1", "fault 1", "runfor 100000", "mark off", "fault 0",
                                           "dhw 0", "runfor 60000", "mark end"], env=Q.ENV)


def run_back(name, edits, gate):
    """Heating, hand-back, a draw starts, the value comes back during the draw; no fault."""
    lose, back, wait, _ = GATES[gate]
    return L.Run(exe(name, edits), HEAT + [lose, "runfor %d" % wait, "quietstate", "dhw 1", "runfor 60000", "mark on", back, "runfor 240000", "mark off",
                                           "dhw 0", "runfor 120000", "mark end"], env=Q.ENV)


class NoOldCsAfterAHandBack(unittest.TestCase):
    def setup_ok(self, r, gate):
        """The scenario is the one of the defect: a heating CS=, one hand-back, and hot-water ticks after it."""
        lost, on, off = r.mark("lost"), r.mark("on"), r.mark("off")
        before = cs(r, 0, lost)
        self.assertGreater(before[-1][1], 20.0, "setup: SAT did not heat before the loss: %r" % before[-3:])
        self.assertIn(GATES[gate][3], r.kind("QUIET")[0][1], "setup: no hand-back")
        self.assertEqual(cs(r, lost, on)[-1][1], 0.0, "setup: the last CS before the draw is not the CS=0 of the hand-back")
        self.assertIn("MM=%d" % MAXMOD, [x for _, x in wire(r, on, off)], "setup: no hot-water tick sent SAT's MM\n" + r.dump(on, off, 40))

    def test_fault_and_hot_water_after_a_hand_back(self):
        for gate in ("flow", "outside"):
            with self.subTest(gate=gate):
                r = run_fault("base", (), gate)
                self.setup_ok(r, gate)
                on, off, end = r.mark("on"), r.mark("off"), r.mark("end")
                self.assertEqual([x for x in cs(r, on, off) if x[1] != 10.0], [], "SAT sent a CS other than 10 between the hand-back and the fault stop")
                after = [x for _, x in wire(r, off, end)]
                self.assertEqual(len([x for x in after if x.startswith("CS=") and float(x[3:]) == 0.0]), 1, "not one hand-back after the fault: %r" % after)
                self.assertEqual((after.count("CH=1"), after.count("MM=T")), (1, 1), after)

    def test_the_value_comes_back_during_a_draw(self):
        for gate in GATES:
            with self.subTest(gate=gate):
                r = run_back("base", (), gate)
                self.setup_ok(r, gate)
                on, off, end = r.mark("on"), r.mark("off"), r.mark("end")
                self.assertEqual([x for x in cs(r, on, off) if x[1] != 0.0], [], "SAT sent a CS during the draw that is not a hand-back")
                after = cs(r, off, end)
                self.assertTrue([t for t, v in after if v > 20.0 and t - off <= 62000], "SAT does not heat again after the draw: %r" % after[:4])


class ADrawWithoutAHandBackKeepsItsKeepalive(unittest.TestCase):
    """Entry 232: a PIC drops SAT's CS when no new one comes within about 63 s."""

    def check(self, events, gap):
        r = L.Run(exe(), HEAT[:-1] + ["mark on", "dhw 1"] + events + ["mark off"], env=Q.ENV)
        on, off = r.mark("on"), r.mark("off")
        last = cs(r, 0, on)[-1]
        self.assertGreater(last[1], 20.0, "setup: SAT did not heat before the draw")
        got = cs(r, on, off)
        self.assertEqual({v for _, v in got}, {last[1]}, "the keepalive must repeat the CS from before the draw: %r" % got)
        times = [last[0]] + [t for t, _ in got] + [off]
        self.assertLessEqual(max(b - a for a, b in zip(times, times[1:])), gap, got)

    def test_a_long_draw(self):
        self.check(["runfor 300000"], 32000)

    def test_a_pic_restart_during_the_draw(self):
        """The restart makes the cache invalid until the next hot-water tick sends MM=, so one gap can be a control interval longer."""
        self.check(["runfor 100000", "picrestart", "runfor 200000"], 62000)


class OldCodeGoesRed(unittest.TestCase):
    """RED PROOF: without the fix the CS from before the hand-back is on the wire again."""

    def old_cs(self, r):
        old = cs(r, 0, r.mark("lost"))[-1][1]
        self.assertIn(old, [v for _, v in cs(r, r.mark("on"), r.mark("off"))], "without the fix the old CS did not come back, so this scenario proves nothing")

    def test_fault_and_hot_water(self):
        for gate in ("flow", "outside"):
            with self.subTest(gate=gate):
                self.old_cs(run_fault("nofix", (NO_FIX,), gate))

    def test_back_during_a_draw(self):
        for gate in GATES:
            with self.subTest(gate=gate):
                self.old_cs(run_back("nofix", (NO_FIX,), gate))


if __name__ == "__main__":
    unittest.main()
