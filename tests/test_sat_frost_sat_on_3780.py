#!/usr/bin/env python3
"""TASK-3780 (ADR-381, register entry 700): the frost guard also acts while SAT is in control and asks for no heat.

REAL CODE: the whole SAT control loop (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub clock, a water model for the boiler, the real
command queue), built by the helpers of tests/test_sat_frost_flow_handback_3336.py. Added by text patch, never in src/: the driver commands
`target`, `saton`, `satoff`, `noroom` (the external sensor stops and its last value is gone) and `probe` (which reason SAT has for no heat, its own
setpoint, the guard, the counters of the diagnostics).
Old-vs-new: in a tree before TASK-3780 state.sat.bNoHeatAsked does not exist; nothing here reads it, so that code compiles and its behaviour goes red.
Marked "green on both" are the tests that guard against a wrong repair.
NOT COVERED: OT-Direct (the commands travel over the PIC transport of the harness), a real boiler, the web page.
Run: python tests/test_sat_frost_sat_on_3780.py
"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_frost_flow_handback_3336 as F  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

SAT_INO = HERE.parent / "src" / "OTGW-firmware" / "SATcontrol.ino"
_exe = {}


def driver():
    d = F.driver()
    old = "    else return 2;"
    assert d.count(old) == 1
    d = d.replace(old, """    else if (!strcmp(cmd, "target")) settings.sat.fTargetTemp = (float)v;
    else if (!strcmp(cmd, "maxuser")) settings.sat.fMaxTSetUser = (float)v;
    else if (!strcmp(cmd, "coeff")) settings.sat.fHeatingCurveCoeff = (float)v;
    else if (!strcmp(cmd, "saton")) settings.sat.bEnabled = true;
    else if (!strcmp(cmd, "satoff")) settings.sat.bEnabled = false;
    else if (!strcmp(cmd, "iface")) g_noInterface = v == 0;      // 0: no command interface, as on a board without a PIC
    else if (!strcmp(cmd, "noroom")) { g_extRoom = NAN; g_muteTr = true; settings.sat.bUseExternalTemp = false; }
    else if (!strcmp(cmd, "probe")) ev("PROBE", "%s guard=%d trip=%d cold=%d band=%d summer=%d valves=%d final=%.1f bActive=%d cycles=%lu noign=%lu st=%d ch=%u",
      a, (int)state.sat.bFrostGuardActive, (int)state.sat.bSafetyTripped, (int)satColdCutActive(), (int)_sat_tolBandOff, (int)(state.sat.bSummerActive && settings.sat.bSummerSimmer),
      (int)state.sat.bValvesOpen, state.sat.fFinalSetpoint, (int)state.sat.bActive, (unsigned long)state.sat.iCycleCount,
      (unsigned long)state.sat.iNoIgnitionEvents, (int)state.sat.eFrostGuardState, (unsigned)state.sat.iLastSentCH);
