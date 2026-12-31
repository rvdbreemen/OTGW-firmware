"""Issue #737: execute the counter and override filter, and pin the firmware hooks."""
from pathlib import Path
import json
import os
import re
import subprocess
import tempfile
import unittest

from test_sat_pwm_override import compile_cpp
from test_ot_override_refused_3033 import MAIN, extract, instrument

SRC = Path(__file__).resolve().parents[1] / "src" / "OTGW-firmware"
CORE = (SRC / "OTGW-Core.ino").read_text()
DIRECT = Path(os.environ.get("OTGW_OTD_INO", SRC / "OTDirect.ino")).read_text()   # another copy for old-vs-fix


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
void reportCommandDropped(const char*) {}   // TASK-3904: the ring reports what became of a queued command; tested in test_otd_loop_task_commands.py
void clearCommandDropped() {}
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

    def test_pic_thermostat_ends_the_override(self):
        # The two real blocks of OTGW-Core.ino, fed with the frames and the line that a PIC reports.
        def cut(first, last):
            start = CORE.index(first)
            return CORE[start:CORE.index(last, start) + len(last)]
        frame = cut("  if (!OTdata.skipthis && !OTdata.bReplayed && !isOTDirectEnabled()) {", "\n  }\n")
        line = cut("    if (!replayed && !isOTDirectEnabled() && strcmp_P(buf, picTok_TDis)", "\n")
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "picend.cpp"
            header = os.environ.get("OTGW_CONTROL_H", f"{SRC}/controlRevision.h")   # another copy for the mutants
            cpp.write_text(f'#include "{header}"\n' + r"""
#include <cassert>
#include <cstring>
#define strcmp_P strcmp
enum { OTGW_BOILER, OTGW_THERMOSTAT, OTGW_REQUEST_BOILER, OTGW_ANSWER_THERMOSTAT };
enum { OT_READ_DATA = 0, OT_WRITE_DATA = 1, OT_READ_ACK = 4 };
enum { OT_TrSet = 16 };
static const char picTok_TDis[] = "Thermostat disconnected";
static bool direct;
static bool isOTDirectEnabled() { return direct; }
struct { int id, rsptype, type; bool skipthis, bReplayed; uint16_t v; uint16_t u16() { return v; } } OTdata;
static void frame(int from, int type, int id, float c, bool replayed = false) {
  OTdata = {id, from, type, false, replayed, (uint16_t)(c * 256)};
""" + frame + r"""
}
static void line(const char* buf, bool replayed = false) {
""" + line + r"""
}
static void answer9(float c) { frame(OTGW_ANSWER_THERMOSTAT, OT_READ_ACK, 9, c); }
static void dial(float c) { frame(OTGW_THERMOSTAT, OT_WRITE_DATA, 16, c); }
int main() {
  uint32_t n = 0;
  for (int i = 0; i < 9; i++) dial(20 + i % 2);
  assert(controlRevision() == n);                          // no override: turning the dial ends nothing
  answer9(18); dial(18.1f); answer9(18); dial(17.9f);      // taken over, within 0.125 C
  assert(controlRevision() == n);
  frame(OTGW_REQUEST_BOILER, OT_WRITE_DATA, 16, 25);       // a BS= to the boiler is not the thermostat
  frame(OTGW_THERMOSTAT, OT_WRITE_DATA, 16, 25, true);     // a replayed line
  assert(controlRevision() == n);
  dial(21);                                                // somebody turns the thermostat
  if (controlRevision() != ++n) return 21;
  dial(22); answer9(0); answer9(0);                        // the PIC answers 0 again, as in a field capture
  assert(controlRevision() == n);                          // counted once
  answer9(18); dial(21); dial(21); dial(21);               // not taken over yet: the PIC gives up at the fourth
  assert(controlRevision() == n);
  dial(21);
  if (controlRevision() != ++n) return 22;
  answer9(18); dial(18); answer9(0);                       // ended, but the frame with the other setpoint was missed
  if (controlRevision() != ++n) return 24;
  answer9(0); dial(21);
  assert(controlRevision() == n);
  answer9(18); dial(18); answer9(19); dial(18);            // a new value: the old setpoint does not end it at once
  assert(controlRevision() == n);
  dial(19);
  line("Thermostat connected"); line("Thermostat disconnected", true);
  assert(controlRevision() == n);
  line("Thermostat disconnected");
  if (controlRevision() != ++n) return 23;
  dial(21);
  assert(controlRevision() == n);
  answer9(18); dial(18);
  controlPicRestart(); n++;
  dial(21);
  assert(controlRevision() == n);                          // the restart cleared it and counted
  direct = true;
  answer9(18); dial(18); dial(21); line("Thermostat disconnected");
  assert(controlRevision() == n);                          // OT-Direct counts this itself
}
""")
            exe = compile_cpp(cpp, Path(tmp) / "picend")
            if not exe:
                self.skipTest("no C++ compiler")
            rc = subprocess.run([str(exe)]).returncode
        self.assertEqual(rc, 0, {21: "not counted: other setpoint", 22: "not counted: never taken over",
                                 23: "not counted: thermostat gone", 24: "not counted: the PIC answers 0 again"}.get(rc, "see the assert"))

    def test_direct_thermostat_ends_the_override(self):
        # The real release rule, the real loss of the thermostat and the real clear, cut from OTDirect.ino.
        def cut(head):
            start = DIRECT.index(head)
            return DIRECT[start:DIRECT.index("\n}\n", start) + 3]
        body = "\n".join(cut(h) for h in ("static void clearRemoteOverride() {",
                                          "static void onThermostatMsgID16(uint8_t msgType, uint16_t f88) {",
                                          "static void checkThermostatTimeout() {"))
        head = (SRC / "OTDirecttypes.h").read_text()
        limits = "\n".join(re.findall(r"^static constexpr \w+ +OT_OVERRIDE_(?:HONOR|RELEASE)_.*$", DIRECT, re.M)) + "\n"
        types = limits + "".join(head[head.index(h):head.index("};", head.index(h)) + 3]
                        for h in ("enum OTDirectMode :", "enum OTRemoteOverrideMode :", "struct OTRemoteOverrideState {"))
        cpp_text = f'#include "{SRC}/controlRevision.h"\n#include <stdio.h>\n' + r"""
#include <cassert>
#include <cstring>
#define F(x) x
#define PSTR(x) x
#define PGM_P const char*
#define OTDDebugTln(...) ((void)0)
#define OTDDebugTf(...) ((void)0)
#define strlcpy_P(d, s, n) snprintf(d, n, "%s", s)
static uint32_t g_now = 1000;
static uint32_t millis() { return g_now; }
""" + types + r"""
static OTRemoteOverrideState otRemoteOverride = {};
static bool otRemoteOverrideClearPending, otRemoteOvrWritten, otThermostatSeen = true;
static OTDirectMode otCurrentMode = OTD_MODE_GATEWAY;
static uint32_t otLastThermostatMs = 1000;
struct { struct { bool bThermostatConnected; OTRemoteOverrideMode eOverrideMode; uint16_t iOverrideF88; } otd; } state;
static void otdReleaseRemoteWrites() {}
static void otdForgetThermostatWrites() {}
static void otDirectBridgeWriteLine(const char*, size_t) {}
static void processOT(const char*, int) {}
static void sendWebSocketJSON(const char*) {}
""" + body + r"""
static void overrideOn(uint16_t f88) {      // a TT= that the thermostat has read and taken over
  otRemoteOverride = {};
  otRemoteOverride.mode = OT_OVERRIDE_TEMPORARY;
  otRemoteOverride.f88Value = f88;
  otRemoteOverride.bMsgId9Answered = true;
  onThermostatMsgID16(1, f88);
  assert(otRemoteOverride.bAccepted);
}
int main() {
  overrideOn(18 * 256);
  for (int i = 0; i < 5; i++) onThermostatMsgID16(1, 18 * 256);
  assert(controlRevision() == 0);                       // the same setpoint again: nothing changed
  onThermostatMsgID16(1, 21 * 256);                     // somebody turns the thermostat
  assert(otRemoteOverride.mode == OT_OVERRIDE_NONE);
  if (controlRevision() != 1) return 11;
  onThermostatMsgID16(1, 22 * 256);                     // turned again, no override left to end
  assert(controlRevision() == 1);

  overrideOn(18 * 256);
  state.otd.bThermostatConnected = true;
  g_now = otLastThermostatMs + 2000;
  checkThermostatTimeout();
  assert(controlRevision() == 1);                       // still there
  g_now = otLastThermostatMs + 4000;
  checkThermostatTimeout();                             // the thermostat is gone and takes the override with it
  assert(otRemoteOverride.mode == OT_OVERRIDE_NONE);
  if (controlRevision() != 2) return 12;
  checkThermostatTimeout();
  assert(controlRevision() == 2);                       // counted once

  otLastThermostatMs = g_now;
  checkThermostatTimeout();
  g_now += 4000;
  checkThermostatTimeout();                             // gone again, without an override
  assert(controlRevision() == 2);
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "release.cpp"
            cpp.write_text(cpp_text)
            exe = compile_cpp(cpp, Path(tmp) / "release")
            if not exe:
                self.skipTest("no C++ compiler")
            rc = subprocess.run([str(exe)]).returncode
        self.assertEqual(rc, 0, {11: "not counted: the thermostat ended the override with another setpoint",
                                 12: "not counted: the thermostat is gone"}.get(rc, "see the assert"))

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
