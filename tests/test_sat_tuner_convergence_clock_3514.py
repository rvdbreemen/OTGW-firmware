#!/usr/bin/env python3
"""TASK-3514: closed-loop convergence of the SAT heating curve self-tune on the ADR-320 CLOCK path.

tests/test_sat_tuner_convergence.py (TASK-1883) has no clock, so the tuner it drives takes the clockless ADR-260 path (fixed 0.05,
reason no_clock_legacy). On the device a set clock sends every decision through satTuneDecideClock() (ADR-320: day-part balanced
offset E, step clamp(0.8 |E| / g, 0.05, 0.20), window emptied after a step). This test drives THAT path on the same plant model:

  - the real pure and glue tuner blocks, the real satCalcHeatingCurve() and the real satCurveShape() (the tick shape), cut out of
    src/OTGW-firmware/SATcontrol.ino and compiled with the firmware's own constants (no LEGACY_TIMING prefix);
  - the base harness stub clock (g_clockHour = local hour in which the closing hour started), advanced with the simulated minutes;
  - the TASK-1883 1R1C house and fixture PI (plant and controller are fixtures; the tuner is not re-implemented).

Noise-free scenarios check the TASK-1883 predicate. Noise scenarios add an hourly random heat disturbance (occupancy, wind, sun)
and report how the coefficient moves: steps, sign flips, the longest same-direction run and the spread over the last 30 days. They
are a measurement for TASK-3508/TASK-3509, not a pass/fail on settling: the only assertion there is that the tuner never leaves
the setting range and stays on the clock path.

Run: python tests/test_sat_tuner_convergence_clock_3514.py
"""
import os
import re
import statistics
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_sat_curve_selftune as base  # noqa: E402
import test_sat_tuner_convergence as conv  # noqa: E402  (PLANT, MAIN, CURVE_RX, CONST_RX, Run, converges, tolerance)

SHAPE_RX = r"(static float satCurveShape\(float targetTemp, float outsideTemp\)\n\{.*?\n\})"

# The TASK-1883 MAIN with three changes: the stub clock follows the simulated time, each tick carries the real curve shape, and an
# optional hourly random disturbance (argv[7] = amplitude in K/h, argv[8] = seed). Applied as exact replacements, so a change to the
# base MAIN that breaks one of them fails here loudly.
MAIN_EDITS = [
    ("// args: c_true c0 days to_mean to_amp [evening_only]\nint main(int argc, char** argv) {\n  if (argc < 6) return 2;\n",
     "// args: c_true c0 days to_mean to_amp evening_only noise_amp seed\nint main(int argc, char** argv) {\n  if (argc < 6) return 2;\n"
     "  const float noiseAmp = argc > 7 ? (float)atof(argv[7]) : 0.0f;\n"
     "  if (argc > 8) g_rng = (uint32_t)strtoul(argv[8], nullptr, 10);\n"
     "  float hourGain = 0.0f;\n  g_clockHour = 23;\n"),
    ("      now += 60000u;\n",
     "      now += 60000u;\n"
     "      if (m % 60 == 0) hourGain = noiseAmp * 2.0f * noise();   // a new random disturbance each hour, uniform in +-noiseAmp\n"
     "      g_clockHour = (int)(((unsigned)(m / 60) + 23u) % 24u);   // the hour that closes at minute m started one hour earlier\n"),
    ("      tin += dtH * (K * (flow - curveAt(cTrue, tin, to)) + gains) + 0.002f * noise();\n",
     "      tin += dtH * (K * (flow - curveAt(cTrue, tin, to)) + gains + hourGain) + 0.002f * noise();\n"),
    ("      t.error = e;\n", "      t.error = e;\n      t.shape = satCurveShape(target, to);\n"),
]


def source(mutant=False):
    src = conv.SAT_INO.read_text(encoding="utf-8")
    body = base.extract(src)
    if mutant:   # the clock path's sign flipped: a raise verdict steps down and the reverse
        old = "const float target = satTuneClampCoeff(floorf((coeff + (float)sgn * mag) * 100.0f + 0.5f) / 100.0f);"
        if body.count(old) != 1:
            raise AssertionError("clock-path step line not found exactly once in the tuner")
        body = body.replace(old, old.replace("(float)sgn * mag", "-(float)sgn * mag"))
    curve = re.search(conv.CURVE_RX, src, re.S)
    shape = re.search(SHAPE_RX, src, re.S)
    consts = re.findall(conv.CONST_RX, src, re.M)
    if not curve or not shape or len(consts) != 2:
        raise AssertionError("satCalcHeatingCurve(), satCurveShape() or the SAT_HC_* constants not found")
    main = conv.MAIN
    for a, b in MAIN_EDITS:
        if main.count(a) != 1:
            raise AssertionError(f"base MAIN changed, edit not applicable: {a[:60]!r}")
        main = main.replace(a, b)
    return base.STUBS + "\n".join(consts) + "\n" + conv.PLANT + body + "\n" + curve.group(1) + "\n" + shape.group(1) + "\n" + main


