"""TASK-3230: host repro of the REST admission gate's liveness (ADR-300), the question after the 527 bench runs on .76.

Question: can the admission logic itself stop admitting for good, so that REST answers 503 on an otherwise idle device?
What this test is NOT: it does not model the async_tcp stack, the lwIP pool or the idle path where the earlier hang was seen. A clean result
here does not clear the gate; it only finds or does not find a stall in the admission logic.

Real code, cut out of restAPI.ino and compiled on the host (as tests/test_rest_gate_diag.py does): restCapBase(), the prerelease state
block, restEffectiveInflightCap(), restSlotRelease() and the admission block of processAPI() (from "const uint8_t effectiveCap" to
"g_restSlotHeld = true;"), plus restRuleVerdict() from restGateDiag.h. Stubbed: the heap readings, the 503 reply, the logging.

Properties (driver in C++, seeded random lifecycles plus fixed scenarios):
  P1 one request is always admitted when nothing is in flight, for every heap reading and for restrule 0 and 1 (liveness);
  P2 when every admitted request is released (the onDisconnect callback), restInFlight returns to 0 and the next request is admitted;
  P3 slot leak, the one way the logic can lock: a request admitted but never released (ESPAsyncWebServer's ~AsyncWebServerRequest() with a
     connected client clears the CLIENT's disconnect handler and never calls the request's own, see WebRequest.cpp ~AsyncWebServerRequest()
     and _onDisconnect()): with a healthy heap the gate locks permanently exactly when the leaked slots reach the cap (4 shipped, 2 with
     restcap 2); one leaked slot with a short heap refuses only until the heap recovers.
Each property must go red on a mutant of the gate (P1: the "one request is always admitted" line removed; P2: restSlotRelease() without the
decrement) and green on the lane code.
"""
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "OTGW-firmware"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_rest_gate_diag import cap_base_block, cut, gate_state_block  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

PRE = r"""
#define _VERSION_PRERELEASE "beta.1"
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define REST_MAX_INFLIGHT 4
#define F(x) x
#define PSTR(x) x
#define RESTDebugTf(...) do {} while (0)
struct { struct { uint8_t iRestCap = 0; } debug; struct { uint32_t iRest503Count = 0; uint32_t iRestInflightHwm = 0; } heapdiag; } state;
static uint32_t g_maxBlock = 30000, g_freeHeap = 60000;
static uint32_t platformMaxFreeBlock() { return g_maxBlock; }
static uint32_t platformFreeHeap() { return g_freeHeap; }
static inline bool restForceStarved() { return false; }
static uint8_t restInFlight = 0;
static bool g_restSlotHeld = false;
static bool g_busy = false;
static void sendApiBusy(const char*) { g_busy = true; }
static void restGateCountRefusal() {}
static void restGateAdmitNote() {}
static void restGateReleaseNote() {}
#include "restGateDiag.h"
"""

DRIVER = r"""
static void admitFront() {
  g_busy = false;
  g_restSlotHeld = false;
  // ---- verbatim from processAPI() ----
@@ADMIT@@
}
static bool tryAdmit() { const uint8_t before = restInFlight; admitFront(); return restInFlight == before + 1; }

struct Heap { uint32_t mb, fh; };
static const Heap HEAPS[] = {{30000, 60000}, {9000, 24000}, {9000, 12000}, {4096, 5656}, {20000, 60000}, {0, 0}};
static const int NHEAP = sizeof(HEAPS) / sizeof(HEAPS[0]);
static void setHeap(int i) { g_maxBlock = HEAPS[i].mb; g_freeHeap = HEAPS[i].fh; }
static uint32_t rng = 1;
static uint32_t rnd() { rng = rng * 1664525u + 1013904223u; return rng >> 8; }

int main(int argc, char** argv) {
  const int rule = argc > 1 ? atoi(argv[1]) : 1;
  const int restcap = argc > 2 ? atoi(argv[2]) : 0;     // 0 = shipped cap (4), 2..8 = the debug override
  g_restKnobs.rule = (uint16_t)rule;
  state.debug.iRestCap = (uint8_t)restcap;
  const uint32_t cap = restCapBase();

  // P1: nothing in flight => admitted, for every heap reading
  int p1 = 0;
  for (int h = 0; h < NHEAP; ++h) { setHeap(h); restInFlight = 0; if (!tryAdmit()) ++p1; restInFlight = 0; }
  std::printf("P1 %d\n", p1);

  // P2: random lifecycles; every admitted request is released later; after the drain the gate admits again
  int p2 = 0, admitted = 0, refused = 0;
  for (uint32_t seed = 1; seed <= 400; ++seed) {
    rng = seed; restInFlight = 0; setHeap(0);
    int held = 0;
    for (int step = 0; step < 300; ++step) {
      const uint32_t a = rnd() % 10;
      if (a < 5) { if (tryAdmit()) { ++held; ++admitted; } else ++refused; }
      else if (a < 9) { if (held) { restSlotRelease(); --held; } }
      else setHeap((int)(rnd() % NHEAP));
      if (restInFlight != held) ++p2;                      // the counter and the held slots agree
      if (restInFlight > cap) ++p2;                         // never above the cap
    }
    while (held) { restSlotRelease(); --held; }
    for (int h = 0; h < NHEAP; ++h) { setHeap(h); if (restInFlight != 0) ++p2; if (!tryAdmit()) ++p2; if (restInFlight) restSlotRelease(); }
  }
  std::printf("P2 %d admitted %d refused %d\n", p2, admitted, refused);

  // P3: leaked slots (admitted, never released). Healthy heap: admits while leaked < cap, locks at cap.
  setHeap(0); restInFlight = 0;
  int firstLock = -1;
  for (uint32_t k = 0; k <= cap + 1; ++k) {
    const bool ok = tryAdmit();                              // this request is the (k+1)-th and leaks
    if (!ok && firstLock < 0) firstLock = (int)k;
  }
  std::printf("P3 cap %u lock_after_leaks %d inflight %u\n", (unsigned)cap, firstLock, (unsigned)restInFlight);
  // one leaked slot, short heap: refused, and admitted again when the heap recovers
  restInFlight = 0; setHeap(0); const bool first = tryAdmit();   // leaks
  setHeap(3); const bool low = tryAdmit();
  setHeap(0); const bool back = tryAdmit();
  std::printf("P3b first %d low %d back %d\n", first, low, back);
  return 0;
}
"""


