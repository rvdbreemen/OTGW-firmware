#!/usr/bin/env python3
"""TASK-3151.4 AC2: rule 15 (heating-failure window) re-tested against the PWM state handling of ADR-305/306.

Rule 15 is unchanged by the mode-switching cleanup; it reads the PWM state through the call site of satDiagEventsStep()
(`d.atMax = atMax || (pwmMode && satPwmInMaxDutyRange())`, `d.bandOff = _sat_tolBandOff`). Real code, nothing re-implemented:
satDiagEventsStep() is cut out of SATcontrol.ino (harness of test_sat_hf_clamp_replay_3362.py) and driven with 30 s rows.

  a  PWM OFF phases keep counting (entry 509, option A): atMax true, CH asked 4 ticks on / 4 off, no band: flagged at 15 min.
  b  a tolerance-band pause restarts the window (entry 501/506): 10 min at the maximum, 10 min band pause, 10 min at the
     maximum with the room still flat: nothing flagged at the 15 min mark of the first stretch, flagged 15 min after resume.
  c  heater-off pause with the mode left at PWM (TASK-3255): the request falls below the maximum (atMax false, CH not asked):
     the window restarts, so 10 + pause + 10 minutes flag nothing.
  d  the call site feeds the PWM state: both lines pinned on the source.

Mutants that must turn a case red: an OFF phase that restarts the window (a); no restart in a band pause (b); no restart
when atMax is false (c); the PWM max-duty term dropped from the call site (d).

    python tests/test_sat_rule15_hf_pwm_state_3151.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_hf_clamp_replay_3362 as H  # noqa: E402

STEP_BAND = "  if (in.bandOff) { _sat_hfSinceMs = 0; return; }"
STEP_ATMAX = "  if (!in.atMax || !in.roomValid) {\n    _sat_hfSinceMs = 0;"
CALL_SITE = "d.atMax = atMax || (pwmMode && satPwmInMaxDutyRange());"


def rows(plan, t0=100000):
    """plan: list of (minutes, atMax, chAsked, bandOff, offPhaseEvery4) ; flat room 20.0 all along."""
    out, i = [], 0
    for minutes, at_max, ch, band, pwm_cycle in plan:
        for _ in range(minutes * 2):
            c = ch if not pwm_cycle else int((i % 8) < 4)
            out.append((t0 + i * 30000, at_max, c, band, 1 if c else 0, 0, 1, "20.00", "55.0", "55.0", "0.00"))
            i += 1
    return out


A = rows([(20, 1, 1, 0, True)])
B = rows([(10, 1, 1, 0, False), (10, 1, 0, 1, False), (10, 1, 1, 0, False)])
C = rows([(10, 1, 1, 0, False), (10, 0, 0, 0, False), (10, 1, 1, 0, False)])


def results(exe):
    return {k: H.run_hf(exe, r)[:2] for k, r in (("a", A), ("b", B), ("c", C))}


class Rule15(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = H.read(H.SAT_INO)
        cls.tmp, cls.exe = H.build_hf(cls.src)
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_pwm_off_phases_keep_counting(self):
        self.assertEqual(H.run_hf(self.exe, A)[:2], (1, 1))

    def test_b_band_pause_restarts_the_window(self):
        self.assertEqual(H.run_hf(self.exe, B)[:2], (0, 0), "30 min with a 10 min pause in the middle: no 15 min window completes")

    def test_c_heater_off_pause_restarts_the_window(self):
        self.assertEqual(H.run_hf(self.exe, C)[:2], (0, 0))

    def test_d_call_site_feeds_the_pwm_state(self):
        t = H.loop_text(self.src)
        self.assertIn(CALL_SITE, t)
        self.assertIn("d.bandOff = _sat_tolBandOff;", t)


class Mutants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = H.read(H.SAT_INO)

    def mutant(self, old, new):
        self.assertIn(old, self.src)
        tmp, exe = H.build_hf(self.src.replace(old, new, 1))
        try:
            if exe is None:
                self.skipTest("no host C++ compiler")
            return results(exe)
        finally:
            tmp.cleanup()

    def test_mutant_off_phase_restarts_the_window(self):
        r = self.mutant(STEP_BAND, "  if (in.bandOff || !in.chAsked) { _sat_hfSinceMs = 0; return; }")
        self.assertEqual(r["a"], (0, 0), "case a goes red on the mutant")

    def test_mutant_band_pause_does_not_restart(self):
        r = self.mutant(STEP_BAND, "  if (in.bandOff) { return; }")
        self.assertNotEqual(r["b"], (0, 0), "case b goes red on the mutant")

    def test_mutant_no_restart_when_below_the_maximum(self):
        r = self.mutant(STEP_ATMAX, "  if (!in.atMax || !in.roomValid) {\n    return;")
        self.assertNotEqual(r["c"], (0, 0), "case c goes red on the mutant")

    def test_mutant_call_site_without_pwm_term(self):
        m = self.src.replace(CALL_SITE, "d.atMax = atMax;")
        self.assertNotIn(CALL_SITE, H.loop_text(m))


if __name__ == "__main__":
    unittest.main(verbosity=2)
