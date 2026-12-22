#!/usr/bin/env python3
"""TASK-3392 AC2: how often the saved PWM flag (/sat_pwm_state.json) is written per full heating-off.

EXPECTED, from the code, written down before the first run: exactly 2 writes per heating-off, a 0 when PWM pauses (satPwmPauseOnHeaterOff()) and a 1
when the pause ends (satPwmSaveStep() after satPwmResumeAfterHeaterOff()), and none in between however long it lasts, because satSavePwmEnabled()
returns when the value did not change. The same 2 when the OpenTherm link is lost during the pause (ADR-371: the loss finds PWM paused already). None
when SAT runs in continuous mode, and none at a restart that restores PWM.
SEEN: that is what the four paths and the link loss do. The first run showed that the 1 belongs to the resume in PWM, not to the heating coming back:
after 600 s of cold cutoff the request is so high that SAT leaves PWM at the first tick with heating, and then there is only the 0. Outside a
heating-off every change between PWM and continuous is one write too; each write below is tied to its cause for that reason.

REAL CODE: the SAT control loop of tests/test_sat_loop_integration.py with satSavePwmEnabled() and its unchanged-value check from SATcontrol.ino.
STUB: only the file object it opens. The shared harness has no mounted LittleFS, so there every open fails and nothing counts as written; here the
open for writing succeeds and close() logs the text that was printed. The `saves` log of tests/test_sat_pwm_pause_3255.py counts changed requests,
not writes, so it cannot show a double write.
NOT COVERED: the flash itself (LittleFS block writes, wear), a full or failing filesystem, a real boiler.
Run: python tests/test_sat_pwm_flag_writes_3392.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_flow_resume_3036 as T  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402

OPEN = '  File f = LittleFS.open(FPSTR(SAT_PWM_STATE_FILE), "w");\n'
STUB = ("static char g_fwText[256][16]; static uint32_t g_fwAt[256]; static int g_fwN = 0;   // test log: every closed write of the flag file\n"
        "struct CountedFile { char b[16] = {0}; explicit operator bool() const { return true; }\n"
        "  template <class S> size_t print(S s) { snprintf(b, sizeof b, \"%s\", (const char*)s); return strlen(b); }\n"
        "  void close() { if (g_fwN < 256) { strcpy(g_fwText[g_fwN], b); g_fwAt[g_fwN++] = millis(); } }\n"
        "  size_t size() const { return strlen(b); } };\n")
LOAD = "static bool satLoadPwmEnabled()\n{\n"
EDITS = ((LOAD, STUB + LOAD), (OPEN, "  CountedFile f;\n"))
NO_CHECK = ("  if (_sat_pwmSavedFlag == (enabled ? 1 : 0)) return;   // unchanged: no flash write\n", "")
_exe = {}


def driver():
    d = T.driver()
    old = "    else return 2;"
    assert d.count(old) == 1
    return d.replace(old, '    else if (!strcmp(cmd, "writes")) { for (int i = 0; i < g_fwN; i++) ev("FWRITE", "%lu %s", (unsigned long)(g_fwAt[i] - g_t0), g_fwText[i]); }\n' + old)


def exe(name="base", edits=()):
    if name not in _exe:
        keep, P.driver = P.driver, driver
        try:
            _exe[name] = P.build("flagwrites3392_" + name, EDITS + tuple(edits))
        finally:
            P.driver = keep
    return _exe[name]


def writes(r):
    return [(int(x.split()[0]), x.split()[1]) for _, x in r.kind("FWRITE")]


ON, OFF = '{"pwm":1}', '{"pwm":0}'
START = ["outside 12", "run 100000"]        # PWM restored at boot, ON phase from the first control tick at 60 s
LONG = "runfor 600000"                      # 20 control ticks
PATHS = {
    "cold cutoff":   ("room 25", "room 20", "runfor 120000", "runfor 300000"),   # 4 ticks off: PWM resumes; a longer one, see the 600 s case
    "valves closed": ("valves 0", "valves 1", LONG, LONG),
    "summer simmer": ("summer 1", "summer 0", LONG, LONG),
    "fault stop":    ("fault 1", "fault 0", LONG, LONG),
}


def heating_off(stop, back, off=LONG, on=LONG):
    return ["mark stop", stop, off, "mark back", back, on, "mark end"]


class WritesPerHeatingOff(unittest.TestCase):
    def run_it(self, script, env=P.ENV, variant="base", edits=()):
        r = L.Run(exe(variant, edits), START + script + ["writes"], env=env)
        return r, writes(r)

    def check_pair(self, name, r, w):
        self.assertEqual(P.modes(r), [(10, 2)], "setup: SAT left PWM, a later write would not belong to the heating-off: %r" % P.modes(r))
        self.assertEqual([x for _, x in w], [OFF, ON], "%s: expected 2 writes, off then on, got %d: %r" % (name, len(w), w))
        self.assertTrue(r.mark("stop") <= w[0][0] <= r.mark("stop") + 31000, "%s: the off write is not at the start of the heating-off: %r" % (name, w))
        self.assertTrue(r.mark("back") <= w[1][0] <= r.mark("end"), "%s: the on write is not after the heating is back: %r" % (name, w))

    def test_two_writes_per_heating_off(self):
        for name, path in PATHS.items():
            with self.subTest(path=name):
                r, w = self.run_it(heating_off(*path))
                self.check_pair(name, r, w)

    def test_long_cold_cutoff_that_ends_pwm_is_one_write(self):
        r, w = self.run_it(heating_off("room 25", "room 20"))
        back = r.mark("back")
        self.assertEqual([m for t, m in P.modes(r) if t > back], [1], "setup: SAT did not go to continuous after the cutoff: %r" % P.modes(r))
        self.assertEqual([x for _, x in w], [OFF], w)

    def test_two_heating_offs_are_four_writes(self):
        r, w = self.run_it(heating_off(*PATHS["valves closed"]) + heating_off(*PATHS["valves closed"]))
        self.assertEqual([x for _, x in w], [OFF, ON, OFF, ON], w)

    def test_link_lost_during_the_pause_adds_no_write(self):
        stop, back = PATHS["valves closed"][:2]
        r, w = self.run_it(["mark stop", stop, "runfor 60000", "link 0", "runfor 120000", "link 1", "runfor 60000", "mark back", back, LONG, "mark end"])
        self.check_pair("link lost during the pause", r, w)

    def test_continuous_mode_writes_nothing(self):
        for name, path in PATHS.items():
            with self.subTest(path=name):
                r, w = self.run_it(heating_off(*path), env={})
                self.assertEqual([x for t, x in w if t <= r.mark("back") + 31000], [], "%s in continuous mode: %r" % (name, w))
                switches = [t for t, m in P.modes(r) if t > 10]
                self.assertEqual(len(w), len(switches), "%s: a later write without a mode change: %r, %r" % (name, w, P.modes(r)))

    def test_without_the_unchanged_check_it_goes_red(self):
        """RED PROOF: the value check taken out writes on every pass."""
        r, w = self.run_it(heating_off(*PATHS["valves closed"]), variant="nocheck", edits=(NO_CHECK,))
        self.assertGreater(len(w), 100, w[:5])
        with self.assertRaises(AssertionError):
            self.check_pair("mutant", r, w)


if __name__ == "__main__":
    unittest.main()
