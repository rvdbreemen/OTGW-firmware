"""TASK-3260 follow-ups of TASK-3255 (ADR-323, entries 593 and 594), tested on the real SAT control loop and the real end-of-cycle step.

L1  The pause saves the PWM flag as off in the same pass as the pause itself, not one pass later in satPwmSaveStep(). A gate that returns
    between the two passes (OpenTherm link lost, safety trip, restart gate) cannot leave the flag at 1 any more.
    The window is one control pass. The host boiler model replies in 500 ms steps, so the link loss cannot be placed inside it; the test
    therefore checks the property that closes the window: the flag write and the pause have the same timestamp.
    Old-vs-fix: run this file against the SATcontrol.ino of c2be8e028 (TASK-3255, flag written one pass later): L1 goes red.
L2  The narration of the pause and the resume says "the first ON phase" when PWM was entered just before (_pwm_entryPending: no off wait).
T2  The pause helper clears the PWM state of the ON phase it ends (the PWM branch of the former test_the_heater_off_branch_resets).
V1  Documents the verdict path of the bench finding of TASK-3255 (5.1.0, pwm.py:298-306): the flame-off caused by the pause can end with an
    underheat verdict, and then the mode goes to continuous and the saved flag stays 0. The verdict class is injected into the real
    satCycleApplyEndOfCycle() (driver command "verdict"); the classifier itself is not run here (its own tests cover it). No guard that
    skips the verdict exists: that needs Sergeant D (Q-PWMPAUSE1b).
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sat_loop_build as B  # noqa: E402
import test_sat_pwm_pause_3255 as T  # noqa: E402

L = T.L
ENV = T.ENV

PAUSE_SCRIPT = ["outside 12", "run 100000", "mark stop", "room 25", "run 160000", "saves"]


def src():
    return B.rd(B.FW / "SATcontrol.ino").replace("\r\n", "\n")


def body(text, sig, end="\n}\n"):
    i = text.index(sig)
    return text[i:text.index(end, i)]


class FlagOffInThePausePass(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.exe = T.build("base")

    def pause_and_flag_times(self, exe):
        r = L.Run(exe, PAUSE_SCRIPT, env=ENV)
        stop = r.mark("stop")
        offs = [t for t, x in T.phases(r) if x == "OFF" and t >= stop]
        self.assertTrue(offs, "setup: no pause after the stop: %r" % T.phases(r))
        sv = T.saves(r)
        self.assertEqual([v for v, _ in sv], [1, 0], "setup: flag writes (value, at ms): %r" % sv)
        return offs[0], sv[1][1]

    def test_l1_the_flag_goes_off_in_the_pause_pass(self):
        pause_t, flag_t = self.pause_and_flag_times(self.exe)
        self.assertEqual(flag_t, pause_t, "the flag went off at %d, the pause is at %d: the flag follows one pass later, a gate in between can leave it at 1" % (flag_t, pause_t))

    def test_l1_mutant_without_the_save_in_the_helper_is_red(self):
        exe = T.build("l1_mutant", [("      satSavePwmEnabled(false);   // TASK-3260 L1", "      // satSavePwmEnabled(false);   // TASK-3260 L1")])
        pause_t, flag_t = self.pause_and_flag_times(exe)
        self.assertGreater(flag_t, pause_t, "mutant must write the flag later than the pause")
        print("\nMUTANT l1_mutant RED: flag at %d, pause at %d" % (flag_t, pause_t))


class VerdictEndsThePause(unittest.TestCase):
    def test_v1_an_underheat_verdict_of_the_pause_flame_off_ends_pwm_and_the_flag_stays_off(self):
        exe = T.build("base")
        r = L.Run(exe, ["outside 12", "run 100000", "mark stop", "room 25", "run 160000", "verdict underheat_pwm", "run 200000", "saves"], env=ENV)
        stop = r.mark("stop")
        pause = [t for t, x in T.phases(r) if x == "OFF" and t >= stop]
        self.assertTrue(pause, "setup: no pause")
        self.assertEqual(T.modes(r)[0], (10, 2))
        self.assertEqual([m for _, m in T.modes(r)], [2, 1], "PWM was paused, then the verdict took the mode to continuous: %r" % T.modes(r))
        self.assertGreaterEqual(T.modes(r)[1][0], 160000)
        self.assertEqual(T.saves(r)[-1][0], 0, "the saved flag must be off after the verdict: %r" % T.saves(r))
        # a restart now comes back in continuous
        r2 = L.Run(exe, ["run 70000"], env={})
        self.assertEqual(T.modes(r2)[:1], [(10, 1)])

    def test_v1_a_good_verdict_leaves_the_pause_alone(self):
        exe = T.build("base")
        r = L.Run(exe, ["outside 12", "run 100000", "mark stop", "room 25", "run 160000", "verdict good", "run 200000"], env=ENV)
        self.assertEqual([m for _, m in T.modes(r)], [2], "a GOOD verdict must not change the mode: %r" % T.modes(r))


class Source(unittest.TestCase):
    text = src()

    def test_l2_the_narration_depends_on_the_pending_entry(self):
        pause = body(self.text, "static void satPwmPauseOnHeaterOff(bool handBack = false)")
        self.assertIn("_pwm_entryPending ? PSTR(\"PWM paused (heating off), the first ON phase follows when heating is back\")", pause)
        self.assertIn("PSTR(\"PWM paused (heating off), resumes after its off time\")", pause)
        resume = body(self.text, "static void satPwmResumeAfterHeaterOff()")
        self.assertIn("_pwm_entryPending ? PSTR(\"PWM resumes (heating on), the first ON phase starts at once\")", resume)
        self.assertIn("PSTR(\"PWM resumes (heating on), the next ON phase follows the off time\")", resume)

    def test_l1_the_save_sits_in_the_first_pause_call_only(self):
        pause = body(self.text, "static void satPwmPauseOnHeaterOff(bool handBack = false)")
        first = pause[pause.index("if (!_pwm_paused) {"):]
        self.assertIn("satSavePwmEnabled(false);", first[:first.index("satNarrate_P")], "the save belongs to the first call of the pause")
        self.assertEqual(pause.count("satSavePwmEnabled(false);"), 1)

    def test_no_guard_that_skips_the_verdict(self):
        cyc = B.rd(B.FW / "SATcycles.ino").replace("\r\n", "\n")
        self.assertNotIn("_pwm_paused", cyc, "a verdict guard needs Sergeant D (Q-PWMPAUSE1b) first")


if __name__ == "__main__":
    unittest.main(verbosity=2)
