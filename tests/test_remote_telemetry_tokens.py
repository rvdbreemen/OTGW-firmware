#!/usr/bin/env python3
"""TASK-3516 AC5 (ADR-353 rule 7, Robert "A: accepteer" 2026-12-17): the catch-up of a unit is a scheduled token bucket.

A unit with a backlog may send up to B = 5 records back to back (at least 300 ms apart), then one every 2.5 s (R = 24 a
minute, the same for every unit, no random factor). The tokens are SCHEDULED: the next one is due 2.5 s after the previous
due time, not 2.5 s after the previous send, so the 500 ms tick of the task loop and the upload time do not stretch the
gap. An idle unit banks at most B tokens (bucket capacity B).

Compiles the REAL token functions of src/OTGW-firmware/RemoteTelemetryPolicy.h (the backoff slice, BACKOFF_FIRST_MS up to
enum Outcome) into a simulation of the task loop: a tick every 500 ms, an upload that blocks the task for `up` ms.
  1  sustained: over 30 minutes of backlog the average is 24 a minute (scheduled), with 0.7 s and 1.9 s uploads
  2  burst: after a long idle at most 5 records back to back, each at least 300 ms apart (here: one per tick)
  3  no 60 s window holds more than B - 1 + 24 sends; the steady gap after the burst is 2.5 s on average
  4  red on a gap measured from the send (the mutant below): the average falls under 24 a minute
Run: python tests/test_remote_telemetry_tokens.py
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

MAIN = r"""
#include <cstdio>
#include <cstdlib>
#include <vector>
int main(int argc, char **argv) {
  const uint32_t up = (uint32_t)atoi(argv[1]);          // ms one upload blocks the task
  const uint32_t idle = (uint32_t)atoi(argv[2]);        // ms without a backlog before it starts
  rtel::TokenBucket b;
  uint32_t now = 1000;
  rtel::tokenSpend(b, now);                              // one record went out long ago
  now += idle;
  std::vector<uint32_t> sent;
  const uint32_t end = now + 30u * 60000u;
  while (now < end) {
    now += 500;                                          // platformTaskDelay(500)
    if (rtel::tokenMay(b, now)) {
      rtel::tokenSpend(b, now);
      sent.push_back(now);
      now += up;                                         // the upload holds the task
    }
  }
  for (uint32_t t : sent) printf("S %u\n", t);
  return 0;
}
"""

MUTANT = [  # a gap measured from the send: no schedule, no banked burst
    ("else if ((int32_t)(now - b.tat) > (int32_t)TOKEN_GAP_MS) b.tat = now;", "else b.tat = now;"),
    ("static const uint8_t  BURST_B          = 5;", "static const uint8_t  BURST_B          = 1;"),
]


def build(policy, tmp, name):
    a = policy.index("static const uint32_t BACKOFF_FIRST_MS")
    b = policy.index("enum Outcome", a)
    cpp = Path(tmp) / f"{name}.cpp"
    cpp.write_text("#include <cstddef>\n#include <cstdint>\nnamespace rtel {\n" + policy[a:b] + "}\n" + MAIN, encoding="utf-8")
    return compile_cpp(cpp, Path(tmp) / (f"{name}.exe" if os.name == "nt" else name))


def run(exe, up, idle):
    out = subprocess.run([str(exe), str(up), str(idle)], capture_output=True, text=True, check=True).stdout
    return [int(l.split()[1]) for l in out.splitlines() if l.startswith("S ")]


class Tokens(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(POLICY, cls.tmp.name, "tok")
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def per_minute(self, s):
        late = [t for t in s if t - s[0] >= 5 * 60000]       # long after the burst
        return (len(late) - 1) / ((late[-1] - late[0]) / 60000.0)

    def test_1_sustained_is_24_a_minute(self):
        for up in (700, 1900):
            s = run(self.exe, up, 600000)
            rate = self.per_minute(s)
            print(f"  up={up}: {len(s)} sends in 30 min, {rate:.2f} a minute after the burst")
            self.assertAlmostEqual(rate, 24.0, delta=0.2, msg=f"upload {up} ms")

    def check_burst(self, s):
        gaps = [b - a for a, b in zip(s, s[1:])]
        fast = 0
        while fast < len(gaps) and gaps[fast] < 2500:
            fast += 1
        return gaps, fast + 1                                          # records sent back to back at the start

    def test_2_burst_after_idle_is_at_most_five(self):
        for up in (0, 700, 1900):
            s = run(self.exe, up, 600000)
            gaps, burst = self.check_burst(s)
            print(f"  up={up}: first gaps after 10 min idle {gaps[:9]}, burst {burst}")
            self.assertLessEqual(burst, 5, f"ADR-353 rule 7, AC5: the burst never exceeds B (upload {up} ms)")
            self.assertGreaterEqual(s[5] - s[0], 5 * 2500, "the 6th record waits for its scheduled due time")
            self.assertTrue(all(g >= 300 for g in gaps), "at least 300 ms between two records")
        s = run(self.exe, 0, 600000)
        self.assertEqual(self.check_burst(s)[1], 5, "the banked tokens are used back to back")

    def test_2b_red_without_the_burst_counter(self):
        old = "if (b.run >= BURST_B) return (int32_t)(now - b.tat) >= 0;"
        self.assertEqual(POLICY.count(old), 1)
        with tempfile.TemporaryDirectory() as d:
            exe = build(POLICY.replace(old, ""), d, "nocount")
            s = run(exe, 700, 600000)
        burst = self.check_burst(s)[1]
        print(f"  mutant without the burst counter: burst {burst}")
        self.assertGreater(burst, 5, "without the counter the refill makes the burst longer than B")

    def test_3_no_minute_holds_more_than_b_minus_1_plus_24(self):
        for up in (700, 1900):
            s = run(self.exe, up, 600000)
            worst = max(sum(1 for t in s if a <= t < a + 60000) for a in s)
            self.assertLessEqual(worst, 5 - 1 + 24, f"upload {up} ms")
            steady = [b - a for a, b in zip(s[10:], s[11:])]
            self.assertAlmostEqual(sum(steady) / len(steady), 2500, delta=25)

    def test_4_red_on_a_gap_measured_from_the_send(self):
        pol = POLICY
        for old, new in MUTANT:
            self.assertEqual(pol.count(old), 1, old)
            pol = pol.replace(old, new)
        with tempfile.TemporaryDirectory() as d:
            exe = build(pol, d, "mut")
            s = run(exe, 700, 600000)
        rate = (len(s) - 1) / ((s[-1] - s[0]) / 60000.0)
        print(f"  mutant (gap from the send): {rate:.2f} a minute")
        self.assertLess(rate, 23.0, "a gap measured from the send loses tokens to the tick and the upload time")


if __name__ == "__main__":
    unittest.main(verbosity=2)
