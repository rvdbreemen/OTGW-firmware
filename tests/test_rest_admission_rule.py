"""TASK-3104 / ADR-300: REST admission by the measured memory need, up to REST_MAX_INFLIGHT (4) in flight.

The real restEffectiveInflightCap() (and the code it reads: the REST_MAX_INFLIGHT block, the TASK-2921 starved key, restCapBase(),
the TASK-3104 knobs) is cut out of restAPI.ino and compiled on the host, once as a production build and once as a prerelease
build, with stubs for platformMaxFreeBlock() / platformFreeHeap() and the in-flight counter. The grid below is the ADR-300 table:
the old rule (dev 42ac7203a: 16000 floor, 24000 test, cap 2) refuses rows 2 and 3; the new rule admits them.

Run against another restAPI.ino with OTGW_RESTAPI_INO=<path> (red run on the old code: the production build only, because the
prerelease knobs do not exist there).
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

REST_INO = Path(os.environ.get("OTGW_RESTAPI_INO", REPO / "src" / "OTGW-firmware" / "restAPI.ino"))
DIAG_H = REPO / "src" / "OTGW-firmware" / "restGateDiag.h"

STUBS = r"""
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
struct { struct { uint8_t iRestCap = 4; } debug; } state;   // 4 = the shipped cap (DebugSection default, ADR-300)
static uint32_t g_maxBlock = 0, g_freeHeap = 0;
static uint32_t platformMaxFreeBlock() { return g_maxBlock; }
static uint32_t platformFreeHeap() { return g_freeHeap; }
static uint8_t restInFlight = 0;
"""

MAIN = r"""
#if !defined(_VERSION_PRERELEASE)
static bool restDebugToggleForceStarved() { return false; }
#endif
int main(int argc, char** argv) {
  if (argc < 4) return 2;
  restInFlight = (uint8_t)atoi(argv[1]);
  g_maxBlock = (uint32_t)atol(argv[2]);
  g_freeHeap = (uint32_t)atol(argv[3]);
  if (argc > 4 && strcmp(argv[4], "B") == 0) restDebugToggleForceStarved();
  printf("CAP %u\n", (unsigned)restEffectiveInflightCap());
  return 0;
}
"""


def cut(src, signature):
    m = re.search(r"^" + re.escape(signature) + r".*?^\}\s*$", src, re.S | re.M)
    if not m:
        raise AssertionError(signature + " not found")
    return m.group(0)


def block(src, pattern, what):
    m = re.search(pattern, src, re.S | re.M)
    if not m:
        raise AssertionError(what + " not found in restAPI.ino")
    return m.group(0)


# (in flight, largest free block, free heap) -> the cap the ADR-300 rule returns; the request is admitted when in flight < cap
GRID = [
    ((0, 4000, 9000), 1),     # nothing in flight: one request is always admitted
    ((1, 15860, 35000), 4),   # old rule: 1 (16000 floor)
    ((2, 19444, 35004), 4),   # old rule: 2 (24000 test)
    ((1, 8191, 60000), 1),    # block one byte short
    ((1, 30000, 22527), 1),   # free heap one byte short (8192 + 14336 = 22528)
    ((1, 8192, 22528), 4),    # exactly at both thresholds
    ((4, 60000, 60000), 4),   # the cap itself: the fifth request is refused (in flight 4 >= cap 4)
]


class AdmissionRule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = REST_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cap_def = block(src, r"^#ifndef REST_MAX_INFLIGHT\n.*?^#endif\n", "REST_MAX_INFLIGHT block")
        starved = block(src, r"^#if defined\(_VERSION_PRERELEASE\)\nstatic std::atomic<bool> s_restForceStarved.*?^#endif\n", "TASK-2921 block")
        cap_base = block(src, r"^#if defined\(_VERSION_PRERELEASE\)\nstatic inline uint8_t restCapBase\(\).*?^#endif\n", "restCapBase() block")
        fn = cut(src, "static inline uint8_t restEffectiveInflightCap(")
        m = re.search(r"^#if defined\(_VERSION_PRERELEASE\)\n// TASK-3104 parts A to C.*?^#endif\n", src, re.S | re.M)
        cls.has_knobs = m is not None
        cls.tmp = tempfile.TemporaryDirectory()
        diag = DIAG_H.read_text(encoding="utf-8") if DIAG_H.exists() else ""
        (Path(cls.tmp.name) / "restGateDiag.h").write_text(diag, encoding="utf-8")
        cls.exe = {}
        builds = [("prod", "")]
        if cls.has_knobs:
            builds.append(("pre", "#define _VERSION_PRERELEASE \"beta.1\"\n"))
        for name, define in builds:
            include = '#include "restGateDiag.h"\n' if diag else ""
            body = cap_def + starved + cap_base + (m.group(0) if (m and name == "pre") else "") + fn + "\n"
            cpp = Path(cls.tmp.name) / (name + ".cpp")
            cpp.write_text(define + STUBS + include + body + MAIN, encoding="utf-8")
            exe = compile_cpp(cpp, Path(cls.tmp.name) / (name + (".exe" if os.name == "nt" else "")))
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler")
            cls.exe[name] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def cap(self, build, args, starved=False):
        argv = [str(self.exe[build])] + [str(a) for a in args] + (["B"] if starved else [])
        r = subprocess.run(argv, capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        m = re.search(r"CAP (\d+)", r.stdout)
        self.assertIsNotNone(m, r.stdout)
        return int(m.group(1))

    def test_grid_production_build(self):
        for args, want in GRID:
            with self.subTest(in_flight=args[0], maxblock=args[1], freeheap=args[2]):
                self.assertEqual(self.cap("prod", args), want)

    def test_grid_prerelease_build_default_rule(self):
        if "pre" not in self.exe:
            self.skipTest("no prerelease knobs in this restAPI.ino")
        for args, want in GRID:
            with self.subTest(in_flight=args[0], maxblock=args[1], freeheap=args[2]):
                self.assertEqual(self.cap("pre", args), want)

    def test_starved_key_wins_over_a_healthy_heap(self):
        if "pre" not in self.exe:
            self.skipTest("no prerelease knobs in this restAPI.ino")
        self.assertEqual(self.cap("pre", (2, 60000, 60000), starved=True), 1)


if __name__ == "__main__":
    unittest.main()
