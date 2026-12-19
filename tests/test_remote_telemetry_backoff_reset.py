#!/usr/bin/env python3
"""TASK-3516 AC2 (ADR-353 rule 3): the backoff step goes back to 0 only when a record was stored, never at a login.

A collection point whose login answers 200 while its batch route fails must let the wait climb. Before this task
remoteTelemetryResume() (the login 200 of the probe) set the step to 0, so the wait bounced between 30 and 60 s forever.

Compiles the REAL remoteTelemetryResume() and remoteTelemetryBackoff() of src/OTGW-firmware/RemoteTelemetryDevice.h with the
REAL src/OTGW-firmware/RemoteTelemetryPolicy.h; only the environment (clock, random value, capture, markers) is a stub.
The loop of a server model is: login 200 (Resume), upload fails (Backoff "upload failed"), wait, again.
Run: python tests/test_remote_telemetry_backoff_reset.py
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
import test_remote_telemetry_local_start_leak as leak  # noqa: E402

SRC = HERE.parent / "src" / "OTGW-firmware"

PRE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "@HDR@"
#define F(x) (reinterpret_cast<const __FlashStringHelper *>(x))
#define PSTR(x) (x)
class __FlashStringHelper;
#define DebugTf(...) do {} while (0)
#define DebugTln(...) do {} while (0)
static uint32_t g_now = 0;
static uint32_t millis() { return g_now; }
static uint32_t platformHardwareRandom() { return 10000u; }   // 100 % of the base: the wait is the base itself
static uint32_t remoteTelemetryRandom() { return 10000u; }    // TASK-3516 rule 5: the per-unit generator, pinned the same way
enum { SVC_OFF, SVC_PROBE, SVC_UP, SVC_BACKOFF, SVC_UID_TAKEN };
static int remoteTelemetrySvc = SVC_PROBE;
static uint8_t remoteTelemetryBackoffStep = 0;
static uint32_t remoteTelemetryNextProbe = 0;
static bool remoteTelemetryWanted = true, remoteTelemetryActive = true, remoteTelemetryLastSkipped = false;
static volatile bool remoteTelemetryStopped = false, remoteTelemetryBlockedNow = false;
static const uint32_t REMOTE_TELEMETRY_SKIP_RETRY_MS = 30000;
static char remoteTelemetryUid[16] = "testunit01";
static void remoteTelemetryPause(bool) {}
static void remoteTelemetryUpdateActive() {}
static void remoteTelemetryEvUploadPause(bool, const char *) {}
static uint32_t remoteTelemetryCapMs() { return rtel::BACKOFF_MAX_MS; }   // the real cap is class Outcomes below
"""

MAIN = r"""
int main() {
  for (int round = 0; round < 10; round++) {
    remoteTelemetryResume();                                   // the login answers 200
    remoteTelemetryBackoff(F("upload failed"), false);         // the batch route fails
    printf("W %d %u %u\n", round, (unsigned)(remoteTelemetryNextProbe - g_now), (unsigned)remoteTelemetryBackoffStep);
    g_now = remoteTelemetryNextProbe;
  }
  return 0;
}
"""