def build(workdir, mutant=False, name="clk"):
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text(source(mutant), encoding="utf-8")
    return base.compile_cpp(cpp, Path(workdir) / f"{name}.exe")


def longest_run(dirs):
    best = cur = 0
    for i, d in enumerate(dirs):
        cur = cur + 1 if i and d == dirs[i - 1] else 1
        best = max(best, cur)
    return best


class ClockPathConvergence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        shm = "/dev/shm"
        cls.state = (tempfile.TemporaryDirectory(dir=shm) if os.name != "nt" and os.path.isdir(shm)
                     and os.access(shm, os.W_OK) else cls.tmp)
        cls.exe = build(cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        if cls.state is not cls.tmp:
            cls.state.cleanup()
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def run_sim(self, c_true, c0, days, to_mean, to_amp, tag, noise=0.0, seed=12345, exe=None):
        d = Path(self.state.name)
        env = dict(os.environ, SATTUNE_FILE=str(d / f"{tag}.json"), SATTUNE_HIST_FILE=str(d / f"{tag}.steps.json"))
        args = [str(exe or self.exe), str(c_true), str(c0), str(days), str(to_mean), str(to_amp), "0", str(noise), str(seed)]
        r = subprocess.run(args, capture_output=True, text=True, check=True, env=env, cwd=self.tmp.name)
        run = conv.Run(r.stdout)
        run.clock_days = [x for x in run.days if x.get("decision") in ("raise", "lower")]
        run.text = r.stdout
        return run

    def assert_clock_path(self, r):
        self.assertNotIn("no_clock_legacy", r.text, "a decision fell back to the clockless rule: the stub clock is not reaching it")
        self.assertIn("SATTUNEP ", r.text, "no ADR-320 decision record")

    def test_converges_without_oscillation_on_the_clock_path(self):
        for name, c_true, c0, days, to_mean, to_amp in conv.SCENARIOS:
            with self.subTest(scenario=name):
                r = self.run_sim(c_true, c0, days, to_mean, to_amp, "clk_" + name)
                print(f"  clock {name}: final={r.final:.2f} steps={len(r.steps)} dir_changes={r.direction_changes()} "
                      f"last_step_day={r.steps[-1][0] if r.steps else '-'} sizes={[round(b - a, 2) for _, a, b in r.steps]}")
                self.assertEqual(r.ticks, days * 1440)
                self.assert_clock_path(r)
                self.assertEqual(conv.converges(r, c_true, c0, days, to_mean), [])

    def test_sign_mutant_fails(self):
        exe = build(self.tmp.name, mutant=True, name="clk_mut")
        failed = []
        for name, c_true, c0, days, to_mean, to_amp in conv.SCENARIOS[:2]:
            r = self.run_sim(c_true, c0, days, to_mean, to_amp, "mut_" + name, exe=exe)
            why = conv.converges(r, c_true, c0, days, to_mean)
            print(f"  clock mutant sign {name}: final={r.final:.2f} steps={len(r.steps)} -> {why}")
            failed.append(bool(why))
        self.assertTrue(all(failed), "the sign mutant passed: the predicate would not catch it")

    def test_noise_measurement(self):
        """Measurement for TASK-3508/3509: does the coefficient settle under an hourly random disturbance? Printed, not pinned."""
        c_true, c0, days = 1.8, 1.0, 120
        tol = conv.tolerance(0.0)
        for amp in (0.0, 0.1, 0.2, 0.4):
            rows = []
            for seed in (1, 2, 3, 4, 5):
                r = self.run_sim(c_true, c0, days, 0.0, 3.0, f"noise_{amp}_{seed}", noise=amp, seed=seed)
                self.assert_clock_path(r)
                self.assertTrue(all(0.1 <= b <= 5.0 for _, _, b in r.steps))
                # coefficient path per day, from the steps
                path, c, k = [], c0, 0
                for dday in range(days):
                    while k < len(r.steps) and r.steps[k][0] == dday:
                        c = r.steps[k][2]
                        k += 1
                    path.append(c)
                tail = path[-30:]
                late = [s for s in r.steps if s[0] >= days - 60]
                rows.append(dict(seed=seed, steps=len(r.steps), flips=r.direction_changes(), run=longest_run(r.dirs),
                                 late=len(late), final=r.final, lo=min(tail), hi=max(tail),
                                 sd=statistics.pstdev(tail), inside=abs(r.final - c_true) <= tol + 1e-6))
            print(f"  noise {amp:.1f} K/h: " + "; ".join(
                f"s{x['seed']} steps={x['steps']} flips={x['flips']} run={x['run']} late60d={x['late']} final={x['final']:.2f} "
                f"tail30d=[{x['lo']:.2f},{x['hi']:.2f}] sd={x['sd']:.3f} in_tol={int(x['inside'])}" for x in rows))


if __name__ == "__main__":
    unittest.main(verbosity=2)
