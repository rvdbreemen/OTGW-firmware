#!/usr/bin/env python3
"""TASK-3876: a line end behind a command from MQTT or from the body of a REST call does not make the command wrong.

"echo 34 | mosquitto_pub -s" sends "34\\n". The PIC ignores a line feed and takes a carriage return as the end of the command
(gateway.asm 6.8 SerialReceive :1457-1487). OT-Direct reads the text itself: since the check on the end of a number (beta.949)
UI=34 with a line feed was answered with SE, where atoi() had read 34.

HOST evidence, on the REAL code, cut out of the sources and compiled: the part of handleMQTTcallback() that makes and queues an
OTGW command, with its command table, and the body part of POST /api/v2/otgw/commands. STUBBED: the queue (it prints what it
gets), the PIC reset, and the JSON reader. What the command does with its number is in test_otd_command_numbers_3876.py.

Red on the old code: OTGW_MQTT_INO and OTGW_RESTAPI_INO point at older copies.
Run: python tests/test_otd_command_line_end_3876.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_otd_command_numbers_3876 import between, braced  # noqa: E402
from test_settings_decimal_comma_3733 import base, cut, text  # noqa: E402

FW = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware"
MQTT = Path(os.environ.get("OTGW_MQTT_INO", FW / "MQTTstuff.ino"))
RESTAPI = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))
HEADER = Path(os.environ.get("OTGW_FIRMWARE_H", FW / "OTGW-firmware.h"))

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <string>
#define PROGMEM
typedef const char* PGM_P;
#define PSTR(s) (s)
#define F(s) (s)
#define pgm_read_ptr(p) (*(p))
#define snprintf_P snprintf
#define strncpy_P strncpy
#define strcmp_P strcmp
#define strlen_P strlen
#ifdef _MSC_VER
#define strcasecmp_P _stricmp
#else
#include <strings.h>
#define strcasecmp_P strcasecmp
#endif
#define DebugTf(...) do {} while (0)
#define MQTTDebugf(...) do {} while (0)
#define MQTTDebugln(...) do {} while (0)
static size_t testStrlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy testStrlcpy
static uint32_t millis() { return 60000; }
static std::string shown(const char* s) { std::string o; for (; *s; s++) o += *s == '\n' ? std::string("<LF>") : *s == '\r' ? std::string("<CR>") : std::string(1, *s); return o; }
static void resetOTGW() { printf("reset\n"); }
enum class CmdQueueResult { Queued, Dropped };
static CmdQueueResult addCommandToQueue(const char* c, size_t n, bool) { printf("queue=%s|%s\n", shown(c).c_str(), n == strlen(c) ? "ok" : "WRONG LENGTH"); return CmdQueueResult::Queued; }
static const char* g_body = "";
static const char* bodyCompat() { return g_body; }
static bool extractJsonField(const char* b, const char*, char* out, size_t n) { if (*b != '{') return false; strlcpy(out, b + 1, n); return true; }   // "{XX=1" stands for the field of a JSON body
static void handleCommandSubmit(const char* c) { printf("rest=%s\n", shown(c).c_str()); }
"""

MAIN = r"""
static void mqtt(const char* topicToken, const char* msgPayload) {
  char otgwcmd[51] = {0};
@@MQTT@@
}
static void rest() {
@@REST@@
}
int main(int argc, char** argv) {
  std::string text;
  for (const char* p = argv[3]; *p; p++) text += *p == '^' ? '\n' : *p == '~' ? '\r' : *p;   // an argument cannot hold a line end on every system
  if (!strcmp(argv[1], "mqtt")) mqtt(argv[2], text.c_str());
  else { g_body = text.c_str(); rest(); }
  return argc == 4 ? 0 : 1;
}
"""


def program():
    mqtt, rest, header = text(MQTT), text(RESTAPI), text(HEADER)
    names = "\n".join(re.findall(r'^const char s_\w+\[\] PROGMEM = "[^"\n]*";', mqtt, re.M))
    table = between(mqtt, "struct MQTT_set_cmd_t", "static int findMQTTSetCommandIndex(") + cut(mqtt, "static int findMQTTSetCommandIndex(")
    a = mqtt.index("        const int cmdIndex = findMQTTSetCommandIndex(topicToken);")
    branch = mqtt[a:mqtt.index("        if (cmdIndex >= 0) {", a)] + braced(mqtt[a:], r"^        if \(cmdIndex >= 0\) \{")
    body = between(rest, "    const char* body = bodyCompat();\n    char cmdBuf[64]", '  } else if (strcmp_P(words[4], PSTR("command")) == 0) {')
    drop = cut(header, "inline void otgwCommandDropLineEnd(") if "inline void otgwCommandDropLineEnd(" in header else ""
    return "\n".join((PRE, names, drop, table, MAIN.replace("@@MQTT@@", branch).replace("@@REST@@", body)))


class LineEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.dir.cleanup)
        cpp = Path(cls.dir.name) / "lineend.cpp"
        cpp.write_text(program(), encoding="utf-8")
        cls.exe = base.compile_cpp(cpp, Path(cls.dir.name) / "lineend.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the code does not compile")

    def go(self, *args):
        p = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=60)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout.splitlines()

    def test_mqtt_named_command(self):
        for end in ("^", "~", "~^", "^^"):
            with self.subTest(end):
                self.assertEqual(self.go("mqtt", "unknownid", "34" + end), ["queue=UI=34|ok"])
        self.assertEqual(self.go("mqtt", "setpoint", "20.5^"), ["queue=TT=20.5|ok"])

    def test_mqtt_raw_command(self):
        for end in ("^", "~", "~^"):
            with self.subTest(end):
                self.assertEqual(self.go("mqtt", "command", "TP=11:12=80" + end), ["queue=TP=11:12=80|ok"])

    def test_rest_body(self):
        for body in ("UI=34^", "UI=34~^", "{UI=34^"):
            with self.subTest(body):
                self.assertEqual(self.go("rest", "-", body), ["rest=UI=34"])

    def test_the_rest_of_the_text_stays_as_it_is(self):
        self.assertEqual(self.go("mqtt", "unknownid", "34"), ["queue=UI=34|ok"])
        self.assertEqual(self.go("mqtt", "unknownid", "34 "), ["queue=UI=34 |ok"])
        self.assertEqual(self.go("mqtt", "unknownid", "3^4"), ["queue=UI=3<LF>4|ok"])
        self.assertEqual(self.go("mqtt", "unknownid", "^"), ["queue=UI=|ok"])
        self.assertEqual(self.go("rest", "-", "^"), ["rest="])

    def test_the_reset_still_wants_exactly_1(self):
        self.assertEqual(self.go("mqtt", "resetgateway", "1"), ["reset"])
        self.assertEqual(self.go("mqtt", "resetgateway", "1^"), [])


if __name__ == "__main__":
    unittest.main()
