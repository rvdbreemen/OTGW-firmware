#!/usr/bin/env python3
"""TASK-3026: a refused local-recording start must not leave its 8 KB heap ring allocated.

Bench .61 (no PSRAM), 2.0.0-beta.425+bbb803c, 2026-11-22 03:04: the recording start answered "allocation failed" with
ring_bytes 8192, and the largest free block fell from 31732 to 22516 B. remoteTelemetryLocalStart() allocated the heap
ring first and only then called remoteTelemetryInitCore(); when that failed the ring stayed allocated, and the next
start overwrote remoteTelemetryRingHeap: 8 KB lost per attempt.

This test compiles the REAL remoteTelemetryLocalStart() and remoteTelemetryLocalStop() (RemoteTelemetryDevice.h)
against stubs on a board without PSRAM, with malloc/free counted:
  a  a start whose recorder init fails, tried twice: no heap block stays allocated
  b  that refused start leaves no ring (the ring is never set to a block)
  c  a start whose init works still gets its 8 KB ring, and the stop frees it (the recorder itself stays, by design)
  d  bench .61, 2.0.0-beta.426+8ea73a3, 04:52: no single free block holds the recorder (buffers + 10 KB task stack)
     AND the ring, so the start is refused before anything is allocated: maxblock 31732 fell to 7668 because the
     recorder was made and kept while the ring then did not fit
Fails on the code before TASK-3026 (a: 2 blocks stay allocated) and on 8ea73a3 (d: the recorder stays). Point RTEL_SRC
at an old tree to see it go red.
TASK-3350 (Robert, 2026-12-10 07:17): a board without PSRAM no longer starts the recorder at all (the heap-ring cases a to d of
TASK-3026 can no longer be reached; tests/test_rtel_nopsram_unavailable.py covers the refusal). Only case e, the PSRAM board, stays here.
Run: python tests/test_remote_telemetry_local_start_leak.py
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
#define PSTR(s) s
#define F(s) s
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
enum { DIAG_START_OK = 0, DIAG_START_ALREADY = 1, DIAG_REFUSED_HEAP = 2, DIAG_REFUSED_ALLOC = 3, DIAG_REFUSED_NO_PSRAM = 4 };
static const uint32_t DIAG_REC_MIN_FREE_AFTER = 5120u;
static const uint32_t REMOTE_TELEMETRY_TASK_STACK = 10240;
static const uint32_t REMOTE_TELEMETRY_RING_HEAP = 8192u;
static const uint32_t REMOTE_TELEMETRY_RING_PSRAM = 1536u * 1024u;
static const uint32_t REMOTE_TELEMETRY_PSRAM_SPARE = 160u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_OTHERS = 64u * 1024u;
static const uint32_t REMOTE_TELEMETRY_RING_MIN = 256u * 1024u;
#define MALLOC_CAP_SPIRAM 0
typedef void *PlatformMutex;
static int g_mutex;
PlatformMutex platformMutexCreate() { return &g_mutex; }
bool platformMutexLock(PlatformMutex, uint32_t) { return true; }
void platformMutexUnlock(PlatformMutex) {}
static bool g_has_psram = false;
static uint32_t g_psram_free = 0;
bool platformHasPsram() { return g_has_psram; }
size_t heap_caps_get_largest_free_block(int) { return g_psram_free; }
void *platformPsramAllocOnce(size_t n) {            // one PSRAM block, never freed
  if (n > g_psram_free) return nullptr;
  g_psram_free -= (uint32_t)n;
  return std::malloc(n);
}
static uint32_t g_free = 120000, g_maxblock = 120000;
uint32_t platformFreeHeap() { return g_free; }
uint32_t platformMaxFreeBlock() { return g_maxblock; }
static int g_live = 0;                       // heap blocks allocated and not yet freed
// A heap with one large free block: every allocation is cut from it and must fit (as on .61, where the recorder and
// the ring together do not fit in the 31732 B block). A free gives the bytes back.
struct Blk { void *p; size_t n; };
static Blk g_blk[16];
void *test_malloc(size_t n) {
  if (n > g_maxblock) return nullptr;
  void *p = std::malloc(n);
  for (Blk &b : g_blk) if (!b.p) { b.p = p; b.n = n; break; }
  g_maxblock -= (uint32_t)n; g_free -= (uint32_t)n; g_live++;
  return p;
}
void test_free(void *p) {
  if (!p) return;
  for (Blk &b : g_blk) if (b.p == p) { g_maxblock += (uint32_t)b.n; g_free += (uint32_t)b.n; b.p = nullptr; }
  g_live--; std::free(p);
}
#define malloc test_malloc
#define free test_free
struct Ring { uint8_t *mem = nullptr; uint32_t cap = 0; bool upOn = false; uint64_t winFrom = 0; bool winOpen = false;
  void init(uint8_t *m, uint32_t c) { mem = m; cap = c; upOn = false; }
  void localStart(uint64_t n) { winFrom = n; winOpen = true; }
  void localStop(uint64_t) { winOpen = false; }
  bool newestSeq(uint64_t &s) const { s = 0; return false; } };
static Ring remoteTelemetryRing;
static PlatformMutex remoteTelemetryRingLock = nullptr;
static volatile bool remoteTelemetryLocalOn = false;
static uint8_t remoteTelemetryLocalLastStart = DIAG_START_OK;
static uint8_t *remoteTelemetryRingPsram = nullptr;
static uint32_t remoteTelemetryRingPsramCap = 0;
enum { RING_WHY_NONE = 0, RING_WHY_FLOOR = 1, RING_WHY_ALLOC = 2 };
static uint8_t remoteTelemetryRingWhy = RING_WHY_NONE;
static PlatformMutex remoteTelemetryLock = &g_mutex;
static uint64_t remoteTelemetrySeqNext = 0;
static uint8_t *remoteTelemetryRingHeap = nullptr;
static uint32_t remoteTelemetryLocalLost = 0;
static bool remoteTelemetryTaskStarted = false;
struct RemoteTelemetryBufs { uint8_t b[14096]; };       // the real one is ~14 KB (Recorder + send buffer + LZ + reply)
static RemoteTelemetryBufs *remoteTelemetryBufs = nullptr;
static bool g_init_ok = false, g_staged = false;
// The real init keeps what it made: the buffers and the task (with its 10 KB stack) live for the rest of the boot.
static bool remoteTelemetryInitCore() {
  if (!g_init_ok) return false;
  if (!remoteTelemetryBufs) remoteTelemetryBufs = (RemoteTelemetryBufs *)test_malloc(sizeof(RemoteTelemetryBufs));
  // On PSRAM the real init also takes the staging slots (4 x 4144 B), after the ring.
  if (g_has_psram && !g_staged) { g_staged = true; platformPsramAllocOnce(4u * 4144u); }
  if (!remoteTelemetryTaskStarted) { test_malloc(REMOTE_TELEMETRY_TASK_STACK); remoteTelemetryTaskStarted = true; }
  return true;
}
"""

