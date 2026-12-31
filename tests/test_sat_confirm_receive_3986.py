#!/usr/bin/env python3
"""TASK-3986 / ADR-439 step 3: the confirmation of an outside controller comes in over REST and MQTT.

HOST evidence, real code: SATconfirm.h, satConfirmReceived() (SATcontrol.ino), the head and the "confirm" branch of handleSAT()
(restAPI.ino), and the command table, its dispatcher and _satConfirmCmd() (MQTTstuff.ino) are cut out and compiled.
STUB: the password check, the web server, the log and the other MQTT handlers. NOT run here: a real broker and its retained mark.
Run: python tests/test_sat_confirm_receive_3986.py
"""
import re
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_mqtt_contract_1485 import COMMON, body, build, read, run, segment  # noqa: E402

PROGRAM = COMMON + r"""
@@HEADER@@
#define strcmp_P strcmp
#define DebugTf(...) ((void)0)
#define DebugTln(x) g_out.push_back("log")
#define satNarrate_P(x) g_out.push_back("satlog")
typedef const char __FlashStringHelper;
enum HTTPMethod { HTTP_GET, HTTP_POST, HTTP_PUT, HTTP_DELETE };
#define API_WORD_LEN 32
static struct { struct { bool bEnabled = false; uint8_t iConfirmTimeoutMin = 0, iStopReason = 0; } sat; } settings;
static struct { struct { bool bFallbackActive = false; } sat; } state;
static unsigned long g_ms = 1000;
static unsigned long millis() { return g_ms; }
static bool g_auth = true;
static bool checkHttpAuth() { if (!g_auth) g_out.push_back("401"); return g_auth; }
static void sendApiError(int code, const char* why) { g_out.push_back(std::to_string(code)); g_out.push_back(strstr(why, "missing") ? "missing" : "off"); }
static void sendApiMethodNotAllowed(const char* allow) { g_out.push_back("405"); g_out.push_back(allow); }
static void webSend(int code, const char*, const char* text) { g_out.push_back(std::to_string(code)); g_out.push_back(text); }
@@SAT@@
@@MQTT@@
@@REST@@
  else g_out.push_back("404");
}
// each argument: name=value sets something, "rest:<method>" and "mqtt:<payload>" send a confirmation, "show" prints the time that was noted
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    const std::string a(argv[i]); const size_t eq = a.find('='); const int v = eq == std::string::npos ? 0 : atoi(a.c_str() + eq + 1);
    const std::string k = a.substr(0, eq);
    if (k == "sat") settings.sat.bEnabled = v; else if (k == "timeout") settings.sat.iConfirmTimeoutMin = (uint8_t)v;
    else if (k == "reason") settings.sat.iStopReason = (uint8_t)v; else if (k == "takeover") state.sat.bFallbackActive = v;
    else if (k == "auth") g_auth = v; else if (k == "ms") g_ms = (unsigned long)v; else if (k == "retained") _mqttMsgRetained = v;
    else if (a.rfind("rest:", 0) == 0) {
      char w[8][API_WORD_LEN] = {"", "api", "v2", "sat", "confirm"};
      handleSAT(w, 5, a == "rest:POST" ? HTTP_POST : a == "rest:PUT" ? HTTP_PUT : HTTP_GET, "");
    }
    else if (a.rfind("mqtt:", 0) == 0) { if (!dispatchSatMqttCmd("confirm", a.c_str() + 5)) g_out.push_back("miss"); }
    else if (a == "show") g_out.push_back("t=" + std::to_string(_sat_confirm.confirmedMs));
  }
  for (auto& s : g_out) printf("%s\n", s.c_str());
  return 0;
}
"""


