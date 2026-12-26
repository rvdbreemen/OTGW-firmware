#!/usr/bin/env python3
"""TASK-3217 review R1-R4 (otgw-architect, 2026-12-03): a lock timeout must fail CLOSED.

remoteTelemetrySeqPeek() read the next seq under the recorder lock and returned 0 when the lock was not free in 50 ms.
Every caller used that 0 as "the newest seq + 1":
  R1  the upload start did upStart(0): the cursor sat at 0 and the uploader sent EVERY ring entry, including records
      captured before the Yes and local-recording records that are LAN only (ADR-302 decision 1, ADR-315 decision 7)
  R2  the local start did localStart(0): the LAN download window opened at seq 0 and served upload-only entries
      (decision 6); the local stop closed the window at 0 when the peek failed
  R3  the local stop cleared LocalOn before it took the ring lock: on a lock timeout the window stayed open and the heap
      ring stayed allocated
  R4  RingStore dropped a record on a ring-lock timeout without counting the loss (since ADR-417 it is kept and tried again)

This test compiles the REAL functions of RemoteTelemetryDevice.h against stubs whose locks can be made to time out.
TASK-3350 (dev, 2026-12-10): a board without PSRAM no longer starts the recorder, so the heap-ring variants of R2 (a refused
start keeps no ring) and R3 (a failed stop keeps the heap ring) cannot be reached and are not tested here; the PSRAM cases stay.
R4 and the wiring of remoteTelemetryStart() are checked in the source text (Start needs the whole device to compile).
Run: python tests/test_remote_telemetry_seq_fail_closed.py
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
from test_sat_pwm_override import compile_cpp  # noqa: E402
import test_remote_telemetry_local_start_leak as leak  # noqa: E402

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))

RING = r"""struct Ring { uint8_t *mem = nullptr; uint32_t cap = 0; bool upOn = false; uint64_t upSeq = 0;
  bool winSet = false, winOpen = false; uint64_t winFrom = 0, winTo = 0; uint64_t newest = 0; bool haveNewest = false;
  void init(uint8_t *m, uint32_t c) { mem = m; cap = c; upOn = false; winSet = false; winOpen = false; }
  void upStart(uint64_t n) { upOn = true; upSeq = n; }
  void localStart(uint64_t n) { winSet = true; winOpen = true; winFrom = n; winTo = 0; }
  void localStop(uint64_t last) { if (winSet) { winOpen = false; winTo = last; } }
  uint64_t skipFrom = 0, skipTo = 0; int skips = 0;
  void upSkip(uint64_t f, uint64_t t) { skipFrom = f; skipTo = t; skips++; }
  bool newestSeq(uint64_t &s) const { if (!haveNewest) return false; s = newest; return true; } };