""" + old)
    # AC5: the gateway had power for a while before initSAT(): the boot clock is ahead, the first message to the boiler is not
    old = "  initSAT();\n"
    assert d.count(old) == 1
    return d.replace(old, '  if (getenv("T_UP")) g_upAhead = (uint32_t)atoi(getenv("T_UP"));\n  (void)platformUptimeSeconds();   // the boot clock starts here, not at its first use\n' + old)


UPTIME_OLD = "static uint32_t platformUptimeSeconds() {"
INTERFACE_OLD = "static bool hasOTCommandInterface() { return true; }"


def exe(name="base", edits=()):
    if name not in _exe:
        keep, asm = P.driver, P.B.assemble

        def assemble(driver=None, overrides=None):
            cpp = asm(driver=driver, overrides=overrides)
            assert cpp.count(INTERFACE_OLD) == 1
            cpp = cpp.replace(INTERFACE_OLD, "static bool g_noInterface = false;\nstatic bool hasOTCommandInterface() { return !g_noInterface; }")
            i = cpp.index(UPTIME_OLD)
            j = cpp.index("\n}\n", i) + 3
            body = cpp[i:j].replace(UPTIME_OLD, "static uint32_t upFromInit() {")
            return cpp[:i] + "static uint32_t g_upAhead = 0;\n" + body + "static uint32_t platformUptimeSeconds() { static const uint32_t first = upFromInit(); return upFromInit() - first + g_upAhead; }\n" + cpp[j:]
        P.driver, P.B.assemble = driver, assemble
        try:
            _exe[name] = P.build("frost3780_" + name, edits)
        finally:
            P.driver, P.B.assemble = keep, asm
    return _exe[name]


def run(*script, name="base", env=None):
    return L.Run(exe(name), list(script), env=dict(F.ENV, **(env or {})))


def probes(r):
    out = {}
    for _, x in r.kind("PROBE"):
        tag, rest = x.split(" ", 1)
        out[tag] = {k: float(v) for k, v in re.findall(r"(\w+)=(-?[\d.]+)", rest)}
    return out


def cs(r, a, b):
    return [v for _, v in F.cs_values(r, a, b)]


def ch(r, a, b):
    return [x for _, x in r.tx(a, b, "CH=")]


# How SAT is brought to each state without a request, and what the probe must show there
STATES = {
    "cold": (["outside 8", "target 5"], lambda p: p["cold"] == 1),
    "band": (["outside -30", "coeff 6", "target 5"], lambda p: p["band"] == 1 and (p["cold"] == 0 or p["guard"] == 0)),   # at 5.9 the band alone, own CS above 30
    "summer": (["outside 8", "target 20", "summer 1"], lambda p: p["summer"] == 1),
    "valves": (["outside 8", "target 20", "valves 0"], lambda p: p["valves"] == 0),
}


class SatInControl(unittest.TestCase):
    def test_target_5_room_59_cold_cutoff_sends_30_until_7(self):               # AC1
        r = run("outside 8", "target 5", "extroom 5.9", "run 100000", "probe on", "mark a", "runfor 120000", "mark b",
                "extroom 6.9", "runfor 40000", "probe still", "mark c", "extroom 7", "runfor 12000", "probe off", "mark d", "runfor 60000", "mark e")
        p = probes(r)
        self.assertEqual([p[k]["guard"] for k in ("on", "still", "off")], [1, 1, 0], p)
        self.assertEqual(p["on"]["cold"], 1, "setup")
        self.assertEqual(set(cs(r, r.mark("a"), r.mark("c"))), {30.0})
        self.assertEqual(set(ch(r, r.mark("a"), r.mark("c"))) - {"CH=1"}, set())
        self.assertLess(cs(r, r.mark("c"), r.mark("d"))[-1], 30.0, "SAT's own CS is not back within 12 s after 7 C")
        self.assertEqual(ch(r, r.mark("c"), r.mark("d"))[-1:], ["CH=0"])
        self.assertNotIn(30.0, cs(r, r.mark("d"), r.mark("e")))

    def test_each_state_without_a_request(self):                                # AC1, ADR-381 points 1 and 2
        for state, (setup, reached) in STATES.items():
            for room, guard in (("5.9", 1), ("6.5", 0)):
                with self.subTest(state=state, room=room):
                    r = run(*setup, "extroom " + room, "run 400000", "probe p", "mark a", "runfor 100000", "mark b")
                    p = probes(r)["p"]
                    self.assertTrue(reached(p), "setup: not in this state: %r" % p)
                    self.assertEqual(p["guard"], guard, p)
                    got = set(cs(r, r.mark("a"), r.mark("b")))
                    if guard:
                        self.assertTrue(got and min(got) >= 30.0, "CS below 30: %r" % got)
                        self.assertEqual(p["ch"], 1, p)
                    else:
                        self.assertEqual(p["ch"], 0, p)

    def test_only_one_sender_for_ten_minutes(self):                             # ADR-381 point 5
        r = run("outside 8", "target 5", "extroom 5", "run 100000", "mark a", "runfor 600000", "mark b", "probe p")
        self.assertEqual(set(cs(r, r.mark("a"), r.mark("b"))), {30.0})
        self.assertLessEqual(set(ch(r, r.mark("a"), r.mark("b"))), {"CH=1"})
        self.assertLessEqual(len(cs(r, r.mark("a"), r.mark("b"))), 24, "more than one sender repeats CS=30")

    def test_the_heat_of_the_guard_is_not_counted(self):                        # ADR-381 point 7
        r = run("outside 8", "target 5", "extroom 5", "run 100000", "probe a", "runfor 1500000", "probe b", "extroom 8", "runfor 60000", "probe c")
        p = probes(r)
        burns = [x for _, x in r.kind("BOILER") if x.startswith("flame on")]
        self.assertTrue(burns, "setup: no flame in the guard")
        self.assertEqual(p["c"]["cycles"], 0, "a burn of the guard was counted as a cycle: %r" % p)
        self.assertEqual(p["c"]["noign"], 0)
        self.assertLess(p["b"]["final"], 30.0, "SAT's own setpoint was changed")

    def test_the_band_with_the_flame_on_for_ten_minutes(self):                  # ADR-381 point 3
        r = run("outside -30", "coeff 6", "target 5", "extroom 5.9", "run 400000", "probe a", "mark a", "runfor 600000", "probe b", "mark b")
        p = probes(r)
        self.assertEqual([(p[k]["band"], p[k]["cold"], p[k]["guard"]) for k in "ab"], [(1, 0, 1)] * 2, p)
        self.assertNotIn("CH=0", ch(r, r.mark("a"), r.mark("b")))
        got = cs(r, r.mark("a"), r.mark("b"))
        self.assertEqual((min(got) >= 30.0, max(got) > 30.0), (True, True), "SAT keeps its own CS where that is higher: %r" % got)
        self.assertEqual(p["b"]["cycles"], p["a"]["cycles"], p)

    def test_a_request_for_heat_keeps_its_own_values(self):                     # ADR-381 point 3, green on both
        script = ["outside 8", "target 20", "run 300000", "mark a", "runfor 900000", "mark b", "probe p"]
        cold, warm = run("extroom 5", *script), run("extroom 5", *script[:-1])
        self.assertEqual([x for _, x in cold.tx()], [x for _, x in warm.tx()])
        self.assertNotIn(30.0, cs(cold, cold.mark("a"), cold.mark("b")))

    def test_the_off_phase_of_pwm_is_no_reason(self):                           # ADR-381 point 3
        r = run("outside 10", "coeff 1.5", "target 8", "extroom 5.8", "run 1200000", "probe p")
        p, off = probes(r)["p"], [t for t, x in r.kind("PWMPHASE") if x == "OFF" and t > 100000]
        self.assertTrue(off, "setup: no PWM off phase")
        self.assertEqual((p["cold"], p["band"], p["guard"]), (0, 0, 1), p)
        self.assertEqual(set(cs(r, off[0] + 5000, 10 ** 9)), {10.0}, "SAT's own CS of the off phase is not kept")
        self.assertEqual(ch(r, off[0], 10 ** 9)[-1:], ["CH=0"])

    def test_a_lower_maximum_caps_the_30(self):
        r = run("maxuser 25", "outside 8", "target 5", "extroom 5", "run 100000", "mark a", "runfor 60000", "mark b")
        self.assertEqual(set(cs(r, r.mark("a"), r.mark("b"))), {25.0})


class FaultWaterRoom(unittest.TestCase):
    def test_nothing_during_the_fault_stop(self):                               # AC2
        r = run("outside 8", "target 5", "extroom 5", "run 100000", "probe before", "fault 1", "runfor 20000", "probe stop", "mark a", "runfor 120000",
                "mark b", "fault 0", "runfor 40000", "probe after", "mark c")
        p = probes(r)
        self.assertEqual([p[k]["guard"] for k in ("before", "stop", "after")], [1, 0, 1], p)
        self.assertEqual(set(cs(r, r.mark("a"), r.mark("b"))), {10.0})
        self.assertLessEqual(set(ch(r, r.mark("a"), r.mark("b"))), {"CH=0"})
        self.assertEqual(cs(r, r.mark("b"), r.mark("c"))[-1], 30.0)

    def test_a_hot_water_draw_goes_first(self):                                 # ADR-381 point 6: no change during the draw
        r = run("outside 8", "target 5", "extroom 8", "run 100000", "dhw 1", "runfor 40000", "mark a", "extroom 5", "runfor 60000", "mark b", "dhw 0",
                "runfor 40000", "mark c")
        self.assertNotIn(30.0, cs(r, r.mark("a"), r.mark("b")))
        self.assertEqual(cs(r, r.mark("b"), r.mark("c"))[-1:], [30.0])

    def test_no_room_temperature_means_no_guard(self):                          # register entry 460
        r = run("outside 8", "target 5", "extroom 5", "run 100000", "probe a", "noroom 0", "runfor 420000", "probe b")
        p = probes(r)
        self.assertEqual([p["a"]["guard"], p["b"]["guard"]], [1, 0], p)

    def test_the_link_lost_and_back(self):
        r = run("outside 8", "target 5", "extroom 5", "run 100000", "probe a", "link 0", "runfor 120000", "probe lost", "link 1", "runfor 60000", "probe back",
                "mark b", "runfor 60000", "mark c")
        p = probes(r)
        self.assertEqual([p[k]["guard"] for k in ("a", "lost", "back")], [1, 0, 1], p)
        self.assertEqual(set(cs(r, r.mark("b"), r.mark("c"))), {30.0})


class SatOnAndOff(unittest.TestCase):
    def test_a_guard_that_is_on_stays_on_at_65(self):                           # ADR-381 point 8: 6.5 C would not start a new one
        r = run("outside 8", "target 5", "extroom 5.9", "run 100000", "extroom 6.5", "runfor 20000", "probe a", "satoff 1", "runfor 12000", "probe off",
                "mark a", "runfor 60000", "mark b", "saton 1", "runfor 60000", "probe on", "mark c", "runfor 60000", "mark d")
        p = probes(r)
        self.assertEqual([p[k]["guard"] for k in ("a", "off", "on")], [1, 1, 1], p)
        self.assertEqual(set(cs(r, r.mark("a"), r.mark("b"))), {30.0})
        self.assertEqual(set(cs(r, r.mark("c"), r.mark("d"))), {30.0})

    def test_sat_off_sends_30_again_within_an_evaluation(self):
        # at 75 s the guard is on for less than the 30 s of its repeat, so that repeat cannot hide a missing command
        r = run("outside 8", "target 5", "extroom 5", "run 75000", "mark a", "satoff 1", "runfor 12000", "mark b")
        self.assertEqual(cs(r, r.mark("a"), r.mark("b"))[-1:], [30.0], r.tx(r.mark("a"), r.mark("b")))


class AfterASafetyStop(unittest.TestCase):
    """No command interface for five control ticks: SAT stops itself and gives the boiler back until it is switched on again."""
    START = ("outside 8", "target 5", "extroom 5", "run 100000", "probe a", "iface 0", "runfor 400000", "probe stop", "iface 1")

    def test_a_warm_room_ends_the_guard(self):
        r = run(*self.START, "extroom 20", "runfor 60000", "probe warm")
        p = probes(r)
        self.assertEqual([p["a"]["guard"], p["a"]["trip"], p["stop"]["trip"], p["warm"]["trip"]], [1, 0, 1, 1], "setup")
        self.assertEqual(p["warm"]["guard"], 0, "the page says that the guard asks for heat, at 20 C")

    def test_a_cold_room_gets_30_from_the_guard_itself(self):
        r = run(*self.START, "runfor 60000", "mark b", "runfor 120000", "probe cold", "mark c", "extroom 7", "runfor 12000", "probe off", "mark d")
        p = probes(r)
        self.assertEqual([p["cold"]["trip"], p["cold"]["guard"], p["off"]["guard"]], [1, 1, 0], p)
        self.assertEqual(set(cs(r, r.mark("b"), r.mark("c"))), {30.0})
        self.assertGreaterEqual(len(cs(r, r.mark("b"), r.mark("c"))), 3, "no repeat every 30 s")
        self.assertEqual(cs(r, r.mark("c"), r.mark("d")), [0.0])

    def test_a_boiler_fault_after_the_stop_does_not_end_the_guard(self):        # as with SAT off: the fault stop is SAT's, and SAT sends nothing
        r = run(*self.START, "runfor 60000", "fault 1", "runfor 30000", "mark b", "runfor 120000", "probe fault", "mark c")
        p = probes(r)
        self.assertEqual([p["fault"]["trip"], p["fault"]["guard"]], [1, 1], p)
        self.assertEqual(set(cs(r, r.mark("b"), r.mark("c"))), {30.0})
        self.assertEqual(set(ch(r, r.mark("b"), r.mark("c"))), {"CH=1"})


class AfterARestart(unittest.TestCase):                                         # AC5
    def silence(self, r):
        first = [t for t, x in r.tx() if x.startswith(L.SAT_CMDS)]
        self.assertTrue(first, "no command at all")
        self.assertGreaterEqual(first[0], 60000, "a command in the silence")
        on = [t for t, v in F.cs_values(r, 0, 10 ** 9) if v == 30.0]
        self.assertTrue(on, "the guard never started")
        self.assertLessEqual(on[0], 66000, "the guard started %d ms after the first message" % on[0])

    def test_the_guard_waits_with_sat(self):
        self.silence(run("outside 8", "target 5", "extroom 5", "run 90000"))

    def test_the_silence_counts_from_the_first_message(self):                   # powered 40 s before the first message
        self.silence(run("outside 8", "target 5", "extroom 5", "run 90000", env={"T_UP": "40"}))

    def test_the_same_with_sat_handed_back(self):                               # no outside temperature: the guard sends by itself
        self.silence(run("noweather 1", "target 5", "extroom 5", "run 90000", env={"T_UP": "40"}))

    def test_with_sat_off_60_s_after_power_on(self):                            # green on both
        r = run("satoff 1", "extroom 5", "run 60000", env={"T_UP": "40"})
        on = [t for t, v in F.cs_values(r, 0, 10 ** 9) if v == 30.0]
        self.assertTrue(on and 20000 <= on[0] <= 26000, on)


if __name__ == "__main__":
    unittest.main()
