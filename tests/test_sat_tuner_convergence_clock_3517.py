#!/usr/bin/env python3
"""TASK-3517: closed-loop convergence of the SAT heating curve self-tune on the ADR-320 CLOCK path.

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

Run: python tests/test_sat_tuner_convergence_clock_3517.py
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
     "  float hourGain = 0.0f;\n  g_clockHour = 23;\n"
     "  const int shiftDay = argc > 9 ? atoi(argv[9]) : -1;          // TASK-3509: the house changes on this day ...\n"
     "  const float cTrue2 = argc > 10 ? (float)atof(argv[10]) : 0.0f;  // ... to this coefficient (-1 = never)\n"),
    ("      now += 60000u;\n",
     "      now += 60000u;\n"
     "      if (m % 60 == 0) hourGain = noiseAmp * 2.0f * noise();   // a new random disturbance each hour, uniform in +-noiseAmp\n"
     "      g_clockHour = (int)(((unsigned)(m / 60) + 23u) % 24u);   // the hour that closes at minute m started one hour earlier\n"),
    ("      tin += dtH * (K * (flow - curveAt(cTrue, tin, to)) + gains) + 0.002f * noise();\n",
     "      const float cNow = (shiftDay >= 0 && day >= shiftDay) ? cTrue2 : cTrue;\n"
     "      tin += dtH * (K * (flow - curveAt(cNow, tin, to)) + gains + hourGain) + 0.002f * noise();\n"),
    ("      t.error = e;\n", "      t.error = e;\n      t.shape = satCurveShape(target, to);\n"),
]


# TASK-3509 option B, test only: the VTherm 13.0.0-alpha1 auto-TPI update (auto_tpi_manager.py _average_kint: ratio bounded to
# [0.5, 2], new = old * ratio^(1/(w+1)), w = min(n + 2, 50)) applied to the curve coefficient. ratio = the coefficient the full
# sized step would give over the current one; the step then shrinks with the number of steps n. The 0.05 floor becomes the 0.01
# resolution; the 0.20 cap stays. Nothing in the firmware changes.
STEP_ORIG = """  float mag = (g > 0.0f) ? SAT_CT_DAMP * fabsf(E) / g : SAT_CT_STEP_MIN;
  if (mag < SAT_CT_STEP_MIN) mag = SAT_CT_STEP_MIN;
  if (mag > SAT_CT_STEP_CAP) mag = SAT_CT_STEP_CAP;                               // P9
  const float target = satTuneClampCoeff(floorf((coeff + (float)sgn * mag) * 100.0f + 0.5f) / 100.0f);
"""
STEP_B = """  static uint16_t s_bSteps = 0;   // TASK-3509 option B (test only): tuner steps so far
  const float raw = (g > 0.0f) ? SAT_CT_DAMP * fabsf(E) / g : SAT_CT_STEP_MIN;
  float ratio = (coeff + (float)sgn * raw) / coeff;
  if (ratio < 0.5f) ratio = 0.5f;
  if (ratio > 2.0f) ratio = 2.0f;
  const float wgt = (float)((s_bSteps + 2u) < 50u ? (s_bSteps + 2u) : 50u);
  float mag = fabsf(coeff * powf(ratio, 1.0f / (wgt + 1.0f)) - coeff);
  if (mag < 0.01f) mag = 0.01f;
  if (mag > SAT_CT_STEP_CAP) mag = SAT_CT_STEP_CAP;
  const float target = satTuneClampCoeff(floorf((coeff + (float)sgn * mag) * 100.0f + 0.5f) / 100.0f);
  if (target != coeff) s_bSteps++;
"""


# TASK-3509 option C, test only: converge, then follow slowly (VTherm 13.0.0-alpha1 completion state followed by a slow EMA). Today's
# step until 48 decisions in a row held inside the band (the TASK-3518 settled horizon); from then on (latched) a quarter of the sized
# step, clamped 0.01..0.05. The latch would reset on a manual change, which these runs do not make.
BAND_ORIG = """  if (fabsf(E) <= SAT_CT_BAND_C)         { out.reason = PSTR("inside_band"); return; }   // P5
"""
BAND_C = """  static uint16_t s_cBand = 0; static bool s_cSettled = false;   // TASK-3509 option C (test only)
  if (fabsf(E) <= SAT_CT_BAND_C)         { if (++s_cBand >= 48) s_cSettled = true; out.reason = PSTR("inside_band"); return; }   // P5
"""
STEP_C = """  float mag = (g > 0.0f) ? SAT_CT_DAMP * fabsf(E) / g : SAT_CT_STEP_MIN;
  if (s_cSettled) { mag *= 0.25f; if (mag < 0.01f) mag = 0.01f; if (mag > 0.05f) mag = 0.05f; }
  else { if (mag < SAT_CT_STEP_MIN) mag = SAT_CT_STEP_MIN; if (mag > SAT_CT_STEP_CAP) mag = SAT_CT_STEP_CAP; }
  const float target = satTuneClampCoeff(floorf((coeff + (float)sgn * mag) * 100.0f + 0.5f) / 100.0f);
  if (target != coeff) s_cBand = 0;
