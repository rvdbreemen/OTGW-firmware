#!/usr/bin/env python3
"""TASK-3738 (ADR-374, register entry 697 by number; the register is private): the experimental setting "After a heating stop".

0 (default) = SAT continues in the PWM it paused, 1 = the first control tick with heating on runs in continuous. Seven stops pause PWM: cold
cutoff, all valves closed, summer simmer, boiler fault, and the hand-backs for a missing outside temperature, a missing flow temperature and a
lost OpenTherm link.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino from src/ on a stub
clock, a water model for the boiler) with the driver of tests/test_sat_pwm_handback_3312.py. Added here by text patch, never in src/: the
commands `afterstop`, `fault` and `hour` (the per-hour PWM start counter).

Default unchanged: each stop runs on the code of before (OLD, SATcontrol.ino and SATcycles.ino from git) and on this code, and the whole
event log (commands on the wire, mode and phase changes, saved flags) must be the same, line by line.
NOT COVERED: the real settings file, a real boiler, the web UI.
Run: python tests/test_sat_after_stop_3738.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_handback_3312 as H  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

OLD = "f07e5796e"   # beta.1014, the last commit without the setting
ENV = P.ENV         # the saved flag restores PWM at the start
_TMP = tempfile.TemporaryDirectory()
_CACHE = {}


def driver():
    d = H.driver()
    old = "| (g_dhw ? 0x04 : 0);\n"
    assert d.count(old) == 1
    d = d.replace(old, "| (g_dhw ? 0x04 : 0) | (g_fault ? 0x01 : 0);\n")
    # the stub clock starts at 1000 s: a stamp of 1 ms is not yet older than the 1 h limit this early, so the stamp is put 1 h back instead
    old = 'g_wxOff = true; state.sat.weather.iLastUpdateMs = 1; }\n'
    i = d.index('"wxexpire"')
    j = d.index(old, i)
    d = d[:j] + 'g_wxOff = true; state.sat.weather.iLastUpdateMs = g_ms - 3600001UL; }\n' + d[j + len(old):]
    d = d.replace("static bool g_dhw = false;", "static bool g_dhw = false, g_fault = false;", 1)
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, '    else if (!strcmp(cmd, "afterstop")) settings.sat.iAfterStop = (uint8_t)atoi(a);\n'
                          '    else if (!strcmp(cmd, "fault")) g_fault = atoi(a) != 0;\n'
                          '    else if (!strcmp(cmd, "hour")) ev("HOUR", "%s %u", a, (unsigned)satCycleGetCyclesThisHour());\n' + old)


def old_file(name):
    p = subprocess.run(["git", "show", "%s:src/OTGW-firmware/%s" % (OLD, name)], cwd=str(HERE.parent), capture_output=True)
    if p.returncode != 0:
        raise unittest.SkipTest("commit %s is not in this clone: the old code cannot be compared" % OLD)
    return p.stdout.decode("utf-8").replace("\r\n", "\n")


def exe(name="new", edits=()):
    if name in _CACHE:
        return _CACHE[name]
    files = {f: old_file(f) if name == "old" else B.rd(B.FW / f) for f in ("SATcontrol.ino", "SATcycles.ino")}
    for old, new in ((P.SAVE_HOOK_OLD, P.SAVE_HOOK_NEW),) + tuple(edits):
        assert files["SATcontrol.ino"].count(old) == 1, "edit target must occur exactly once: %r" % old[:90]
        files["SATcontrol.ino"] = files["SATcontrol.ino"].replace(old, new)
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(B.assemble(driver=driver(), overrides=files), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for %s:\n%s" % (name, out[-3000:]))
    _CACHE[name] = d / "t.exe"
    return _CACHE[name]


START = ["outside 12", "run 100000", "mark stop", "hour before"]


def stop(off, on, ms=90000):
    return START + off + ["runfor %d" % ms, "mark back"] + on + ["runfor 40000", "hour after", "runfor 660000", "saves"]


STOPS = {   # the PWM ON phase runs from 60 s; every stop begins at 100 s
    # the request is computed again at 300 s: the cutoff ends there, with the room at 18 C since 220 s ("back" = just before that step)
    "cold cutoff": stop(["room 25", "runfor 120000", "room 18"], [], 70000),
    "valves closed": stop(["valves 0"], ["valves 1"]),
    "summer simmer": stop(["summer 1"], ["summer 0"]),
    "boiler fault": stop(["fault 1"], ["fault 0"]),
    "outside temperature missing": stop(["wxexpire"], ["wxon"]),
    "flow temperature missing": stop(["mute25 1"], ["mute25 0"], 120000),
    "OpenTherm lost": stop(["link 0"], ["link 1"]),
}
HANDBACKS = ("outside temperature missing", "flow temperature missing", "OpenTherm lost")   # CS=0 once, then silence; the others send CS=10
OTHERS = {   # not a stop in the sense of ADR-374: the same in both settings
    # 5 C outside keeps the request (31 C) above the cold setpoint (28 C). At 12 C outside the same warm room is a cold cutoff, so a stop
    "tolerance band": ["outside 5", "run 100000", "room 20.1", "runfor 400000", "mark cold", "room 19.5", "runfor 900000", "saves"],
    "hot-water draw": ["outside 12", "run 100000", "dhw 1", "runfor 120000", "dhw 0", "runfor 900000", "saves"],
    "gateway restart": ["outside 12", "run 900000", "saves"],
}


def play(e, script, setting=None):
    return L.Run(e, ([] if setting is None else ["afterstop %d" % setting]) + script, env=ENV)


def hour(r, tag):
    return [int(x.split()[1]) for _, x in r.kind("HOUR") if x.split()[0] == tag][0]


def saves_until(r, t):
    return [(v, at) for v, at in P.saves(r) if at <= t]


def check_stop(tc, r, name):
    """The scenario reached its stop: PWM paused, the commands of that kind of stop on the wire, the saved flag off."""
    a, back = r.mark("stop"), r.mark("back")
    want = "CS=0" if name in HANDBACKS else "CS=10.0"
    tc.assertIn(want, [x for _, x in r.tx(a, back, "CS=")], "setup: %s did not happen\n%s" % (name, r.dump(a, back, 40)))
    tc.assertTrue([t for t, x in P.phases(r) if x == "OFF" and a <= t <= back], "setup: %s did not pause the ON phase: %r" % (name, P.phases(r)))
    tc.assertEqual([m for t, m in P.modes(r) if t <= back], [2], "%s: the mode must stay PWM during the stop: %r" % (name, P.modes(r)))
    tc.assertEqual([v for v, _ in saves_until(r, back)], [1, 0], "%s: the saved PWM flag is off during the stop: %r" % (name, P.saves(r)))


def check_continuous(tc, r, name):
    back = r.mark("back")
    check_stop(tc, r, name)
    later = [(t, m) for t, m in P.modes(r) if t > back]
    tc.assertTrue(later and later[0][1] == 1, "%s: the first heating start must be in continuous: %r\n%s" % (name, later, r.dump(back, back + 60000, 40)))
    t_c = later[0][0]
    # the first control tick: within one control interval (30 s) after the end of the stop
    tc.assertLessEqual(t_c - back, 31000, "%s: the change to continuous came %d ms after the stop, not on the first tick" % (name, t_c - back))
    # the same tick sends the continuous setpoint and CH=1: no wait for the off time, no tick with 10 C in between
    cs = r.tx(back, t_c + 3000, "CS=")
    heat = [(t, x) for t, x in cs if float(x[3:]) > 10.05]
    tc.assertTrue(heat, "%s: no heating setpoint with the change to continuous: %r\n%s" % (name, cs, r.dump(back, t_c + 5000, 40)))
    cold = [(t, x) for t, x in r.tx(back if name in HANDBACKS else t_c, t_c + 30000) if x in ("CS=10.0", "CH=0")]
    tc.assertFalse(cold, "%s: heating was held off after the resume: %r" % (name, cold))
    tc.assertIn("CH=1", [x for _, x in r.tx(back, t_c + 3000, "CH=")], "%s: no CH=1 with the change to continuous" % name)
    tc.assertFalse([1 for t, x in r.kind("PWMPHASE", back, t_c + 3000) if x == "ON"], "%s: a PWM ON phase started at the resume" % name)
    tc.assertGreaterEqual(hour(r, "before"), 1, "setup: no PWM start was counted before the stop")
    tc.assertGreaterEqual(hour(r, "after"), hour(r, "before"), "%s: the hourly start counter was cleared" % name)


class AfterStop(unittest.TestCase):
    def test_default_is_the_same_as_before_for_all_seven_stops(self):
        for name, script in STOPS.items():
            with self.subTest(name):
                old, new = play(exe("old"), script), play(exe(), script)
                check_stop(self, new, name)
                self.assertEqual(old.ev, new.ev)

    def test_continuous_after_all_seven_stops(self):
        for name, script in STOPS.items():
            with self.subTest(name):
                check_continuous(self, play(exe(), script, 1), name)

    def test_nothing_changes_during_the_stop(self):
        for name, script in STOPS.items():
            with self.subTest(name):
                a, b = play(exe(), script, 0), play(exe(), script, 1)
                self.check_same_stop(a, b, name)

    def check_same_stop(self, a, b, name):
        check_stop(self, a, name)
        back = a.mark("back")
        self.assertEqual([e for e in a.ev if e[0] <= back], [e for e in b.ev if e[0] <= back])
        self.assertEqual(saves_until(a, back), saves_until(b, back), "%s: the saved flag" % name)   # printed at the end of the script, so not in the slice above

    def test_a_second_stop_during_the_first(self):
        s = START + ["valves 0", "runfor 60000", "fault 1", "runfor 40000", "valves 1", "runfor 40000", "mark back", "fault 0", "runfor 40000", "hour after",
                     "runfor 660000", "saves"]
        check_continuous(self, play(exe(), s, 1), "boiler fault")

    def test_a_stop_that_ends_inside_a_tolerance_band_pause(self):
        # the band still holds CH off when the valves open; the heating start after it must be in continuous, with no PWM in between.
        # 0 C outside: in milder weather the cold cutoff, itself a stop, holds CH off next to the band
        s = ["outside 0", "run 100000", "mark stop", "valves 0", "runfor 60000", "room 20.2", "runfor 200000", "mark back", "valves 1", "runfor 120000", "mark cold", "room 19.5", "runfor 300000", "saves"]
        r = play(exe(), s, 1)
        check_stop(self, r, "valves closed")
        back, cold = r.mark("back"), r.mark("cold")
        self.assertFalse(r.tx(back, cold, "CH=1"), "setup: the band did not hold CH off after the stop\n" + r.dump(back, cold, 40))
        self.assertEqual([m for t, m in P.modes(r) if back < t < cold], [1], "the stop was not over while the band held CH off: %r" % P.modes(r))
        ch = r.tx(cold, 10 ** 12, "CH=1")
        self.assertTrue(ch, "heating never came back\n" + r.dump(cold, cold + 100000, 40))
        self.assertEqual([m for t, m in P.modes(r) if back < t <= ch[0][0]], [1], "the heating start was not in continuous: %r" % P.modes(r))
        self.assertFalse([1 for t, x in r.kind("PWMPHASE", back, ch[0][0]) if x == "ON"])

    def test_a_warm_room_in_mild_weather_is_a_cold_cutoff(self):
        # the room is over the band and the request falls under the cold setpoint: that is a stop, so the setting counts
        s = ["outside 12", "run 100000", "room 20.6", "runfor 400000", "room 19.5", "runfor 300000", "saves"]
        a, b = play(exe(), s, 0), play(exe(), s, 1)
        self.assertEqual([v for v, _ in saves_until(b, 500000)], [1, 0], "setup: no stop: %r" % P.saves(b))
        change = [t for t, m in P.modes(b) if m == 1][0]
        self.assertEqual([e for e in a.ev if e[0] < change], [e for e in b.ev if e[0] < change])
        self.assertIn((change, "PWMPHASE", "ON"), a.ev, "the default did not go on in PWM on the same tick")

    def test_the_setting_is_read_at_the_end_of_the_stop(self):
        s = STOPS["valves closed"]
        i = s.index("mark back")
        check_continuous(self, play(exe(), s[:i] + ["afterstop 1"] + s[i:], 0), "switched on during the stop")
        self.assertEqual(play(exe(), s[:i] + ["afterstop 0"] + s[i:], 1).ev, play(exe(), s, 0).ev, "switched off during the stop: the default")

    def test_other_pauses_are_the_same_in_both_settings(self):
        for name, script in OTHERS.items():
            with self.subTest(name):
                a, b = play(exe(), script, 0), play(exe(), script, 1)
                self.assertEqual(P.modes(a)[:1], [(10, 2)], "setup: PWM was not restored")
                if name == "tolerance band":
                    self.assertTrue(a.tx(100000, 500000, "CH=0"), "setup: no pause by the tolerance band\n" + a.dump(100000, 200000, 40))
                    # a stop saves the PWM flag as off: here it stays on, so CH was off for the band alone
                    self.assertEqual([v for v, _ in saves_until(a, a.mark("cold"))], [1], "setup: the scenario holds a real stop: %r" % P.saves(a))
                if name == "hot-water draw":
                    self.assertNotEqual(a.ev, play(exe(), [x for x in script if not x.startswith("dhw")], 0).ev, "setup: the draw changed nothing")
                self.assertEqual(a.ev, b.ev)

    def test_mutants_go_red(self):
        for key, old, new in (
                ("ignored", "  if (settings.sat.iAfterStop == 1) {\n    satSetControlMode(SAT_MODE_CONTINUOUS);", "  if (false) {\n    satSetControlMode(SAT_MODE_CONTINUOUS);"),
                ("later", "    satSetControlMode(SAT_MODE_CONTINUOUS);\n    satNarrate_P(PSTR(\"Heating on after a stop", "    satPwmReset();\n    satNarrate_P(PSTR(\"Heating on after a stop"),
                ("one_tick_late", "  if (settings.sat.iAfterStop == 1) {\n    satSetControlMode", "  static bool s_mut = false;\n  if (settings.sat.iAfterStop == 1 && !s_mut) { s_mut = true; return; }\n  if (settings.sat.iAfterStop == 1) {\n    satSetControlMode")):
            with self.subTest(key):
                r = play(exe("m_" + key, ((old, new),)), STOPS["valves closed"], 1)
                with self.assertRaises(AssertionError):
                    check_continuous(self, r, "valves closed")
        with self.subTest("saves the flag during the stop"):
            x = exe("m_save", (("      satSavePwmEnabled(false);   // TASK-3260 L1", "      satSavePwmEnabled(settings.sat.iAfterStop == 1);   // TASK-3260 L1"),))
            with self.assertRaises(AssertionError):
                self.check_same_stop(play(x, STOPS["valves closed"], 0), play(x, STOPS["valves closed"], 1), "valves closed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