def program():
    rest, mq, sat = read("restAPI.ino"), read("MQTTstuff.ino"), read("SATcontrol.ino")
    head = segment(rest, "static void handleSAT(const char words[][API_WORD_LEN], uint8_t wc, HTTPMethod method, const char* originalURI)\n{", "  if (wc <= 4) {")
    i = rest.index('  else if (strcasecmp_P(sub, PSTR("confirm")) == 0) {')
    branch = rest[i:rest.index("\n  }\n", i) + 5]
    table = segment(mq, "static const SatMqttCmdEntry kSatMqttCmds[] PROGMEM = {", "// Returns true when the sub-command")
    names = set(re.findall(r"\{\s*\"[^\"]+\",\s*nullptr,\s*(\w+)\s*\}", table)) - {"_satConfirmCmd"}
    mqtt = (re.search(r"^static bool _mqttMsgRetained = false;.*\n", mq, re.M).group(0)
            + "static void updateSetting(const char*, const char*) {}\n"
            + segment(mq, "typedef void (*SatMqttHandler)(const char*);", "// Dispatch table.")
            + "".join("static void %s(const char*) {}\n" % n for n in sorted(names))
            + body(mq, "static void _satConfirmCmd(const char* v)") + "\n" + table
            + body(mq, "static bool dispatchSatMqttCmd(const char* cmd, const char* payload)"))
    code = PROGRAM.replace("@@HEADER@@", read("SATconfirm.h").replace("#pragma once", ""))
    code = code.replace("@@SAT@@", "static SatConfirmTimes _sat_confirm;\n" + body(sat, "bool satConfirmReceived()"))
    return code.replace("@@MQTT@@", mqtt).replace("@@REST@@", head + "  const char* sub = words[4];\n  if (false) {}\n" + branch)


class Receive(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.exe = build(cls.tmp.name, "confirm", program())

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def go(self, *steps):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        return run(self.exe, *steps)

    def test_rest_notes_the_time_and_says_ok(self):
        self.assertEqual(self.go("sat=1", "timeout=2", "ms=5000", "rest:POST", "show"), ["200", '{"status":"ok","confirm_state":"ok"}', "t=5000"])

    def test_rest_says_that_the_timeout_is_off(self):
        """The controller must not think that it is guarded."""
        self.assertEqual(self.go("sat=1", "timeout=0", "rest:POST"), ["200", '{"status":"ok","confirm_state":"off"}'])

    def test_rest_is_refused_while_sat_is_off(self):
        self.assertEqual(self.go("sat=0", "timeout=2", "rest:POST", "show"), ["409", "off", "t=0"])
        self.assertEqual(self.go("sat=0", "timeout=2", "reason=1", "rest:POST", "show"), ["409", "missing", "t=0"])

    def test_rest_is_refused_during_the_takeover(self):
        """SATmqttfallback switched SAT on while SATenabled is off: there is no period to start again."""
        self.assertEqual(self.go("sat=0", "takeover=1", "timeout=2", "rest:POST", "show"), ["409", "off", "t=0"])

    def test_rest_needs_the_password_and_post(self):
        self.assertEqual(self.go("sat=1", "timeout=2", "auth=0", "rest:POST", "show"), ["401", "t=0"])
        self.assertEqual(self.go("sat=1", "timeout=2", "rest:GET", "rest:PUT", "show"), ["405", "POST", "405", "POST", "t=0"])

    def test_mqtt_notes_the_time(self):
        self.assertEqual(self.go("sat=1", "timeout=2", "ms=7000", "mqtt:1", "show"), ["t=7000"])

    def test_a_retained_message_is_refused_and_logged(self):
        """It comes back at each reconnect, also when the controller is dead."""
        self.assertEqual(self.go("sat=1", "timeout=2", "retained=1", "mqtt:1", "show"), ["satlog", "t=0"])

    def test_a_fresh_message_counts_after_a_retained_one(self):
        self.assertEqual(self.go("sat=1", "timeout=2", "retained=1", "mqtt:1", "retained=0", "ms=9000", "mqtt:1", "show"), ["satlog", "t=9000"])

    def test_mqtt_takes_the_payload_1_only(self):
        for payload in ("", "0", "true", "11", "1 "):
            self.assertEqual(self.go("sat=1", "timeout=2", "mqtt:" + payload, "show"), ["log", "t=0"], payload)

    def test_mqtt_is_ignored_while_sat_is_off(self):
        self.assertEqual(self.go("sat=0", "timeout=2", "mqtt:1", "show"), ["log", "t=0"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
