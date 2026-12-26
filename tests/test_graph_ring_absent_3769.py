#!/usr/bin/env python3
"""TASK-3769, ADR-420: the small graph ring comes from the internal heap, once, and only when there is no PSRAM ring; without any ring
the gateway goes on without history.

The real graphHistoryInit(), graphHistoryTick() and sendGraphHistory() of src/OTGW-firmware/graphHistoryStuff.ino run here with the real
graphHistoryStuff.h and jsonEmit.h. Stubs: the two allocators, the clock, the lock, the boiler values and the web server.

  psram      the PSRAM block is there: 5046 slots of 120 s, and nothing is taken from the internal heap
  psramfull  a board with PSRAM whose allocation fails: 126 slots of 30 s, one internal block of 2268 B
  nopsram    a board without PSRAM: the same
  none       no block at all: two hours of ticks store nothing, the request gets the low-memory answer, nothing divides by zero

Each case runs two hours of ticks and asks for the history before and after them. The mutant below takes the check for a missing ring
out: the first tick then divides by zero. Before TASK-3769 the small ring was a static array, and OTGW_FW_DIR=<old src/OTGW-firmware>
gives red for psram, psramfull, nopsram and none. NOT proven here: the free heap on a unit (bench).
Run: python tests/test_graph_ring_absent_3769.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_published_curve import compile_cpp  # noqa: E402

FW = Path(os.environ.get("OTGW_FW_DIR", HERE.parent / "src" / "OTGW-firmware")).resolve()
CHECK = "return r.slot != nullptr && r.cap != 0 && r.intervalS != 0;"

PRE = r"""
#include "Arduino.h"
#include "jsonEmit.h"
#include "graphHistoryStuff.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <memory>
#include <string>

#undef DebugTf
#undef DebugTln
static std::string g_log;
#define DebugTf(...) do { char l_[160]; snprintf(l_, sizeof l_, __VA_ARGS__); g_log += l_; } while (0)
#define DebugTln(x) (g_log += (const char*)(x))

// ---- the two allocators
static bool g_psram = false, g_internal = false;       // does the block fit
static int g_psramAsks = 0, g_internalAsks = 0;
static size_t g_psramBytes = 0, g_internalBytes = 0;
static void* platformPsramAllocOnce(size_t n) { g_psramAsks++; g_psramBytes += n; return g_psram ? malloc(n) : nullptr; }
static void* platformInternalAllocOnce(size_t n) { g_internalAsks++; g_internalBytes += n; return g_internal ? malloc(n) : nullptr; }

// ---- the lock and the clock
typedef void* PlatformMutex;
static int g_mutex, g_locked = 0;
static PlatformMutex platformMutexCreate() { return &g_mutex; }
static bool platformMutexLock(PlatformMutex, uint32_t = 0) { g_locked++; return true; }
static void platformMutexUnlock(PlatformMutex) { g_locked--; }
static uint32_t g_now = 1000;
static uint32_t ms_() { return g_now; }
#define millis ms_

// ---- what the tick reads
struct { struct { bool bRoomTempLost; struct { bool bValid; float fTemperature; uint32_t iLastUpdateMs; } weather; } sat;
         struct { bool bOTGWSimulation; } debug; } state;
struct { struct { bool bSimulation; float fTargetTemp; } sat; } settings;
struct { float Tboiler, Tret, TSet, TrSet, Tr, RelModLevel, Toutside; } OTcurrentSystemState = {45, 35, 50, 20, 19, 40, 8};
static uint16_t getMsgLastUpdated(uint8_t) { return 1; }
static bool otValueReplayed(uint8_t) { return false; }
static int32_t boilerAnswerAgeS(uint8_t, uint32_t) { return 0; }
static bool isFlameStatus() { return true; }
static bool isDomesticHotWaterActive() { return false; }
static bool isCentralHeatingActive() { return true; }
static bool satIsEnabled() { return false; }
static float satRoomForHistory() { return NAN; }
static uint32_t currentTrackedSeconds() { return 1; }
static uint32_t elapsedTrackedSeconds(uint32_t, uint32_t) { return 0; }

