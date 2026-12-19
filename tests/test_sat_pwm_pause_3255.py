#!/usr/bin/env python3
"""TASK-3255 (Sergeant D entries 593 and 594, ADR-323): SAT keeps PWM paused through a full heating-off and resumes it after its off time.

Before: the three full heating-off paths (cold cutoff, all valves closed, summer simmer) called satPwmDisableOnHeaterOff(), which set the
control mode to continuous; the next heating start ran in continuous (ADR-305). After (entry 593 B, as SAT 5.1.0 heating_control.py:302,
pwm.py:132-143): the mode stays PWM, an ON phase becomes OFF with its anchor set to now, an OFF phase keeps its anchor, CH 0 / minimum CS /
maximum modulation go out while paused, and when heating returns the normal schedule decides (off time since the anchor, per-hour limit).
Entry 594 (restart in a pause comes back in continuous): the saved PWM flag is written as off while paused.

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py (SATcontrol.ino, SATcycles.ino, SATpid.ino compiled from src/ on
a stub clock, a water model for the boiler). Added here by text patch, never in src/: the driver commands `valves`, `summer`, `dhw`,
`satoff`, an OFFT event (the last PWM off time) on every PWM phase edge, and a log of every value satSavePwmEnabled() is asked to save
(LittleFS is not mounted, so the file itself cannot be read back; the saved value is what the real satPwmSaveStep() decided).
NOT COVERED: the real flash file, the bench narration, a real boiler. The boiler is the model of the shared driver.

Red on the code before TASK-3255: the mode goes to continuous at the stop (MODE 1 event). Green after. Mutants (text edits of an in-memory copy
of the real source): the pause helper skips the off wait, the save step ignores the pause, the schedule runs while paused.
Run: python tests/test_sat_pwm_pause_3255.py
"""
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as L  # noqa: E402

_TMP = tempfile.TemporaryDirectory()
_CACHE = {}
ENV = {"SAT_PWMFLAG": "1"}   # the boot restores PWM (the saved flag stands in for "PWM was enabled before the restart")


def driver():
    d = L.driver_with_burn()
    # an OFFT event (the last PWM off time, ms) on every PWM phase edge: the off wait the schedule used
    old = '    if (ph != pp) { pp = ph; ev("PWMPHASE", "%s", ph < 0 ? "none" : (ph ? "ON" : "OFF")); }\n'
    assert d.count(old) == 1
    d = d.replace(old, '    if (ph != pp) { pp = ph; ev("PWMPHASE", "%s", ph < 0 ? "none" : (ph ? "ON" : "OFF")); ev("OFFT", "%lu", (unsigned long)satPwmLastOffTimeMs()); }\n')
    # a DHW draw: bit 2 of the slave status (the control tick reads it as bDhwActive)
    old = "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0);\n"
    assert d.count(old) == 1
    d = d.replace(old, "  OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_dhw ? 0x04 : 0);\n")
    d = d.replace("static float g_outside = 8.0f, g_room = 20.0f;", "static float g_outside = 8.0f, g_room = 20.0f;\nstatic bool g_dhw = false;", 1)
    old = "    else return 2;"
    assert d.count(old) == 1
    cmds = (
        '    else if (!strcmp(cmd, "valves")) state.sat.bValvesOpen = atoi(a) != 0;\n'
        '    else if (!strcmp(cmd, "dhw")) g_dhw = atoi(a) != 0;\n'
        '    else if (!strcmp(cmd, "summer")) { const bool on = atoi(a) != 0; settings.sat.bSummerSimmer = on; state.sat.bSummerActive = on; g_outside = on ? 30.0f : 12.0f; }\n'
        '    else if (!strcmp(cmd, "satoff")) settings.sat.bEnabled = false;\n'
        '    else if (!strcmp(cmd, "saves")) { for (int i = 0; i < g_saveN; i++) ev("SAVE", "%d at %lu", g_saveV[i], (unsigned long)(g_saveT[i] - g_t0)); }\n')
    return d.replace(old, cmds + old)


SAVE_HOOK_OLD = "static void satSavePwmEnabled(bool enabled)\n{\n"
SAVE_HOOK_NEW = ("static int g_saveV[256]; static uint32_t g_saveT[256]; static int g_saveN = 0;   // test log: every changed value the save step asked for\n"
                 "static void satSavePwmEnabled(bool enabled)\n{\n"
                 "  if ((g_saveN == 0 || g_saveV[g_saveN - 1] != (int)enabled) && g_saveN < 256) { g_saveV[g_saveN] = enabled; g_saveT[g_saveN] = millis(); g_saveN++; }\n")


