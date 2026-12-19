#!/usr/bin/env python3
"""TASK-3516 AC1 (ADR-353 rule 1, Robert "A: accepteer" 2026-12-17): the backoff cap of an unreachable service is half the
buffer time of this unit, clamped to 15..240 minutes, and the ladder can reach it.

Compiles the REAL backoff part of src/OTGW-firmware/RemoteTelemetryPolicy.h (from BACKOFF_FIRST_MS up to enum Outcome, the
same slice tests/test_remote_telemetry_backoff.py uses) and checks:
  1  capFor() for the field classes of the 17 Dec report (3.1 to 13.8 KB a minute appended to a 1536 KB ring, the 20 byte
     entry header counted in the rate): half the buffer time, 55 to 240 minutes; the 15 minute floor before 10 minutes of
     rate data, for an empty ring or a zero rate; the 240 minute ceiling for a quiet unit
  2  the ladder: BACKOFF_STEPS lets the base reach 256 minutes, so backoffMs() reaches a 240 minute cap (9 steps, 0..8)
  3  the append-rate average: a running mean over the first hour, then an average over about 60 minutes; ten minutes of
     data before the cap may grow
  4  the blocked, stopped and refresh cap stays 15 minutes (ADR-317 part A, ADR-353 rule 2)
Run: python tests/test_remote_telemetry_backoff_cap.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

POLICY = (HERE.parent / "src" / "OTGW-firmware" / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8")
MIN = 60000
RING = 1536 * 1024

MAIN = r"""
#include <cstdio>
int main() {
  const uint32_t ring = 1536u * 1024u;
  const uint32_t rates[] = {3174u, 6000u, 10000u, 14131u, 100u};      // bytes a minute: 3.1 KB, ..., 13.8 KB, a quiet unit
  for (uint32_t r : rates) printf("CAP %u %u\n", r, rtel::capFor(ring, r, true));
  printf("WARM %u\n", rtel::capFor(ring, 3174u, false));
  printf("EMPTY %u %u\n", rtel::capFor(0, 3174u, true), rtel::capFor(ring, 0, true));
  printf("STEPS %u\n", (unsigned)rtel::BACKOFF_STEPS);
  uint32_t hi = 0;
  for (int step = 0; step < 20; step++) {
    uint32_t w = rtel::backoffMs((uint8_t)step, 10000u, rtel::capFor(ring, 3174u, true));   // rnd 10000: 100 % of the base
    printf("LADDER %d %u\n", step, w);
  }
  rtel::RateAvg a;
  for (int m = 1; m <= 9; m++) rtel::rateUpdate(a, 10000u);
  printf("AVG9 %u %d\n", a.perMin, (int)rtel::rateReady(a));
  rtel::rateUpdate(a, 10000u);
  printf("AVG10 %u %d\n", a.perMin, (int)rtel::rateReady(a));
  for (int m = 0; m < 50; m++) rtel::rateUpdate(a, 10000u);
  for (int m = 0; m < 60; m++) rtel::rateUpdate(a, 4000u);                                // the rate falls to 4000 for an hour
  printf("AVGDROP %u\n", a.perMin);
  rtel::RateAvg b;
  for (int m = 0; m < 30; m++) rtel::rateUpdate(b, (m % 2) ? 2000u : 6000u);             // records close unevenly: mean 4000
  printf("AVGMEAN %u\n", b.perMin);
  printf("PAUSE %u %u\n", rtel::BACKOFF_PAUSE_MAX_MS, rtel::BACKOFF_MAX_MS);
  return 0;
}
"""


class BackoffCap(unittest.TestCase):
    @staticmethod
    def rows_for(policy, tmp, name):
        cpp = Path(tmp) / f"{name}.cpp"
        a = policy.index("static const uint32_t BACKOFF_FIRST_MS")
        b = policy.index("enum Outcome", a)
        body = "namespace rtel {\n" + policy[a:b] + "}\n"
        cpp.write_text("#include <cstddef>\n#include <cstdint>\n" + body + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(tmp) / (f"{name}.exe" if os.name == "nt" else name))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        return out, [l.split() for l in out.splitlines()]

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        out, cls.rows = cls.rows_for(POLICY, cls.tmp.name, "cap")
        print(out)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def get(self, tag):
        return [r[1:] for r in self.rows if r[0] == tag]

    def test_1_cap_is_half_the_buffer_time_clamped(self):
        cap = {int(r): int(c) for r, c in self.get("CAP")}
        half = lambda rate: RING / 2 / rate * MIN
        self.assertAlmostEqual(cap[14131], half(14131), delta=MIN)        # heaviest class: about 55 min
        self.assertTrue(54 * MIN <= cap[14131] <= 57 * MIN, cap[14131])
        self.assertAlmostEqual(cap[10000], half(10000), delta=MIN)
        self.assertAlmostEqual(cap[6000], half(6000), delta=MIN)
        self.assertEqual(cap[3174], 240 * MIN, "3.1 KB a minute gives about 248 min: clamped to 240")
        self.assertEqual(cap[100], 240 * MIN, "a quiet unit: the 240 minute ceiling")

    def test_1b_floor_before_ten_minutes_and_for_no_data(self):
        self.assertEqual(int(self.get("WARM")[0][0]), 15 * MIN)
        self.assertEqual([int(v) for v in self.get("EMPTY")[0]], [15 * MIN, 15 * MIN])

    def test_2_ladder_reaches_the_cap_in_nine_steps(self):
        self.assertEqual(int(self.get("STEPS")[0][0]), 8)
        lad = {int(s): int(w) for s, w in self.get("LADDER")}
        for s in range(0, 8):
            self.assertEqual(lad[s], MIN << s, s)                          # 1, 2, 4, ... 128 min
        self.assertEqual(lad[8], 240 * MIN, "step 8: base 256 min, capped at 240")
        self.assertEqual(lad[19], 240 * MIN)

    def test_2b_red_on_the_old_six_step_ladder(self):
        import re
        mut, n = re.subn(r"BACKOFF_STEPS\s*=\s*8;", "BACKOFF_STEPS = 6;", POLICY)
        self.assertEqual(n, 1)
        _, rows = self.rows_for(mut, self.tmp.name, "six")
        lad = {int(r[1]): int(r[2]) for r in rows if r[0] == "LADDER"}
        print(f"  mutant 6 steps: step 8 waits {lad[8] // 60000} min")
        self.assertLess(lad[8], 240 * 60000, "with 6 steps the ladder stops at 64 min and never reaches the cap")

    def test_3_rate_average(self):
        self.assertEqual(self.get("AVG9")[0], ["10000", "0"], "nine minutes: not ready, the cap stays at the floor")
        self.assertEqual(self.get("AVG10")[0], ["10000", "1"], "ten minutes: ready")
        drop = int(self.get("AVGDROP")[0][0])
        self.assertTrue(4000 < drop < 7000, f"an hour at 4000 after 10000: the average follows over about an hour ({drop})")
        self.assertEqual(int(self.get("AVGMEAN")[0][0]), 4000, "the first hour is a plain running mean")

    def test_4_blocked_and_capturing_caps_stay_15_min(self):
        self.assertEqual([int(v) for v in self.get("PAUSE")[0]], [15 * MIN, 15 * MIN])


if __name__ == "__main__":
    unittest.main(verbosity=2)