// ---- the web server: what the request got
static std::string g_answer;
static uint32_t platformMaxFreeBlock() { return 60000; }
static void sendApiBusyLowHeap() { g_answer = "low heap"; }
static void sendApiBusy(const void*) { g_answer = "busy"; }
static bool hasArgCompat(const char*) { return false; }
static const char* argCompat(const char*) { return ""; }
static void webPushHeader(const void*, const void*) {}
struct Out : public Print {
  size_t write(uint8_t c) override { g_answer += (char)c; return 1; }
};
template <class E> static void restSendChunked(const char*, E emit) { Out o; g_answer.clear(); JsonEmit je(o); emit(je); }
"""

MAIN = r"""
int main(int, char** argv) {
  const std::string c = argv[1];
  g_psram = c == "psram";
  g_internal = c != "none";
  graphHistoryInit();
  printf("cap=%u\ninterval=%u\n", graphHistRing.cap, graphHistRing.intervalS);
  sendGraphHistory();                                     // right after the start: no slot yet
  printf("first=%s\n", g_answer.c_str());
  for (int s = 0; s < 7200; s++) { graphHistoryTick(); g_now += 1000; }
  printf("total=%u\ncount=%u\n", (unsigned)graphHistRing.total, graphHistRing.count);
  sendGraphHistory();
  printf("answer=%s\n", g_answer.c_str());
  GraphHistSlot s = graphHistEmptySlot();                 // and the pure functions by themselves, as a later caller could use them
  graphHistCommit(graphHistRing, graphHistClock, 0, s);
  if (!graphHistRing.cap) graphHistCommit(graphHistRing, graphHistClock, 1, s);
  printf("n=%u\n", graphHistMakeSnapshot(graphHistRing, graphHistClock, g_now).n);
  printf("psram_asks=%d\npsram_bytes=%u\ninternal_asks=%d\ninternal_bytes=%u\nlocked=%d\n", g_psramAsks, (unsigned)g_psramBytes,
         g_internalAsks, (unsigned)g_internalBytes, g_locked);
  printf("log=%s\n", g_log.c_str());
  return 0;
}
"""


def text(name):
    return (FW / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def code_under_test(ino):
    a = ino.index("static GraphHistRing  graphHistRing;")
    return ino[a:ino.index("\n}\n", ino.index("void sendGraphHistory()", a)) + 3]


class GraphRing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ino = text("graphHistoryStuff.ino")
        cls.header = text("graphHistoryStuff.h")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = cls.build("real", cls.header)

    @classmethod
    def build(cls, name, header):
        d = Path(cls.tmp.name) / name
        d.mkdir()
        for stub in ("Arduino.h", "platform.h"):
            shutil.copy(HERE / "stubs" / stub, d / stub)
        for h, t in (("graphHistoryStuff.h", header), ("jsonEmit.h", text("jsonEmit.h"))):
            (d / h).write_text(re.sub(r"#include\s*<(Arduino|platform)\.h>", r'#include "\1.h"', t), encoding="utf-8")
        cpp = d / "ring.cpp"
        cpp.write_text(PRE + code_under_test(cls.ino) + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, d / "ring.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return exe

    def go(self, case):
        r = subprocess.run([str(self.exe), case], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, "%s: the gateway would restart here (exit %#x)\n%s" % (case, r.returncode & 0xFFFFFFFF, r.stdout[-600:]))
        return dict(line.split("=", 1) for line in r.stdout.splitlines() if "=" in line)

    def test_with_the_psram_ring_no_internal_memory_is_taken(self):
        r = self.go("psram")
        self.assertEqual((r["cap"], r["interval"]), ("5046", "120"))
        self.assertEqual((r["psram_asks"], r["psram_bytes"]), ("1", str(5046 * 18)))
        self.assertEqual((r["internal_asks"], r["internal_bytes"]), ("0", "0"))
        self.assertNotRegex(self.ino, r"(?m)^static\s+GraphHistSlot\s+\w+\s*\[", "a static ring costs every board 2268 B")

    def small(self, case):
        r = self.go(case)
        self.assertEqual((r["cap"], r["interval"]), ("126", "30"))
        self.assertEqual((r["internal_asks"], r["internal_bytes"]), ("1", "2268"))
        self.assertEqual((r["total"], r["count"]), ("239", "126"))     # two hours: one slot per 30 s, the first after 30 s
        self.assertIn('"interval_s":30,', r["answer"])
        self.assertIn('"count":120,', r["answer"])
        self.assertIn("450,450", r["answer"], "the flow temperature of 45.0")
        self.assertIn("internal RAM", r["log"])

    def test_a_failed_psram_block_gives_the_small_ring(self):
        self.small("psramfull")

    def test_a_board_without_psram_gets_the_small_ring(self):
        self.small("nopsram")

    def test_without_any_ring_the_gateway_goes_on_without_history(self):
        r = self.go("none")
        self.assertEqual((r["psram_asks"], r["internal_asks"]), ("1", "1"), "asked once, not again later in the same boot")
        self.assertEqual((r["total"], r["count"], r["n"]), ("0", "0", "0"))
        self.assertEqual((r["first"], r["answer"]), ("low heap", "low heap"))
        self.assertEqual(r["locked"], "0", "a lock that stays taken stops the loop task")
        self.assertEqual(r["log"].count("Graph history:"), 1, "said once")

    def test_mutant_without_the_check_the_first_tick_is_caught(self):
        self.assertEqual(self.header.count(CHECK), 1)
        exe = self.build("mutant", self.header.replace(CHECK, "(void)r; return true;"))
        r = subprocess.run([str(exe), "none"], capture_output=True, text=True, timeout=60)
        self.assertNotEqual(r.returncode, 0, "no ring and no check, and nothing happens: " + r.stdout[-300:])
        r = subprocess.run([str(exe), "nopsram"], capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, "the mutant changes nothing with a ring")

    def test_with_a_ring_the_first_answer_is_empty_and_valid(self):
        for case, interval in (("psram", 120), ("nopsram", 30)):
            self.assertTrue(self.go(case)["first"].replace(" ", "").startswith('{"interval_s":%d,"newest_age_ms":0,"count":0,' % interval), case)


if __name__ == "__main__":
    unittest.main(verbosity=2)
