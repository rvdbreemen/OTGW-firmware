#!/usr/bin/env python3
"""TASK-3023: POST /api/v2/sat/settings/<name> answers the value that is stored, not the text that was posted.

The setters limit a value (flow_offset 99 is stored as 10.0) or ignore it (room_source foo). The answer repeated the posted text, so a
client could not see that. It was also put into 96 bytes without escaping: a long or quoted text gave an answer that is not JSON.

HOST evidence, on the REAL code cut out of the sources and compiled with the real settings structs (sat_loop_build.real_types()):
  - the whole GET /api/v2/settings answer and the settings branch of handleSAT() (restAPI.ino), written with the real jsonEmit.h;
  - the real updateSetting() branch of every setting that this endpoint can set (settingStuff.ino);
  - the handlers and names of room source, preset, heating mode and control mode (SATcontrol.ino).
Only the dispatch around the updateSetting() branches is generated. NOT run here: the web server, settings.ini and the boiler commands.

Red on the old code: OTGW_RESTAPI_INO points at an older restAPI.ino.
Run: python tests/test_sat_settings_answer_3023.py
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sat_loop_build as loop  # noqa: E402  (real_types(), cl_compile(): g++, clang++ or MSVC)
from test_settings_decimal_comma_3733 import cut, mqtt_names, text  # noqa: E402

FW = HERE.parent / "src" / "OTGW-firmware"
RESTAPI = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))
GET_END = "} // sendDeviceSettings()\n"
SWITCH_ON = {"SATsimulation", "SATbleenable"}   # both have a guard of their own; the stubs below allow them

HEAD = r"""
#include <Arduino.h>
#include <platform.h>
#include <functional>
#include <map>
#include <memory>
#include <string>
#define FPSTR(p) (reinterpret_cast<const __FlashStringHelper*>(p))
class Print {
public:
  virtual ~Print() {}
  virtual size_t write(uint8_t b) = 0;
  size_t print(const char* s) { size_t n = 0; for (; s && *s; s++) n += write((uint8_t)*s); return n; }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(const __FlashStringHelper* s) { return print(reinterpret_cast<const char*>(s)); }
};
class String {
  std::string s;
public:
  String(const char* v = "") : s(v) {}
  const char* c_str() const { return s.c_str(); }
};
"""

STUBS = r"""
#include "jsonEmit.h"
#define CSTR(x) (x)
#define EVALBOOLEAN(x) (strcasecmp(x,"true")==0||strcasecmp(x,"on")==0||strcasecmp(x,"1")==0)
#define CHANGE_INTERVAL_SEC(...) do{}while(0)
#define DebugTf(...) do{}while(0)
#define DebugTln(...) do{}while(0)
#define SATDebugTf(...) do{}while(0)
#define SATDebugTln(...) do{}while(0)
#define RESTDebugTf(...) do{}while(0)
#define satNarratef_P(...) do{}while(0)
#define satPostWsEvent_P(...) do{}while(0)
#define _SEMVER_FULL "2.0.3-test+0000000"
using std::isfinite;
static char* dtostrf(double v, int, unsigned char p, char* b) { sprintf(b, "%.*f", (int)p, v); return b; }
static struct { String SSID() { return String("home"); } } WiFi;
namespace rtel { static int effectiveOptin(int o, bool) { return o; } }
static uint8_t remoteTelemetryOptIn() { return 2; }
static bool g_all = true;      // every group of settings is shown: OT-Direct and Ethernet
static bool isOTDirectUiExposed() { return g_all; }
namespace statshare {
enum : uint8_t { SHARE_OFF = 0, SHARE_ON = 1, SHARE_NEVER = 2, SHARE_UNREAD = 3 };
struct Live { uint8_t share = SHARE_ON; char reported[32] = "2.0.3"; explicit Live(const char*) {} };
}
struct StrSink : Print { std::string s; size_t write(uint8_t b) override { s += (char)b; return 1; } };
typedef StrSink AsyncResponseStream;
static int g_status = 0; static std::string g_answer; static StrSink g_stream;
typedef std::function<void(JsonEmit&)> RestEmitFn;
static void restSendChunked(const char*, RestEmitFn fn) { StrSink out; JsonEmit je(out); fn(je); g_status = 200; g_answer = out.s; }
static AsyncResponseStream* restBeginStream(const char*) { g_stream.s.clear(); return &g_stream; }
static void restFinalize(bool = false) { g_status = 200; g_answer = g_stream.s; }
static void sendApiError(int code, const __FlashStringHelper* m) { g_status = code; g_answer = reinterpret_cast<const char*>(m); }
static void webSend(int code, const __FlashStringHelper*, const char* m) { g_status = code; g_answer = m; }
#define REST_PERF_SETTINGS 0
#define SETTING_GPIO_MAX 48
static void restPerfBegin(int) {}
static void restPerfCommit(int, uint32_t) {}
static bool satBoilerHardwarePresent() { return false; }
static bool psramFound() { return true; }
static bool platformHasPsram() { return true; }
static struct { uint16_t SlaveConfigMemberIDcode = 0; } OTcurrentSystemState;
static void addCommandToQueue(const char*, int, bool = false, int = 0) {}
static void satCurveTuneNoteManualChange() {}
static void satResetControlStateIfTargetChanged(float) {}
static void satSyncPresetTopic(SATPreset) {}
static void satHandleEnabled(const char*) {}
static bool satFollowAdoptPendingNext(bool p, bool, bool, bool, bool, bool) { return p; }
static void sendMQTTData(const __FlashStringHelper*, const char*, bool) {}
static bool g_loadingSettingsFile = false, g_sawSatFollowKey = false, g_sawSatPvAgeKey = false, g_sawBleEnableKey = false, g_bleRefusedNoPsram = false;
static void clearSimState() {}
"""

MAIN = r"""
static void postSat(const char* settingName, const char* val) {
  bool handled = false;
@@SAT@@
}
// stdin: "R" default settings, "G" every group, "g" without OT-Direct and Ethernet, "S<name>\t<value>" one POST. One answer per line.
int main() {
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    std::string t(line); while (!t.empty() && (t.back() == '\n' || t.back() == '\r')) t.pop_back();
    g_status = 0; g_answer.clear();
    if (t[0] == 'R') { settings = OTGWSettings(); state.sat.eActivePreset = SAT_PRESET_NONE; continue; }
    if (t[0] == 'G' || t[0] == 'g') { g_all = t[0] == 'G'; state.hw.bEthernetPresent = g_all; sendDeviceSettings(); }
    else { const size_t tab = t.find('\t'); postSat(t.substr(1, tab - 1).c_str(), t.substr(tab + 1).c_str()); }
    printf("%d\t%s\n", g_status, g_answer.c_str());
  }
  return 0;
}
"""


def setting_branches(src):
    """{setting key: the real statement or block of its updateSetting() branch}"""
    body = src[src.index("void updateSetting(const char *field, const char *newValue)"):src.index("} // updateSetting()")]
    marks = list(re.finditer(r'^  (?:else )?if \(strcasecmp_P\(field, PSTR\("(\w+)"\)\)\s*==\s*0\)', body, re.M))
    ends = [m.start() for m in re.finditer(r"^  (?:else )?if \(", body, re.M)] + [len(body)]
    return {m.group(1): body[m.end():min(e for e in ends if e > m.start())] for m in marks}


def sat_chain(rest):
    """The settings branch of handleSAT(), from the check for a value to the answer."""
    i = rest.index('strcasecmp_P(sub, PSTR("settings")) == 0')
    a = rest.index('    if (!val) { sendApiError(400, F("Missing value")); return; }', i)
    return rest[a:rest.index("  }\n  // --- TASK-586", a)]


def names_of(chain):
    """[(name in the URL, setting key)] of every name that goes to updateSetting()."""
    return re.findall(r'strcasecmp_P\(settingName, PSTR\("(\w+)"\)\) == 0\) \{(?:(?!strcasecmp_P).)*?updateSetting\("(\w+)", val\)', chain, re.S)


def source(rest):
    st, sat, mqtt = text(FW / "settingStuff.ino"), text(FW / "SATcontrol.ino"), text(FW / "MQTTstuff.ino")
    chain = sat_chain(rest)
    real = setting_branches(st)
    keys = dict.fromkeys([k for _, k in names_of(chain)] + ["SATheatingmode"])
    setters = "".join('  if (strcasecmp_P(field, PSTR("%s")) == 0) {%s\n  return; }\n' % (k, real[k]) for k in keys)
    parts = [HEAD, loop.real_types(), STUBS]
    parts += [cut(st, "static float clampSettingFloat("), cut(st, "static float parseMaxTSetUser("), cut(st, "static const char* const PROGMEM intSettings[]", "};\n"),
              cut(st, "static bool isIntSetting("), cut(st, "static bool isWholeNumberText("), cut(st, "static bool satBleMacValid("),
              cut(st, "const __FlashStringHelper* sensorAddressError("), cut(st, "static bool bleEnableAllowed(bool psram, bool want)")]
    parts += [cut(sat, "const char* satPrimaryRoomSourceName(uint8_t src)\n"), cut(sat, "uint8_t satRoomSourceParse(const char* v, uint8_t current)\n"),
              cut(sat, "static const char* satGetPresetName(SATPreset p)\n")]
    if "static const char* satRequestedControlModeName()\n" in sat:
        parts += [cut(sat, "static const char* satRequestedControlModeName()\n")]
    parts += ["static void updateSetting(const char* field, const char* newValue) {\n", setters, "}\n"]
    parts += [cut(sat, "void %s(const char* value)\n" % f) for f in ("satHandlePreset", "satHandleHeatingMode", "satHandleControlMode")]
    parts += [cut(rest, "static const char* const PROGMEM floatSettings[]", "};\n"), cut(rest, "static bool isFloatSetting("), cut(rest, "static bool refuseSettingValue(")]
    parts += ["struct SatMqttCmdEntry { const char* cmd; const char* settingKey; };\nstatic const SatMqttCmdEntry kSatMqttCmds[] = {",
              " ".join('{ "%s", "%s" },' % n for n in mqtt_names(mqtt)), "{ nullptr, nullptr } };\n", cut(mqtt, "static const char* satMqttSettingKey(")]
    parts += [cut(rest, "struct SsidText {", GET_END)]
    if "static void sendStoredSatSetting(" in rest:
        parts += [cut(rest, "static void sendStoredSatSetting(")]
    return "\n".join(parts) + MAIN.replace("@@SAT@@", chain)


def as_text(value):
    """A value of the GET as the text that the answer of the POST has."""
    return {True: "true", False: "false"}[value] if isinstance(value, bool) else str(value)


class StoredValue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rest = text(RESTAPI)
        cls.tmp = tempfile.TemporaryDirectory(prefix="answer3023_")
        cpp, cls.exe = Path(cls.tmp.name) / "t.cpp", Path(cls.tmp.name) / "t.exe"
        cpp.write_text(source(cls.rest), encoding="utf-8")
        rc, out = loop.cl_compile(cpp, cls.exe)
        if rc is None:
            raise unittest.SkipTest(out)
        if rc:
            raise AssertionError("the harness does not compile:\n" + "\n".join(l for l in out.splitlines() if "error" in l)[:4000])

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_lines(self, *lines):
        p = subprocess.run([str(self.exe)], input="\n".join(lines) + "\n", capture_output=True, encoding="utf-8", timeout=60)
        out = [ln.split("\t", 1) for ln in p.stdout.splitlines()]
        self.assertEqual(len(out), sum(1 for ln in lines if ln != "R"), p.stdout[-400:] + p.stderr[-400:])
        return [(int(s), a) for s, a in out]

    def value(self, *posts):
        """The value in the answer of the last (name, value), after default settings and the posts before it."""
        status, answer = self.run_lines("R", *("S%s\t%s" % p for p in posts))[-1]
        self.assertEqual(status, 200, answer)
        reply = json.loads(answer)
        self.assertEqual((reply["status"], reply["setting"]), ("ok", posts[-1][0]))
        return reply["value"]

    def settings(self, command="G"):
        return json.loads(self.run_lines("R", command)[0][1], parse_float=str, parse_int=str)["settings"]

    def test_a_limited_value_answers_the_limit(self):
        for name, posted, stored in (("flow_offset", "99", "10.0"), ("heating_curve_coeff", "77", "5.0"), ("max_modulation", "150", "100"),
                                     ("cycles_per_hour", "9", "4"), ("valve_offset", "-3", "-1.00")):
            self.assertEqual(self.value((name, posted)), stored, name)

    def test_an_ignored_value_answers_what_was_stored_before(self):
        self.assertEqual(self.value(("room_source", "thermostat"), ("room_source", "foo")), "thermostat")
        self.assertEqual(self.value(("preset", "eco"), ("preset", "foo")), "eco")
        self.assertEqual(self.value(("control_mode", "pwm")), "auto")   # the command is ignored since ADR-305

    def test_a_number_for_a_named_value_answers_the_name(self):
        self.assertEqual(self.value(("room_source", "3")), "ble")

    def test_heating_mode_answers_the_stored_number(self):
        self.assertEqual([self.value(("heating_mode", v)) for v in ("eco", "comfort", "7")], ["1", "0", "1"])

    def test_every_name_answers_the_value_of_the_get(self):
        chain = sat_chain(self.rest)
        names = names_of(chain)
        self.assertEqual(len(names), len(re.findall(r'updateSetting\("', chain)), "a branch that this test does not see")
        self.assertGreater(len(names), 55)
        defaults, lines, posted = self.settings(), [], []
        for name, key in names:
            e = defaults[key.lower()]
            if e["type"] == "b":
                v = "0" if e["value"] else "1"
            elif e["type"] == "s":
                v = "11:22:33:44:55:66" if key == "SATblemac" else "home/preset"
            else:
                v = e["max"] if float(e["value"]) != float(e["max"]) else e["min"]
            posted.append((name, key.lower(), as_text(e["value"])))
            lines += ["R", "S%s\t%s" % (name, v), "G"]
        out = self.run_lines(*lines)
        bad = []
        for (name, key, before), post, get in zip(posted, out[0::2], out[1::2]):
            stored = as_text(json.loads(get[1], parse_float=str, parse_int=str)["settings"][key]["value"])
            if stored == before:
                bad.append("%s: the test did not change the setting (%s)" % (name, before))
            want = "areas" if name == "room_source" else stored
            answer = json.loads(post[1]).get("value", "no value in the answer") if post[0] == 200 else post
            if answer != want:
                bad.append("%s: answer %r, stored %r" % (name, answer, want))
        self.assertEqual(bad, [])

    def test_a_long_or_quoted_text_gives_valid_json(self):
        for topic in ("home/floor1/livingroom/thermostat/preset/set/value/of/the/room", 'home/"a"\\b'):
            self.assertEqual(self.value(("preset_sync_topic", topic)), topic)

    def test_a_refused_value_is_still_refused(self):
        rows = [("flow_offset", "abc", 400), ("max_modulation", "5.7", 400), ("heating_mode", "abc", 400), ("max_setpoint", "10", 400),
                ("min_start_setpoint", "5", 400), ("ble_mac", "nonsense", 400), ("no_such_name", "1", 404)]
        got = self.run_lines("R", *("S%s\t%s" % r[:2] for r in rows))
        self.assertEqual([g[0] for g in got], [r[2] for r in rows])

    def test_the_get_still_has_the_whole_list(self):
        for command, least in (("G", 175), ("g", 155)):
            got = self.settings(command)
            self.assertGreater(len(got), least)
            shape = {"b": {"value", "type"}, "s": {"value", "type", "maxlen"}, "r": {"value", "type", "maxlen"}, "p": {"value", "type", "maxlen"},
                     "i": {"value", "type", "min", "max"}, "f": {"value", "type", "min", "max"}}
            self.assertEqual([k for k, e in got.items() if set(e) != shape[e["type"]]], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