MAIN = r"""
int main(int argc, char **argv) {
  const char *c = argc > 1 ? argv[1] : "";
  if (c[0] == 'a' || c[0] == 'b') {
    g_init_ok = false;
    uint8_t r1 = remoteTelemetryLocalStart();
    uint8_t r2 = remoteTelemetryLocalStart();
    printf("r1=%u r2=%u live=%d ringcap=%u on=%d\n", r1, r2, g_live, remoteTelemetryRing.cap, (int)remoteTelemetryLocalOn);
  } else if (c[0] == 'e') {
    g_has_psram = true; g_init_ok = true; g_psram_free = 1930000;   // .63: ~1.93 MB PSRAM free before the start
    uint8_t r = remoteTelemetryLocalStart();
    printf("r=%u ringcap=%u left=%u on=%d\n", r, remoteTelemetryRing.cap, g_psram_free, (int)remoteTelemetryLocalOn);
  } else if (c[0] == 'f') {
    g_has_psram = true; g_init_ok = true; g_psram_free = 1380000;   // .63 as measured: largest block ~1.38 MB (others use ~185 KB)
    uint8_t r = remoteTelemetryLocalStart();
    printf("r=%u ringcap=%u left=%u on=%d\n", r, remoteTelemetryRing.cap, g_psram_free, (int)remoteTelemetryLocalOn);
  } else if (c[0] == 'd') {
    g_init_ok = true; g_free = 60000; g_maxblock = 31732;   // .61 before the start (8ea73a3 run, 04:51:49)
    uint8_t r1 = remoteTelemetryLocalStart();
    uint8_t r2 = remoteTelemetryLocalStart();
    printf("r1=%u r2=%u live=%d ringcap=%u on=%d\n", r1, r2, g_live, remoteTelemetryRing.cap, (int)remoteTelemetryLocalOn);
  } else {
    g_init_ok = true;
    uint8_t r = remoteTelemetryLocalStart();
    int liveOn = g_live;
    unsigned cap = remoteTelemetryRing.cap;
    remoteTelemetryLocalStop();
    printf("r=%u liveOn=%d cap=%u liveOff=%d on=%d\n", r, liveOn, cap, g_live, (int)remoteTelemetryLocalOn);
  }
  return 0;
}
"""


def extract(src, head):
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 3]


class LocalStartLeak(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        body = extract(dev, "static bool remoteTelemetryRingEnsure() {") + extract(dev, "static bool remoteTelemetrySeqPeek(uint64_t &out) {") + extract(dev, "uint8_t remoteTelemetryLocalStart() {") + extract(dev, "bool remoteTelemetryLocalStop() {")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "leak.cpp"
        cpp.write_text(PRE + body + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("leak.exe" if os.name == "nt" else "leak"))
        if cls.exe is None:
            raise unittest.SkipTest("no host compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, c):
        out = subprocess.run([str(self.exe), c], capture_output=True, text=True, check=True).stdout.strip()
        print(f"  {c}: {out}")
        return dict(kv.split("=") for kv in out.split())

    def test_e_psram_board_gets_its_ring_first(self):
        # TASK-3031: bench .63, f74dba3: the init took its PSRAM first, the 1.5 MB ring then failed
        r = self.run_case("e")
        self.assertEqual(r["r"], "0", "the start on a PSRAM board is refused")
        self.assertEqual(r["ringcap"], str(1536 * 1024), "the ring is in PSRAM")
        self.assertEqual(r["on"], "1")
        self.assertGreaterEqual(int(r["left"]), 160 * 1024, "the TLS spare stays free after the ring and the staging slots")

    def test_f_two_mb_board_starts_a_local_recording(self):
        # TASK-3217: the ring is sized to the largest free block minus the spare, so a 2 MB board (largest block ~1.38 MB)
        # starts a local recording; with the fixed 1.5 MB ring it was refused (DIAG_REFUSED_ALLOC)
        r = self.run_case("f")
        self.assertEqual(r["r"], "0", "no local recording on a 2 MB board")
        self.assertGreaterEqual(int(r["ringcap"]), 256 * 1024)
        self.assertLess(int(r["ringcap"]), 1536 * 1024)
        self.assertGreaterEqual(int(r["left"]), 160 * 1024, "the TLS spare stays free")

if __name__ == "__main__":
    unittest.main(verbosity=2)
