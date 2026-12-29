#!/usr/bin/env python3
"""TASK-3938 (2.x, GH #753): a valid PS=1 summary keeps the OpenTherm liveness flags true.

The real processPSSummary() and evaluateOTBusLiveness() are cut from OTGW-Core.ino and compiled with a host compiler.
The PIC, MQTT, decoder and clock are stubs. Expected: a valid 25-field summary sets boiler, thermostat and online true;
the 30 s window still clears them on silence; an invalid comma line does nothing; the raw-frame path is unchanged.
OTGW_SRC_DIR points at another copy of src/OTGW-firmware (old-vs-fix).
Run: python tests/test_ps_summary_liveness_3938.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_pic_settings_cycle_drip import braced  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))

PRE = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <cstdlib>
typedef long long sim_time;
#define time_t sim_time
static sim_time g_now = 1000;
static sim_time simTime(void*) { return g_now; }
#define time(x) simTime(x)
#define PSTR(s) s
#define PROGMEM
#define pgm_read_byte(p) (*(const uint8_t*)(p))
#define PROGMEM_readAnything(p, d) ((void)0)
#define OTDebugTf(...) ((void)0)
static const uint8_t OT_MSGID_MAX = 126;
enum class OTBusLivenessTrigger : uint8_t { Frame, FirstFrame, Tick };
struct { int type = 0; const char *label = "field"; } OTlookupitem;
static int OTmap[128];
struct { struct { bool bOnline = false, bBoilerState = false, bThermostatState = false;
                  sim_time tBoilerLastSeen = 0, tThermostatLastSeen = 0; } otBus; } state;
static bool isFlashing() { return false; }
static void publishBoilerConnectedState() {}
static void publishThermostatConnectedState() {}
static void publishOTGWConnectedState() {}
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
static void enterPSMode(const char *, const char *, bool) {}
"""

MAIN = r"""
static const char *VALID = "0,20.0,0,0,0,0,0,0,20.0,50.0,0.0,10.0,35.0,0,0,0,0,0,0,0,0,0,0,0,0";
static void show(const char *tag) {
  printf("%s=%d%d%d\n", tag, state.otBus.bBoilerState ? 1 : 0,
         state.otBus.bThermostatState ? 1 : 0, state.otBus.bOnline ? 1 : 0);
}
int main(int argc, char **argv) {
  const char *mode = argc > 1 ? argv[1] : "valid";
  if (!strcmp(mode, "invalid")) { processPSSummary("1,2,3", 5); show("flags"); return 0; }
  if (!strcmp(mode, "clear30")) {
    g_now = 1000; processPSSummary(VALID, (int)strlen(VALID)); show("after");
    g_now = 1030; evaluateOTBusLiveness(OTBusLivenessTrigger::Tick); show("cleared");
    return 0;
  }
  if (!strcmp(mode, "raw")) {
    g_now = 1000; state.otBus.tBoilerLastSeen = 1000; state.otBus.tThermostatLastSeen = 1000;
    evaluateOTBusLiveness(OTBusLivenessTrigger::Frame); show("frame");
    g_now = 1030; evaluateOTBusLiveness(OTBusLivenessTrigger::Tick); show("cleared");
    return 0;
  }
  g_now = 1000; processPSSummary(VALID, (int)strlen(VALID)); show("flags");
  return 0;
}
"""


def source():
    core = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
    a = core.index("static const uint8_t PSSUMMARY_MSGIDS_OLD[25] PROGMEM = {")
    b = core.index("};", core.index("static const uint8_t PSSUMMARY_MSGIDS_NEW[34] PROGMEM = {")) + 3
    return (PRE + core[a:b]
            + braced(core, r"void evaluateOTBusLiveness\(OTBusLivenessTrigger trigger\)\s*\{")
            + braced(core, r"void processPSSummary\(const char \*buf, int len\)\s*\{")
            + MAIN)


class PSSummaryLiveness(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(source(), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("t.exe" if os.name == "nt" else "t"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, *args):
        r = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=20, check=True)
        return r.stdout.strip().splitlines()

    def test_a_valid_ps_summary_keeps_all_three_connected(self):
        self.assertEqual(self.run_case("valid"), ["flags=111"])

    def test_silence_for_the_30_s_window_still_clears_the_flags(self):
        self.assertEqual(self.run_case("clear30"), ["after=111", "cleared=000"])

    def test_an_invalid_comma_line_does_not_mark_the_bus_alive(self):
        self.assertEqual(self.run_case("invalid"), ["flags=000"])

    def test_the_raw_frame_path_is_unchanged(self):
        self.assertEqual(self.run_case("raw"), ["frame=111", "cleared=000"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
