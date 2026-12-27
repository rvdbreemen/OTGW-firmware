#!/usr/bin/env python3
"""Exercise the actual PIC frame parser and the SAT mismatch timer together.

Use OTGW_CORE_INO to point at another tree (with SATcontrol.ino next to it).
Only the SAT inputs and clock are substituted. Each run starts with clean statics.
"""
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_ot_log_order as ot


SAT_INPUTS = r"""
namespace sample {
struct {
  struct {
    bool bActive = true, bLastSentValid = true, bSetpointMismatch = true;
    bool bFrostGuardActive = false, bNoHeatAsked = false;
    int iLastSentCH = 1;
    uint32_t iLastSentCSMs = 9000, iMismatchSinceMs = 1000;
    float fLastSentCS = 36.7f, fFinalSetpoint = 36.7f;
  } sat;
} state;
struct { struct { bool bSimulation = false; } sat; } settings;
struct { float TSet = 32; } OTcurrentSystemState;
static bool _sat_chSentValid = true, pic = true;
static bool isPICEnabled() { return pic; }
static float maxSp = 62.0f;
static float satEffectiveMaxSetpoint() { return maxSp; }
"""


def source():
    sat = ot.CORE.with_name("SATcontrol.ino").read_text(encoding="utf-8")
    a = sat.index("static inline float satQuantizeTenths(")
    quantize = sat[a:sat.index("\n}", a) + 2]
    sync = sat[sat.index("//=== OT Setpoint Sync Sensor"):sat.index("//=== Flame Status Tracker")]
    # Use the same effective target as the periodic check, including the RC4 frost guard.
    frost = ""
    if "satFrostLiftCS(" in sync:
        a = sat.index("static const float SAT_FROST_CS_C")
        frost = sat[a:sat.index("static bool satOwnChOn()", a)]
    # The unpatched parser has no hook. Run it too, to reproduce the missed match.
    hook = "using sample::satOnSetpointAck;\n" if "void satOnSetpointAck(" in sync else ""
    core = ot.CORE.read_text(encoding="utf-8")
    header = ot.CORE.with_suffix(".h").read_text(encoding="utf-8")
    a = header.index("struct OTFrameMsg {")
    message = header[a:header.index("\n};", a) + 3]
    a = core.index("bool enqueueOTFrame(const char *buf,")
    enqueue = core[a:core.index("\n}", a) + 2]
    # On a stock RC3 the queue supplies neither the receive time nor a gap flag.
    extra = ", q.picRxMs, q.picGapBefore" if "bool picGapBefore" in core else ""
    return (ot.PRE + SAT_INPUTS + quantize + "\n" + frost + "\n" + sync + "}\n" + hook
            + ot.region(core, stub_sat_ack=False) + "\n#define MAX_BUFFER_READ 512\n" + message
            + QUEUE + enqueue + FEED.replace("EXTRA", extra))


QUEUE = r"""
static void* otFrameQueue = &g_clock_ms;
static unsigned otFrameQueueDrops;
enum { OTFRAME_SRC_PIC = 0 };
static bool dropLine;
static OTFrameMsg q;
static bool platformQueueSend(void*, const void* msg) {
  if (dropLine) return false;
  q = *static_cast<const OTFrameMsg*>(msg);
  return true;
}
"""

FEED = r"""
static void feed(const char* line, uint32_t ms, bool local = false, bool replay = false,
                 bool drop = false, uint32_t delay = 0) {
  g_clock_ms = ms;
  dropLine = drop;
  if (!enqueueOTFrame(line, strlen(line), false, OTFRAME_SRC_PIC)) return;
  g_clock_ms += delay;
  processOT(q.line, q.len, false, local, replay EXTRA);
}
"""