def lane_source():
    return (SRC / "restAPI.ino").read_text(encoding="utf-8").replace("\r\n", "\n")


def admit_block(src):
    m = re.search(r"^  const uint8_t effectiveCap = restEffectiveInflightCap\(\);.*?^  g_restSlotHeld = true;\n", src, re.S | re.M)
    if not m:
        raise AssertionError("the admission block of processAPI() was not found")
    return m.group(0)


def build(mutant=None, tag="x"):
    src = lane_source()
    parts = [cap_base_block(src), gate_state_block(src), cut(src, "static inline uint8_t restEffectiveInflightCap("),
             cut(src, "void restSlotRelease()")]
    text = "\n".join(parts)
    if mutant == "no_liveness_line":
        assert "  if (restInFlight == 0) return 1;" in text
        text = text.replace("  if (restInFlight == 0) return 1;", "")
    elif mutant == "release_without_decrement":
        assert "if (restInFlight) restInFlight--;" in text
        text = text.replace("if (restInFlight) restInFlight--;", "")
    cpp = PRE + text + "\n" + DRIVER.replace("@@ADMIT@@", admit_block(src))
    tmp = tempfile.TemporaryDirectory()
    d = Path(tmp.name)
    (d / "restGateDiag.h").write_text((SRC / "restGateDiag.h").read_text(encoding="utf-8"), encoding="utf-8")
    (d / f"live_{tag}.cpp").write_text(cpp, encoding="utf-8")
    exe = compile_cpp(d / f"live_{tag}.cpp", d / f"live_{tag}.exe")
    return tmp, exe


def run(exe, rule, restcap):
    r = subprocess.run([str(exe), str(rule), str(restcap)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    out = {}
    for ln in r.stdout.splitlines():
        k, *v = ln.split()
        out[k] = v
    return out


class GateLiveness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp, cls.exe = build(None, "lane")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_one_request_is_always_admitted_when_nothing_is_in_flight(self):
        for rule in (0, 1):
            for cap in (0, 2, 8):
                self.assertEqual(run(self.exe, rule, cap)["P1"], ["0"], (rule, cap))

    def test_released_slots_return_to_zero_and_the_gate_admits_again(self):
        for rule in (0, 1):
            for cap in (0, 2):
                o = run(self.exe, rule, cap)
                self.assertEqual(o["P2"][0], "0", (rule, cap, o))
                self.assertGreater(int(o["P2"][2]), 1000, "the random run must admit many requests")
                self.assertGreater(int(o["P2"][4]), 1000, "and refuse many: otherwise the cap and the memory rule were never exercised")

    def test_only_leaked_slots_can_lock_the_gate_and_exactly_at_the_cap(self):
        o = run(self.exe, 1, 0)
        self.assertEqual(o["P3"], ["cap", "4", "lock_after_leaks", "4", "inflight", "4"])
        o2 = run(self.exe, 1, 2)
        self.assertEqual(o2["P3"], ["cap", "2", "lock_after_leaks", "2", "inflight", "2"])
        self.assertEqual(o["P3b"], ["first", "1", "low", "0", "back", "1"])   # a short heap refuses only until the heap recovers

    def mutant(self, name):
        tmp, exe = build(name, name)
        self.addCleanup(tmp.cleanup)
        return run(exe, 1, 0)

    def test_mutant_without_the_liveness_line_is_caught(self):
        o = self.mutant("no_liveness_line")
        self.assertNotEqual(o["P1"], ["0"])

    def test_mutant_release_without_decrement_is_caught(self):
        o = self.mutant("release_without_decrement")
        self.assertNotEqual(o["P2"][0], "0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