class BackoffReset(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        heads = ["static void remoteTelemetryResume() {", "static void remoteTelemetryBackoff("]
        body = "".join(leak.extract(dev, h) for h in heads)
        cls.tmp = tempfile.TemporaryDirectory()
        hdr = str(SRC / "RemoteTelemetryPolicy.h").replace("\\", "/")
        cpp = Path(cls.tmp.name) / "reset.cpp"
        cpp.write_text(PRE.replace("@HDR@", hdr) + body + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / ("reset.exe" if os.name == "nt" else "reset"))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        print(out)
        cls.w = {int(p[1]): (int(p[2]), int(p[3])) for p in (l.split() for l in out.splitlines()) if p[:1] == ["W"]}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_login_ok_batch_fails_the_wait_climbs(self):
        waits = [self.w[i][0] for i in range(10)]
        self.assertEqual(waits[:5], [60000, 120000, 240000, 480000, 900000],
                         "a login 200 must not reset the step: 1, 2, 4, 8 min, then the cap of this outcome")
        self.assertTrue(all(w >= 15 * 60000 for w in waits[4:]), waits)

    def test_step_keeps_counting(self):
        self.assertEqual([self.w[i][1] for i in range(5)], [1, 2, 3, 4, 5])


OUT_PRE = PRE.replace("static uint32_t remoteTelemetryCapMs() { return rtel::BACKOFF_MAX_MS; }   // the real cap is class Outcomes below\n", "").replace("static void remoteTelemetryEvUploadPause(bool, const char *) {}\n", r"""static void remoteTelemetryEvUploadPause(bool, const char *) {}
#ifdef _MSC_VER
#define __atomic_fetch_add(p, v, o) (*(p) += (v))
#endif
#define __ATOMIC_RELAXED 0
struct Ring { uint32_t cap = 1536u * 1024u; int released = 0; void upRelease() { released++; } };
static Ring remoteTelemetryRing;
static int g_ringLock;
typedef int *PlatformMutex;
static PlatformMutex remoteTelemetryRingLock = &g_ringLock;
static bool platformMutexLock(PlatformMutex, uint32_t) { return true; }
static void platformMutexUnlock(PlatformMutex) {}
static int g_blocked = 0;
static void remoteTelemetryBlocked() { g_blocked++; }
static uint32_t remoteTelemetryRefusedLost = 0, remoteTelemetryLostRecordsPending = 0;
static rtel::RateAvg remoteTelemetryRate;
""")

OUT_MAIN = r"""
static void fail(int n, rtel::Outcome o, const char *tag, bool login = true) {
  for (int i = 0; i < n; i++) {
    if (login) remoteTelemetryResume();                         // the attempt is preceded by a good login (none when the probe gets no answer)
    remoteTelemetryUploadDone(100, o, false);
    printf("%s %d %u %u\n", tag, i, (unsigned)(remoteTelemetryNextProbe - g_now), (unsigned)remoteTelemetryBackoffStep);
    g_now = remoteTelemetryNextProbe;
  }
}
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  for (int m = 0; m < 30; m++) rtel::rateUpdate(remoteTelemetryRate, 14131u);   // 13.8 KB a minute: half the buffer is about 55.7 min
  if (c[0] == 'D') fail(12, rtel::OUT_DOWN, "D");                    // silent service: up to half the buffer time
  else if (c[0] == 'A') fail(12, rtel::OUT_AUTH, "A");               // 401/403: 15 min
  else if (c[0] == 'W') { remoteTelemetryRate = rtel::RateAvg(); for (int m = 0; m < 9; m++) rtel::rateUpdate(remoteTelemetryRate, 14131u); fail(12, rtel::OUT_DOWN, "W"); }
  else if (c[0] == 'P' || c[0] == 'Q') {                            // ADR-353 rule 2: a maintainer pause or stop answers 503 at the gate
    const char *body = c[0] == 'P' ? "{\"data\":{},\"message\":\"otgw-paused\",\"status\":503}"
                                   : "{\"data\":{},\"message\":\"otgw-stopped\",\"status\":503}";
    fail(12, rtel::classifyReply(503, body), c[0] == 'P' ? "P" : "Q");
  }
  else if (c[0] == 'S') { remoteTelemetryStopped = true; fail(12, rtel::OUT_DOWN, "S"); }    // a stopped unit whose refresh times out
  else if (c[0] == 'B') { remoteTelemetryBlockedNow = true; fail(12, rtel::OUT_DOWN, "B", false); } // a blocked unit whose probe gets no answer
  else if (c[0] == 'R') fail(12, rtel::classifyReply(503, "{\"data\":{},\"message\":\"otgw-ingest-paused (restart ramp)\",\"status\":503}"), "R");
  else if (c[0] == 'G') fail(12, rtel::classifyReply(503, "{\"data\":{},\"message\":\"otgw-ingest-paused (gate error)\",\"status\":503}"), "G");
  else if (c[0] == 'C') fail(12, rtel::classifyReply(503, "<html><title>503</title>tunnel down, see otgw-paused docs</html>"), "C");   // proxy page, no gate message
  else if (c[0] == 'Y') fail(12, rtel::classifyReply(502, "{\"data\":{},\"message\":\"otgw-paused\",\"status\":502}"), "Y");     // only a 503 counts
  else if (c[0] == 'X') fail(12, rtel::classifyReply(503, "{\"message\":\"Service Unavailable\"}"), "X");   // a plain 503: silence
  else if (c[0] == 'K') {                                            // reset only on a stored record
    fail(5, rtel::OUT_DOWN, "K");
    remoteTelemetryUploadDone(100, rtel::OUT_OK, false); printf("OK %u %d\n", (unsigned)remoteTelemetryBackoffStep, remoteTelemetryRing.released);
    fail(3, rtel::OUT_DOWN, "K");
    remoteTelemetryUploadDone(101, rtel::OUT_DUPLICATE, false); printf("DUP %u %d\n", (unsigned)remoteTelemetryBackoffStep, remoteTelemetryRing.released);
    fail(3, rtel::OUT_DOWN, "K");
    remoteTelemetryUploadDone(102, rtel::OUT_REFUSED, false); remoteTelemetryUploadDone(102, rtel::OUT_REFUSED, false);
    remoteTelemetryUploadDone(102, rtel::OUT_REFUSED, false);        // the third refusal gives it up: released, counted, no reset
    printf("GIVEUP %u %d %u\n", (unsigned)remoteTelemetryBackoffStep, remoteTelemetryRing.released, (unsigned)remoteTelemetryRefusedLost);
    remoteTelemetryUploadDone(103, rtel::OUT_DOWN, true); printf("BLOCK %d\n", g_blocked);
  }
  return 0;
}
"""


class Outcomes(unittest.TestCase):
    """ADR-353 rules 1 to 3 through the REAL remoteTelemetryUploadDone, remoteTelemetryOutcomeKeeps, remoteTelemetryBackoff,
    remoteTelemetryCapMs and remoteTelemetryResume; the ring and the block handler are stubs."""

    @classmethod
    def setUpClass(cls):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        heads = ["static uint32_t remoteTelemetryCapMs() {", "static void remoteTelemetryResume() {", "static void remoteTelemetryBackoff(",
                 "static bool remoteTelemetryOutcomeKeeps(", "static void remoteTelemetryUploadDone("]
        body = "".join(leak.extract(dev, h) for h in heads)
        a = dev.index("static const uint8_t REMOTE_TELEMETRY_REFUSE_MAX")
        state = dev[a:dev.index("static bool remoteTelemetryOutcomeKeeps(", a)]   # the refusal-run state the real function uses
        cls.tmp = tempfile.TemporaryDirectory()
        hdr = str(SRC / "RemoteTelemetryPolicy.h").replace("\\", "/")
        cpp = Path(cls.tmp.name) / "out.cpp"
        cpp.write_text(OUT_PRE.replace("@HDR@", hdr) + state + body + OUT_MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("out.exe" if os.name == "nt" else "out"))
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, c):
        out = subprocess.run([str(self.exe), c], capture_output=True, text=True, check=True).stdout
        print(f"  {c}: {out.strip().splitlines()[-3:]}")
        return [l.split() for l in out.splitlines()]

    def waits(self, rows, tag):
        return [int(r[2]) for r in rows if r[0] == tag]

    def test_down_backs_off_to_half_the_buffer_time(self):
        w = self.waits(self.run_case("D"), "D")
        self.assertEqual(w[:5], [60000, 120000, 240000, 480000, 960000])
        self.assertTrue(all(54 * 60000 <= x <= 57 * 60000 for x in w[6:]), w)

    def test_an_answer_keeps_the_15_minute_cap(self):
        w = self.waits(self.run_case("A"), "A")
        self.assertEqual(max(w), 15 * 60000)

    def test_before_ten_minutes_of_rate_the_floor_holds(self):
        w = self.waits(self.run_case("W"), "W")
        self.assertEqual(max(w), 15 * 60000)

    def test_paused_and_stopped_at_the_gate_keep_15_min(self):
        for c in "PQ":
            w = self.waits(self.run_case(c), c)
            self.assertEqual(max(w), 15 * 60000, f"{c}: rule 2, a gateway the maintainer paused or stopped polls every 15 min")

    def test_stopped_or_blocked_unit_keeps_15_min_on_silence(self):
        for c in "SB":
            w = self.waits(self.run_case(c), c)
            self.assertEqual(max(w), 15 * 60000, f"{c}: rule 2, stop and block keep the 15 minute cap")

    def test_every_503_of_our_gate_keeps_15_min(self):
        # ADR-353 rule 2 as clarified by the architect 2026-12-19 (option A): a deliberate 503 of the ingest gate is an answer
        for c in "RG":
            w = self.waits(self.run_case(c), c)
            self.assertEqual(max(w), 15 * 60000, c)

    def test_a_plain_503_a_proxy_page_and_a_502_are_silence(self):
        for c in "XCY":
            w = self.waits(self.run_case(c), c)
            self.assertTrue(54 * 60000 <= max(w) <= 57 * 60000, (c, w))

    def test_reset_only_on_a_stored_record(self):
        rows = {r[0]: r[1:] for r in self.run_case("K") if r[0] in ("OK", "DUP", "GIVEUP", "BLOCK")}
        self.assertEqual(rows["OK"], ["0", "1"])
        self.assertEqual(rows["DUP"], ["0", "2"])
        self.assertEqual(rows["GIVEUP"][1:], ["3", "1"], "the third refusal releases the record and counts it lost")
        self.assertNotEqual(rows["GIVEUP"][0], "0", "a record given up is not a stored record: no reset")
        self.assertEqual(rows["BLOCK"], ["1"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
