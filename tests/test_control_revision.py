"""Issue #737: execute the counter and override filter, and pin the firmware hooks."""
from pathlib import Path
import json
import re
import subprocess
import tempfile
import unittest

from test_sat_pwm_override import compile_cpp
from test_ot_override_refused_3033 import MAIN, extract, instrument

SRC = Path(__file__).resolve().parents[1] / "src" / "OTGW-firmware"
CORE = (SRC / "OTGW-Core.ino").read_text()
DIRECT = (SRC / "OTDirect.ino").read_text()


class ControlRevision(unittest.TestCase):
    def test_commands_restart_wrap(self):
        header = SRC / "controlRevision.h"
        self.assertTrue(header.is_file())
        body = instrument(extract(CORE))
        harness = MAIN.replace("@BODY@", body).replace("int main(", "int unused_main(")
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "revision.cpp"
            cpp.write_text(f'#include "{header}"\n' + harness + r"""
#include <cassert>
#include <atomic>
#include <type_traits>
static_assert(std::is_same<decltype(controlRevisionValue), std::atomic<uint32_t>>::value,
              "Use a portable atomic revision counter");
int main() {
  assert(controlRevision() == 0);
  otOverrideOnThermostatSetpoint(18);
  otOverrideNoteCommand("TT=18", 5);
  otOverrideNoteCommand("TT=18", 5);
  otOverrideNoteCommand("TC=0", 4);
  otOverrideNoteCommand("TT=0", 4);
  otOverrideNoteCommand("PR=M", 4);
  assert(controlRevision() == 4);
  otOverrideOnThermostatSetpoint(19);
  assert(controlRevision() == 4);
  controlPicMode(false);
  controlPicMode(false);
  assert(controlRevision() == 4);
  controlPicMode(true);
  controlPicMode(true);
  assert(controlRevision() == 5);
  controlPicRestart();
  controlPicMode(false);
  assert(controlRevision() == 6);
  controlRevisionValue = UINT32_MAX;
  controlBump();
  assert(controlRevision() == 0);
  return 0;
}
""")
            exe = compile_cpp(cpp, Path(tmp) / "revision")
            if not exe:
                self.skipTest("no C++ compiler")
            subprocess.run([str(exe)], check=True)

    def test_direct_acceptance_and_retry(self):
        send = CORE.split("bool sendPICSerial(const char* buf, int len)\n{")[1].split("#else")[0]
        ring = DIRECT.split("// --- otdCmdTextRing begin")[1].split("// --- otdCmdTextRing end")[0]
        self.assertEqual(CORE.count("controlCommand("), 3)
        self.assertNotIn("controlCommand(", DIRECT)
        branch = send.split("#if HAS_DIRECT_OT")[1]
        cpp_text = f'#include "{SRC}/controlRevision.h"\n' + r"""
#include <cassert>
#include <cstring>
#define PIC_CMD_MAX_LEN 32
#define portMUX_TYPE int
#define portMUX_INITIALIZER_UNLOCKED 0
#define portENTER_CRITICAL(x) ((void)0)
#define portEXIT_CRITICAL(x) ((void)0)
#define OTDebugTf(...) ((void)0)
struct { struct { unsigned iCmdRingDropped; } otd; } state;
bool otMasterRequestActive, otdBridgeLine, accepted;
bool platformOnLoopTask() { return true; }
bool handleOTDirectCommand(const char*, int, bool = false) { return accepted; }
void otOverrideNoteCommand(const char* cmd, int len) { controlCommand(cmd, len); }
""" + ring + """
void send(const char* buf, int len) {
""" + branch + """
}
int main() {
  otdBridgeLine = true;
  send("TT=18", 5);                   // refused
  assert(controlRevision() == 0);
  accepted = true;
  send("TT=18", 5);
  assert(controlRevision() == 1);
  otdBridgeLine = false;
  send("TT=18", 5);                   // internal retry
  assert(controlRevision() == 1);
  otMasterRequestActive = true;
  otdCmdTextPush("PR=M", 4, false);
  otdBridgeLine = true;
  send("TC=0", 4);
  assert(controlRevision() == 1);     // still waiting
  otMasterRequestActive = false;
  otdCmdTextDrain();
  assert(controlRevision() == 2);
  accepted = false;
  otdCmdTextPush("TC=0", 4, false);
  otdCmdTextDrain();
  assert(controlRevision() == 2);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "direct.cpp"
            cpp.write_text(cpp_text)
            exe = compile_cpp(cpp, Path(tmp) / "direct")
            if not exe:
                self.skipTest("no C++ compiler")
            subprocess.run([str(exe)], check=True)

    def test_pic_banner_and_mode(self):
        # Exercise the actual dispatch guards, keeping unrelated SAT/MQTT calls out.
        banner = CORE.split('} else if (strstr(buf, OTGW_BANNER)!=NULL){', 1)[1].split('//found a banner', 1)[0]
        mode = CORE.split("if (reg == 'M') {", 1)[1].split("if (isGateway != prevGatewayMode", 1)[0]
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "pic.cpp"
            cpp.write_text(f'#include "{SRC}/controlRevision.h"\n' + r"""
