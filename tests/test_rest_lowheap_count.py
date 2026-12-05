"""REST 'low heap' refusals are counted (observability gap found by the 2026-12-05 bench, build 557+c4461e3).

The handlers refuse with sendApiBusy(F("low heap")) when their own memory floor fails. Those refusals were not in
iRest503Count or in the gate_* reasons, so the page saw refusals the device did not count (25 of 27 in one run).
The real sendApiBusy() and sendApiBusyLowHeap() are cut out of restAPI.ino and compiled on the host, once as a production
build and once as a prerelease build, with stubs for the response calls. Checks:
  1. every call raises state.heapdiag.iRestLowHeapCount by one (both builds) and, in the prerelease build, g_restRefused[RGR_LOWHEAP];
  2. it does not touch iRest503Count (that one stays the concurrency-gate count) and the other gate reasons;
  3. the answer is unchanged: 503 "low heap" with Retry-After while maxblock >= 4096, the connection is aborted below it;
  4. no handler still calls sendApiBusy(F("low heap")) directly (source scan of restAPI.ino, SATcontrol.ino, graphHistoryStuff.ino).
Run against another restAPI.ino with OTGW_RESTAPI_INO=<path> (red run: the code before has no sendApiBusyLowHeap()).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_rest_admission_rule as base  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

REST_INO = base.REST_INO
SRC_DIR = base.REPO / "src" / "OTGW-firmware"

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
struct __FlashStringHelper;
#define F(x) ((const __FlashStringHelper*)(x))
struct { struct { uint32_t iRest503Count = 0, iRestLowHeapCount = 0; uint16_t iRestLowHeapMinBlock = 0xFFFF, iRestLowHeapLastBlock = 0; } heapdiag; } state;
static uint32_t g_maxBlock = 0;
static uint32_t platformMaxFreeBlock() { return g_maxBlock; }
static bool restForceStarved() { return false; }
static int g_aborts = 0, g_503 = 0, g_retryAfter = 0; static char g_msg[64] = "";
static void webAbortCurrentRequest() { g_aborts++; }
static void webPushHeader(const __FlashStringHelper* n, const __FlashStringHelper*) { if (!strcmp((const char*)n, "Retry-After")) g_retryAfter++; }
static void sendApiError(int code, const __FlashStringHelper* m) { if (code == 503) g_503++; strncpy(g_msg, (const char*)m, sizeof(g_msg) - 1); }
"""

MAIN = r"""
int main(int argc, char** argv) {
  if (argc < 3) return 2;
  g_maxBlock = (uint32_t)atol(argv[1]);
  const int n = atoi(argv[2]);
  for (int i = 0; i < n; i++) sendApiBusyLowHeap();
  if (argc > 3) { g_maxBlock = (uint32_t)atol(argv[3]); sendApiBusyLowHeap(); }   // a second refusal at another block size
  uint32_t lh = 0;
#if defined(_VERSION_PRERELEASE)
  lh = g_restRefused[RGR_LOWHEAP];
#endif
  printf("MINB %u LASTB %u\n", (unsigned)state.heapdiag.iRestLowHeapMinBlock, (unsigned)state.heapdiag.iRestLowHeapLastBlock);
  printf("LOWHEAP %u R503 %u GATELOW %u OTHERGATE %u ABORT %d S503 %d RA %d MSG %s\n", (unsigned)state.heapdiag.iRestLowHeapCount,
         (unsigned)state.heapdiag.iRest503Count, (unsigned)lh,
#if defined(_VERSION_PRERELEASE)
         (unsigned)(g_restRefused[RGR_FLOOR] + g_restRefused[RGR_BLOCK] + g_restRefused[RGR_FREE] + g_restRefused[RGR_CAP] + g_restRefused[RGR_TX]),
#else
         0u,
#endif
         g_aborts, g_503, g_retryAfter, g_msg);
  return 0;
}
"""


