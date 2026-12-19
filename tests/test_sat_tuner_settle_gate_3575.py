#!/usr/bin/env python3
"""TASK-3575: does a setpoint schedule bias the SAT curve self-tune, and would a VTherm-style settle gate help? (measurement)

VTherm 13.0.0-alpha1 auto-TPI does not learn until some time after a setpoint change and until the room is near the target. Our
curve self-tune has no target-change exclusion (SATcurveTune.h SatTuneReason). This test drives the real tuner on the ADR-320 clock
path (the TASK-3517 harness: real pure + glue tuner blocks, real satCalcHeatingCurve() and satCurveShape(), TASK-1883 1R1C house
and fixture PI) with a daily setpoint schedule, and compares three test-only gates. Nothing in the firmware changes.

Test-only parts, all in the simulation main:
  - schedule: 0 = constant 20 C; 1 = 20 C from 07:00 to 23:00, 17 C at night; 2 = the same with 18.5 C at night;
  - the boiler is off (flameOn false) while the PI asks for the 10 C flow floor, so a night setback does not feed burning ticks;
  - gate: after a target change (both directions, or downward only) the hours are marked not counted through the existing
    satCurveTuneNoteNotControlling() until N hours have passed AND the room is within 0.3 C of the target.

A measurement for the Sergeant D question (TASK-3575 AC1): printed, not pinned. Asserted only: every run stays on the clock path
and in the setting range, and the gate really excludes hours.

Run: python tests/test_sat_tuner_settle_gate_3575.py
"""
import os
import statistics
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
     "  const int gateH = argc > 12 ? atoi(argv[12]) : 0;          // hours the gate stays closed at least (0 = no gate)\n"
     "  const int gateMode = argc > 13 ? atoi(argv[13]) : 1;       // 1 both directions, 2 downward changes only\n"
     "  const bool resetI = argc > 14 && atoi(argv[14]) != 0;      // reset the fixture integral on a target change, like\n"
     "                                                              // satResetControlState() (SATcontrol.ino:2293-2296)\n"
     "  bool gateClosed = false; long changeMin = 0; unsigned long gatedTicks = 0, changes = 0;\n"),
    ("      const float to = toMean + toAmp * sinf(PI2 * (float)m / 1440.0f);\n",
     "      {   // TASK-3575: the setpoint schedule and the test-only settle gate\n"
     "        const bool dayTime = m >= 420 && m < 1380;\n"
     "        const float want = sched == 0 ? 20.0f : (dayTime ? 20.0f : (sched == 1 ? 17.0f : 18.5f));\n"
     "        const long absMin = (long)day * 1440L + m;\n"
     "        if (want != target) {\n"
     "          changes++;\n"
     "          if (gateH > 0 && (gateMode == 1 || want < target)) { gateClosed = true; changeMin = absMin; }\n"
     "          target = want;\n"
     "          if (resetI) integ = 0.0f;\n"
     "        }\n"
     "        if (gateClosed && absMin - changeMin >= (long)gateH * 60L && fabsf(target - tin) <= 0.3f) gateClosed = false;\n"
     "      }\n"
     "      const float to = toMean + toAmp * sinf(PI2 * (float)m / 1440.0f);\n"),
    ("      t.relMod = 40.0f; t.minMod = 20.0f;\n",
     "      t.relMod = 40.0f; t.minMod = 20.0f;\n"
     "      t.flameOn = flow > 10.0f + 1e-3f;                             // TASK-3575: at the flow floor the boiler is off\n"),
    ("      satCurveTuneNoteTick(t);\n",
     "      satCurveTuneNoteTick(t);\n"
     "      if (gateClosed) { satCurveTuneNoteNotControlling(); gatedTicks++; }   // TASK-3575: the hour does not count\n"),
    ("  printf(\"FINAL coeff=%.2f writes=%d ticks=%lu tin=%.2f\\n\", (double)settings.sat.fHeatingCurveCoeff, g_writes, ticks,\n",
     "  printf(\"GATE gated_ticks=%lu changes=%lu\\n\", gatedTicks, changes);\n"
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

    def run_sim(self, tag, c_true=1.8, c0=1.0, days=120, noise=0.0, seed=1, sched=0, gate_h=0, gate_mode=1, shift=(-1, 0.0),
                reset_i=0):
        d = Path(self.tmp.name)
        env = dict(os.environ, SATTUNE_FILE=str(d / f"{tag}.json"), SATTUNE_HIST_FILE=str(d / f"{tag}.steps.json"))
        args = [str(self.exe), str(c_true), str(c0), str(days), "0.0", "3.0", "0", str(noise), str(seed), str(shift[0]),
                str(shift[1]), str(sched), str(gate_h), str(gate_mode), str(reset_i)]
        r = subprocess.run(args, capture_output=True, text=True, check=True, env=env, cwd=self.tmp.name)
        run = conv.Run(r.stdout)
        run.text = r.stdout
        line = next(l for l in r.stdout.splitlines() if l.startswith("GATE "))
        run.gated = int(line.split("gated_ticks=")[1].split()[0])
        run.changes = int(line.split("changes=")[1].split()[0])
        self.assertNotIn("no_clock_legacy", r.stdout)
        self.assertIn("SATTUNEP ", r.stdout)
        self.assertTrue(all(0.1 <= b <= 5.0 for _, _, b in run.steps))
        return run

    def test_gate_excludes_hours(self):
        r0 = self.run_sim("chk0", days=10, sched=1)
        r1 = self.run_sim("chk1", days=10, sched=1, gate_h=2)
        self.assertEqual(r0.gated, 0)
        self.assertGreater(r1.gated, 0, "the gate never closed")
        self.assertEqual(r1.changes, 21, "the first minute (20 -> 17 at midnight), then two target changes a day")

    def test_measure(self):
        """Printed table for TASK-3575 AC1 (means over 5 seeds, c_true 1.8, start 1.0, 120 days)."""
        variants = [("const  none", 0, 0, 1, 0), ("20/17  none", 1, 0, 1, 0), ("20/17  gate2 both", 1, 2, 1, 0),
                    ("20/17  gate4 both", 1, 4, 1, 0), ("20/17  gate2 down", 1, 2, 2, 0), ("20/18.5 none", 2, 0, 1, 0),
                    ("20/18.5 gate2 both", 2, 2, 1, 0), ("20/17  none   resetI", 1, 0, 1, 1),
                    ("20/17  gate2 resetI", 1, 2, 1, 1)]
        print("\n  noise variant              steps  flips  final(mean) |final-1.8| max  tail30_sd  days_to_0.2  gated_share")
        for noise in (0.0, 0.2, 0.4):
            for name, sched, gh, gm, ri in variants:
                steps = flips = 0
                finals, sds, first_in, gshare = [], [], [], []
                for seed in (1, 2, 3, 4, 5):
                    r = self.run_sim(f"m_{noise}_{sched}_{gh}_{gm}_{ri}_{seed}", noise=noise, seed=seed, sched=sched, gate_h=gh,
                                     gate_mode=gm, reset_i=ri)
                    p = clk.path_of(r, 1.0, 120)
                    steps += len(r.steps); flips += r.direction_changes()
                    finals.append(r.final); sds.append(statistics.pstdev(p[-30:]))
                    first_in.append(next((dd for dd, x in enumerate(p) if abs(x - 1.8) <= 0.2), 999))
                    gshare.append(r.gated / (120 * 1440))
                print(f"  {noise:.1f}   {name:20s} {steps / 5:6.1f} {flips / 5:6.1f}   {statistics.mean(finals):.2f}        "
                      f"{max(abs(f - 1.8) for f in finals):.2f}        {statistics.mean(sds):.3f}      "
                      f"{statistics.median(first_in):5}      {statistics.mean(gshare):.2f}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