#include <cassert>
#define OTDebugTf(...) ((void)0)
static bool direct;
bool isOTDirectEnabled() { return direct; }
bool isPICEnabled() { return !direct; }
void bannerReceived(bool replayed) {
""" + banner + """
}
struct { struct { bool bGatewayMode, bGatewayModeKnown; } otBus; } state;
void checkMode(bool gateway) {
  assert(state.otBus.bGatewayModeKnown);
  assert(state.otBus.bGatewayMode == gateway);
  controlPicMode(gateway);
}
#define controlPicMode checkMode
void modeReceived(const char* value, bool replayed) {
  state.otBus.bGatewayModeKnown = false;
""" + mode + """
}
int main() {
  modeReceived("G", false);
  bannerReceived(true);
  modeReceived("M", true);
  modeReceived("G", false);
  assert(controlRevision() == 0);
  modeReceived("M", false);
  assert(controlRevision() == 1);
  bannerReceived(false);
  modeReceived("G", false);  // first report after a real restart
  assert(controlRevision() == 2);
  direct = true;
  modeReceived("M", false);
  bannerReceived(false);
  assert(controlRevision() == 2);
}
""")
            exe = compile_cpp(cpp, Path(tmp) / "pic.exe")
            if not exe:
                self.skipTest("no C++ compiler")
            subprocess.run([str(exe)], check=True)

    def test_rest_read_only(self):
        main = (SRC / "OTGW-firmware.ino").read_text()
        self.assertEqual(main.count("controlBootId = platformHardwareRandom();"), 1)
        route = (SRC / "restAPI.ino").read_text().split("GET /api/v2/otgw/overrides", 1)[1]
        body = route[route.index("JsonEmit je"):route.index("// close root")]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            for name in ("Arduino.h", "platform.h"):
                (work / name).write_bytes((Path(__file__).parent / "stubs" / name).read_bytes())
            emit = (SRC / "jsonEmit.h").read_text()
            (work / "jsonEmit.h").write_text(re.sub(r'#include\s*<(Arduino|platform)\.h>', r'#include "\1.h"', emit))
            cpp = work / "rest.cpp"
            cpp.write_text(f'#include "{SRC}/controlRevision.h"\n' + r"""
#include "jsonEmit.h"
struct Output : Print {
  size_t write(uint8_t b) override { putchar(b); return 1; }
};
constexpr int OVERRIDE_STORE_MAX = 1, OT_MSGID_MAX = 0, OT_OVERRIDE_ANSWER = 1;
constexpr uint32_t OVERRIDE_ACTIVE_TIMEOUT = 10000;
struct OTlookup_t { const char *label, *friendlyname; } OTmap[] = {{"Status", "Status flags"}};
#define PROGMEM_readAnything(ptr, dest) dest = *(ptr)
struct Entry { uint32_t lastSeen; uint8_t id, kind; float value; };
Entry otOverrideStore[] = {{0, 0, OT_OVERRIDE_ANSWER, 18.5f}};
uint32_t millis() { return 4000; }
void readOverrides(Print* strm) {
""" + body + r"""
  putchar('\n');
}
int main() {
  Output out;
  controlBootId = 0xabc;
  readOverrides(&out);
  otOverrideStore[0].lastSeen = 1000;
  controlRevisionValue = UINT32_MAX;
  readOverrides(&out);
  readOverrides(&out);
}
""")
            exe = compile_cpp(cpp, work / "rest.exe")
            if not exe:
                self.skipTest("no C++ compiler")
            lines = subprocess.check_output([str(exe)], text=True).splitlines()
        empty, active, repeated = map(json.loads, lines)
        self.assertEqual(empty, {"boot_id": "00000abc", "control_revision": 0, "overrides": []})
        self.assertEqual(active, {"boot_id": "00000abc", "control_revision": 4294967295,
                                  "overrides": [{"id": 0, "label": "Status", "friendly": "Status flags",
                                                 "kind": "answer", "value": 18.5, "age_s": 3}]})
        self.assertEqual(active, repeated)


if __name__ == "__main__":
    unittest.main()
