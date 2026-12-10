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
typedef void *PlatformMutex;
static int g_mutex;
PlatformMutex platformMutexCreate() { return &g_mutex; }
bool platformMutexLock(PlatformMutex, uint32_t) { return true; }
void platformMutexUnlock(PlatformMutex) {}
static bool g_has_psram = false;
static uint32_t g_psram_free = 0, g_queue_bytes = 0;
bool platformHasPsram() { return g_has_psram; }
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
struct Ring { uint8_t *mem = nullptr; uint32_t cap = 0; void init(uint8_t *m, uint32_t c) { mem = m; cap = c; } };
static Ring remoteTelemetryRing;
static PlatformMutex remoteTelemetryRingLock = nullptr;
static volatile bool remoteTelemetryLocalOn = false;
static uint8_t remoteTelemetryLocalLastStart = DIAG_START_OK;
static uint8_t *remoteTelemetryRingPsram = nullptr;
static uint8_t *remoteTelemetryRingHeap = nullptr;
static uint32_t remoteTelemetryLocalLost = 0;
static bool remoteTelemetryTaskStarted = false;
struct RemoteTelemetryBufs { uint8_t b[14096]; };       // the real one is ~14 KB (Recorder + send buffer + LZ + reply)
static RemoteTelemetryBufs *remoteTelemetryBufs = nullptr;
static bool g_init_ok = false;
// The real init keeps what it made: the buffers and the task (with its 10 KB stack) live for the rest of the boot.
static bool remoteTelemetryInitCore() {
  if (!g_init_ok) return false;
  if (!remoteTelemetryBufs) remoteTelemetryBufs = (RemoteTelemetryBufs *)test_malloc(sizeof(RemoteTelemetryBufs));
  // On PSRAM the real init sizes the send queue to the free PSRAM minus the spare (up to 127 slots of ~4.1 KB).
  if (g_has_psram && !g_queue_bytes) {
    uint32_t room = g_psram_free > REMOTE_TELEMETRY_PSRAM_SPARE ? g_psram_free - REMOTE_TELEMETRY_PSRAM_SPARE : 0;
    if (room > 127u * 4144u) room = 127u * 4144u;
    if (room && platformPsramAllocOnce(room)) g_queue_bytes = room;
  }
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
    printf("r=%u ringcap=%u queue=%u on=%d\n", r, remoteTelemetryRing.cap, g_queue_bytes, (int)remoteTelemetryLocalOn);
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
        body = extract(dev, "uint8_t remoteTelemetryLocalStart() {") + extract(dev, "bool remoteTelemetryLocalStop() {")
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

    def test_a_refused_start_keeps_no_heap_block(self):
        r = self.run_case("a")
        self.assertEqual(r["r1"], "3", "the start is refused (allocation failed)")
        self.assertEqual(r["r2"], "3")
        self.assertEqual(r["live"], "0", "a refused start left its heap ring allocated")

    def test_b_refused_start_leaves_no_ring(self):
        r = self.run_case("b")
        self.assertEqual(r["ringcap"], "0", "the ring points at a block although the start was refused")
        self.assertEqual(r["on"], "0")

    def test_c_working_start_gets_its_ring_and_stop_frees_it(self):
        r = self.run_case("c")
        self.assertEqual(r["r"], "0")
        self.assertEqual(r["liveOn"], "3", "buffers, task stack and ring")
        self.assertEqual(r["cap"], "8192")
        self.assertEqual(r["liveOff"], "2", "the stop frees the ring; the recorder stays for the rest of the boot")
        self.assertEqual(r["on"], "0")


    def test_d_no_room_for_recorder_and_ring_allocates_nothing(self):
        r = self.run_case("d")
        self.assertEqual(r["r1"], "4", "refused for the missing PSRAM before anything is allocated")
        self.assertEqual(r["r2"], "4")
        self.assertEqual(r["live"], "0", "a refused start kept the recorder (buffers + task stack)")
        self.assertEqual(r["ringcap"], "0")

    def test_e_psram_board_gets_its_ring_before_the_queue(self):
        # TASK-3031: bench .63, f74dba3: the init sized the queue to the free PSRAM first, the 1.5 MB ring then failed
        r = self.run_case("e")
        self.assertEqual(r["r"], "0", "the start on a PSRAM board is refused")
        self.assertEqual(r["ringcap"], str(1536 * 1024), "the ring is in PSRAM")
        self.assertEqual(r["on"], "1")
        self.assertGreater(int(r["queue"]), 0, "the send queue is sized on what is left")

if __name__ == "__main__":
    unittest.main(verbosity=2)
