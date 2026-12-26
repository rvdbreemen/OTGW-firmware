#!/usr/bin/env python3
"""TASK-3217 (Robert, 2026-12-11, DM 1581006500242006087 "B"): on a 2 MB PSRAM unit with remote upload on, the local
recording starts AND the upload keeps running at once. One ring serves both (ADR-315 decisions 8 and 9).

Field fact (bench .63, 2 MB PSRAM, largest free block about 1.38 MB, documented in tests/test_remote_telemetry_local_start_leak.py):
before TASK-3217 the upload took its own queue first and the local recording asked for a fixed 1.5 MB ring: refused
(DIAG_REFUSED_ALLOC, "allocation failed").

This test compiles the REAL rtel::RecRing (RecRing.h), the REAL RemoteTelemetryPolicy.h and the REAL functions of
RemoteTelemetryDevice.h that start the upload and the local recording on a PSRAM board:
  remoteTelemetryRingEnsure, remoteTelemetryInitCore, remoteTelemetrySeqPeek, remoteTelemetryUpStartFresh,
  remoteTelemetryLocalStart, remoteTelemetryLocalStop
against stubs for the platform (PSRAM allocator with the .63 free-block numbers, locks, the task create, the recorder).
  A  upload on first (ring, init, cursor, three unsent records), then a local recording starts:
       started (r=0), the same ring (no second PSRAM block), the upload still on, the three records still unsent and the
       uploader still loads the oldest one (seq 100), the LAN window opens at the next seq.
  B  local recording first, then the upload starts: the same ring, the upload cursor set, nothing cleared.
  C  the same as A on a board with 3.5 MB free (control: the result does not depend on the board size).
  D  a stop of the local recording leaves the upload on and the unsent records in the ring.
Mutants (each must turn A red): the local start re-initialises a ring that holds unsent records (decision 8 gone); the
ring has the fixed 1.5 MB size of before TASK-3217 (a 2 MB board then refuses: the field defect).
Red on dev: dev has no shared ring (no remoteTelemetryRingEnsure, a slot queue taken at the upload start): the functions
under test do not exist there, and its LocalStart on 1.38 MB free is refused (see the TASK-3217 notes for that run).
Run: python tests/test_rtel_two_mb_upload_and_local.py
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

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))

PRE = r"""
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <new>
#include <string.h>
#ifdef _MSC_VER
#define __builtin_strncmp strncmp
#define __builtin_strstr strstr
#endif
#include "RecRing.h"
#include "RemoteTelemetryPolicy.h"
namespace rtel { static const size_t REC_MAX_BYTES = 4144u; }   // RemoteTelemetryCodec.h holds the real value (4 x 4144 B staging)
#define PSTR(s) s
#define F(s) s
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
enum { DIAG_START_OK = 0, DIAG_START_ALREADY = 1, DIAG_REFUSED_HEAP = 2, DIAG_REFUSED_ALLOC = 3, DIAG_REFUSED_NO_PSRAM = 4 };
static const uint32_t REMOTE_TELEMETRY_TASK_STACK = 10240;
static const uint32_t REMOTE_TELEMETRY_RING_HEAP = 8192u;
static const uint32_t REMOTE_TELEMETRY_RING_PSRAM = 1536u * 1024u;
static const uint32_t REMOTE_TELEMETRY_PSRAM_SPARE = 160u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_OTHERS = 64u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_MIN = 256u * 1024u;
static const int REMOTE_TELEMETRY_STAGE = 4;
#define MALLOC_CAP_SPIRAM 0
#define MALLOC_CAP_INTERNAL 0
#define MALLOC_CAP_8BIT 0
typedef void *PlatformMutex;
static int g_mutex;
PlatformMutex platformMutexCreate() { return &g_mutex; }
bool platformMutexLock(PlatformMutex, uint32_t) { return true; }
void platformMutexUnlock(PlatformMutex) {}
static bool g_has_psram = false;
static uint32_t g_psram_free = 0;               // the largest free PSRAM block, also what is left in total
static uint32_t g_psram_blocks = 0;             // PSRAM blocks taken since the start
bool platformHasPsram() { return g_has_psram; }
size_t heap_caps_get_largest_free_block(int) { return g_psram_free; }
void *platformPsramAllocOnce(size_t n) {        // one PSRAM block, never freed
  if (n > g_psram_free) return nullptr;
  g_psram_free -= (uint32_t)n; g_psram_blocks++;
  return std::malloc(n);
}
void *heap_caps_malloc(size_t n, int) { return std::malloc(n); }
bool platformTaskCreatePinnedPsramStack(void (*)(void *), const char *, uint32_t, void *, int) { return true; }
bool platformTaskCreatePinnedPsramStackOnly(void (*)(void *), const char *, uint32_t, void *, int) { return true; }
static void remoteTelemetryStoreTask(void *) {}
static const uint32_t REMOTE_TELEMETRY_STORE_STACK = 4096;
static void remoteTelemetryTask(void *) {}
static void remoteTelemetryIdentity() {}
static uint64_t remoteTelemetryNowUs() { return 0; }
struct RemoteTelemetryRec { void begin(uint64_t) {} };
static RemoteTelemetryRec remoteTelemetry;
struct RemoteTelemetryBufs { uint8_t b[4096]; bool storeTask; };
static RemoteTelemetryBufs *remoteTelemetryBufs = nullptr;
static uint8_t remoteTelemetrySendBuf[rtel::REC_MAX_BYTES];
static rtel::Slot remoteTelemetryStage[REMOTE_TELEMETRY_STAGE] = {};
static int remoteTelemetryStageCount = 0;
static rtel::RecRing remoteTelemetryRing;
static PlatformMutex remoteTelemetryRingLock = nullptr;
static PlatformMutex remoteTelemetryLock = nullptr;
static volatile bool remoteTelemetryLocalOn = false;
static uint8_t remoteTelemetryLocalLastStart = DIAG_START_OK;
static uint8_t *remoteTelemetryRingPsram = nullptr;
static uint32_t remoteTelemetryRingPsramCap = 0;
enum { RING_WHY_NONE = 0, RING_WHY_FLOOR = 1, RING_WHY_ALLOC = 2 };
static uint8_t remoteTelemetryRingWhy = RING_WHY_NONE;
static uint64_t remoteTelemetrySeqNext = 0;
static uint8_t *remoteTelemetryRingHeap = nullptr;
static uint32_t remoteTelemetryLocalLost = 0;
static bool remoteTelemetryTaskStarted = false;
"""

MAIN = r"""
static bool put(uint64_t seq, uint32_t len) {
  if (!remoteTelemetryRing.begin(4, len, seq, (int64_t)seq * 1000, 0)) return false;
  for (uint32_t i = 0; i < len; i++) remoteTelemetryRing.byte((uint8_t)(seq + i));
  remoteTelemetryRing.commit();
  return true;
}
static void show(const char *tag, int r, uint32_t capBefore, uint32_t leftBefore, uint32_t blocksBefore) {
  uint8_t dst[rtel::REC_MAX_BYTES];
  bool have = remoteTelemetryRing.upLoad(dst, sizeof(dst));
  printf("%s r=%d cap=%u same_cap=%d same_psram=%d blocks=%u upOn=%d entries=%u unsent=%u up_seq=%llu on=%d winSet=%d winFrom=%llu\n",
         tag, r, (unsigned)remoteTelemetryRing.cap, (int)(remoteTelemetryRing.cap == capBefore), (int)(g_psram_free == leftBefore),
         (unsigned)(g_psram_blocks - blocksBefore), (int)remoteTelemetryRing.upOn, (unsigned)remoteTelemetryRing.entries,
         (unsigned)remoteTelemetryRing.unsentCount(), (unsigned long long)(have ? remoteTelemetryRing.up.seq : 0),
         (int)remoteTelemetryLocalOn, (int)remoteTelemetryRing.winSet, (unsigned long long)remoteTelemetryRing.winFrom);
}
static bool uploadStart() {      // what remoteTelemetryStart() does on a PSRAM board, minus the consent and the network
  if (!remoteTelemetryRingEnsure()) return false;
  if (!remoteTelemetryInitCore()) return false;
  return remoteTelemetryUpStartFresh();
}
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  g_has_psram = true;
  g_psram_free = (c[0] == 'C') ? 3500000u : 1380000u;   // .63 as measured: largest block about 1.38 MB
  remoteTelemetrySeqNext = 100;
  if (c[0] == 'A' || c[0] == 'C') {
    if (!uploadStart()) { printf("uploadStart failed\n"); return 0; }
    for (uint64_t s = 100; s < 103; s++) put(s, 70);
    uint32_t cap = remoteTelemetryRing.cap, left = g_psram_free, blocks = g_psram_blocks;
    remoteTelemetrySeqNext = 103;
    int r = remoteTelemetryLocalStart();
    show("A", r, cap, left, blocks);
  } else if (c[0] == 'B') {
    int r = remoteTelemetryLocalStart();
    uint32_t cap = remoteTelemetryRing.cap, left = g_psram_free, blocks = g_psram_blocks;
    for (uint64_t s = 100; s < 103; s++) put(s, 70);
    remoteTelemetrySeqNext = 103;
    bool up = uploadStart();
    remoteTelemetrySeqNext = 106;
    for (uint64_t s = 103; s < 106; s++) put(s, 70);
    printf("B start=%d up=%d ", r, (int)up);
    show("B", r, cap, left, blocks);
  } else if (c[0] == 'D') {
    if (!uploadStart()) { printf("uploadStart failed\n"); return 0; }
    for (uint64_t s = 100; s < 103; s++) put(s, 70);
    remoteTelemetrySeqNext = 103;
    int r = remoteTelemetryLocalStart();
    uint32_t cap = remoteTelemetryRing.cap, left = g_psram_free, blocks = g_psram_blocks;
    bool stopped = remoteTelemetryLocalStop();
    printf("D stopped=%d ", (int)stopped);
    show("D", r, cap, left, blocks);
  }
  return 0;
}
"""

HEADS = ["static bool remoteTelemetryRingEnsure() {", "static bool remoteTelemetryInitCore() {",
         "static bool remoteTelemetrySeqPeek(uint64_t &out) {", "static bool remoteTelemetryUpStartFresh() {",
         "uint8_t remoteTelemetryLocalStart() {", "bool remoteTelemetryLocalStop() {"]


def extract(src, head):
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 3]


def build(mutant=None):
    dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
    body = "".join(extract(dev, h) for h in HEADS)
    if mutant:
        old, new = mutant
        assert body.count(old) == 1, f"mutant text {old!r} occurs {body.count(old)}x"
        body = body.replace(old, new)
    tmp = tempfile.TemporaryDirectory()
    d = Path(tmp.name)
    for name in ("RecRing.h", "RemoteTelemetryPolicy.h"):
        (d / name).write_text((SRC / name).read_text(encoding="utf-8"), encoding="utf-8")
    cpp = d / "two_mb.cpp"
    # RemoteTelemetryUpStartFresh and the others use the stubs above; the decls the real code needs first
    cpp.write_text(PRE + "static bool remoteTelemetryRingEnsure();\n" + body + MAIN, encoding="utf-8")
    exe = compile_cpp(cpp, d / ("two_mb.exe" if os.name == "nt" else "two_mb"))
    return tmp, exe


def run(exe, case):
    out = subprocess.run([str(exe), case], capture_output=True, text=True, check=True).stdout.strip()
    print(f"  {case}: {out}")
    last = out.split("\n")[-1]
    kv = dict(p.split("=") for p in last.replace("A r=", "r=").replace("B r=", "r=").replace("D r=", "r=").split() if "=" in p)
    return out, kv


class TwoMbUploadAndLocal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.exe = build()
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def check_a(self, case):
        out, r = run(self.exe, case)
        self.assertNotIn("failed", out, "the upload did not start on this board")
        self.assertEqual(r["r"], "0", "the local recording must start (0 = DIAG_START_OK; 3 = allocation failed)")
        self.assertEqual((r["same_cap"], r["same_psram"], r["blocks"]), ("1", "1", "0"), "one ring: no second PSRAM block, the ring is not replaced")
        self.assertEqual(r["upOn"], "1", "the upload keeps running")
        self.assertEqual((r["entries"], r["unsent"]), ("3", "3"), "the unsent records stay in the ring for the upload")
        self.assertEqual(r["up_seq"], "100", "the uploader still loads the oldest unsent record")
        self.assertEqual((r["on"], r["winSet"], r["winFrom"]), ("1", "1", "103"), "the LAN window opens at the next seq")

    def test_a_upload_on_then_local_start_on_a_2_mb_board(self):
        self.check_a("A")

    def test_b_local_first_then_upload_start(self):
        out, r = run(self.exe, "B")
        self.assertEqual(r["start"], "0")
        self.assertEqual(r["up"], "1", "the upload starts on the ring the recording made")
        self.assertEqual((r["same_cap"], r["same_psram"], r["blocks"]), ("1", "1", "0"))
        self.assertEqual((r["upOn"], r["on"]), ("1", "1"))
        self.assertEqual(r["unsent"], "3", "only the records after the Yes are unsent; the three before it are not uploaded")
        self.assertEqual(r["entries"], "6", "nothing was cleared")

    def test_c_control_bigger_board(self):
        self.check_a("C")

    def test_d_local_stop_leaves_the_upload_and_its_records(self):
        out, r = run(self.exe, "D")
        self.assertEqual(r["stopped"], "1")
        self.assertEqual((r["upOn"], r["unsent"], r["entries"], r["on"]), ("1", "3", "3", "0"))

    def mutant(self, old, new):
        tmp, exe = build((old, new))
        try:
            if exe is None:
                self.skipTest("no host compiler")
            try:
                self.check_a_on(exe)
            except AssertionError:
                return
            self.fail("the mutant still passes case A")
        finally:
            tmp.cleanup()

    def check_a_on(self, exe):
        out, r = run(exe, "A")
        self.assertNotIn("failed", out)
        self.assertEqual(r["r"], "0")
        self.assertEqual((r["same_cap"], r["same_psram"], r["blocks"]), ("1", "1", "0"))
        self.assertEqual(r["upOn"], "1")
        self.assertEqual((r["entries"], r["unsent"]), ("3", "3"))
        self.assertEqual(r["up_seq"], "100")

    def test_mutant_local_start_reinitialises_a_ring_with_unsent_records(self):
        self.mutant("if (!remoteTelemetryRing.upOn || !platformHasPsram()) remoteTelemetryRing.init(mem, cap);",
                    "remoteTelemetryRing.init(mem, cap);")

    def test_mutant_fixed_1_5_mb_ring_like_before_task_3217(self):
        self.mutant("size_t cap = big > reserve ? big - reserve : 0;", "size_t cap = REMOTE_TELEMETRY_RING_PSRAM; (void)reserve;")


if __name__ == "__main__":
    unittest.main(verbosity=2)