"""


def source(mutant=False, option_b=False, option_c=False):
    src = conv.SAT_INO.read_text(encoding="utf-8")
    body = base.extract(src)
    if option_b:
        if body.count(STEP_ORIG) != 1:
            raise AssertionError("clock-path step block not found exactly once: option B cannot be applied")
        body = body.replace(STEP_ORIG, STEP_B)
    if option_c:
        if body.count(STEP_ORIG) != 1 or body.count(BAND_ORIG) != 1:
            raise AssertionError("clock-path step or band line not found exactly once: option C cannot be applied")
        body = body.replace(BAND_ORIG, BAND_C).replace(STEP_ORIG, STEP_C)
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


def build(workdir, mutant=False, name="clk", option_b=False, option_c=False):
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text(source(mutant, option_b, option_c), encoding="utf-8")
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

    def run_sim(self, c_true, c0, days, to_mean, to_amp, tag, noise=0.0, seed=12345, exe=None, shift=None):
        d = Path(self.state.name)
        env = dict(os.environ, SATTUNE_FILE=str(d / f"{tag}.json"), SATTUNE_HIST_FILE=str(d / f"{tag}.steps.json"))
        args = [str(exe or self.exe), str(c_true), str(c0), str(days), str(to_mean), str(to_amp), "0", str(noise), str(seed)]
        if shift:
            args += [str(shift[0]), str(shift[1])]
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


def path_of(r, c0, days):
    path, c, k = [], c0, 0
    for dday in range(days):
        while k < len(r.steps) and r.steps[k][0] == dday:
            c = r.steps[k][2]
            k += 1
        path.append(c)
    return path


class OptionBComparison(unittest.TestCase):
    """TASK-3509: today's clock-path step (A) against option B (VTherm-style shrinking step), same plant, seeds and noise.
    A measurement for the Sergeant D question: printed, not pinned. Asserted only: both stay in range and on the clock path."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe_a = build(cls.tmp.name, name="optA")
        cls.exe_b = build(cls.tmp.name, name="optB", option_b=True)
        cls.exe_c = build(cls.tmp.name, name="optC", option_c=True)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    run_sim = ClockPathConvergence.run_sim
    state = property(lambda self: self.tmp)

    def setUp(self):
        if not self.exe_a:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def summary(self, exe, c_true, c0, days, noise, seed, tag, shift=None):
        r = self.run_sim(c_true, c0, days, 0.0, 3.0, tag, noise=noise, seed=seed, exe=exe, shift=shift)
        self.assertNotIn("no_clock_legacy", r.text)
        self.assertTrue(all(0.1 <= b <= 5.0 for _, _, b in r.steps))
        p = path_of(r, c0, days)
        return r, p

    def test_compare(self):
        rows = []
        for amp in (0.0, 0.2, 0.4, 0.6):
            for name, exe in (("A", self.exe_a), ("B", self.exe_b), ("C", self.exe_c)):
                steps = flips = late = 0
                sds, errs, first_in = [], [], []
                for seed in (1, 2, 3, 4, 5):
                    r, p = self.summary(exe, 1.8, 1.0, 120, amp, seed, f"cmp_{name}_{amp}_{seed}")
                    steps += len(r.steps); flips += r.direction_changes(); late += sum(1 for s in r.steps if s[0] >= 60)
                    sds.append(statistics.pstdev(p[-30:])); errs.append(max(abs(x - 1.8) for x in p[-30:]))
                    first_in.append(next((d for d, x in enumerate(p) if abs(x - 1.8) <= 0.2), 999))
                rows.append((amp, name, steps / 5, flips / 5, late / 5, statistics.mean(sds), max(errs), statistics.median(first_in)))
        print("\n  amp option steps/120d flips/120d steps_after_day60 tail30_sd max_tail30_err days_to_within_0.2 (means over 5 seeds)")
        for amp, name, st, fl, la, sd, me, fi in rows:
            print(f"  {amp:.1f}  {name}      {st:6.1f}     {fl:6.1f}     {la:6.1f}           {sd:.3f}     {me:.2f}          {fi}")
        # tracking: the house changes on day 60 from 1.8 to 1.4 (insulation, season); how fast does each option follow?
        print("\n  tracking 1.8 -> 1.4 on day 60, noise 0.2 K/h: days after the change until within 0.2 of 1.4 (5 seeds)")
        for name, exe in (("A", self.exe_a), ("B", self.exe_b), ("C", self.exe_c)):
            lag = []
            for seed in (1, 2, 3, 4, 5):
                r, p = self.summary(exe, 1.8, 1.0, 150, 0.2, seed, f"trk_{name}_{seed}", shift=(60, 1.4))
                lag.append(next((d - 60 for d in range(60, 150) if abs(p[d] - 1.4) <= 0.2), 999))
            print(f"  {name}: {lag}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
