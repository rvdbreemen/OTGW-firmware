#!/usr/bin/env python3
"""TASK-3571: in OT-Direct master mode a served thermostat gets the TT=/TC= override answer (MsgID 9 and 100), and its
MsgID 16 writes feed the release rule, so Push (SAT's setpoint shown on the thermostat) and Follow (a dial change adopted)
work as in gateway mode. Robert, interactive 2026-12-18 12:29: "2.0.0: opties werken in master".

REAL code, cut from src/OTGW-firmware/OTDirect.ino: buildOTResponse(), otdOverrideFlagsData() + otdRemoteOverrideReply()
(between their markers) and handleMasterModeSlaveFrame(). STUBBED: the override state, the boiler cache, the write cache
(records MsgID 16), onThermostatMsgID16() (records the calls), the reply and the frame log. Not covered by this host test:
the boiler-write side of TC= in master mode (open point b, decided in the ADR) and the real timing on the bus.
Old-vs-fix: OTGW_OTD_INO=<older OTDirect.ino> python tests/test_otd_master_override_3571.py
Run: python tests/test_otd_master_override_3571.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
sys.path.insert(0, str(TESTS))
from test_sat_pwm_override import compile_cpp  # noqa: E402

REPO = TESTS.parent
OTD_INO = Path(os.environ.get("OTGW_OTD_INO", REPO / "src" / "OTGW-firmware" / "OTDirect.ino"))

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#define F(x) x
#define OTDDebugTln(x) do {} while (0)
#define OTDDebugTf(...) do {} while (0)
#define PSTR(x) x
enum OTRemoteOverrideMode { OT_OVERRIDE_NONE = 0, OT_OVERRIDE_TEMPORARY = 1, OT_OVERRIDE_CONSTANT = 2 };
struct OTRemoteOverrideState { OTRemoteOverrideMode mode; uint16_t f88Value; uint32_t setAtMs; uint32_t lastThermostatMs;
  uint16_t lastThermostatVal; bool bHaveLastThermostat; uint8_t mismatchCount; bool bAccepted; bool bMsgId9Answered; };
static OTRemoteOverrideState otRemoteOverride = { OT_OVERRIDE_NONE, 0, 0, 0, 0, false, 0, false, false };
static bool otRemoteOverrideClearPending = false;
static uint8_t otOverrideHB = 0;
static uint32_t g_now = 0;
static uint32_t millis() { return g_now; }
static bool satOwnsControlSetpoint() { return false; }
static int g_wc16 = -1;                       // last updateWriteCache(16) value, -1 = none
static void setOverride(uint8_t, uint16_t) {}
static void clearWriteOverride(uint8_t) {}
static void updateWriteCache(uint8_t id, uint16_t v) { if (id == 16) g_wc16 = v; }
static uint32_t otCSLastCommandMs = 0;
static int g_calls16 = 0; static int g_calls16Type = -1; static int g_calls16Val = -1;
static void onThermostatMsgID16(uint8_t t, uint16_t f88) { g_calls16++; g_calls16Type = t; g_calls16Val = f88; }
static void setOTParityBit(unsigned long& f) {
  f &= 0x7FFFFFFFUL; int ones = 0; for (int i = 0; i < 31; i++) ones += (int)((f >> i) & 1UL); if (ones & 1) f |= 0x80000000UL;
}
static void bridgeFrameToParser(char, unsigned long) {}
static unsigned long g_reply = 0; static int g_replies = 0;
static bool otdSendReply(unsigned long r) { g_reply = r; g_replies++; return true; }
static bool otBoilerCacheValid[128];
static uint16_t otBoilerCache[128];
static struct { struct { bool bOnline = true; } otBus; } state;
static uint8_t g_unknown[256];
static uint8_t getUnknownCount(uint8_t id) { return g_unknown[id]; }
"""

MAIN = r"""
// argv: ovrMode f88hex clearPending online | cacheValid9 cache9hex unknown9 cache100 | frame(hex)
int main(int argc, char** argv) {
  otRemoteOverride.mode = (OTRemoteOverrideMode)atoi(argv[1]);
  otRemoteOverride.f88Value = (uint16_t)strtoul(argv[2], 0, 16);
  otRemoteOverrideClearPending = atoi(argv[3]) != 0;
  state.otBus.bOnline = atoi(argv[4]) != 0;
  if (atoi(argv[5])) { otBoilerCacheValid[9] = true; otBoilerCache[9] = (uint16_t)strtoul(argv[6], 0, 16); }
  g_unknown[9] = (uint8_t)atoi(argv[7]);
  g_unknown[100] = 0;
  if (strcmp(argv[8], "-") != 0) { otBoilerCacheValid[17] = true; otBoilerCache[17] = (uint16_t)strtoul(argv[8], 0, 16); }
  unsigned long frame = strtoul(argv[9], 0, 16);
  handleMasterModeSlaveFrame(frame);
  printf("replies=%d reply=%08lX clear=%d answered9=%d calls16=%d type=%d val=%04X wc16=%d\n", g_replies, g_reply,
         otRemoteOverrideClearPending ? 1 : 0, otRemoteOverride.bMsgId9Answered ? 1 : 0, g_calls16, g_calls16Type,
         g_calls16 ? g_calls16Val : 0, g_wc16);
  return 0;
}
"""


