#!/usr/bin/env python3
"""TASK-3386, ADR-347 (Accepted 2026-12-12): a boiler fault is a fourth full heating-off. The fault stop pauses PWM through
satPwmPauseOnHeaterOff() and sends CS=10, MM = settings.sat.iMaxRelModulation and CH=0 on every tick; the first control tick without the
fault bit ends the pause; the next ON phase waits for the off time counted from the anchor. Register entries 641, 642, 643, 644, 645 (by
number; the register is private).

REAL CODE: the whole SAT control loop of tests/test_sat_loop_integration.py, compiled from src/ (SATcontrol.ino, SATcycles.ino, SATpid.ino) on
a stub clock with a water model for the boiler; the driver patches (fault, boilerst, saves, pwmtrace) are the ones of
tests/test_sat_fault_characterisation_3386.py. Nothing is re-implemented here, src/ is never written. PWM runs from the first control tick at
60 s (SAT_PWMFLAG=1), every scenario acts at 100 s with the ON phase running.

RED ON THE OLD CODE: written before the change; on origin/dev 7745b93f0 the fault block sends no MM and does not pause PWM, so every test
that names MM or the pause fails there (counts in the task notes). Tests marked "guard" (G) pin behaviour that must not change and pass on both.

MUTANTS (text edits of the fixed source, each must turn its test red): no pause call, no MM send, a clear debounce of 45 s, PWM ended
instead of paused. They are built only when the source holds the fix.

Run: python tests/test_sat_fault_pause_3386.py
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_fault_characterisation_3386 as C  # noqa: E402  (driver, build, readers; it imports the loop and pause harnesses)
import test_sat_loop_integration as L  # noqa: E402
import test_sat_pwm_pause_3255 as P  # noqa: E402
import sat_loop_build as B  # noqa: E402

PRE = ["outside 12", "run 100000"]            # the ON phase runs from 60 s; the fault starts at 100 s
FIX_PAUSE = "    satPwmPauseOnHeaterOff();   // ADR-347, TASK-3386 (entries 641, 642)\n"
FIX_MM = "      satSendMM(settings.sat.iMaxRelModulation);   // ADR-347 Decision 1 (entry 641): the configured maximum, like the other three stops\n"
FAULT_COND = "  if (OTcurrentSystemState.SlaveStatus & 0x01) { // Bit 0 = fault indication\n"


def has_fix():
    return FIX_PAUSE in B.rd(B.FW / "SATcontrol.ino")


MUTANTS = {
    "no_pause": [(FIX_PAUSE, "")],
    "no_mm": [(FIX_MM, "")],
    "debounce": [(FAULT_COND, "  static uint32_t _mutFaultMs = 0;\n  if (OTcurrentSystemState.SlaveStatus & 0x01) _mutFaultMs = millis();\n"
                              "  if ((OTcurrentSystemState.SlaveStatus & 0x01) || (_mutFaultMs && (uint32_t)(millis() - _mutFaultMs) < 45000UL)) {\n")],
    "end_pwm": [(FIX_PAUSE, "    satPwmReset(); state.sat.eControlMode = SAT_MODE_CONTINUOUS;   // mutant: PWM ended, not paused\n")],
}


def real():
    return C.real()


def mutant(key):
    if not has_fix():
        raise unittest.SkipTest("the source holds no fix yet: mutants of the fix cannot be built")
    return C.build("fp_" + key, MUTANTS[key])


def run(exe, script, env=None):
    return L.Run(exe, script, env=C.ENV if env is None else env)


def fault_edge(tc, r, fault, label):
    offs = [t for t, x in C.phases(r) if x == "OFF" and fault <= t <= fault + 31000]
    tc.assertTrue(offs, "%s: the ON phase did not become OFF within one control interval of the fault (ADR-347 Decision 2): %r\n%s"
                  % (label, C.phases(r), r.dump(fault, fault + 60000, 30)))
    return offs[0]


# ---- A: fault in the ON phase: pause, MM, flag saved off, off wait after the clear ---------------------------------------------------------
def s_a(exe):
    return run(exe, PRE + ["mark fault", "fault 1", "run 200000", "boilerst fault", "mark clear", "fault 0", "run 1900000", "saves"])


def check_a(tc, r):
    fault, clear = r.mark("fault"), r.mark("clear")
    ph = C.phases(r)
    tc.assertTrue([t for t, x in ph if x == "ON"][:1] and [t for t, x in ph if x == "ON"][0] <= 61000, "setup: no ON phase at 60 s: %r" % ph)
    anchor = fault_edge(tc, r, fault, "A")
    tc.assertEqual([m for _, m in C.modes(r)], [2], "A: the mode stays PWM through the fault stop (entry 642): %r" % C.modes(r))
    mm = r.tx(anchor, clear, "MM=")
    tc.assertTrue(mm and all(x == "MM=100" for _, x in mm), "A: the stop sends MM = the configured maximum (entry 641), got %r\n%s" % (mm, r.dump(fault, fault + 60000, 30)))
    tc.assertTrue(all(abs(float(x[3:]) - 10.0) < 0.05 for _, x in r.tx(anchor, clear, "CS=")), "A: only CS=10 during the stop: %r" % r.tx(anchor, clear, "CS="))
    tc.assertFalse(r.tx(anchor + 2000, clear, "CH=1"), "A: no CH=1 during the stop")
    st, _ = C.boilerst(r, "fault")
    tc.assertEqual((st["mm"], st["ch"]), ("100", "0"), "A: the boiler side holds MM=100 and CH=0 at the end of the stop: %r" % st)
    sv = C.saves(r)
    tc.assertEqual([v for v, _ in sv], [1, 0, 1], "A: PWM flag saved 1 (restore), 0 (pause), 1 (resume), got %r" % sv)
    tc.assertTrue(fault <= sv[1][1] <= clear, "A: the flag went to 0 at %d, not inside the stop [%d, %d]" % (sv[1][1], fault, clear))
    ons = [t for t, x in ph if x == "ON" and t > anchor]
    tc.assertTrue(ons, "A: PWM never resumed after the clear: %r" % ph)
    off_time = P.offt_at(r, anchor)
    tc.assertGreater(anchor + off_time, clear + 5000, "setup: the off time (%d ms from %d) must outlast the stop (clear %d)" % (off_time, anchor, clear))
    tc.assertGreater(ons[0], clear, "A: an ON phase started during the stop: %d <= %d" % (ons[0], clear))
    tc.assertGreaterEqual(ons[0] - anchor, off_time - 100, "A: the next ON phase skipped the off wait (%d ms since the anchor, off time %d)" % (ons[0] - anchor, off_time))


# ---- B: clear and set again at once: no extra ON phase (Decision 4, no debounce, no restart of the off time) -----------------------------
def s_b(exe):
    return run(exe, PRE + ["mark fault", "fault 1", "run 300000", "fault 0", "run 330000", "fault 1", "run 400000", "mark clear", "fault 0", "run 1900000", "saves"])


def check_b(tc, r):
    fault, clear = r.mark("fault"), r.mark("clear")
    anchor = fault_edge(tc, r, fault, "B")
    ph = C.phases(r)
    off_time = P.offt_at(r, anchor)
    ons = [t for t, x in ph if x == "ON" and t > anchor]
    tc.assertTrue(ons, "B: PWM never resumed: %r" % ph)
    tc.assertGreaterEqual(ons[0] - anchor, off_time - 100, "B: an ON phase started %d ms after the anchor, before the off time %d: the clear and set again must not start one" % (ons[0] - anchor, off_time))
    tc.assertEqual([m for _, m in C.modes(r)], [2], "B: PWM stays the mode: %r" % C.modes(r))
    tc.assertEqual([v for v, _ in C.saves(r)][:2], [1, 0], "B: the flag goes to 0 at the first fault tick: %r" % C.saves(r))


# ---- C: fault that starts in continuous: nothing to pause, MM goes out, mode stays continuous (Decision 3) ----------------------------------
def s_c(exe):
    return run(exe, ["outside 12", "run 100000", "mark fault", "fault 1", "run 300000", "boilerst fault", "mark clear", "fault 0", "run 500000"], env={})


def check_c(tc, r):
    fault, clear = r.mark("fault"), r.mark("clear")
    tc.assertEqual([m for t, m in C.modes(r) if t <= clear], [1], "C: continuous stays continuous through the stop: %r" % C.modes(r))
    tc.assertNotIn("ON", [x for t, x in C.phases(r) if t <= clear], "C: continuous starts no PWM phase during the stop")
    mm = r.tx(fault, clear, "MM=")
    tc.assertTrue(mm and all(x == "MM=100" for _, x in mm), "C: the stop sends MM = the configured maximum in continuous too, got %r\n%s" % (mm, r.dump(fault, fault + 60000, 30)))
    st, _ = C.boilerst(r, "fault")
    tc.assertEqual((st["mm"], st["ch"]), ("100", "0"), "C: boiler side MM=100 CH=0: %r" % st)


# ---- D: a restart during the fault comes back in continuous (entry 594: the flag holds 0) ---------------------------------------------------
def s_d(exe):
    return run(exe, PRE + ["mark fault", "fault 1", "run 300000", "saves"])


def check_d(tc, r):
    fault = r.mark("fault")
    sv = C.saves(r)
    flag = [v for v, t in sv if t <= 300000][-1]
    tc.assertEqual(flag, 0, "D: the PWM flag the file holds during the fault is 0 (saved by the pause): %r" % sv)
    # the restart reads the flag run 1 left behind: flag 0 -> the harness boots without SAT_PWMFLAG, flag 1 -> with it (as test_sat_pwm_pause_3255 does)
    r2 = run(real(), ["run 70000"], env=(C.ENV if flag == 1 else {}))
    tc.assertEqual(C.modes(r2)[:1], [(10, 1)], "D: a restart during the fault (flag %d) comes back in continuous" % flag)


# ---- E: hot water keeps priority (entry 643): the stop starts at the first tick after the draw; the pause follows then (guard + red) -------
def s_e(exe):
    return run(exe, PRE + ["fault 1", "mark draw", "dhw 1", "run 250000", "mark drawend", "dhw 0", "run 330000", "mark end"])


def check_e(tc, r):
    draw, drawend, end = r.mark("draw"), r.mark("drawend"), r.mark("end")
    tc.assertEqual(r.tx(draw + 1500, drawend, "CS=10"), [], "E: the fault stop CS=10 is not sent while the draw lasts (hot water first, entry 643): %r" % r.tx(draw, drawend, "CS="))
    cs10 = r.tx(drawend, end, "CS=10")
    tc.assertTrue(cs10 and cs10[0][0] - drawend <= 31000, "E: the stop CS=10 starts within one interval after the draw: %r\n%s" % (cs10[:2], r.dump(drawend, end, 30)))
    offs = [t for t, x in C.phases(r) if x == "OFF" and drawend <= t <= drawend + 31000]
    tc.assertTrue(offs, "E: PWM is paused at the first tick after the draw (ADR-347 Decision 5): %r" % C.phases(r))


# ---- G (guard): status bits other than bit 0 pause nothing, send no stop (entry 645) --------------------------------------------------------
def s_g(exe):
    return run(exe, PRE + ["statusbits 40", "f5 257", "run 400000", "saves"])


def check_g(tc, r):
    tc.assertEqual(r.tx(100000, 400000, "CS=10"), [], "G: no CS=10 for the diagnostic bit and the MsgID 5 flags")
    tc.assertEqual([v for v, _ in C.saves(r)], [1], "G: the PWM flag stays 1, nothing paused: %r" % C.saves(r))
    tc.assertFalse([t for t, x in C.phases(r) if x == "OFF" and 100000 <= t <= 131000], "G: no pause edge: %r" % C.phases(r))


# ---- H: the first control tick without the bit resumes the normal path (entry 644, no debounce) --------------------------------------------
# After the clear the PWM OFF phase sends its own values (MM=0) at the first control tick; the stop MM (100) is replaced at once.
def s_h(exe):
    return run(exe, PRE + ["fault 1", "run 220000", "mark clear", "fault 0", "run 320000", "mark end"])


def check_h(tc, r):
    clear, end = r.mark("clear"), r.mark("end")
    mm = r.tx(clear, end, "MM=")
    tc.assertTrue(mm, "H: no MM= after the clear\n" + r.dump(clear, end, 40))
    tc.assertEqual(mm[0][1], "MM=0", "H: the first MM= after the clear is the PWM OFF phase value, not the stop maximum: %r" % mm[:3])
    tc.assertLessEqual(mm[0][0] - clear, 31000, "H: the normal path resumes within one control interval of the clear (no debounce): %r" % mm[:3])


SCEN = {
    "a_on_phase_fault": (s_a, check_a, ["no_pause", "no_mm", "end_pwm"]),
    "b_quick_clear_and_set": (s_b, check_b, ["no_pause", "end_pwm"]),
    "c_continuous_fault": (s_c, check_c, ["no_mm"]),
    "d_restart_during_fault": (s_d, check_d, ["no_pause"]),
    "e_hot_water_first_then_pause": (s_e, check_e, ["no_pause"]),
    "g_other_status_bits_guard": (s_g, check_g, []),
    "h_resume_first_tick_no_debounce": (s_h, check_h, ["debounce"]),
}


class RealCode(unittest.TestCase):
    """Each scenario on the real source."""


class Mutants(unittest.TestCase):
    """The same check on a mutant of the fixed source: red."""


def _mk_real(key):
    def t(self):
        sc, ck, _ = SCEN[key]
        ck(self, sc(real()))
    return t


def _mk_mut(key, mkey):
    def t(self):
        sc, ck, _ = SCEN[key]
        r = sc(mutant(mkey))
        with self.assertRaises(AssertionError, msg="%s stayed green on mutant %s" % (key, mkey)) as cm:
            ck(self, r)
        print("    red because: " + str(cm.exception).splitlines()[0][:170])
    return t


for _k, (_sc, _ck, _mks) in SCEN.items():
    setattr(RealCode, "test_%s" % _k, _mk_real(_k))
    for _m in _mks:
        setattr(Mutants, "test_%s_mutant_%s_is_red" % (_k, _m), _mk_mut(_k, _m))


if __name__ == "__main__":
    unittest.main()
