#!/usr/bin/env python3
"""TASK-3808: over MQTT, otgw32/room_temp and otgw32/room_setpoint queue nothing for the boiler when the message is not one number.

atof() made 0 of "unavailable" (Home Assistant, when a sensor drops out) and of an empty message, and 0 C passed the range check.

HOST evidence, on the REAL code cut out of the sources and compiled: the otgw32 branch of handleMQTTcallback() and, when present,
mqttPayloadNumber() (MQTTstuff.ino); otdMqttSetRoomTemp(), otdMqttSetRoomSetpoint() and floatToF88() (OTDirect.ino).
The message comes in through the real onMqttMessage(), which hands on the retained flag (TASK-3771: a retained room_temp is ignored).
While SAT is enabled room_setpoint is refused like BS= (TASK-3781, Robert 2026-12-26); satOwnsControlSetpoint() and satNoteExternalRefused() are stubs.
enqueueWriteCommand() is a stub that records what would go to the boiler. NOT run here: the MQTT library and the broker, the OpenTherm bus.

Red on the old code: OTGW_MQTT_INO and OTGW_OTDIRECT_INO point at older copies.
Run: python tests/test_otgw32_room_text_3808.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_pwm_override as base  # noqa: E402  (compile_cpp: g++, clang++ or MSVC)

FW = HERE.parent / "src" / "OTGW-firmware"
MQTT = Path(os.environ.get("OTGW_MQTT_INO", FW / "MQTTstuff.ino"))
OTD = Path(os.environ.get("OTGW_OTDIRECT_INO", FW / "OTDirect.ino"))


def text(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end, i) + len(end)]


CPP = r"""
#include <cctype>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
using std::isfinite;
#ifdef _WIN32
#define strcasecmp _stricmp
#else
#include <strings.h>
#endif
#define HAS_DIRECT_OT 1
#define PSTR(s) (s)
#define F(s) (s)
#define strcasecmp_P strcasecmp
static std::string g_dbg, g_queue;
static void dbgf(const char* fmt, ...) { char b[300]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap); g_dbg += b; }
#define MQTTDebugTf(...) dbgf(__VA_ARGS__)
#define MQTTDebugTln(x) dbgf("%s", x)
#define snprintf_P snprintf
static bool isOTDirectEnabled() { return true; }
static bool g_sat; static bool satOwnsControlSetpoint() { return g_sat; }
static void satNoteExternalRefused(const char* c, int n) { g_dbg += "NOTED<" + std::string(c, n) + "> "; }
static bool readMQTTTopicToken(const char*& cur, char* out, size_t n) { snprintf(out, n, "%s", cur); cur += strlen(cur); return out[0] != 0; }
enum { OTD_MODE_GATEWAY, OTD_MODE_MASTER, OT_OVERRIDE_NONE, OT_OVERRIDE_TEMPORARY };
static int otCurrentMode; static bool otRemoteOvrWritten; static struct { int mode; } otRemoteOverride;
static bool otdRoom16CacheSet, otdRoom16OvrSet; static uint16_t otdRoom16CacheF88, otdRoom16OvrF88;
static bool enqueueWriteCommand(uint8_t id, uint16_t v, const char*) { char b[40]; snprintf(b, sizeof b, "%u:%g ", id, (int16_t)v / 256.0); g_queue += b; return true; }
static uint32_t otdRoom24MqttMs, otdRoom24EndMs; static uint32_t g_now; static uint32_t otdRoom24Now() { return ++g_now; }   // TASK-3771: tests/test_room_temp_five_minutes_3771.py
@@OTD@@
@@NUMBER@@
typedef unsigned char byte;
#define MQTT_TOPIC_MAX_LEN 200
#define strlcpy(d, s, n) snprintf(d, n, "%s", s)
namespace espMqttClientTypes { struct MessageProperties { uint8_t qos; bool dup; bool retain; uint16_t packetId; }; }
static bool _mqttMsgRetained;
static void appProgressNote() {}   // TASK-2038: a web request was answered or a message came in
static bool handleDiscoveryVerifyMessage(const char*, unsigned) { return false; }
static void handleMQTTcallback(char* topicCursorBuf, byte* payload, unsigned int length, bool retained) {   // the topic here is only the sub-command
  const char* topicCursor = topicCursorBuf; const std::string m((const char*)payload, length); const char* msgPayload = m.c_str();
  const char* topicToken = "otgw32"; (void)retained;
@@BRANCH@@
}
@@SHIM@@
// stdin: <sub-command>|<m when TT= holds the slot in master mode, else -; + keeps the state of the line before; r the message is retained; s SAT is enabled>|<message to the end of the line>, with \n and \t written as such
int main() {
  char line[400];
  while (fgets(line, sizeof line, stdin)) {
    std::string l(line); while (!l.empty() && (l.back() == '\n' || l.back() == '\r')) l.pop_back();
    const size_t a = l.find('|'), b = l.find('|', a + 1);
    std::string msg; for (size_t i = b + 1; i < l.size(); i++) { if (l[i] == '\\' && i + 1 < l.size()) { i++; msg += l[i] == 'n' ? '\n' : '\t'; } else msg += l[i]; }
    const bool held = l[a + 1] == 'm', keep = l.substr(a + 1, b - a - 1).find('+') != std::string::npos, kept = l.substr(a + 1, b - a - 1).find('r') != std::string::npos;
    if (!keep) { otdRoom16CacheSet = otdRoom16OvrSet = false; otdRoom16CacheF88 = otdRoom16OvrF88 = 0; otdRoom24MqttMs = g_now = 0; }
    g_sat = l.substr(a + 1, b - a - 1).find('s') != std::string::npos;
    otCurrentMode = held ? OTD_MODE_MASTER : OTD_MODE_GATEWAY; otRemoteOverride.mode = held ? OT_OVERRIDE_TEMPORARY : OT_OVERRIDE_NONE; otRemoteOvrWritten = held;
    g_dbg.clear(); g_queue.clear();
    onMqttMessage({0, false, kept, 0}, l.substr(0, a).c_str(), (const uint8_t*)msg.c_str(), msg.size(), 0, msg.size());
    for (char& c : g_dbg) if (c == '\r' || c == '\n') c = ' ';
    printf("%s|%d|%g %g|%u|%s\n", g_queue.c_str(), (int)(otdRoom16CacheSet || otdRoom16OvrSet), (int16_t)otdRoom16CacheF88 / 256.0, (int16_t)otdRoom16OvrF88 / 256.0, (unsigned)otdRoom24MqttMs, g_dbg.c_str());
  }
  return 0;
}
"""

TOPICS = (("room_temp", 24), ("room_setpoint", 16))
REFUSED = ["unavailable", "unknown", "", " ", "nan", "NaN", "inf", "-inf", "1e99", "20,5", "20.5abc", "20.5 C", "abc", "-", ".", "None", "null", "true"]
ACCEPTED = [("20.5", 20.5), ("-3", -3), ("0", 0), ("0.0", 0), ("21", 21), ("+5", 5), (" 20.5", 20.5), ("20.5 ", 20.5), (r"20.5\n", 20.5), ("127", 127), ("-40", -40)]


class RoomText(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        mqtt, otd = text(MQTT), text(OTD)
        i = mqtt.index('if (strcasecmp_P(topicToken, PSTR("otgw32")) == 0) {')
        branch = mqtt[i:mqtt.index("\n          return;\n        }\n", i) + len("\n          return;\n        }\n")]
        number = cut(mqtt, "static bool mqttPayloadNumber(") if "static bool mqttPayloadNumber(" in mqtt else ""
        parts = (cut(otd, "static inline uint16_t floatToF88(float celsius)") + cut(otd, "void otdMqttSetRoomTemp(float tempC) {")
                 + cut(otd, "void otdMqttSetRoomSetpoint(float tempC) {"))
        cls.dir = tempfile.TemporaryDirectory(prefix="room3808_")
        cls.addClassCleanup(cls.dir.cleanup)
        cpp = Path(cls.dir.name) / "room.cpp"
        cpp.write_text(CPP.replace("@@OTD@@", parts).replace("@@NUMBER@@", number).replace("@@BRANCH@@", branch).replace("@@SHIM@@", cut(mqtt[mqtt.rindex("static void onMqttMessage("):], "static void onMqttMessage(")), encoding="utf-8")
        cls.exe = base.compile_cpp(cpp, Path(cls.dir.name) / "room.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def send(self, cmd, msg, held=False):
        """-> (what is queued for the boiler, a stored room setpoint changed, debug text)"""
        return self.send_all([(cmd, "m" if held else "-", msg)])[0][:3]

    def send_all(self, rows):
        """rows (command, state, message) go to one process -> [(queued, stored, debug, kept setpoint: cache and frame override, start of the 5 minutes of room_temp, 0 = none)]"""
        p = subprocess.run([str(self.exe)], input="".join("%s|%s|%s\n" % r for r in rows), capture_output=True, text=True, timeout=60)
        out = [ln.split("|", 4) for ln in p.stdout.splitlines()]
        self.assertEqual(len(out), len(rows), p.stdout + p.stderr)
        return [(q.strip(), stored == "1", dbg, kept, int(clock)) for q, stored, kept, clock, dbg in out]

    def test_text_queues_nothing_and_stores_nothing(self):
        for cmd, _ in TOPICS:
            for msg in REFUSED:
                with self.subTest(command=cmd, message=msg):
                    self.assertEqual(self.send(cmd, msg)[:2], ("", False))

    def test_a_number_is_queued_as_before(self):
        for cmd, msgid in TOPICS:
            for msg, want in ACCEPTED:
                with self.subTest(command=cmd, message=msg):
                    self.assertEqual(self.send(cmd, msg)[0], "%d:%g" % (msgid, want))

    def test_text_does_not_replace_the_setpoint_that_was_sent_before(self):
        for state in ("m", "-"):
            for msg in ("unavailable", "", "20,5", "nan"):
                with self.subTest(override_held=state == "m", message=msg):
                    first, second, third = self.send_all([("room_setpoint", state, "20.5"), ("room_setpoint", state + "+", msg), ("room_setpoint", state + "+", "19")])
                    self.assertEqual((first[1], first[3]), (True, "20.5 20.5"))
                    self.assertEqual((second[0], second[1], second[3]), ("", True, "20.5 20.5"))
                    self.assertEqual(third[3], "19 19")

    def test_out_of_range_is_still_dropped(self):
        for cmd, _ in TOPICS:
            for msg in ("-41", "128"):
                self.assertEqual(self.send(cmd, msg)[:2], ("", False))

    def test_a_retained_room_temperature_is_ignored_after_every_reconnect(self):
        """TASK-3771, Robert 2026-12-24: the broker hands it out again after every reconnect and does not say how old it is."""
        for q, _, dbg, _, clock in self.send_all([("room_temp", "-r", "5.9")] + [("room_temp", "-+r", "5.9")] * 3):
            self.assertEqual((q, clock), ("", 0), "nothing for the boiler, and no 5 minutes start, so a value of RT= keeps no limit")
            self.assertIn("room_temp ignored, the message is retained", dbg)

    def test_a_live_room_temperature_works_before_and_after_a_retained_one(self):
        rows = [("room_temp", "-", "20.5"), ("room_temp", "-+r", "5.9"), ("room_temp", "-+", "20.75"), ("room_temp", "-+r", "5.9"), ("room_temp", "-+", "21")]
        out = self.send_all(rows)
        self.assertEqual([r[0] for r in out], ["24:20.5", "", "24:20.75", "", "24:21"])
        self.assertEqual([r[4] for r in out], [1, 1, 2, 2, 3], "a retained copy does not start the 5 minutes of the live value again")

    def test_a_retained_room_setpoint_is_taken_as_before(self):
        self.assertEqual(self.send_all([("room_setpoint", "-r", "20.5")])[0][0], "16:20.5")

    def test_with_sat_on_a_room_setpoint_is_refused_like_bs(self):
        """TASK-3781, Robert 2026-12-26 10:19: MQTT otgw32/room_setpoint writes the same MsgID 16 as BS=, which SAT refuses."""
        for state in ("-", "m"):       # m: a TT= holds the slot in master mode, the value would be stored for later
            with self.subTest(override_held=state == "m"):
                out = self.send_all([("room_setpoint", state, "19"), ("room_setpoint", state + "+s", "20.5"), ("room_setpoint", state + "+", "21")])
                self.assertEqual((out[1][0], out[1][3]), ("", "19 19"), "nothing for the boiler, and the value from before SAT stays")
                self.assertIn("NOTED<BS=20.50>", out[1][2])
                self.assertIn("room_setpoint refused, SAT is enabled", out[1][2])
                self.assertEqual(out[2][3], "21 21", "with SAT off again it is taken")

    def test_with_sat_on_a_room_temperature_and_text_go_as_before(self):       # green on both
        out = self.send_all([("room_temp", "-s", "20.5"), ("room_setpoint", "-s", "unavailable")])
        self.assertEqual(out[0][0], "24:20.5")
        self.assertIn("room_setpoint ignored, not one number", out[1][2])
        self.assertNotIn("NOTED", out[0][2] + out[1][2])

    def test_the_debug_line_names_the_command(self):
        for cmd, _ in TOPICS:
            self.assertIn("%s ignored, not one number" % cmd, self.send(cmd, "unavailable")[2])
            self.assertNotIn("ignored", self.send(cmd, "20.5")[2])
        self.assertIn("unknown sub-command [other]", self.send("other", "abc")[2])


if __name__ == "__main__":
    unittest.main(verbosity=2)
