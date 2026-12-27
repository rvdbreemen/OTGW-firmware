#!/usr/bin/env python3
"""TASK-3575 (ADR-412): the settle time after a target change, in a closed loop with the real tuner.

The curve self-tune does not count the ticks after a target change of 0.5 C or more until the room has settled (register entry 707,
option B). This test drives the real tuner on the ADR-320 clock path (the TASK-3517 harness: real pure + glue tuner blocks, real
satCalcHeatingCurve() and satCurveShape(), TASK-1883 1R1C house and fixture PI) with a daily setpoint schedule. The rule under test is
the one in the firmware. "Rule off" means that the ticks carry a constant target, so the tuner never sees the change.

Test-only parts, all in the simulation main:
  - schedule: 0 = constant 20 C; 1 = 20 C from 07:00 to 23:00, 17 C at night; 2 = the same with 18.5 C at night;
  - the boiler is off (flameOn false) while the PI asks for the 10 C flow floor, so a night setback does not feed burning ticks;
  - the integral of the fixture PI starts again on a target change, like satResetControlState() in the firmware.

Limits: one simple model of a normal house and a simple controller, no sun and no hot water. A slow house ends too high even with the
rule (OTGW-field-data/_comms/design-3575-settle-gate_2026-12-26.md); that is not tested here.

Run: python tests/test_sat_tuner_settle_gate_3575.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_tuner_convergence as conv  # noqa: E402
import test_sat_tuner_convergence_clock_3517 as clk  # noqa: E402

# Applied on top of the TASK-3517 source (exact replacements, so a change in the harness fails loudly).
GATE_EDITS = [
    ("  const float target = 20.0f, K = 0.1f, Kp = 4.0f, Ki = 0.4f, dtH = 1.0f / 60.0f;\n",
     "  float target = 20.0f;\n  const float K = 0.1f, Kp = 4.0f, Ki = 0.4f, dtH = 1.0f / 60.0f;\n"
     "  const int sched = argc > 11 ? atoi(argv[11]) : 0;          // TASK-3575: 0 constant, 1 20/17, 2 20/18.5\n"
     "  const bool ruleOn = argc > 12 && atoi(argv[12]) != 0;      // 0 = the tuner is told a constant target\n"
     "  unsigned long changes = 0;\n"),
    ("      const float to = toMean + toAmp * sinf(PI2 * (float)m / 1440.0f);\n",
     "      {   // TASK-3575: the setpoint schedule \n"
     "        const bool dayTime = m >= 420 && m < 1380;\n"
     "        const float want = sched == 0 ? 20.0f : (dayTime ? 20.0f : (sched == 1 ? 17.0f : 18.5f));\n"
     "        if (want != target) {\n"
     "          changes++;\n"
     "          target = want;\n"
     "          integ = 0.0f;\n"
     "        }\n"
     "      }\n"
     "      const float to = toMean + toAmp * sinf(PI2 * (float)m / 1440.0f);\n"),
    ("      t.relMod = 40.0f; t.minMod = 20.0f;\n",
     "      t.relMod = 40.0f; t.minMod = 20.0f;\n"
     "      t.flameOn = flow > 10.0f + 1e-3f;                             // TASK-3575: at the flow floor the boiler is off\n"),
    ("      satCurveTuneNoteTick(t);\n",
     "      t.target = ruleOn ? target : 20.0f; t.nowMs = now;\n"
     "      satCurveTuneNoteTick(t);\n"),
    ("  printf(\"FINAL coeff=%.2f writes=%d ticks=%lu tin=%.2f\\n\", (double)settings.sat.fHeatingCurveCoeff, g_writes, ticks,\n",
     "  { SatTuneProgress p; satCurveTuneGetProgress(p);\n"
     "    printf(\"SCHED changes=%lu window_excluded=%u\\n\", changes, (unsigned)p.exclHours[SATT_TARGET_CHANGE]); }\n"
     "  printf(\"FINAL coeff=%.2f writes=%d ticks=%lu tin=%.2f\\n\", (double)settings.sat.fHeatingCurveCoeff, g_writes, ticks,\n"),
]


def source():
    src = clk.source()
    for a, b in GATE_EDITS:
        if src.count(a) != 1:
            raise AssertionError(f"harness changed, edit not applicable: {a[:70]!r}")
        src = src.replace(a, b)
    return src


class SettleGate(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "gate.cpp"
        cpp.write_text(source(), encoding="utf-8")
        cls.exe = clk.base.compile_cpp(cpp, Path(cls.tmp.name) / "gate.exe")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def run_sim(self, sched, rule, seed=1, days=120, noise=0.2, c_true=1.8, c0=1.0):
        d = Path(self.tmp.name)
        tag = f"{sched}_{rule}_{seed}_{days}"
        env = dict(os.environ, SATTUNE_FILE=str(d / f"{tag}.json"), SATTUNE_HIST_FILE=str(d / f"{tag}.steps.json"))
        args = [str(self.exe), str(c_true), str(c0), str(days), "0.0", "3.0", "0", str(noise), str(seed), "-1", "0.0", str(sched), str(rule)]
        r = subprocess.run(args, capture_output=True, text=True, check=True, env=env, cwd=self.tmp.name)
        run = conv.Run(r.stdout)
        self.assertNotIn("no_clock_legacy", r.stdout)
        self.assertIn("SATTUNEP ", r.stdout)
        self.assertTrue(all(0.1 <= b <= 5.0 for _, _, b in run.steps))
        run.changes = int(r.stdout.split("SCHED changes=")[1].split()[0])
        run.excluded = r.stdout.count(" reason=target_change")
        return run

    def series(self, name, sched, rule):
        runs = [self.run_sim(sched, rule, seed) for seed in (1, 2, 3, 4, 5)]
        print(f"  {name:28s} steps {[len(r.steps) for r in runs]} last {[r.final for r in runs]} excluded hours {[r.excluded for r in runs]}")
        return runs

    def test_night_setback(self):
        """20 C by day and 17 C at night: with the rule few steps and close to the true 1.8; without it the tuner keeps moving."""
        on, off = self.series("20/17, rule on", 1, 1), self.series("20/17, rule off", 1, 0)
        self.assertEqual({r.changes for r in on}, {241}, "one at the first midnight, then two a day")
        for r in on:
            self.assertLess(len(r.steps), 20)
            self.assertLessEqual(abs(r.final - 1.8), 0.2 + 1e-6)
            self.assertGreater(r.excluded, 0)
        for r in off:
            self.assertGreaterEqual(len(r.steps), 20, "without the rule this house is steady too, so the test proves nothing")

    def test_constant_target_is_not_touched(self):
        on, off = self.series("20, rule on", 0, 1), self.series("20, rule off", 0, 0)
        self.assertEqual([r.steps for r in on], [r.steps for r in off])
        self.assertEqual({r.excluded for r in on}, {0})

    def test_small_night_setback(self):
        """20 C by day and 18.5 C at night: a measurement with the same limit for the last value."""
        for r in self.series("20/18.5, rule on", 2, 1):
            self.assertLessEqual(abs(r.final - 1.8), 0.2 + 1e-6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
