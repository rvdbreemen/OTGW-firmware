#!/usr/bin/env python3
"""TASK-3522: frames, longest gap, stalls, relay latency and the first-frame time also count on a line that sends with RMT.

On beta.705/706 GET /api/v2/debug/ottiming showed edges 0 and frames 0 on the OTGW32: the statistics were written only in the
GPTimer callback, which never runs for a frame that RMT plays.

REAL code: OTTimingStats.h is compiled as it is; the "RMT frame count" block (otdTimingNoteRmtFrame, otdBootSend) and the send
part of sendMasterRequestAsync() are cut from src/OTGW-firmware/OTDirect.ino. STUBBED: the library line (busy or free, RMT or
timer, a transmit that fails), the clock and the frame bridge.
NOT covered: the real RMT peripheral, the interrupt path of a timer line (test_ot_timing_stats_3522.py pins its text), the JSON
as served, and how far the loop task's stamp lies from the edge on the pad.
Red on the old code: OTGW_OTD_INO=<old OTDirect.ino> OTGW_OT_TIMING_H=<old OTTimingStats.h> python tests/test_ot_timing_rmt_frames_3522.py
Run: python tests/test_ot_timing_rmt_frames_3522.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"
OTD = Path(os.environ.get("OTGW_OTD_INO", FW / "OTDirect.ino")).read_text(encoding="utf-8").replace("\r\n", "\n")
HDR = Path(os.environ.get("OTGW_OT_TIMING_H", FW / "OTTimingStats.h"))
HAS_FIRST = "firstFrameUs" in HDR.read_text(encoding="utf-8")
BEGIN, END = "// TASK-3522 RMT frame count begin\n", "// TASK-3522 RMT frame count end\n"

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define _VERSION_PRERELEASE beta.0
#define OPENTHERM_TX_RMT
#define SOC_RMT_SUPPORTED 1
#define F(x) x
#include "HDR"
static uint32_t g_us = 0;
static int64_t esp_timer_get_time() { return (int64_t)g_us; }
static unsigned long millis() { return g_us / 1000U; }
static void noInterrupts() {}
static void interrupts() {}
struct Line {
  bool rmt = true, ready = true, fail = false; uint32_t done = 0;
  bool isReady() const { return ready; }
  bool rmtTxActive() const { return rmt; }
  uint32_t rmtTxFramesDone() const { return done; }
  bool sendRequestAsync(unsigned long) { if (!ready || fail) return false; if (rmt) done++; return true; }
  unsigned long sendRequest(unsigned long q) { if (!sendRequestAsync(q)) return 0; g_us += 34200; return 0; }   // no answer: timeout is 0 too
};
static Line otMaster;
static OTTimingStats otdTiming = {};
static volatile bool otdTimingRelayPending = false;
static volatile uint32_t otdTimingRelayFromUs = 0;
static volatile uint32_t otdTimingAcceptedUs = 0;
enum OTDirectRequestOrigin { OT_DIRECT_ORIGIN_GATEWAY, OT_DIRECT_ORIGIN_THERMOSTAT, OT_DIRECT_ORIGIN_THERMOSTAT_OVERRIDDEN };
static unsigned long otLastSentRequest, otLastAnySendMs; static OTDirectRequestOrigin otLastRequestOrigin; static bool otMasterRequestActive;
static void bridgeSentRequest(unsigned long, OTDirectRequestOrigin) {}
"""

MAIN = r"""
// tokens: t<us> clock; g gateway frame; h<us> thermostat frame with its stop bit at <us>; b boot handshake frame;
// timer / rmt transmitter; busy / free line; fail / ok transmit; z reset of the statistics
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    const char* a = argv[i];
    if (!strcmp(a, "timer")) otMaster.rmt = false;
    else if (!strcmp(a, "rmt")) otMaster.rmt = true;
    else if (!strcmp(a, "busy")) otMaster.ready = false;
    else if (!strcmp(a, "free")) otMaster.ready = true;
    else if (!strcmp(a, "fail")) otMaster.fail = true;
    else if (!strcmp(a, "ok")) otMaster.fail = false;
    else if (a[0] == 't') g_us = (uint32_t)strtoul(a + 1, 0, 10);
    else if (a[0] == 'z') otTimingReset(otdTiming);
    else if (a[0] == 'g') sendPart(0, OT_DIRECT_ORIGIN_GATEWAY);
    else if (a[0] == 'h') { otdTimingAcceptedUs = (uint32_t)strtoul(a + 1, 0, 10); sendPart(0, OT_DIRECT_ORIGIN_THERMOSTAT); }
    else if (a[0] == 'b') BOOTSEND(0);
  }
  printf("frames=%lu gap=%lu stalls=%lu relay=%lu first=%lu\n", (unsigned long)otdTiming.frames, (unsigned long)otdTiming.maxGapUs,
         (unsigned long)otdTiming.stalls, (unsigned long)otdTiming.maxRelayUs, (unsigned long)FIRST);
  return 0;
}
"""