"""
LOCKS = r"""static int g_mutex2;
static bool g_failRec = false, g_failRingLock = false;
static int g_failRecNth = 0;      // > 0: the Nth recorder-lock call from now times out, the others work
PlatformMutex platformMutexCreate() { return &g_mutex2; }
bool platformMutexLock(PlatformMutex m, uint32_t) {
  if (m == &g_mutex) { if (g_failRecNth > 0 && --g_failRecNth == 0) return false; return !g_failRec; }
  return !g_failRingLock;
}
"""


def build_pre():
    pre = leak.PRE
    a = pre.index("struct Ring {")
    b = pre.index("static Ring remoteTelemetryRing;")
    pre = pre[:a] + RING + pre[b:]
    pre = pre.replace("PlatformMutex platformMutexCreate() { return &g_mutex; }\n", "")
    pre = pre.replace("bool platformMutexLock(PlatformMutex, uint32_t) { return true; }\n", LOCKS)
    return pre


MAIN = r"""
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  g_has_psram = true; g_init_ok = true; g_psram_free = 1930000;
  remoteTelemetrySeqNext = 100;
  if (c[0] == '1') {                       // R1: upload start, recorder lock times out
    remoteTelemetryRingEnsure();
    g_failRec = true;
    bool ok = remoteTelemetryUpStartFresh();
    printf("ok=%d upOn=%d upSeq=%llu\n", (int)ok, (int)remoteTelemetryRing.upOn, (unsigned long long)remoteTelemetryRing.upSeq);
  } else if (c[0] == '2') {                // R1 control: lock free, the cursor starts at seq + 1
    remoteTelemetryRingEnsure();
    bool ok = remoteTelemetryUpStartFresh();
    printf("ok=%d upOn=%d upSeq=%llu\n", (int)ok, (int)remoteTelemetryRing.upOn, (unsigned long long)remoteTelemetryRing.upSeq);
  } else if (c[0] == '3') {                // R2: local start, recorder lock times out
    remoteTelemetryRingEnsure();
    g_failRec = true;
    uint8_t r = remoteTelemetryLocalStart();
    printf("r=%u on=%d winSet=%d winOpen=%d winFrom=%llu\n", r, (int)remoteTelemetryLocalOn, (int)remoteTelemetryRing.winSet,
           (int)remoteTelemetryRing.winOpen, (unsigned long long)remoteTelemetryRing.winFrom);
  } else if (c[0] == '5') {                // R2: local stop (PSRAM ring), recorder lock times out: close with the ring's newest seq
    remoteTelemetryRingEnsure();
    remoteTelemetryLocalStart();
    remoteTelemetryRing.newest = 140; remoteTelemetryRing.haveNewest = true;
    g_failRec = true;
    bool ok = remoteTelemetryLocalStop();
    printf("ok=%d winOpen=%d winTo=%llu on=%d\n", (int)ok, (int)remoteTelemetryRing.winOpen, (unsigned long long)remoteTelemetryRing.winTo, (int)remoteTelemetryLocalOn);
  } else if (c[0] == '6') {                // R3: local stop, ring lock times out: still on, window open, nothing half done
    remoteTelemetryRingEnsure();
    remoteTelemetryLocalStart();
    g_failRingLock = true;
    bool ok = remoteTelemetryLocalStop();
    printf("ok=%d on=%d winOpen=%d\n", (int)ok, (int)remoteTelemetryLocalOn, (int)remoteTelemetryRing.winOpen);
  } else if (c[0] == '9') {                // N1: nothing was ever started (no ring lock): the stop has nothing to do and succeeds
    bool ok = remoteTelemetryLocalStop();
    printf("ok=%d on=%d\n", (int)ok, (int)remoteTelemetryLocalOn);
  } else if (c[0] == '8') {                // control: the stop with every lock free closes the window at the peeked seq - 1
    remoteTelemetryRingEnsure();
    remoteTelemetryLocalStart();
    remoteTelemetrySeqNext = 120;
    bool ok = remoteTelemetryLocalStop();
    printf("ok=%d on=%d winOpen=%d winTo=%llu\n", (int)ok, (int)remoteTelemetryLocalOn, (int)remoteTelemetryRing.winOpen, (unsigned long long)remoteTelemetryRing.winTo);
  }
  return 0;
}
"""


def extract(src, head):
    return leak.extract(src, head)


class SeqFailClosed(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        heads = ["static bool remoteTelemetryRingEnsure() {", "static bool remoteTelemetrySeqPeek(uint64_t &out) {",
                 "static bool remoteTelemetryUpStartFresh() {", "uint8_t remoteTelemetryLocalStart() {", "bool remoteTelemetryLocalStop() {"]
        body = "".join(extract(cls.dev, h) for h in heads)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "seq.cpp"
        cpp.write_text(build_pre() + body + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("seq.exe" if os.name == "nt" else "seq"))
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, c):
        out = subprocess.run([str(self.exe), c], capture_output=True, text=True, check=True).stdout.strip()
        print(f"  {c}: {out}")
        return dict(kv.split("=") for kv in out.split())

    def test_r1_upload_start_with_a_failed_peek_does_not_start(self):
        r = self.run_case("1")
        self.assertEqual(r["ok"], "0", "the upload start must report the failure")
        self.assertEqual(r["upOn"], "0", "upOn with a cursor at 0 uploads every ring entry (privacy)")

    def test_r1_control_upload_start_begins_after_the_newest_seq(self):
        r = self.run_case("2")
        self.assertEqual((r["ok"], r["upOn"], r["upSeq"]), ("1", "1", "100"))

    def test_r2_local_start_with_a_failed_peek_is_refused(self):
        r = self.run_case("3")
        self.assertEqual(r["r"], "3", "refused (DIAG_REFUSED_ALLOC)")
        self.assertEqual((r["on"], r["winSet"], r["winOpen"]), ("0", "0", "0"), "a window from seq 0 serves upload-only entries on the LAN")

    def test_r2_local_stop_with_a_failed_peek_closes_at_the_rings_newest_seq(self):
        r = self.run_case("5")
        self.assertEqual((r["ok"], r["on"], r["winOpen"]), ("1", "0", "0"))
        self.assertEqual(r["winTo"], "140", "closing at 0 would hide the whole recording; leaving it open would serve later upload entries")

    def test_r3_stop_that_cannot_take_the_ring_lock_changes_nothing(self):
        r = self.run_case("6")
        self.assertEqual((r["ok"], r["on"], r["winOpen"]), ("0", "1", "1"), "LocalOn was cleared before the lock: the state is half stopped")

    def test_n1_stop_without_a_ring_lock_succeeds(self):
        r = self.run_case("9")
        self.assertEqual((r["ok"], r["on"]), ("1", "0"), "a stop that cannot run because nothing runs must not leave the setting stuck on")

    def test_control_stop_with_every_lock_free(self):
        r = self.run_case("8")
        self.assertEqual((r["ok"], r["on"], r["winOpen"], r["winTo"]), ("1", "0", "0", "119"))


class SourceWiring(unittest.TestCase):
    """Start() is not compilable on the host: its wiring is read from the source."""

    @classmethod
    def setUpClass(cls):
        cls.dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_no_caller_uses_a_peek_that_falls_back_to_zero(self):
        self.assertNotIn("static uint64_t remoteTelemetrySeqPeek()", self.dev)
        self.assertEqual(len(re.findall(r"remoteTelemetrySeqPeek\(\)", self.dev)), 0, "every caller takes the value by reference and checks the result")

    def test_start_stops_when_the_upload_cursor_cannot_be_set(self):
        start = extract(self.dev, "static void remoteTelemetryStart() {")
        i = start.index("\n  if (!remoteTelemetryUpStartFresh()) {")   # exactly this guard, not a disabled one
        self.assertIn("remoteTelemetryWanted = false;", start[i:i + 400], "a failed cursor start must undo Wanted and return")
        self.assertLess(i, start.index("remoteTelemetrySvc = SVC_PROBE;"))
        self.assertIn("remoteTelemetryStartRetry = true;", start)

    def test_loop_retries_a_failed_start(self):
        loop = extract(self.dev, "void remoteTelemetryLoop() {")
        self.assertIn("remoteTelemetryStartRetry", loop)

    def test_n1_the_setting_follows_a_successful_stop(self):
        ino = (SRC / "localRecording.ino").read_text(encoding="utf-8").replace(chr(13) + chr(10), chr(10))
        stop = extract(ino, "bool recordingStop()")
        self.assertLess(stop.index("remoteTelemetryLocalStop()"), stop.index('updateSetting("DiagRecordingOn", "false")'),
                        "the setting must not be written before the stop")
        self.assertIn("if (ok)", stop, "a stop that failed (lock busy) keeps the recording and the setting on")

    def test_r4_a_ring_lock_timeout_in_ringstore_keeps_the_record(self):
        """ADR-417 decision 1: nothing is lost, so nothing is counted; the behaviour runs in test_telemetry_staging_no_loss_3890.py."""
        store = extract(self.dev, "static rtel::StoreResult remoteTelemetryRingStore(rtel::Slot &q) {")
        self.assertIn("if (!platformMutexLock(remoteTelemetryRingLock, 200)) return rtel::STORE_RETRY;", store)
        close = extract(self.dev, "static void remoteTelemetryCloseLocked(int64_t reopenMs) {")
        for need in ("remoteTelemetryLocalLost++", "remoteTelemetryRecordLossPending", "remoteTelemetryDroppedRecords++"):
            self.assertIn(need, close, "a record without a free slot is the one loss at the hand-off, and it is counted")


if __name__ == "__main__":
    unittest.main(verbosity=2)