MAIN = r"""
int main(int argc, char** argv) {
  const std::string mode(argv[1]);
  auto& s = sample::state.sat;
  if (mode == "frost" || mode == "frost-cap" || mode == "frost-stale") {
    s.bFrostGuardActive = s.bNoHeatAsked = true;
    s.fFinalSetpoint = 10.0f;
    if (mode == "frost-cap") sample::maxSp = 25.0f;
    s.fLastSentCS = mode == "frost-cap" ? 25.0f : mode == "frost" ? 30.0f : 10.0f;
  }
  if (mode == "inactive") s.bActive = false;
  if (mode == "no-pic") sample::pic = false;
  if (mode == "simulation") sample::settings.sat.bSimulation = true;
  if (mode == "no-ch") s.iLastSentCH = 0;
  if (mode == "unknown-ch") sample::_sat_chSentValid = false;
  if (mode == "unknown-cs") s.bLastSentValid = false;
  if (mode == "same-cs-repeat") s.iLastSentCSMs = 10050;
  if (mode == "new-goal") s.fFinalSetpoint = 36.8f;
  if (mode == "different-cs") s.fLastSentCS = 36.8f;
  if (mode == "wrong-request") s.fFinalSetpoint = s.fLastSentCS = 36.8f;
  if (mode == "wrap") s.iLastSentCSMs = 0xffffff00u;
  if (mode == "timer" || mode == "interrupted") s.bSetpointMismatch = false;

  // Actual PIC pair, 36.7 C. For ID 1 only the R payload is significant.
  uint32_t t = mode == "wrap" ? 0xfffffff0u : 10000;
  if (mode != "only-b") {
    const char* request = mode == "thermostat" ? "T100124B4" :
                          mode == "frost" ? "R10011E00" :
                          mode == "frost-cap" ? "R90011900" :
                          mode == "frost-stale" ? "R10010A00" : "R100124B4";
    feed(request, t, mode == "local-r", mode == "replay-r");
  }
  if (mode == "drop" || mode == "drop-echo") feed("T10010000", t + 10, false, false, true);
  if (mode == "drop-echo") feed("CS: 36.70", t + 20);
  if (mode == "intervening") feed("T10010000", t + 20);
  if (mode == "echo" || mode == "only-echo") feed("CS: 36.70", t + 30);
  if (mode != "only-r" && mode != "only-echo" && mode != "timer") {
    const char* reply = mode == "zero" || mode.find("frost") == 0 ? "BD0010000" :
                        mode == "invalid" ? "E500124B3" :
                        mode == "wrong-id" ? "B500224B3" :
                        mode == "answer" ? "A500124B3" :
                        mode == "data-invalid" ? "BE0010000" :
                        mode == "unknown" ? "B70010000" : "B500124B3";
    feed(reply, t + (mode == "late" ? 500 : 210), mode == "local-b", mode == "replay-b", false,
         mode == "queue-delay" ? 800 : 0);
  }
  if (mode == "substituted") feed("AD0012019", t + 220);
  feed("T10010000", t + 1300); // make the parser publish the deferred reply
  if (mode == "timer" || mode == "interrupted") {
    for (uint32_t now : {31000u, 61000u, 91000u}) {
      g_clock_ms = now;
      sample::satCheckSetpointSync();
      printf("%d ", s.bSetpointMismatch);
    }
  }
  printf("%u %d\n", (unsigned)s.iMismatchSinceMs, s.bSetpointMismatch);
}
"""


class SetpointAck(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cpp = Path(tmp.name) / "sat_ack.cpp"
        cpp.write_text(source() + MAIN, encoding="utf-8")
        cls.exe = ot.compile_cpp(cpp, cpp.with_suffix(".exe"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def check(self, case):
        return subprocess.check_output([str(self.exe), case], text=True).strip()

    def test_confirmed_current_write_interrupts_mismatch(self):
        for case in ("actual", "zero", "echo", "substituted", "wrap", "same-cs-repeat", "queue-delay"):
            with self.subTest(case=case):
                self.assertEqual(self.check(case), "0 0")

    def test_frost_guard_uses_the_effective_target(self):
        self.assertEqual(self.check("frost"), "0 0")
        self.assertEqual(self.check("frost-cap"), "0 0")
        self.assertEqual(self.check("frost-stale"), "1000 1")

    def test_unrelated_or_stale_traffic_does_not_clear(self):
        for case in ("only-r", "only-b", "only-echo", "thermostat", "intervening", "late",
                     "wrong-id", "answer", "data-invalid", "unknown", "invalid", "local-r", "local-b",
                     "replay-r", "replay-b", "new-goal", "drop", "drop-echo", "different-cs", "wrong-request",
                     "inactive", "simulation", "no-ch", "unknown-ch", "unknown-cs", "no-pic"):
            with self.subTest(case=case):
                self.assertEqual(self.check(case), "1000 1")

    def test_elapsed_time_counts_only_since_last_match(self):
        self.assertEqual(self.check("timer"), "0 1 1 1000 1")
        self.assertEqual(self.check("interrupted"), "0 0 1 31000 1")


if __name__ == "__main__":
    unittest.main()
