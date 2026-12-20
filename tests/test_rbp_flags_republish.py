#!/usr/bin/env python3
"""TASK-3580 (2.x port of 1.x TASK-3476, GH #712): the cached RBP flags (OT ID 6) are published again after the ID 6 discovery config
went out and after Home Assistant comes back online, without a new ID 6 frame.

Behaviour part: compiles the real publishRBPFlagsState(), the real tracked-slot gates (shouldPublishTrackedStatusBit/
Byte, publishGatedBitMQTT/ByteMQTT, confirm*) and the new scheduleRBPFlagsRepublish()/serviceRBPFlagsRepublish()
cut from OTGW-Core.ino, with sendMQTTData/publishMQTTOnOff and OTPublishGate stubbed (they record what would be
sent when the gate allows it). Scenario: the ID 6 frame at boot publishes the six RBP topics once; repeating the
same value later publishes nothing (no bus frame, gates closed); after scheduleRBPFlagsRepublish(5000) the service
publishes all six again, not earlier than 5 s.
Wiring part: the drip publish of the ID 6 config (MQTTstuff.ino) and requestMQTTRepublishAll() (OTGW-Core.ino, the
HA online / broker restart / REST republish path) schedule the republish, and doTaskEvery1s() runs the service.
On origin/dev before the fix none of this exists.
OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix). Run: python tests/test_rbp_flags_republish.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ot_log_order import compile_cpp  # noqa: E402


def fn(text, signature):
    i = text.index(signature)
    j = text.index("{", i)
    depth, k = 1, j + 1
    while depth:
        depth += {"{": 1, "}": -1}.get(text[k], 0)
        k += 1
    return text[i:k] + "\n"


def code():
    c = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8")
    parts = [
        re.search(r"struct MQTTPendingTrackedUpdate \{.*?\};\n", c, re.S).group(0),
        "static MQTTPendingTrackedUpdate mqttPendingBitSlot  = {nullptr, 0, 0, false};\n",
        "static MQTTPendingTrackedUpdate mqttPendingByteSlot = {nullptr, 0, 0, false};\n",
        re.search(r"static constexpr uint16_t TRACKED_TIME_UNSEEN .*\n", c).group(0),
        re.search(r"static constexpr uint32_t TRACKED_TIME_MODULUS .*\n", c).group(0),
        re.search(r"static constexpr uint16_t STATUS_HEARTBEAT_INTERVAL_SEC .*\n", c).group(0),
        re.search(r"static uint16_t mqttlastsentRBPbit\[4\].*\n", c).group(0),
        re.search(r"static uint16_t mqttlastsentRBPbyte\[2\].*\n", c).group(0),
        fn(c, "static uint16_t currentTrackedSeconds()"),
        fn(c, "static uint16_t elapsedTrackedSeconds(uint16_t now, uint16_t lastTime)"),
        fn(c, "static bool hasTrackedTime(uint16_t trackedTime)"),
        fn(c, "void confirmMQTTPublishBitSlot()"),
        fn(c, "void confirmMQTTPublishByteSlot()"),
        fn(c, "static bool shouldPublishTrackedStatusBit("),
        fn(c, "static bool shouldPublishTrackedStatusByte("),
        fn(c, "static void publishGatedBitMQTT("),
        fn(c, "static void publishGatedByteMQTT(uint16_t *trackedSlots, uint8_t byteSlot,\n                                 const __FlashStringHelper *topic"),
        fn(c, "static void copyBinaryByteString("),
        fn(c, "static uint16_t publishRBPFlagsState("),
    ]
    start = c.index("static bool     sRBPflagsKnown")
    end_marker = "  publishRBPFlagsState(hb, lb, hb, lb);\n}\n"
    parts.append(c[start:c.index(end_marker, start) + len(end_marker)])
    return "".join(parts)


PRE = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
class __FlashStringHelper;
// publishRBPFlagsState() copies with strlcpy: MSVC and glibc before 2.38 have none, newer glibc declares one, so the stub is
// renamed by macro (the cut firmware code then calls it too).
#define strlcpy host_strlcpy
static size_t strlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t k = l >= n ? n - 1 : l; memcpy(d, s, k); d[k] = 0; } return l; }
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
static unsigned long g_ms = 0;
static unsigned long millis() { return g_ms; }
static std::vector<std::string> sent;
static bool g_allow = true;
struct OTPublishGate { bool prev; explicit OTPublishGate(bool a) : prev(g_allow) { g_allow = a; } ~OTPublishGate() { g_allow = prev; } };
static bool sendMQTTData(const __FlashStringHelper* t, const char* p) { if (!g_allow) return false; sent.push_back(std::string((const char*)t) + "=" + p); return true; }
static bool publishMQTTOnOff(const __FlashStringHelper* t, bool v) { return sendMQTTData(t, v ? "ON" : "OFF"); }
static const char* byte_to_binary(uint8_t x) { static char b[9]; for (int i = 0; i < 8; i++) b[i] = (x & (0x80 >> i)) ? '1' : '0'; b[8] = 0; return b; }
struct { uint16_t RBPflags = 0; } OTcurrentSystemState;
struct { struct { bool bConnected = true; } mqtt; } state;
struct { struct { bool bUseLegacyOtTopics = false; } mqtt; } settings;
'''

MAIN = r'''
int main() {
  for (int i = 0; i < 4; i++) mqttlastsentRBPbit[i] = TRACKED_TIME_UNSEEN;
  mqttlastsentRBPbyte[0] = mqttlastsentRBPbyte[1] = TRACKED_TIME_UNSEEN;
  g_ms = 10000;                         // ID 6 frame at boot (what print_RBPflags does)
  OTcurrentSystemState.RBPflags = publishRBPFlagsState(0x03, 0x03, 0, 0);
  sRBPflagsKnown = true;
  printf("BOOT %zu\n", sent.size()); sent.clear();
  g_ms = 20000; serviceRBPFlagsRepublish();
  printf("IDLE %zu\n", sent.size()); sent.clear();
  g_ms = 30000; scheduleRBPFlagsRepublish(5000);   // ID 6 config published by the drip
  g_ms = 33000; serviceRBPFlagsRepublish();
  printf("EARLY %zu\n", sent.size()); sent.clear();
  g_ms = 35000; serviceRBPFlagsRepublish();
  printf("DUE %zu\n", sent.size());
  for (auto& s : sent) printf("  %s\n", s.c_str());
  sent.clear();
  g_ms = 36000; serviceRBPFlagsRepublish();
  printf("AFTER %zu\n", sent.size());
  return 0;
}
'''


def run():
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t.cpp"
        cpp.write_text(PRE + code() + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / "t.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout


class RBPRepublish(unittest.TestCase):
    def test_republish_from_cache(self):
        out = run()
        counts = dict(l.split() for l in out.splitlines() if not l.startswith("  "))
        self.assertEqual(counts["BOOT"], "6", out)
        self.assertEqual(counts["IDLE"], "0", out)
        self.assertEqual(counts["EARLY"], "0", out)
        self.assertEqual(counts["DUE"], "6", out)
        self.assertEqual(counts["AFTER"], "0", out)
        self.assertIn("RBP_flags_transfer_enable=00000011", out)
        self.assertIn("supports_central_heating_setpoint_transfer=ON", out)   # ADR-106 alias label (modern default)

    def test_wiring(self):
        m = (SRC / "MQTTstuff.ino").read_text(encoding="utf-8")
        drip = m[m.index('MQTTDebugTf(PSTR("[drip] OT ID %d published OK'):]
        self.assertIn("if (msgId == OT_RBPflags) scheduleRBPFlagsRepublish(", drip[:600])
        online = m[m.index('DebugTln(F("Home Assistant went online!"));'):]
        online = online[:online.index("} else {")]
        self.assertIn("requestMQTTRepublishAll();", online)
        c = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8")
        self.assertIn("scheduleRBPFlagsRepublish(", fn(c, "void requestMQTTRepublishAll()"))
        fw = (SRC / "OTGW-firmware.ino").read_text(encoding="utf-8")
        self.assertIn("serviceRBPFlagsRepublish();", fn(fw, "void doTaskEvery1s()"))


if __name__ == "__main__":
    if "--print" in sys.argv:
        print(run())
    else:
        unittest.main()