def build(name, edits=()):
    """Compile one variant (cached): the real SATcontrol.ino with the save log and the given (old, new) edits, each old exactly once."""
    if name in _CACHE:
        return _CACHE[name]
    src = B.rd(B.FW / "SATcontrol.ino")
    for old, new in ((SAVE_HOOK_OLD, SAVE_HOOK_NEW),) + tuple(edits):
        assert src.count(old) == 1, "edit target must occur exactly once, found %d: %r" % (src.count(old), old[:90])
        src = src.replace(old, new)
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(B.assemble(driver=driver(), overrides={"SATcontrol.ino": src}), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for variant %s:\n%s" % (name, out[-3000:]))
    _CACHE[name] = d / "t.exe"
    return _CACHE[name]


def modes(r):
    return [(t, int(x)) for t, x in r.kind("MODE")]


def phases(r):
    return [(t, x) for t, x in r.kind("PWMPHASE")]


def offt_at(r, t):
    return [int(x) for tt, x in r.kind("OFFT") if tt == t][0]


def saves(r):
    return [(int(x.split()[0]), int(x.split()[-1])) for _, x in r.kind("SAVE")]


# ---- scenario: PWM ON phase, then a full heating-off of each kind, then heating back --------------------------------------------------
# t=10 ms the saved flag restores PWM; the first control tick at 60 s starts the ON phase on the plain request (test_sat_loop_integration r2).
SCEN = {
    "cold":   (["outside 12", "run 100000", "mark stop", "room 25", "run 220000", "mark back", "room 20", "run 700000", "saves"], "room"),
    "valves": (["outside 12", "run 100000", "mark stop", "valves 0", "run 140000", "mark back", "valves 1", "run 700000", "saves"], "valves"),
    "summer": (["outside 12", "run 100000", "mark stop", "summer 1", "run 140000", "mark back", "summer 0", "run 700000", "saves"], "summer"),
}


class PauseThroughFullHeatingOff(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = build("base")

    def check(self, kind):
        script, _ = SCEN[kind]
        r = L.Run(self.exe, script, env=ENV)
        stop, back = r.mark("stop"), r.mark("back")
        ph = phases(r)
        ons = [t for t, x in ph if x == "ON"]
        self.assertTrue(ons and ons[0] <= 61000, "setup: no PWM ON phase at the first tick: %r\n%s" % (ph, r.dump(limit=30)))
        # (1) the mode stays PWM: the restore is the only mode event
        self.assertEqual(modes(r), [(10, 2)], "%s: PWM must stay the mode through the heating-off (entry 593 B):\n%s" % (kind, r.dump(stop - 2000, stop + 60000, 40)))
        # (2) the ON phase became OFF at the stop; the next ON phase comes only after the heating is back and the off time passed
        offs = [t for t, x in ph if x == "OFF" and stop <= t < back]
        self.assertTrue(offs, "%s: the ON phase did not end (pause) at the heating-off: %r\n%s" % (kind, ph, r.dump(stop - 2000, back, 40)))
        anchor = offs[0]
        later_on = [t for t in ons if t > anchor]
        self.assertTrue(later_on, "%s: PWM never resumed after the heating came back: %r\n%s" % (kind, ph, r.dump(back, back + 300000, 40)))
        t_on = later_on[0]
        self.assertGreater(t_on, back, "%s: an ON phase started while the heating was off (%d <= %d)" % (kind, t_on, back))
        off_time = offt_at(r, t_on)
        if kind != "cold":   # the cold case resumes at a request so high that the duty is range 5 (off time 0, no wait): the off wait is tested by the other two
            self.assertGreater(off_time, (back - anchor) + 3000, "setup: the pause (%d ms) outlasts the off time (%d ms), the off wait would not be tested" % (back - anchor, off_time))
            self.assertGreaterEqual(t_on - anchor, off_time - 100, "%s: the ON phase after the pause skipped the off wait (%d ms since the anchor, off time %d ms)" % (kind, t_on - anchor, off_time))
        # (3) while paused: CS minimum only, no CH on
        cs = r.tx(anchor, back, "CS=")
        self.assertTrue(all(abs(float(x[3:]) - 10.0) < 0.05 for _, x in cs), "%s: a CS above the minimum went out while paused: %r" % (kind, cs))
        self.assertFalse(r.tx(anchor + 2000, back, "CH=1"), "%s: CH=1 went out while paused" % kind)
        # (4) the saved flag: on at the restore, off for the pause, on again when the pause ends in PWM; one write each (entry 594)
        sv = saves(r)
        self.assertEqual([v for v, _ in sv], [1, 0, 1], "%s: saved PWM flag sequence (value, at ms): %r" % (kind, sv))
        self.assertTrue(stop <= sv[1][1] <= back, "%s: the flag went off at %d, not inside the pause [%d, %d]" % (kind, sv[1][1], stop, back))
        # (5) a restart inside the pause comes back in continuous: the flag the file holds at that moment is 0
        flag_in_pause = [v for v, t in sv if t <= back][-1]
        self.assertEqual(flag_in_pause, 0)
        r2 = L.Run(self.exe, ["run 70000"], env={} if flag_in_pause == 0 else ENV)
        self.assertEqual(modes(r2)[:1], [(10, 1)], "restart inside a pause must come back in continuous (entry 594)")

    def test_cold_cutoff_pauses_pwm(self):
        self.check("cold")

    def test_all_valves_closed_pauses_pwm(self):
        self.check("valves")

    def test_summer_simmer_pauses_pwm(self):
        self.check("summer")

    def test_pause_from_the_off_phase_keeps_its_anchor(self):
        # pause 1 turns the ON phase into OFF (anchor A); heating is back for a moment (the off time has not passed, no ON phase); pause 2
        # starts in the OFF phase and must keep A (pwm.py:132-143). Back after A + the off time, the ON phase follows at the first heating tick:
        # with an anchor moved to the second pause it would wait the whole off time again.
        r = L.Run(self.exe, ["outside 12", "run 100000", "valves 0", "run 140000", "valves 1", "run 250000", "mark stop2", "valves 0",
                             "run 330000", "mark back", "valves 1", "run 600000"], env=ENV)
        stop2, back = r.mark("stop2"), r.mark("back")
        ph = phases(r)
        offs = [t for t, x in ph if x == "OFF"]
        ons = [t for t, x in ph if x == "ON"]
        anchor = [t for t in offs if t > 100000][0]
        off_time = offt_at(r, anchor)
        self.assertEqual([t for t in ons if anchor < t < back], [], "setup: an ON phase started before the second pause ended: %r" % ph)
        self.assertGreater(stop2, anchor, "setup")
        self.assertLess(anchor + off_time, back - 20000, "setup: the off time (%d ms from %d) must be over before the second pause ends (%d)" % (off_time, anchor, back))
        self.assertGreater(stop2 + off_time, back + 40000, "setup: a moved anchor must make the ON phase wait past the end of the window")
        resumed = [t for t in ons if t > back]
        self.assertTrue(resumed, "PWM never resumed: %r %s" % (ph, r.dump(back, back + 200000, 40)))
        self.assertLess(resumed[0] - back, 40000, "the first ON phase after a pause from the OFF phase must follow at once (anchor kept): %d ms" % (resumed[0] - back))
        self.assertEqual([m for m in modes(r) if m[0] <= resumed[0]], [(10, 2)], "PWM must stay the mode: " + r.dump(stop2 - 2000, stop2 + 60000, 40))

    def test_hot_water_during_a_pause_starts_no_pwm_phase(self):
        # a draw while all valves are closed runs the PWM schedule step of the hot-water tick; paused PWM must not start an ON phase there
        r = L.Run(self.exe, ["outside 12", "run 100000", "mark stop", "valves 0", "run 120000", "dhw 1", "run 620000", "mark back", "dhw 0", "run 640000", "snap s"], env=ENV)
        stop, back = r.mark("stop"), r.mark("back")
        ons = [t for t, x in phases(r) if x == "ON" and stop < t < back]
        self.assertEqual(ons, [], "an ON phase started during the pause (hot-water tick): %r" % ons)
        self.assertEqual(modes(r), [(10, 2)])

    def test_continuous_stays_continuous_through_a_heating_off(self):
        r = L.Run(self.exe, ["outside 12", "run 100000", "mark stop", "room 25", "run 200000", "room 20", "run 300000"])
        self.assertEqual([x for _, x in modes(r)][:1], [1], "setup: a boot without the flag is continuous")
        self.assertNotIn(2, [x for _, x in modes(r)], "a heating-off in continuous must stay continuous (nothing to pause): %r" % modes(r))

    def test_switching_sat_off_still_ends_pwm(self):
        r = L.Run(self.exe, ["outside 12", "run 100000", "mark stop", "room 25", "run 130000", "satoff", "run 160000"], env=ENV)
        self.assertIn(0, [x for _, x in modes(r)], "switching SAT off must end PWM (mode OFF): %r\n%s" % (modes(r), r.dump(limit=40)))


class Mutants(unittest.TestCase):
    """Each mutant is an edit of the new code; the check of the same scenario must go red (printed as MUTANT .. RED)."""

    def red(self, name, edits, scen_test):
        exe = build(name, edits)
        t = PauseThroughFullHeatingOff("test_cold_cutoff_pauses_pwm")
        t.exe = exe
        try:
            scen_test(t)
        except AssertionError as e:
            print("\nMUTANT %s RED: %s" % (name, " ".join(str(e).split())[:200]))
            return
        self.fail("mutant %s was not caught" % name)

    def test_m1_pause_skips_the_off_wait(self):
        self.red("m1", [("  _pwm_paused = true;\n", "  _pwm_paused = true; _pwm_entryPending = true;\n")], lambda t: t.check("valves"))

    def test_m2_save_step_ignores_the_pause(self):
        self.red("m2", [("satSavePwmEnabled(state.sat.eControlMode == SAT_MODE_PWM && !_pwm_paused);", "satSavePwmEnabled(state.sat.eControlMode == SAT_MODE_PWM);")],
                 lambda t: t.check("cold"))

    def test_m3_schedule_runs_while_paused(self):
        def scen(t):
            r = L.Run(t.exe, ["outside 12", "run 100000", "mark stop", "valves 0", "run 120000", "dhw 1", "run 620000", "mark back", "dhw 0", "run 640000"], env=ENV)
            stop, back = r.mark("stop"), r.mark("back")
            ons = [x for x in phases(r) if x[1] == "ON" and stop < x[0] < back]
            t.assertEqual(ons, [], "an ON phase started during the pause (hot-water tick): %r" % ons)
        self.red("m3", [("  if (_pwm_paused) return;   // TASK-3255: the schedule does not run while PWM is paused\n", "")], scen)


class Source(unittest.TestCase):
    """AC2: the pause helper replaces satPwmDisableOnHeaterOff() at the three heating-off sites and is not a mode change."""

    src = B.rd(B.FW / "SATcontrol.ino").replace("\r\n", "\n")

    def body(self, sig):
        i = self.src.index(sig)
        return self.src[i:self.src.index("\n}\n", i)]

    def test_the_old_helper_is_gone(self):
        self.assertNotIn("satPwmDisableOnHeaterOff", self.src)

    def test_the_four_sites_call_the_pause_helper(self):
        loop = self.src[self.src.index("void satControlLoopRun"):]
        sites = {
            "summer simmer": ("if (state.sat.bSummerActive && settings.sat.bSummerSimmer) {", "return;"),
            "valves closed": ("if (!state.sat.bValvesOpen) {", "return;"),
            "cold cutoff":   ("if (coldCutoff) {", "\n  }"),
            "boiler fault":  ("if (OTcurrentSystemState.SlaveStatus & 0x01) {", "return;"),   # TASK-3386, ADR-347: the fourth full heating-off
        }
        for name, (start, end) in sites.items():
            blk = loop[loop.index(start):]
            blk = blk[:blk.index(end)]
            self.assertEqual(blk.count("satPwmPauseOnHeaterOff();"), 1, name)
        self.assertEqual(self.src.count("satPwmPauseOnHeaterOff();"), 4, "exactly four call sites (ADR-347 adds the boiler fault stop)")

    def test_the_helper_is_not_a_mode_change_and_arms_no_entry(self):
        h = self.body("static void satPwmPauseOnHeaterOff(bool handBack = false)")
        self.assertNotIn("satSetControlMode(", h)
        self.assertNotIn("_pwm_entryPending = true", h)
        self.assertNotIn("_pwm_entryPending=true", h)


if __name__ == "__main__":
    unittest.main(verbosity=2)
