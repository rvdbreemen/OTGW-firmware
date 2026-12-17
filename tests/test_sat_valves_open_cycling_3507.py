#!/usr/bin/env python3
"""TASK-3507: does an external on/off boiler request through sat/valves_open (as Versatile Thermostat's central boiler would send it)
bypass SAT's burner protections? A characterization of the CURRENT behaviour, not a fix.

Background. VTherm 13.0.0-alpha1 (c269d8a) switches a central boiler with a Home Assistant service call when the number of active
devices or their summed power reaches a threshold (feature_central_boiler_manager.py:241). The natural coupling to our firmware is that
service publishing set/<node>/sat/valves_open 1/0 (MQTTstuff.ino _satValvesOpenCmd). While valves_open is false the control tick sends
CS=10, MM and CH=0 and returns (SATcontrol.ino, `if (!state.sat.bValvesOpen)` block in satControlLoopRun), before the tolerance band,
whose stop waits for the 180 s minimum burn (satBandWaitsForMinBurn, tests/test_sat_cold_cut_min_burn.py), and before the PWM start limit.

REAL CODE: the whole SAT loop, PIC queue and boiler-frame hooks of tests/test_sat_loop_integration.py (tests/sat_loop_build.py), nothing
re-implemented. The only addition is a driver command `valves 0|1` that writes state.sat.bValvesOpen, as the MQTT handler does, by text
patch of an in-memory copy of tests/sat_loop_driver.inc (the shared file is not edited).
MODEL LIMITS: the boiler is the first-order model of tests/sat_loop_driver.inc (24 kW, 20 % minimum modulation, 5 K hysteresis cut-off,
60 s minimum off time). Absolute times are the model's; the question here is only whether SAT itself ends a burn early or lets the
starts per hour exceed its own PWM limit. A real boiler's own anti-cycling may hold it off longer; that stays a bench item.

Patterns (VTherm TPI cycle 5 min, over_switch room driving the central boiler):
  baseline  valves_open always 1
  duty50    1 for 150 s, 0 for 150 s
  duty20    1 for 60 s, 0 for 240 s
The scenario warms up 20 min (outside 8 C, room 19 C, target 20 C: real demand), then runs the pattern for 60 min.

Run: python tests/test_sat_valves_open_cycling_3507.py      (prints the measurement table, then the assertions)
"""
import re
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_loop_integration as L  # noqa: E402

B = L.B
WARM_MS = 20 * 60 * 1000
PATTERN_MS = 60 * 60 * 1000
MIN_BURN_S = 180          # SAT's own minimum burn before a band stop (satMinBurnMs for a gas boiler)


def driver_with_valves():
    d = L.driver_with_burn()
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, '    else if (!strcmp(cmd, "valves")) { state.sat.bValvesOpen = atoi(a) != 0; ev("VALVES", "%d", atoi(a)); }\n' + old)


_EXE = {}


def exe():
    if "v" not in _EXE:
        d = Path(L._TMP.name) / "valves3507"
        d.mkdir(exist_ok=True)
        (d / "t.cpp").write_text(B.assemble(driver=driver_with_valves()), encoding="utf-8")
        rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
        if rc is None:
            raise unittest.SkipTest("no host C++ compiler")
        if rc != 0:
            raise RuntimeError("host compile failed:\n" + out[-3000:])
        _EXE["v"] = d / "t.exe"
    return _EXE["v"]


def script(on_s, off_s):
    # `run N` runs until N ms after the start of the program (sat_loop_driver.inc run(untilRelMs)), not for N ms.
    s = ["outside 8", "room 19", "run %d" % WARM_MS, "mark pattern"]
    if off_s == 0:
        s.append("run %d" % (WARM_MS + PATTERN_MS))
    else:
        t = WARM_MS
        while t < WARM_MS + PATTERN_MS:
            t += on_s * 1000
            s += ["valves 1", "run %d" % t]
            t += off_s * 1000
            s += ["valves 0", "run %d" % t]
        s.append("valves 1")
    s.append("snap end")
    return s


def burns(r, t0):
    """Burner ON intervals (start_ms, end_ms) from the model's flame events, limited to the pattern window."""
    out, on = [], None
    for t, x in r.kind("BOILER"):
        if x.startswith("flame on"):
            on = t
        elif x.startswith("flame off") and on is not None:
            if on >= t0:
                out.append((on, t))
            on = None
    return out


def measure(on_s, off_s):
    r = L.Run(exe(), script(on_s, off_s))
    t0 = r.mark("pattern")
    b = burns(r, t0)
    durs = [(e - s) / 1000.0 for s, e in b]
    # Was the flame put out because valves_open went to 0? SAT then sends CS=10 first (the model's flame goes out on CS + hysteresis
    # before the CH=0 line is on the wire), so the burn end is attributed to a VALVES 0 event within one control tick (30 s) plus the
    # PIC queue and echo (10 s), not to a CH=0 line.
    closes = [t for t, x in r.kind("VALVES", t0) if x == "0"]
    short_by_valves = [d for (s, e), d in zip(b, durs) if d < MIN_BURN_S and any(c <= e <= c + 40000 for c in closes)]
    return {"starts": len(b), "min_burn": min(durs) if durs else None, "median_burn": sorted(durs)[len(durs) // 2] if durs else None,
            "short": sum(1 for d in durs if d < MIN_BURN_S), "short_by_valves": len(short_by_valves)}


RESULTS = {}


def results():
    if not RESULTS:
        for name, (on_s, off_s) in (("baseline", (0, 0)), ("duty50", (150, 150)), ("duty20", (60, 240))):
            RESULTS[name] = measure(on_s, off_s)
        print("\nTASK-3507 measurement, 60 min after a 20 min warm-up (model boiler, real SAT loop):")
        print("%-9s %7s %9s %12s %10s %16s" % ("pattern", "starts", "min burn", "median burn", "<180 s", "<180 s by valves"))
        for k, v in RESULTS.items():
            print("%-9s %7d %9s %12s %10d %16d" % (k, v["starts"], v["min_burn"], v["median_burn"], v["short"], v["short_by_valves"]))
    return RESULTS


class ValvesOpenCycling(unittest.TestCase):
    def test_baseline_has_no_burn_cut_short_by_sat(self):
        self.assertEqual(results()["baseline"]["short_by_valves"], 0, results()["baseline"])

    def test_characterization_toggling_valves_open_ends_burns_before_min_burn(self):
        """CURRENT behaviour (pinned so a change shows up): with valves_open toggled by a 5-minute on/off pattern, SAT ends burns
        shorter than its own 180 s minimum burn: the burner goes out within one tick of valves_open going to 0. If TASK-3507's question to Sergeant D leads to a change (option B/C/D), this test is
        expected to flip and must be rewritten with the decision's entry number."""
        r = results()
        self.assertGreater(r["duty20"]["short_by_valves"], 0, r)
        self.assertGreater(r["duty50"]["short_by_valves"], 0, r)

    def test_characterization_toggling_valves_open_exceeds_the_pwm_start_limit(self):
        """CURRENT behaviour: the PWM start limit (3 to 4 starts per rolling hour, SATcontrol.ino satPwmSchedule) does not apply to starts
        that an external valves_open request causes; duty20 gives more starts in one hour than that limit."""
        self.assertGreater(results()["duty20"]["starts"], 4, results())


if __name__ == "__main__":
    unittest.main(verbosity=2)