def program(otd: str) -> str:
    block = otd[otd.index(BEGIN):otd.index(END)] if BEGIN in otd else ""
    a = otd.index("  if (!otMaster.isReady()) return false;  // bus busy")
    send = "static bool sendPart(unsigned long request, OTDirectRequestOrigin origin) {\n" + otd[a:otd.index("\n}\n", a)] + "\n}\n"
    main = MAIN.replace("BOOTSEND", "otdBootSend" if block else "otMaster.sendRequest").replace("FIRST", "otdTiming.firstFrameUs" if HAS_FIRST else "0")
    return PRE.replace("HDR", HDR.as_posix()) + block + send + main


def build(otd: str, tmp: str) -> Path:
    cpp = Path(tmp) / "t.cpp"
    cpp.write_text(program(otd), encoding="utf-8")
    exe = compile_cpp(cpp, Path(tmp) / "t.exe")
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


def run(exe, *tokens) -> dict:
    out = subprocess.run([str(exe), *tokens], capture_output=True, text=True, check=True).stdout
    return {k: int(v) for k, v in (p.split("=") for p in out.split())}


class RmtLine(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(OTD, cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_frames_and_longest_gap(self):
        d = run(self.exe, "t1000000", "g", "t2000000", "g", "t3100000", "g")
        self.assertEqual((d["frames"], d["gap"], d["stalls"]), (3, 1100000, 0))

    def test_a_silent_line_is_a_stall(self):
        d = run(self.exe, "t1000000", "g", "t61000000", "g")
        self.assertEqual((d["gap"], d["stalls"]), (60000000, 1))

    def test_relay_latency_runs_to_the_start_bit(self):
        d = run(self.exe, "t5000000", "h4990000")               # sent 10 ms after the stop bit, start bit 200 us later
        self.assertEqual(d["relay"], 10200)

    def test_a_gateway_frame_has_no_relay_latency(self):
        self.assertEqual(run(self.exe, "t5000000", "g")["relay"], 0)

    def test_first_frame_since_boot_survives_a_reset(self):
        d = run(self.exe, "t2500000", "g", "t9000000", "z", "g")
        self.assertEqual((d["first"], d["frames"], d["gap"]), (2500200, 1, 0))

    def test_boot_handshake_frames_count(self):
        d = run(self.exe, "t800000", "b", "t1900000", "g")      # the gap from the handshake to the first loop frame is seen
        self.assertEqual((d["frames"], d["first"], d["gap"]), (2, 800200, 1100000))

    def test_a_frame_that_did_not_start_is_not_counted(self):
        self.assertEqual(run(self.exe, "t1000000", "busy", "g", "b", "free", "fail", "g", "b")["frames"], 0)

    def test_a_failed_relay_leaves_no_stamp(self):
        d = run(self.exe, "t1000000", "fail", "h900000", "ok", "t2000000", "g")
        self.assertEqual((d["frames"], d["relay"]), (1, 0))

    def test_a_timer_line_is_left_to_its_interrupt(self):
        self.assertEqual(run(self.exe, "timer", "t1000000", "g", "b")["frames"], 0)

    def test_the_first_frame_of_a_timer_line_comes_from_the_sending_task(self):
        self.assertEqual(run(self.exe, "timer", "t1000000", "g", "t2000000", "g")["first"], 1000200)
        self.assertEqual(run(self.exe, "timer", "t800000", "b", "t1900000", "g")["first"], 800200)   # boot handshake

    def test_a_first_frame_that_did_not_start_is_not_noted(self):
        for line in ("timer", "rmt"):
            with self.subTest(line=line):
                self.assertEqual(run(self.exe, line, "t1000000", "busy", "g", "b")["first"], 0)

    def test_the_record_is_masked_against_a_clear_from_another_task(self):
        a = OTD.index("static void otdTimingNoteRmtFrame(")          # source check: a host program has no second task
        body = OTD[a:OTD.index("\n}\n", a)]
        order = [body.index(x) for x in ("  noInterrupts();", "otTimingRecordFrame(", "otTimingRecordRelay(", "  interrupts();")]
        self.assertEqual(order, sorted(order))

    def test_the_interrupt_does_not_carry_the_first_frame(self):
        h = HDR.read_text(encoding="utf-8").replace("\r\n", "\n")   # code in the interrupt is IRAM, and that is heap on the S3
        for name in ("otTimingRecordFrame", "otTimingRecordEdge"):
            a = h.index("void " + name + "(")
            self.assertNotIn("firstFrameUs", h[a:h.index("\n}\n", a)])


class Mutants(unittest.TestCase):
    def frames(self, old, new, *tokens):
        self.assertEqual(OTD.count(old), 1, "mutation anchor moved; update the test")
        with tempfile.TemporaryDirectory() as t:
            return run(build(OTD.replace(old, new), t), *tokens)

    def test_without_the_note_in_the_send_path(self):
        self.assertEqual(self.frames("  else otdTimingNoteRmtFrame(otdSentUs);\n", "", "t1000000", "g")["frames"], 0)

    def test_without_the_transmitter_check(self):
        self.assertEqual(self.frames("  if (!otMaster.rmtTxActive()) return; ", "  ", "timer", "t1000000", "g")["frames"], 1)

    def test_every_boot_frame_goes_through_the_counting_send(self):
        a = OTD.index("static void otdBootHandshake() {")
        body = OTD[a:OTD.index("\n}\n", a)]
        self.assertNotIn("otMaster.sendRequest(", body)
        self.assertEqual(body.count("otdBootSend("), 5)


if __name__ == "__main__":
    unittest.main()