class LowHeapCount(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        minblock = base.block(src, r"^static const uint32_t REST_BUSY_MIN_MAXBLOCK = \d+;\n", "REST_BUSY_MIN_MAXBLOCK")
        busy = minblock + base.cut(src, "static void sendApiBusy(")
        low = base.cut(src, "static void sendApiBusyLowHeap(")   # AssertionError on the code before
        cls.tmp = tempfile.TemporaryDirectory()
        (Path(cls.tmp.name) / "restGateDiag.h").write_text(base.DIAG_H.read_text(encoding="utf-8"), encoding="utf-8")
        cls.exe = {}
        for name, define, pre in (("prod", "", ""), ("pre", '#define _VERSION_PRERELEASE "beta.1"\n',
                                                      '#include "restGateDiag.h"\nstatic uint32_t g_restRefused[RGR_COUNT];\n')):
            cpp = Path(cls.tmp.name) / (name + ".cpp")
            cpp.write_text(define + STUBS + ('#include "restGateDiag.h"\n' if pre else "") + (pre.split("\n", 1)[1] if pre else "")
                           + busy + "\n" + low + "\n" + MAIN, encoding="utf-8")
            exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + (".exe" if os.name == "nt" else "")))
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler")
            cls.exe[name] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_exe(self, name, maxblock, n):
        out = subprocess.run([str(self.exe[name]), str(maxblock), str(n)], capture_output=True, text=True, timeout=20).stdout
        m = re.search(r"LOWHEAP (\d+) R503 (\d+) GATELOW (\d+) OTHERGATE (\d+) ABORT (-?\d+) S503 (\d+) RA (\d+) MSG ?(.*)", out.strip())
        self.assertIsNotNone(m, out)
        return dict(zip(("lowheap", "r503", "gatelow", "othergate", "abort", "s503", "ra", "msg"),
                        [int(x) for x in m.groups()[:7]] + [m.group(8)]))

    def test_every_refusal_is_counted(self):
        for name in self.exe:
            for n in (1, 5):
                r = self.run_exe(name, 6000, n)
                self.assertEqual(r["lowheap"], n, name)
                self.assertEqual(r["r503"], 0, "iRest503Count stays the concurrency-gate count")
                if name == "pre":
                    self.assertEqual(r["gatelow"], n)
                    self.assertEqual(r["othergate"], 0)

    def test_block_size_at_refusal_is_kept(self):
        for name in self.exe:
            out = subprocess.run([str(self.exe[name]), "6000", "1", "5000"], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"MINB (\d+) LASTB (\d+)", out)
            self.assertIsNotNone(m, out)
            self.assertEqual((int(m.group(1)), int(m.group(2))), (5000, 5000), name)   # min over 6000, 5000; last = 5000
            out = subprocess.run([str(self.exe[name]), "5000", "1", "7000"], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"MINB (\d+) LASTB (\d+)", out)
            self.assertEqual((int(m.group(1)), int(m.group(2))), (5000, 7000), name)   # min stays 5000, last moves to 7000
            out = subprocess.run([str(self.exe[name]), "200000", "1"], capture_output=True, text=True, timeout=20).stdout
            m = re.search(r"MINB (\d+) LASTB (\d+)", out)
            self.assertEqual((int(m.group(1)), int(m.group(2))), (65535, 65535), name)   # capped at 65535

    def test_answer_unchanged(self):
        for name in self.exe:
            r = self.run_exe(name, 6000, 2)   # maxblock >= REST_BUSY_MIN_MAXBLOCK (4096): a real 503 with Retry-After
            self.assertEqual((r["s503"], r["ra"], r["abort"], r["msg"]), (2, 2, 0, "low heap"), name)
            r = self.run_exe(name, 3000, 2)   # starved: the connection is closed without a response, still counted
            self.assertEqual((r["s503"], r["abort"], r["lowheap"]), (0, 2, 2), name)

    def test_no_handler_bypasses_the_counter(self):
        for f in ("restAPI.ino", "SATcontrol.ino", "graphHistoryStuff.ino"):
            txt = (SRC_DIR / f).read_text(encoding="utf-8")
            if f == "restAPI.ino":
                txt = re.sub(r"static void sendApiBusyLowHeap\(\) \{.*?^\}", "", txt, flags=re.S | re.M)
            self.assertNotIn('sendApiBusy(F("low heap"))', txt, f)

    def test_health_and_debug_expose_it(self):
        txt = REST_INO.read_text(encoding="utf-8")
        self.assertIn('F("hd_rest_lowheap")', txt)
        self.assertIn('F("gate_lowheap")', txt)
        self.assertIn("gate_lowheap=%lu", txt)
        self.assertIn('F("hd_rest_lowheap_min_block")', txt)
        self.assertIn('F("hd_rest_lowheap_last_block")', txt)


if __name__ == "__main__":
    unittest.main()
