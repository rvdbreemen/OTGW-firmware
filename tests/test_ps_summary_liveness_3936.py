#!/usr/bin/env python3
"""TASK-3936 (1.x, GH #753): a valid PS=1 summary keeps the three OT-bus connected flags true.

In PS=1 summary mode the PIC sends comma-separated summary lines, not raw T/B frames, so processPSSummary() is the
only traffic path. The real processPSSummary() and evaluateOTBusLiveness() are cut from OTGW-Core.ino and compiled
with a host compiler; the PIC, MQTT and OT value decoder are stubs. A valid 25-field summary must set boiler,
thermostat and online true; an invalid comma line must leave them false.

OTGW_CORE_INO points at another copy of OTGW-Core.ino (old-vs-fix).
Run: python tests/test_ps_summary_liveness_3936.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
CORE = Path(os.environ.get("OTGW_CORE_INO", SRC / "OTGW-Core.ino"))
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
    c = CORE.read_text(encoding="utf-8").replace("\r\n", "\n")
    a = c.index("static const uint8_t PSSUMMARY_MSGIDS_OLD[25] PROGMEM = {")
    b = c.index("};", c.index("static const uint8_t PSSUMMARY_MSGIDS_NEW[34] PROGMEM = {")) + 3
    parts = [
        "#include \"%s\"\n" % (SRC / "otBusLiveness.h").as_posix(),
        c[a:b],
        fn(c, "void evaluateOTBusLiveness(bool firstMessage)"),
    ]
    helper = "static void notePSSummaryBusTraffic() {"
    if helper in c:
        parts.append(fn(c, helper))
    parts.append(fn(c, "void processPSSummary(const char *buf, int len)"))
    return "".join(parts)


PRE = r'''
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <ctime>
typedef const char* PGM_P;
#define PSTR(x) x
#define PROGMEM
#define F(x) x
#define CCONOFF(x) ((x) ? "on" : "off")
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#define PROGMEM_readAnything(p, d) ((void)0)
#define OTGWDebugTf(...) ((void)0)
static const uint8_t OT_MSGID_MAX = 126;
static int OTmap[128];
struct { int type = 0; const char *label = "field"; } OTlookupitem;
struct { struct { bool bBoilerState = false, bThermostatState = false, bOnline = false; } otgw; } state;
static time_t epochBoilerlastseen = 0;
static time_t epochThermostatlastseen = 0;
static bool bOTGWboilerpreviousstate = false;
static bool bOTGWthermostatpreviousstate = false;
static bool bOTGWpreviousstate = false;
static bool isFlashing() { return false; }
static void sendMQTTDataPic(const char *, const char *) {}
static void publishHvacMode(bool) {}
static void publishHvacAction(bool) {}
static uint32_t mqttSendSuccessCount = 0;
struct { bool pending = false; } mqttPendingSlot;
static void confirmMQTTPublishSlot() {}
struct OTPublishGate { explicit OTPublishGate(bool) {} };
static bool shouldPublishMQTTForPSField(uint8_t) { return false; }
static bool publishPSSummaryFieldValue(uint8_t, int, const char *, const char *) { return false; }
static void ensurePSSummaryDiscovery(uint8_t) {}
static void logPSSummaryField(const char *, const char *) {}
static void enterPSMode(PGM_P, PGM_P, bool) {}
'''

MAIN = r'''
static const char *VALID = "0,20.0,0,0,0,0,0,0,20.0,50.0,0.0,10.0,35.0,0,0,0,0,0,0,0,0,0,0,0,0";
int main(int argc, char **argv) {
  if (argc > 1 && strcmp(argv[1], "invalid") == 0) processPSSummary("1,2,3", 5);
  else processPSSummary(VALID, (int)strlen(VALID));
  evaluateOTBusLiveness(false);
  printf("boiler=%d thermostat=%d online=%d\n",
         state.otgw.bBoilerState ? 1 : 0,
         state.otgw.bThermostatState ? 1 : 0,
         state.otgw.bOnline ? 1 : 0);
  return 0;
}
'''


class PSSummaryLiveness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(PRE + code() + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, *args):
        r = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=20, check=True)
        return r.stdout.strip()

    def test_a_valid_ps_summary_keeps_all_three_connected(self):
        self.assertEqual(self.run_case(), "boiler=1 thermostat=1 online=1")

    def test_an_invalid_comma_line_does_not_mark_the_bus_alive(self):
        self.assertEqual(self.run_case("invalid"), "boiler=0 thermostat=0 online=0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
