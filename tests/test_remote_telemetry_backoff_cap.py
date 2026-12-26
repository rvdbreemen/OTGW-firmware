#!/usr/bin/env python3
"""TASK-3895, ADR-419: no wait of the remote telemetry upload is longer than 10 minutes, whatever the reason.

Compiles the REAL remoteTelemetryUploadDone, remoteTelemetryOutcomeKeeps, remoteTelemetryBackoff and remoteTelemetryBlocked of
src/OTGW-firmware/RemoteTelemetryDevice.h with the REAL RemoteTelemetryPolicy.h, and lets every kind of failure happen 40 times in a
row, for the smallest, the largest and many random values. The clock, the capture and the ring are stubs.
A second part runs the send path of test_telemetry_refused_record_waits_3893.py against a collection point that is silent for four
hours, with a new record every 3.1 s in the first twelve minutes: no record may be given up.

The code before ADR-419: OTGW_SRC_DIR=<old src/OTGW-firmware> runs the same cases on it.
Replaces the test of the cap "half the buffer time" (TASK-3516, ADR-353 rule 1), which ADR-419 takes away.
Run: python tests/test_remote_telemetry_backoff_cap.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_remote_telemetry_backoff_reset as reset  # noqa: E402
import test_telemetry_refused_record_waits_3893 as send  # noqa: E402
from test_remote_telemetry_local_start_leak import extract  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", HERE.parent / "src" / "OTGW-firmware")).resolve()
MIN = 60000
STEPS = [1 * MIN, 2 * MIN, 4 * MIN, 8 * MIN] + [10 * MIN] * 36

GATE = '{\\"data\\":{},\\"message\\":\\"otgw-paused\\",\\"status\\":503}'
CASES = {   # name: what happens after a good login, or instead of one
    "silent": "remoteTelemetryUploadDone(1, rtel::OUT_DOWN, false);",
    "http 429": 'remoteTelemetryUploadDone(1, rtel::classifyReply(429, ""), false);',
    "http 502": 'remoteTelemetryUploadDone(1, rtel::classifyReply(502, ""), false);',
    "http 401": 'remoteTelemetryUploadDone(1, rtel::classifyReply(401, ""), false);',
    "paused by the server": f'remoteTelemetryUploadDone(1, rtel::classifyReply(503, "{GATE}"), false);',
    "blocked": "remoteTelemetryUploadDone(1, rtel::OUT_BLOCKED, true);",
    "blocked, and silent": 'remoteTelemetryBlockedNow = true; remoteTelemetryBackoff(F("x"), false);',
    "stopped, and silent": 'remoteTelemetryStopped = true; remoteTelemetryBackoff(F("x"), false);',
    "id with another secret": 'remoteTelemetryBackoff(F("x"), true);',
}

MAIN = r"""
static void go(int c) { switch (c) { @CASES@ } }
int main() {
  for (int c = 0; c < @N@; c++) for (int k = 0; k < 40; k++) {
    uint32_t lo = 0xFFFFFFFFu, hi = 0;
    for (uint32_t r = 0; r < 600; r++) {
      g_rnd = r < 2 ? r * 10000u : r * 2654435761u;      // 50 %, 100 % and values in between
      remoteTelemetryBackoffStep = (uint8_t)k; remoteTelemetryStopped = remoteTelemetryBlockedNow = false;
      go(c);
      const uint32_t w = remoteTelemetryNextProbe - g_now;
      if (w < lo) lo = w;
      if (w > hi) hi = w;
    }
    printf("M %d %d %u %u %d\n", c, k, (unsigned)lo, (unsigned)hi, (int)remoteTelemetryBackoffStep - k);
  }
  return 0;
}
"""

SILENT = "  if (is(\"down\") && t < 240u * 60000u) return 0;\n"


def source(text, policy_path):
    old = "static uint32_t remoteTelemetryCapMs() {" in text
    pre = reset.OUT_PRE.replace("@HDR@", str(policy_path).replace("\\", "/"))
    pre = pre.replace("static int g_blocked = 0;\nstatic void remoteTelemetryBlocked() { g_blocked++; }\n",
                      "static rtel::RemoteCfg remoteTelemetryRemote = {rtel::RM_DEFAULT, 0, 0, false};\nstatic void remoteTelemetryApplyRemote() {}\n")
    pre, n = re.subn(r"static uint32_t remoteTelemetryRandom\(\) \{[^\n]*\n", "static uint32_t g_rnd = 0;\nstatic uint32_t remoteTelemetryRandom() { return g_rnd; }\n", pre)
    assert n == 1 and "g_blocked" not in pre
    if old:
        pre += "static rtel::RateAvg remoteTelemetryRate = {14131u, 60};      // the busiest class: half its buffer is about 55 minutes\n"
    a = text.index("static const uint8_t REMOTE_TELEMETRY_REFUSE_MAX")
    body = text[a:text.index("static bool remoteTelemetryOutcomeKeeps(", a)]
    for h in (["static uint32_t remoteTelemetryCapMs() {"] if old else []) + ["static void remoteTelemetryBackoff(", "static void remoteTelemetryBlocked() {",
              "static bool remoteTelemetryOutcomeKeeps(", "static void remoteTelemetryUploadDone("]:
        body += extract(text, h)
    cases = " ".join(f"case {i}: {{ {c} }} break;" for i, c in enumerate(CASES.values()))
    return pre + body + MAIN.replace("@CASES@", cases).replace("@N@", str(len(CASES)))


def table(tmp, name, change=lambda f, s: s):
    text = {f: change(f, (SRC / f).read_text(encoding="utf-8").replace("\r\n", "\n")) for f in ("RemoteTelemetryDevice.h", "RemoteTelemetryPolicy.h")}
    d = Path(tmp) / name
    d.mkdir()
    (d / "RemoteTelemetryPolicy.h").write_text(text["RemoteTelemetryPolicy.h"], encoding="utf-8")
    cpp = d / "cap.cpp"
    cpp.write_text(source(text["RemoteTelemetryDevice.h"], d / "RemoteTelemetryPolicy.h"), encoding="utf-8")
    exe = compile_cpp(cpp, d / ("cap.exe" if os.name == "nt" else "cap"))
    if exe is None:
        return None
    rows = {}
    for line in subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.splitlines():
        c, _, lo, hi, step = (int(x) for x in line.split()[1:])
        rows.setdefault(list(CASES)[c], []).append((lo, hi, step))
    return rows


class NoWaitAboveTenMinutes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.rows = table(cls.tmp.name, "real")
        if cls.rows is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_reason_and_any_number_of_failures(self):
        self.assertEqual(list(self.rows), list(CASES))
        for name, rows in self.rows.items():
            with self.subTest(name):
                print(f"  {name}: longest {max(hi for _, hi, _ in rows) / MIN:.1f} min")
                self.assertEqual([hi for _, hi, _ in rows], STEPS)
                self.assertEqual([lo for lo, _, _ in rows], [s // 2 for s in STEPS], "a random part of 50 to 100 %")
                self.assertEqual({s for _, _, s in rows}, {1}, "every failure counts one step")

    def test_a_maximum_of_15_minutes_goes_red(self):
        def change(f, s):
            if f.endswith("Policy.h"):
                s, n = re.subn(r"BACKOFF_MAX_MS( *)= 10UL", r"BACKOFF_MAX_MS\1= 15UL", s)
                self.assertEqual(n, 1)
            return s
        rows = table(self.tmp.name, "m15", change)
        self.assertEqual(max(hi for r in rows.values() for _, hi, _ in r), 15 * MIN)

    def test_the_regular_check_is_ten_minutes_too(self):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8")
        self.assertRegex(dev, r"REMOTE_TELEMETRY_REFRESH_MS = 10UL \* 60UL \* 1000UL;")

    def test_four_hours_of_silence_cost_no_record(self):
        old_server, old_main = send.SERVER, send.MAIN
        try:
            at = "  if (is(\"window\")"
            self.assertEqual(send.SERVER.count(at), 1)
            send.SERVER = send.SERVER.replace(at, SILENT + at)
            self.assertEqual(send.MAIN.count("pass < 4 * 7200"), 1)
            send.MAIN = send.MAIN.replace("pass < 4 * 7200", "pass < 6 * 7200")
            exe = send.build(self.tmp.name, "down")
        finally:
            send.SERVER, send.MAIN = old_server, old_main
        for rnd in (0, 3333, 10000):
            with self.subTest(rnd=rnd):
                offers, end, _ = send.run(exe, "down", rnd)
                gaps = [b[1] - a[1] for a, b in zip(offers, offers[1:]) if a[2] == 0]
                first = next(t for _, t, st in offers if st == 200) - 240 * MIN
                print(f"  random {rnd}: {len(gaps)} attempts in four hours, longest wait {max(gaps) / MIN:.2f} min, first record {first / MIN:.2f} min after the return")
                self.assertLessEqual(max(gaps), 10 * MIN + 1500)      # the task looks every 500 ms
                self.assertLessEqual(first, 10 * MIN + 1500)
                send.all_stored(end, "no record is given up")
                send.in_order(offers)


if __name__ == "__main__":
    unittest.main(verbosity=2)