def cut_marked(src, name):
    m = re.search(r"// --- %s begin\r?\n(.*?)// --- %s end" % (name, name), src, re.S)
    if not m:
        raise AssertionError("no '%s' block in OTDirect.ino" % name)
    return m.group(1)


def cut(src, start, end_marker):
    a = src.index(start)
    return src[a:src.index(end_marker, a)]


def build_source():
    src = OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
    resp = cut(src, "static unsigned long buildOTResponse(uint8_t type, uint8_t msgId, uint16_t data) {",
               "\nstatic void handleMasterModeSlaveFrame(") + "\n"
    handler = cut(src, "static void handleMasterModeSlaveFrame(unsigned long frame) {", "\n// ----") + "\n"
    # otdRemoteOverrideReply uses setOTParityBit and sits in one marked block together with otdOverrideFlagsData.
    reply = cut_marked(src, "otdRemoteOverrideReply")
    # the helper + the handler must see the same parity stub; the handler is compiled after the helper
    return STUBS + resp + reply + handler + MAIN


def frame(typ, mid, data):
    f = (typ << 28) | (mid << 16) | data
    p = bin(f & 0x7FFFFFFF).count("1") & 1
    return f | (p << 31)


class MasterOverride(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        (d / "t.cpp").write_text(build_source(), encoding="utf-8")
        cls.exe = compile_cpp(d / "t.cpp", d / ("t.exe" if os.name == "nt" else "t"))
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, fr, ovr=0, f88="0000", pending=0, online=1, cache9=None, unknown9=0, cache17=None):
        args = [str(self.exe), str(ovr), f88, str(pending), str(online),
                "1" if cache9 is not None else "0", cache9 or "0000", str(unknown9), cache17 or "-", "%08X" % fr]
        out = subprocess.run(args, capture_output=True, text=True, check=True).stdout.strip()
        return {k: v for k, v in (kv.split("=") for kv in out.split())}

    def typ(self, r):
        return (int(r["reply"], 16) >> 28) & 7

    def data(self, r):
        return int(r["reply"], 16) & 0xFFFF

    # --- a) Push: the override answer -------------------------------------------------------------------------
    def test_a1_read9_with_active_tc_override_answers_the_override(self):
        r = self.run_case(frame(0, 9, 0), ovr=2, f88="1500", unknown9=3)   # boiler says Unknown for 9
        self.assertEqual((self.typ(r), self.data(r)), (4, 0x1500), r)      # READ_ACK 21.0
        self.assertEqual(r["answered9"], "1", "the release rule counts frames only after this answer")

    def test_a2_read9_override_wins_over_a_boiler_value(self):
        r = self.run_case(frame(0, 9, 0), ovr=2, f88="1500", cache9="0A00")
        self.assertEqual((self.typ(r), self.data(r)), (4, 0x1500), r)

    def test_a3_read100_answers_the_flags(self):
        r = self.run_case(frame(0, 100, 0), ovr=2, f88="1500")             # TC= constant, OH=0: flags 0x0001
        self.assertEqual((self.typ(r), self.data(r)), (4, 0x0001), r)
        r = self.run_case(frame(0, 100, 0), ovr=1, f88="1500")             # TT= temporary: 0x0003
        self.assertEqual((self.typ(r), self.data(r)), (4, 0x0003), r)

    def test_a4_no_override_unknown_becomes_read_ack_0(self):
        r = self.run_case(frame(0, 9, 0), ovr=0, unknown9=3)               # gateway parity: not Unknown-DataID
        self.assertEqual((self.typ(r), self.data(r)), (4, 0), r)

    def test_a5_clear_pending_answers_read_ack_0_once_over_a_boiler_value(self):
        r = self.run_case(frame(0, 9, 0), ovr=0, pending=1, cache9="0A00")
        self.assertEqual((self.typ(r), self.data(r), r["clear"]), (4, 0, "0"), r)

    def test_a6_no_override_boiler_value_passes_through(self):
        r = self.run_case(frame(0, 9, 0), ovr=0, cache9="0A00")
        self.assertEqual((self.typ(r), self.data(r)), (4, 0x0A00), r)

    def test_a7_other_reads_are_unchanged_and_do_not_touch_the_answer_state(self):
        r = self.run_case(frame(0, 17, 0), ovr=2, f88="1500", cache17="1234")
        self.assertEqual((self.typ(r), self.data(r), r["answered9"]), (4, 0x1234, "0"), r)

    def test_a8_offline_boiler_gets_no_answer(self):
        r = self.run_case(frame(0, 9, 0), ovr=2, f88="1500", online=0)
        self.assertEqual(r["replies"], "0", r)

    # --- c) the release rule sees the thermostat's MsgID 16 ------------------------------------------------------
    def test_c1_write16_calls_the_release_rule_once_and_keeps_the_write_cache(self):
        r = self.run_case(frame(1, 16, 0x1000), ovr=2, f88="1500")
        self.assertEqual((r["calls16"], r["type"], int(r["val"], 16), r["wc16"]), ("1", "1", 0x1000, str(0x1000)), r)
        self.assertEqual((self.typ(r), self.data(r)), (5, 0x1000), "still WRITE_ACK with the thermostat's value")

    def test_c2_other_writes_do_not_call_it(self):
        for mid in (1, 24, 14):
            r = self.run_case(frame(1, mid, 0x1000), ovr=2, f88="1500")
            self.assertEqual(r["calls16"], "0", (mid, r))


if __name__ == "__main__":
    unittest.main(verbosity=2)
