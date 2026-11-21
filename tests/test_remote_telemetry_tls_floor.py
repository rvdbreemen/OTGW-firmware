#!/usr/bin/env python3
"""TASK-3001: the TLS allocator refuses a large internal-RAM fallback below a floor instead of spilling.

Bench f1f9bf5 on .63 (2026-11-21): with PSRAM full, mbedTLS blocks fell back to internal RAM and its minimum free
dropped to 772 B, far below ADR-030's 3072 B critical level. This test compiles the REAL remoteTelemetryTlsCalloc()
(RemoteTelemetryDevice.h) and rtel::tlsInternalOk() (RemoteTelemetryPolicy.h) against stubs where PSRAM is exhausted
and internal RAM has a chosen amount free:
  a  a small block (< 4096 B, e.g. the WiFi supplicant's crypto) still comes from internal RAM, also when RAM is low
  b  a large block is refused when internal RAM would keep less than 8192 B free after it, and counted
  c  a large block is allowed when enough internal RAM stays free
  d  with PSRAM available every block comes from PSRAM (no change)
Fails on the code before TASK-3001 (no rtel::tlsInternalOk: compile error = red).
Run: python tests/test_remote_telemetry_tls_floor.py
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

SRC = Path(os.environ.get("RTEL_SRC", HERE.parent / "src" / "OTGW-firmware"))

PRE = r"""
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#define MALLOC_CAP_SPIRAM 1
#define MALLOC_CAP_INTERNAL 2
#define MALLOC_CAP_8BIT 4
static bool g_psram = false;
static size_t g_internal_free = 0;
static int g_internal_allocs = 0;
void *heap_caps_calloc(size_t n, size_t sz, unsigned caps) {
  if ((caps & MALLOC_CAP_SPIRAM) && !g_psram) return nullptr;
  if (caps & MALLOC_CAP_INTERNAL) g_internal_allocs++;
  return calloc(n, sz);
}
size_t heap_caps_get_free_size(unsigned caps) { return g_internal_free; }
#if defined(_MSC_VER)   // GCC builtin used by the firmware; same semantics for the host compiler
static bool __builtin_mul_overflow(size_t a, size_t b, size_t *r) { *r = a * b; return a && *r / a != b; }
#endif
"""

MAIN = r"""
static void run(const char *id, bool psram, size_t freeB, size_t want) {
  g_psram = psram; g_internal_free = freeB; g_internal_allocs = 0;
  uint32_t before = remoteTelemetryTlsRefused;
  void *p = remoteTelemetryTlsCalloc(1, want);
  printf("%s %d %d %u\n", id, p != nullptr, g_internal_allocs, (unsigned)(remoteTelemetryTlsRefused - before));
  free(p);
}
int main() {
  run("a", false, 6000, 512);      // small, RAM low: still allowed
  run("b", false, 20000, 16384);   // large: 20000 - 16384 = 3616 < 8192 -> refused
  run("c", false, 40000, 16384);   // large: 23616 left -> allowed
  run("d", true, 1000, 16384);     // PSRAM available: from PSRAM
  return 0;
}
"""


def extract(text, start, end_marker="\n}\n"):
    i = text.index(start)
    return text[i:text.index(end_marker, i) + len(end_marker)]


class TlsFloor(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        pol = (SRC / "RemoteTelemetryPolicy.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        dev = (SRC / "RemoteTelemetryDevice.h").read_text(encoding="utf-8").replace("\r\n", "\n")
        try:
            policy = ("namespace rtel {\n" + extract(pol, "static const size_t TLS_INTERNAL_BIG", "\n}\n") + "}\n")
        except ValueError:
            raise AssertionError("rtel::tlsInternalOk is missing from RemoteTelemetryPolicy.h")
        alloc = extract(dev, "static const size_t REMOTE_TELEMETRY_TLS_PSRAM_MIN")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "f.cpp"
        cpp.write_text(PRE + policy + alloc + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / ("f.exe" if os.name == "nt" else "f"))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split("\n")
        cls.r = {l.split()[0]: l.split()[1:] for l in out if l.strip()}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_small_block_keeps_the_fallback(self):
        self.assertEqual(self.r["a"], ["1", "1", "0"])

    def test_b_large_block_below_the_floor_is_refused_and_counted(self):
        self.assertEqual(self.r["b"], ["0", "0", "1"])

    def test_c_large_block_with_room_is_allowed(self):
        self.assertEqual(self.r["c"], ["1", "1", "0"])

    def test_d_psram_first_unchanged(self):
        self.assertEqual(self.r["d"], ["1", "0", "0"])


if __name__ == "__main__":
    unittest.main()
