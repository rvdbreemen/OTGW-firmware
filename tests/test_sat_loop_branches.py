#!/usr/bin/env python3
"""TASK-3301: the branches of the real satControlLoopRun that only source greps reached before (rules 11 to 16 and 26 of the rule to
test map in docs/sat/sat-msgid-inventory.md), driven through the real loop and asserted on what the real code outputs.

REAL CODE: exactly what tests/test_sat_loop_integration.py compiles (SATcontrol.ino, SATcycles.ino, SATpid.ino whole, the PIC command
queue, the boiler-frame hooks); see that file for the list and for what is stubbed. Nothing is re-implemented here and src/ is never written.

NEW HERE: a text-patched COPY of the shared driver (tests/sat_loop_driver.inc is not edited) with
  - `wx 0|1`       the outside temperature source on or off (off: no valid outside temperature)
  - `fault 0|1`    bit 0 of the slave status (MsgID 0), the boiler fault flag
  - `dhw 0|1`      bit 2 of the slave status, a hot-water draw
  - `noignite 0|1` the burner refuses to light (a boiler that does not ignite)
  - `snapx tag`    a second snapshot with the diagnostic-event flags, the tolerance-band input and the cold-cut latch
Each scenario has a mutant: a text edit of an in-memory COPY of the real source that makes the branch behave differently; the assertions
must fail on it and pass on the real source. Run: python tests/test_sat_loop_branches.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as B  # noqa: E402
import test_sat_loop_integration as I  # noqa: E402  (Run, mutant, the compile helper)

_CACHE = {}
_TMP = tempfile.TemporaryDirectory()


def patched_driver():
    d = B.rd(HERE / "sat_loop_driver.inc")

    def once(old, new):
        nonlocal d
        assert d.count(old) == 1, "driver patch target must occur exactly once, found %d: %r" % (d.count(old), old)
        d = d.replace(old, new)

    once("static uint32_t g_ticks = 0;", "static uint32_t g_ticks = 0;\nstatic bool g_fault = false, g_dhw = false, g_noIgnite = false, g_wxOn = true;")
    once("  state.sat.weather.bValid = true; state.sat.weather.iLastUpdateMs = g_ms ? g_ms : 1; state.sat.weather.fTemperature = g_outside;",
         "  if (!g_wxOn) { state.sat.weather.bValid = false; return; }   // TASK-3328: no outside temperature source at all\n"
         "  state.sat.weather.bValid = true; state.sat.weather.iLastUpdateMs = g_ms ? g_ms : 1; state.sat.weather.fTemperature = g_outside;")
    once("OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0);",
         "OTcurrentSystemState.SlaveStatus = (bo.flame ? 0x08 : 0) | (bo.ch ? 0x02 : 0) | (g_fault ? 0x01 : 0) | (g_dhw ? 0x04 : 0);")
    once("    if (bo.ch && bo.cs > bo.flow + 0.5f &&", "    if (!g_noIgnite && bo.ch && bo.cs > bo.flow + 0.5f &&")
    once("    else return 2;",
         '    else if (!strcmp(cmd, "fault")) g_fault = atoi(a) != 0;\n'
         '    else if (!strcmp(cmd, "dhw")) g_dhw = atoi(a) != 0;\n'
         '    else if (!strcmp(cmd, "wx")) g_wxOn = atoi(a) != 0;\n'
         '    else if (!strcmp(cmd, "noignite")) g_noIgnite = atoi(a) != 0;\n'
         '    else if (!strcmp(cmd, "snapx")) ev("STATEX", "%s noIgn=%d noIgnEvents=%u hf=%d tolBandOff=%d tolErr=%.3f coldCut=%d final=%.1f mode=%d", a,\n'
         '        (int)state.sat.bNoIgnition, (unsigned)state.sat.iNoIgnitionEvents, (int)state.sat.bHeatingFailure, (int)_sat_tolBandOff,\n'
         '        (double)(isnan(_sat_tolErr) ? -99.0f : _sat_tolErr), (int)_sat_coldCut, state.sat.fFinalSetpoint, state.sat.eControlMode);\n'
         "    else return 2;")
    return d


def build(name="base", overrides=None):
    key = name
    if key in _CACHE:
        return _CACHE[key]
    d = Path(_TMP.name) / name
    d.mkdir()
    (d / "t.cpp").write_text(B.assemble(driver=patched_driver(), overrides=overrides), encoding="utf-8")
    rc, out = B.cl_compile(d / "t.cpp", d / "t.exe")
    if rc is None:
        raise unittest.SkipTest("no host C++ compiler (MSVC) found")
    if rc != 0:
        raise RuntimeError("host compile failed for variant %s:\n%s" % (name, out[-3000:]))
    _CACHE[key] = d / "t.exe"
    return _CACHE[key]


class X(I.Run):
    def snapx(self, tag):
        for t, k, x in self.ev:
            if k == "STATEX" and x.startswith(tag + " "):
                return dict(p.split("=") for p in x.split()[1:]), t
        raise AssertionError("no snapx %s" % tag)



def mut(name, old, new):
    """A variant of the real source with exactly one text edit; the fixed list MUTANTS names every one (quoted in the task notes)."""
    return build(name, I.mutant("SATcontrol.ino", old, new))


MUTANTS = {
    "fault_skip_removed": ("if (OTcurrentSystemState.SlaveStatus & 0x01) { // Bit 0 = fault indication",
                           "if (false && (OTcurrentSystemState.SlaveStatus & 0x01)) { // Bit 0 = fault indication"),
    "fault_stop_cs_removed": ("      satSendCS(10.0f);   // TASK-1370, TASK-1924: called every tick, an unchanged CS goes out again after about 30 s\n      satSendMM(settings.sat.iMaxRelModulation);   // ADR-347 Decision 1 (entry 641): the configured maximum, like the other three stops\n      satSendCH(0);\n",
                              "      satSendMM(settings.sat.iMaxRelModulation);   // ADR-347 Decision 1 (entry 641): the configured maximum, like the other three stops\n      satSendCH(0);\n"),
    "fault_stop_mm_removed": ("      satSendMM(settings.sat.iMaxRelModulation);   // ADR-347 Decision 1 (entry 641): the configured maximum, like the other three stops\n      satSendCH(0);\n",
                              "      satSendCH(0);\n"),
    "fault_nowx_gate_first": ("\n      if (OTcurrentSystemState.SlaveStatus & 0x01) return false;\n", "\n"),   # the outside gate; the leading newline keeps the flow gate (8 spaces) out of the match
    "dhw_mm_removed": ("if (hasOTCommandInterface()) satSendMMDuringDhw();", "if (false) satSendMMDuringDhw();"),
    "pwm_at_max_exit_removed": ("if (pidOutput >= maxSetpoint && state.sat.eControlMode == SAT_MODE_PWM) {",
                                "if (pidOutput >= maxSetpoint + 1000.0f && state.sat.eControlMode == SAT_MODE_PWM) {"),
    "cold_override_not_minimum": ("    finalSetpoint = SAT_MIN_SETPOINT;\n    state.sat.fFinalSetpoint = finalSetpoint;\n    satPwmPauseOnHeaterOff();",
                                  "    finalSetpoint = SAT_MIN_SETPOINT + 7.0f;\n    state.sat.fFinalSetpoint = finalSetpoint;\n    satPwmPauseOnHeaterOff();"),
    "tol_input_sign_flipped": ("satToleranceMaxError(roomValid, satPidError(effectiveTarget, roomTemp),",
                              "satToleranceMaxError(roomValid, -satPidError(effectiveTarget, roomTemp),"),
    "diag_ch_never_asked": ("d.chAsked = !coldCutoff &&", "d.chAsked = false && !coldCutoff &&"),
    "diag_never_at_max": ("d.atMax = atMax ||", "d.atMax = false && atMax ||"),
}


def real():
    return build()


def variant(key):
    return mut(key, *MUTANTS[key])


# ---- scenarios: a function of (exe) -> Run; the check functions raise AssertionError on a wrong output ------------------------------
# All scenarios start from the loop's own boot (60 s of silence, then continuous), reach PWM at 510 s on the steady low load of the
# integration test (S1) and act on it at 700 s (PWM ON phase running, flow held at the request).

def run(exe, script):
    return X(exe, script)


def s_fault(exe):
    return run(exe, ["run 700000", "snapx pre", "fault 1", "run 830000", "snapx fault", "fault 0", "run 1500000", "snapx post"])


def check_fault(tc, r):
    pre, _ = r.snapx("pre")
    tc.assertEqual(pre["mode"], "2", "not in PWM before the fault")
    # TASK-3328 (entries 606, 623, 625): a boiler fault stops the boiler. From the first control tick after the flag (SAT interval 30 s,
    # 735 s) to the end of the fault SAT sends CS=10 and CH=0 every tick and never CH=1 (the 60 s repair of the normal path would send CH=1)
    win = (735000, 830000)
    cs = r.tx(*win, "CS=")
    tc.assertTrue(cs, "no CS= while the boiler fault flag is set\n" + r.dump(700000, 830000))
    tc.assertTrue(all(x == "CS=10.0" for _, x in cs), "a CS other than 10.0 while the fault flag is set: %r" % cs)
    ch = r.tx(*win, "CH=")
    tc.assertTrue(ch, "no CH= while the boiler fault flag is set\n" + r.dump(700000, 830000))
    tc.assertTrue(all(x == "CH=0" for _, x in ch), "CH=1 sent while the boiler fault flag is set: %r" % ch)
    # TASK-3386, ADR-347 (entries 641, 642): the stop also sends the configured maximum MM and pauses PWM (the mode stays PWM, the ON phase becomes OFF)
    mm = r.tx(*win, "MM=")
    tc.assertTrue(mm and all(x == "MM=100" for _, x in mm), "MM other than the configured maximum (or none) while the fault flag is set: %r" % mm)
    fault, _ = r.snapx("fault")
    tc.assertEqual(fault["mode"], "2", "the control mode changed during the fault stop (PWM is paused, not ended)")
    # the fault is gone at 830 s: the normal path runs at the next tick (840 s), still in the paused OFF phase (MM=0 of the OFF phase replaces the stop MM);
    # CH=1 comes with the next ON phase, which waits for the off time counted from the anchor of the pause (720 s)
    tc.assertTrue(r.tx(830000, 871000, "MM=0"), "no OFF-phase MM=0 within one tick after the fault flag was cleared\n" + r.dump(830000, 960000))
    on = [t for t, x in r.kind("PWMPHASE") if x == "ON" and t > 830000]
    tc.assertTrue(on, "no ON phase after the fault flag was cleared\n" + r.dump(830000, 1500000, 40))
    ch1 = r.tx(830000, 1500000, "CH=1")
    tc.assertTrue(ch1 and ch1[0][0] >= on[0], "CH=1 before the next ON phase: %r vs ON at %d" % (ch1[:2], on[0]))
    tc.assertGreater(on[0], 840000 + 60000, "the next ON phase must wait for the off time after the pause anchor")
    tc.assertEqual(r.tx(735000, 830000, "CH=1"), [], "CH=1 inside the fault window")


def s_fault_nowx(exe):
    # the fault flag is in the status first (the driver sends the status frame every 1 s), then every outside temperature source goes (entry 629: the fault wins over the hand-back)
    return run(exe, ["run 700000", "snapx pre", "fault 1", "run 702000", "wx 0", "run 830000", "snapx fault", "fault 0", "run 960000", "snapx post"])


def check_fault_nowx(tc, r):
    pre, _ = r.snapx("pre")
    tc.assertEqual(pre["mode"], "2", "not in PWM before the fault")
    win = (735000, 830000)
    cs = r.tx(*win, "CS=")
    tc.assertTrue(cs and all(x == "CS=10.0" for _, x in cs),
                  "entry 629: CS=10.0 every tick while the fault flag is set and the outside temperature is missing: %r\n" % cs + r.dump(700000, 830000))
    ch = r.tx(*win, "CH=")
    tc.assertTrue(ch and all(x == "CH=0" for _, x in ch), "entry 629: CH=0 every tick during the fault: %r\n" % ch + r.dump(700000, 830000))
    tc.assertEqual(r.tx(700000, 830000, "MM=T"), [], "the outside-temperature hand-back ran during the fault\n" + r.dump(700000, 830000))
    tc.assertEqual(r.tx(700000, 830000, "CS=0"), [], "CS=0 (hand-back) during the fault")
    # the fault is gone at 830 s and the outside temperature is still missing: the hand-back follows (CS=0, CH=1, MM=T)
    tc.assertTrue(r.tx(830000, 960000, "CS=0"), "no hand-back (CS=0) after the fault cleared with the outside temperature still missing\n" + r.dump(830000, 960000))
    tc.assertTrue(r.tx(830000, 960000, "MM=T"), "no hand-back (MM=T) after the fault cleared\n" + r.dump(830000, 960000))


# TASK-3386 review note (c), ADR-347 Decision 5 (entry 643): a hot-water draw that starts while the fault stop already runs. The draw branch runs first
# (MM=100 of the draw path, the keepalive CS), the stop CS=10/CH=0 continues at the first tick after the draw, PWM stays paused through all of it.
def s_fault_dhw(exe):
    return run(exe, ["run 700000", "snapx pre", "fault 1", "run 760000", "dhw 1", "run 850000", "snapx draw", "dhw 0", "run 950000", "snapx post"])


def check_fault_dhw(tc, r):
    pre, _ = r.snapx("pre")
    tc.assertEqual(pre["mode"], "2", "not in PWM before the fault")
    tc.assertEqual([t for t, x in r.kind("PWMPHASE") if x == "ON" and t > 700000], [], "an ON phase started while the stop and the draw run (PWM stays paused)")
    tc.assertTrue(r.tx(720000, 760000, "MM=100"), "the stop sent no MM=100 before the draw started (ADR-347 Decision 1)\n" + r.dump(700000, 770000))
    mm = r.tx(720000, 950000, "MM=")
    tc.assertTrue(mm and all(x == "MM=100" for _, x in mm), "MM other than the configured maximum during the stop and the draw: %r" % mm)
    tc.assertEqual(r.tx(720000, 950000, "CH=1"), [], "CH=1 while the fault stop and the draw run")
    ch = r.tx(850000, 881000, "CH=0")
    tc.assertTrue(ch, "the stop CH=0 did not resume within one tick after the draw ended\n" + r.dump(850000, 900000))
    draw, _ = r.snapx("draw")
    tc.assertEqual(draw["mode"], "2", "the control mode changed during the draw inside the fault stop")


# TASK-3386 review note (c), ADR-344 + ADR-347: the fault starts DURING a running outside-temperature hand-back. The hand-back (PWM paused since 700 s) ends,
# the stop sends CS=10, MM=100, CH=0 every tick, PWM stays paused; when the fault clears with the outside temperature still missing the hand-back goes out again.
def s_fault_in_handback(exe):
    return run(exe, ["run 700000", "snapx pre", "wx 0", "run 900000", "snapx hb", "fault 1", "run 1000000", "snapx fault", "fault 0", "run 1250000", "snapx post"])


def check_fault_in_handback(tc, r):
    pre, _ = r.snapx("pre")
    tc.assertEqual(pre["mode"], "2", "not in PWM before the hand-back")
    tc.assertTrue(r.tx(700000, 701000, "CS=0") and r.tx(700000, 702000, "MM=T"), "setup: the outside-temperature hand-back did not run at 700 s\n" + r.dump(700000, 705000))
    win = (901000, 1000000)
    cs = r.tx(*win, "CS=")
    tc.assertTrue(cs and all(x == "CS=10.0" for _, x in cs), "CS=10.0 every tick during the fault inside the hand-back: %r" % cs)
    mm = r.tx(*win, "MM=")
    tc.assertTrue(mm and all(x == "MM=100" for _, x in mm), "MM = the configured maximum (not MM=T) during the fault inside the hand-back: %r" % mm)
    tc.assertEqual(r.tx(*win, "MM=T"), [], "the hand-back MM=T went out during the fault")
    ch = r.tx(*win, "CH=")
    tc.assertTrue(ch and all(x == "CH=0" for _, x in ch), "CH=0 during the fault inside the hand-back: %r" % ch)
    tc.assertEqual([t for t, x in r.kind("PWMPHASE") if x == "ON" and t > 700000], [], "an ON phase started: PWM stays paused through the hand-back and the fault")
    fault, _ = r.snapx("fault")
    tc.assertEqual(fault["mode"], "2", "the control mode changed (PWM is paused, not ended)")
    tc.assertTrue(r.tx(1000000, 1031000, "CS=0") and r.tx(1000000, 1031000, "MM=T"),
                  "the hand-back did not go out again within one tick after the fault cleared\n" + r.dump(1000000, 1040000))


def s_dhw(exe):
    return run(exe, ["run 700000", "snapx pre", "snap pre", "dhw 1", "run 790000", "snapx dhw", "dhw 0", "run 880000", "snapx post"])


def check_dhw(tc, r):
    pre, _ = r.snapx("pre")
    tc.assertEqual(pre["mode"], "2", "not in PWM before the draw")
    # PWM sends MM=0 (gas boiler); the draw sends MM=100 once (satSendMMDuringDhw), CH= is not sent, CS= only repeats the held request
    tc.assertTrue(r.tx(700000, 790000, "MM=100"), "no MM=100 during the hot-water draw\n" + r.dump(700000, 790000))
    tc.assertEqual(r.tx(700000, 790000, "MM=0"), [], "MM=0 sent during the draw")
    tc.assertEqual(r.tx(725000, 790000, "CH="), [], "CH= sent during the draw\n" + r.dump(700000, 790000))
    held = float(r.snap("pre")[0]["lastCS"])
    for t, x in r.tx(700000, 790000, "CS="):
        tc.assertAlmostEqual(float(x[3:]), held, places=1, msg="CS= changed during the draw: %s at %d" % (x, t))
    # after the draw the PWM MM=0 returns
    tc.assertTrue(r.tx(790000, 880000, "MM=0"), "MM=0 did not return after the draw\n" + r.dump(790000, 880000))


def s_atmax(exe):
    return run(exe, ["run 700000", "snapx pre", "room 5", "outside -10", "run 800000", "snapx post"])


def check_atmax(tc, r):
    pre, _ = r.snapx("pre")
    tc.assertEqual(pre["mode"], "2", "not in PWM before the demand rose")
    modes = [(t, x) for t, x in r.kind("MODE") if t > 700000]
    tc.assertTrue(modes and modes[0][1] == "1" and modes[0][0] < 760000,
                  "PWM did not exit to continuous within 60 s of a demand at the maximum: %r\n%s" % (modes, r.dump(700000, 800000)))
    post, _ = r.snapx("post")
    tc.assertEqual(post["mode"], "1")


def s_cold(exe):
    return run(exe, ["run 200000", "snapx before", "room 24", "outside 20", "run 400000", "snapx cold"])


def check_cold(tc, r):
    b, _ = r.snapx("before")
    tc.assertEqual((b["coldCut"], b["mode"]), ("0", "1"))
    c, _ = r.snapx("cold")
    tc.assertEqual(c["coldCut"], "1", "the cold cutoff did not latch: %r" % c)
    tc.assertEqual(float(c["final"]), 10.0, "final setpoint is not SAT_MIN_SETPOINT in the cold cutoff: %r" % c)
    tc.assertTrue(r.tx(200000, 400000, "CS=10.0"), "CS=10.0 not on the wire\n" + r.dump(200000, 300000))
    tc.assertTrue(r.tx(200000, 400000, "CH=0"), "CH=0 not on the wire\n" + r.dump(200000, 300000))
    tc.assertEqual([x for t, x in r.tx(215000, 400000, "CS=") if x != "CS=10.0"], [], "a CS other than the minimum while cold cut")


def s_tol(exe):
    return run(exe, ["run 200000", "room 19.5", "run 260000", "snapx lo", "room 20.8", "run 330000", "snapx hi"])


def check_tol(tc, r):
    lo, _ = r.snapx("lo")
    hi, _ = r.snapx("hi")
    # target 20.0: a room below it is a positive error (the band input is target minus room), a room above it a negative one;
    # the room is smoothed, so the numbers are ranges, the sign is the test
    tc.assertTrue(0.2 < float(lo["tolErr"]) < 0.6, "band input for a room below the target: %r" % lo)
    tc.assertTrue(-0.9 < float(hi["tolErr"]) < -0.3, "band input for a room above the target: %r" % hi)
    tc.assertEqual(lo["tolBandOff"], "0")
    tc.assertEqual(hi["tolBandOff"], "1", "a room above the band did not pause heating: %r" % hi)


def s_noign(exe):
    return run(exe, ["noignite 1", "run 100000", "snapx t100", "run 330000", "snapx t330"])


def check_noign(tc, r):
    a, _ = r.snapx("t100")
    b, _ = r.snapx("t330")
    tc.assertEqual((a["noIgn"], b["noIgn"], b["noIgnEvents"]), ("0", "1", "1"),
                   "no-ignition event: %r %r" % (a, b))


def s_hf(exe):
    return run(exe, ["room 5", "outside -10", "run 600000", "snapx t600", "run 1500000", "snapx t1500"])


def check_hf(tc, r):
    a, _ = r.snapx("t600")
    b, _ = r.snapx("t1500")
    tc.assertEqual((a["hf"], b["hf"]), ("0", "1"), "heating-failure event: %r %r" % (a, b))


SCENARIOS = {   # key -> (scenario, check, mutant key)
    "fault": (s_fault, check_fault, "fault_skip_removed"),
    "fault_cs": (s_fault, check_fault, "fault_stop_cs_removed"),
    "fault_nowx": (s_fault_nowx, check_fault_nowx, "fault_nowx_gate_first"),
    "fault_mm": (s_fault, check_fault, "fault_stop_mm_removed"),
    "fault_dhw": (s_fault_dhw, check_fault_dhw, "fault_stop_mm_removed"),
    "fault_in_handback": (s_fault_in_handback, check_fault_in_handback, "fault_stop_mm_removed"),
    "dhw": (s_dhw, check_dhw, "dhw_mm_removed"),
    "atmax": (s_atmax, check_atmax, "pwm_at_max_exit_removed"),
    "cold": (s_cold, check_cold, "cold_override_not_minimum"),
    "tol": (s_tol, check_tol, "tol_input_sign_flipped"),
    "noign": (s_noign, check_noign, "diag_ch_never_asked"),
    "hf": (s_hf, check_hf, "diag_never_at_max"),
}


class RealCode(unittest.TestCase):
    """Each branch on the real source: green."""


class MutantsRed(unittest.TestCase):
    """Each branch on a mutant of the real source: the same check goes red (assertion), so it tests the branch and not a source grep."""


def _mk_real(key):
    def t(self):
        sc, ck, _ = SCENARIOS[key]
        ck(self, sc(real()))
    return t


def _mk_mut(key):
    def t(self):
        sc, ck, mk = SCENARIOS[key]
        r = sc(variant(mk))
        with self.assertRaises(AssertionError, msg="the %s scenario stayed green on mutant %s" % (key, mk)):
            ck(self, r)
    return t


for _k in SCENARIOS:
    setattr(RealCode, "test_%s_real" % _k, _mk_real(_k))
    setattr(MutantsRed, "test_%s_mutant_is_red" % _k, _mk_mut(_k))


if __name__ == "__main__":
    unittest.main()
