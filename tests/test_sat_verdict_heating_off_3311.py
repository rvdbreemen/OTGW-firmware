#!/usr/bin/env python3
"""TASK-3311 (Sergeant D entry 604, answer C; release 2.0.0 by entry 607): the end-of-cycle OVERSHOOT verdict leaves out the flame seconds
after a heating-off, driven through the REAL control loop.

REAL CODE: exactly what tests/test_sat_loop_integration.py compiles (SATcontrol.ino, SATcycles.ino, SATpid.ino whole, the PIC command queue,
the boiler-frame hooks); see that file for the list and for what is stubbed. src/ is never written. The shared driver file
(tests/sat_loop_driver.inc) is not edited: this test patches a text COPY of it, as tests/test_sat_loop_branches.py does, with
  - `runon <ms>`  the burner keeps burning that long after CH=0 reached the boiler (the model's flame otherwise goes out at once; a real
                  boiler runs on, the 29 Nov field case ran on 20 s)
  - `valves 0|1`, `summer 1` the two heating-off paths that are not reachable through the room temperature
  - `snaph <tag>` the marker state.sat.bHeatingOff, the control mode and the control setpoint.

The shared driver sets the master CH-enable bit (0x0100) while CH=1, as a real MsgID 0 frame does (TASK-3737). Without that bit every cycle is
of unknown kind and no verdict runs: the mutant without the marker then does not switch to PWM and its test fails, so this file guards the bit.

SCENARIOS: a continuous burn at the maximum setpoint (cold room), then a heating-off by (1) the cold cutoff (room warm), (2) all valves
closed, (3) summer simmer; the burner runs on 25 s after the heating-off tick. On the code before the fix the 10 C seconds make the
flame-off verdict OVERSHOOT and SAT switches to PWM ("Control mode: PWM (the last cycle overshot)", the field symptom); with the fix the
mode stays continuous.

Mutants (text edits of an in-memory copy of the real source): the marker not set at one site goes red for that site; the marker not cleared
by a normal tick or by the thermal-safe tick leaves it set while the real setpoint is back.

Run: python tests/test_sat_verdict_heating_off_3311.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as I  # noqa: E402  (Run, mutant, driver_with_burn)

_CACHE = {}
_TMP = tempfile.TemporaryDirectory()


def patched_driver():
    d = I.driver_with_burn()
    # an old-vs-fix run: a copy of the firmware without the marker still compiles and reports ho=0
    ho_expr = "(int)state.sat.bHeatingOff" if "bHeatingOff" in B.rd(B.FW / "SATtypes.h") else "0"

    def once(old, new):
        nonlocal d
        assert d.count(old) == 1, "driver patch target must occur exactly once, found %d: %r" % (d.count(old), old)
        d = d.replace(old, new)

    once("static uint32_t g_ticks = 0;", "static uint32_t g_ticks = 0;\nstatic uint32_t g_runOnMs = 0, g_chOffMs = 0;")
    # the run-on clock starts when the boiler is told to stop: CH=0 or a setpoint at the minimum, whichever comes first
    once("  if (!strncmp(line, \"CS=\", 3)) bo.cs = (float)atof(line + 3);",
         "  if (!strncmp(line, \"CS=\", 3)) { const float nc = (float)atof(line + 3); if (bo.cs > 10.5f && nc <= 10.5f && bo.ch) g_chOffMs = g_ms; bo.cs = nc; }")
    once("  else if (!strncmp(line, \"CH=\", 3)) bo.ch = atoi(line + 3) != 0;",
         "  else if (!strncmp(line, \"CH=\", 3)) { const bool nc = atoi(line + 3) != 0; if (bo.ch && !nc && bo.cs > 10.5f) g_chOffMs = g_ms; bo.ch = nc; }")
    once("  } else if (!bo.ch || bo.flow >= bo.cs + bo.hystK) {",
         "  } else if (((!bo.ch || bo.cs <= 10.5f) && (uint32_t)(now - g_chOffMs) >= g_runOnMs) || (bo.ch && bo.cs > 10.5f && bo.flow >= bo.cs + bo.hystK)) {")
    once("    else return 2;",
         '    else if (!strcmp(cmd, "runon")) g_runOnMs = (uint32_t)atoi(a);\n'
         '    else if (!strcmp(cmd, "thermal")) { state.sat.bFallbackActive = atoi(a) != 0; state.sat.iLastKnownRoomMs = g_ms - 8000000UL; }\n'
         '    else if (!strcmp(cmd, "valves")) state.sat.bValvesOpen = atoi(a) != 0;\n'
         '    else if (!strcmp(cmd, "summer")) { settings.sat.bSummerSimmer = true; state.sat.bSummerActive = atoi(a) != 0; }\n'
         '    else if (!strcmp(cmd, "snaph")) ev("STATEH", "%s ho=%d mode=%d final=%.1f flame=%d", a, ' + ho_expr + ',\n'
         '        (int)state.sat.eControlMode, state.sat.fFinalSetpoint, (int)bo.flame);\n'
         "    else return 2;")
    return d


def build(name="base", overrides=None):
    if name in _CACHE:
        return _CACHE[name]
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(B.assemble(driver=patched_driver(), overrides=overrides), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for variant %s:\n%s" % (name, out[-3000:]))
    _CACHE[name] = d / "t.exe"
    return _CACHE[name]


class X(I.Run):
    def snaph(self, tag):
        for t, k, x in self.ev:
            if k == "STATEH" and x.startswith(tag + " "):
                return dict(p.split("=") for p in x.split()[1:]), t
        raise AssertionError("no snaph %s" % tag)


# The burn: a cold room and a cold outside keep continuous mode at the maximum setpoint; 25 s of run-on after the heating-off tick.
BASE = ["runon 25000", "room 5", "outside -10", "run 600000", "snaph pre"]
AFTER = ["run 760000", "snaph post"]
SCRIPTS = {
    "cold_cutoff": BASE + ["room 25", "outside 5"] + AFTER,
    "valves_closed": BASE + ["valves 0"] + AFTER,
    "summer_simmer": BASE + ["outside 25", "summer 1"] + AFTER,
}


def play(exe, key):
    return X(exe, SCRIPTS[key])


def check_no_false_switch(tc, r, key):
    pre, _ = r.snaph("pre")
    tc.assertEqual((pre["mode"], pre["flame"], pre["ho"]), ("1", "1", "0"),
                   "%s: not in a continuous burn before the heating-off: %r\n%s" % (key, pre, r.dump(500000, 620000)))
    # the heating-off reached the boiler (CH=0 on the wire) and the flame ran on: the false seconds exist in this run
    ch0 = r.tx(600000, 760000, "CS=10.0")
    tc.assertTrue(ch0, "%s: no CS=10.0 after the heating-off was provoked\n%s" % (key, r.dump(600000, 700000)))
    t_off = ch0[0][0]
    flame_off = [t for t, x in r.kind("BOILER", 600000, 760000) if x.startswith("flame off")]
    tc.assertTrue(flame_off and flame_off[0] - t_off >= 18000,
                  "%s: the burner did not run on at least 18 s after the heating-off (heating-off CS=10.0 at %d, flame off %r): the scenario would prove nothing"
                  % (key, t_off, flame_off))
    # the verdict at flame off must not have switched to PWM; the mode stays continuous
    modes = [(t, x) for t, x in r.kind("MODE", 600000, 760000)]
    tc.assertEqual(modes, [], "%s: control mode changed after the heating-off (the flame seconds counted as overshoot): %r\n%s"
                   % (key, modes, r.dump(t_off - 2000, 760000, 40)))
    post, _ = r.snaph("post")
    tc.assertEqual(post["mode"], "1", "%s: mode after the flame-off verdict" % key)
    tc.assertEqual(post["ho"], "1", "%s: the marker is set while the heating-off holds" % key)
    tc.assertEqual(float(post["final"]), 10.0, "%s: the heating-off 10 C is what the marker marks" % key)


class HeatingOffVerdict(unittest.TestCase):
    def test_cold_cutoff(self):
        check_no_false_switch(self, play(build(), "cold_cutoff"), "cold_cutoff")

    def test_valves_closed(self):
        check_no_false_switch(self, play(build(), "valves_closed"), "valves_closed")

    def test_summer_simmer(self):
        check_no_false_switch(self, play(build(), "summer_simmer"), "summer_simmer")

    def test_marker_is_cleared_when_a_real_setpoint_is_back(self):
        # heating-off (cold cutoff), then the room is cold again: the first normal tick writes a real control setpoint and clears the marker
        r = X(build(), BASE + ["room 25", "outside 5", "run 700000", "snaph off", "room 5", "outside -10", "run 800000", "snaph back"])
        off, _ = r.snaph("off")
        back, _ = r.snaph("back")
        self.assertEqual(off["ho"], "1")
        self.assertEqual(back["ho"], "0", "the marker is still set while a real control setpoint is sent: real seconds would be left out")
        self.assertGreater(float(back["final"]), 10.0)

    # The thermal safe fallback tick (SATcontrol.ino, `_sat_thermalSafeActive = true`) writes a real control setpoint and returns. Driving it
    # through the real loop needs SAT enabled by the MQTT fallback plus two hours of estimated room temperature (the shared driver has
    # neither), so this is a SOURCE-CONTRACT test: the block that writes it also clears the marker. The loop tests cover the other clear sites.
    THERMAL_BLOCK = re.compile(r"_sat_thermalSafeActive = true;.*?return;", re.S)

    def test_thermal_safe_tick_clears_the_marker_source_contract(self):
        src = B.rd(B.FW / "SATcontrol.ino")
        m = self.THERMAL_BLOCK.search(src)
        self.assertTrue(m, "thermal safe block not found")
        self.assertIn("state.sat.fFinalSetpoint = satThermalSafeSetpoint();", m.group(0))
        self.assertIn("state.sat.bHeatingOff = false;", m.group(0), "the thermal safe tick writes a real setpoint without clearing the marker")

    # ---- mutants: one text edit of the real source each; the scenario assertions must fail on them ----
    def mutant_run(self, key, old, new, name):
        exe = build(name, I.mutant("SATcontrol.ino", old, new))
        return play(exe, key)

    def assert_red(self, key, old, new, name):
        r = self.mutant_run(key, old, new, name)
        with self.assertRaises(AssertionError, msg="the mutant %s did not turn %s red" % (name, key)):
            check_no_false_switch(self, r, key)
        return r

    def test_mutant_marker_not_set_by_the_helper_goes_red_for_all_three_sites(self):
        old = "  state.sat.bHeatingOff = true;\n"
        src = B.rd(B.FW / "SATcontrol.ino")
        if "bHeatingOff = true" not in src:
            self.skipTest("no heating-off marker in this copy of SATcontrol.ino")
        for key in SCRIPTS:
            r = self.assert_red(key, "state.sat.bHeatingOff = true;", "(void)0;", "m_nomark_" + key)
            # the field symptom itself: the verdict at flame off switches to PWM. Without the CH-enable bit in the shared driver no verdict
            # runs and this list stays empty (TASK-3737)
            self.assertIn("2", [x for _, x in r.kind("MODE", 600000, 760000)], "%s: the false seconds did not lead to a switch to PWM" % key)

    def test_mutant_marker_never_cleared_by_the_normal_tick_goes_red(self):
        src = B.rd(B.FW / "SATcontrol.ino")
        old = "  state.sat.bHeatingOff = false;        // TASK-3311: a real control setpoint; the cold cutoff below sets it again with its 10 C\n"
        if old.replace("\n", "\r\n") in src:
            old = old.replace("\n", "\r\n")
        if "bHeatingOff = false;        // TASK-3311" not in src:
            self.skipTest("no heating-off marker in this copy of SATcontrol.ino")
        exe = build("m_noclear", I.mutant("SATcontrol.ino", "state.sat.bHeatingOff = false;        // TASK-3311: a real control setpoint; the cold cutoff below sets it again with its 10 C",
                                          "(void)0;"))
        r = X(exe, BASE + ["room 25", "outside 5", "run 700000", "room 5", "outside -10", "run 800000", "snaph back"])
        back, _ = r.snaph("back")
        self.assertEqual(back["ho"], "1", "the mutant must leave the marker set (that is what makes it a mutant)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
