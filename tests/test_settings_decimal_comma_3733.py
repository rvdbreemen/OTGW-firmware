#!/usr/bin/env python3
"""TASK-3733: a setting typed with a decimal comma keeps its value, and a value that is not a number is refused.

A tester typed "0,69" for a consumption setting. strtof() stops at the comma, so 0 was stored and the answer was 200.

HOST evidence, on the REAL code cut out of the sources and compiled:
  - postSettings() and isKnownSetting() from restAPI.ino, extractJsonField() and its readers from jsonStuff.ino;
  - the name-to-setting part of POST /api/v2/sat/settings/<name> (handleSAT() in restAPI.ino) and satMqttSettingKey() with
    the names and settings of the real kSatMqttCmds[] table (MQTTstuff.ino);
  - clampSettingFloat() and parseMaxTSetUser() from settingStuff.ino;
  - per setting the REAL right-hand side of its updateSetting() branch (the call with its real bounds). Only the
    dispatch around it is generated: updateSetting() itself needs the whole firmware.
NOT run here: the web server, settings.ini, and the side effects of updateSetting().

Red on the old code: OTGW_SETTING_INO, OTGW_RESTAPI_INO and OTGW_MQTT_INO point at older copies.
Run: python tests/test_settings_decimal_comma_3733.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_pwm_override as base  # noqa: E402  (compile_cpp: g++, clang++ or MSVC)

FW = HERE.parent / "src" / "OTGW-firmware"
SETTING = Path(os.environ.get("OTGW_SETTING_INO", FW / "settingStuff.ino"))
MQTT = Path(os.environ.get("OTGW_MQTT_INO", FW / "MQTTstuff.ino"))
RESTAPI = Path(os.environ.get("OTGW_RESTAPI_INO", FW / "restAPI.ino"))

# The fields the reading names (task description), plus the one the tester most likely used.
NAMED = ["satcoefficient", "satpresetcomfort", "satpreseteco", "satpresetaway", "satpresetsleep", "satpresetactivity", "satpresethome",
         "satflowoffset", "satflameoffset", "satminstartsetpoint", "satmaxsetpoint", "satpwmswitchmargin", "satboilercapacity",
         "satboilerefficiency", "satminpressure", "satmaxpressure", "satmaxpressdrop", "otdsetbacktemp", "satminconsumption",
         "satmaxconsumption", "satareaweight0", "satareaweight1", "satareaweight2", "satareaweight3", "satsolarminrise",
         "satsolaroffset", "satsolarminelev", "satsummerthreshold", "satmodsupdelay", "satmodsupoffset", "satpvboostdeltac",
         "satpvboostmaxindoorc"]


def text(p):
    return Path(p).read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(src, start, end="\n}\n"):
    i = src.index(start)
    return src[i:src.index(end, i) + len(end)]


def mqtt_names(src):
    """[(name, setting key)] of the rows of kSatMqttCmds[] that go straight to a setting."""
    table = src[src.index("kSatMqttCmds[] "):]
    return re.findall(r'^\s*\{ "(\w+)",\s*"(\w+)",\s*nullptr \}', table[:table.index("sentinel")], re.M)


def float_branches(setting):
    """{lower-case key: (call text, field text)} of every updateSetting() branch that stores through clampSettingFloat()."""
    body = setting[setting.index("void updateSetting(const char *field, const char *newValue)"):]
    marks = [(m.start(), m.group(1).lower()) for m in re.finditer(r'strcasecmp_P\(field, PSTR\("(\w+)"\)\)', body)]
    out = {}
    for m in re.finditer(r'(settings\.[\w.\[\]]+) = ((?:clampSettingFloat|parseMaxTSetUser)\(newValue, .*?\));', body):
        before = [(p, k) for p, k in marks if p < m.start()]
        out[before[-1][1]] = (m.group(2), m.group(1))
    return out


CPP = r"""
#include <cctype>
#include <cmath>
#include <cstdarg>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
using std::isfinite;
#ifdef _WIN32
#define strcasecmp _stricmp
#define strncasecmp _strnicmp
#else
#include <strings.h>
#endif
struct __FlashStringHelper;
typedef const char* PGM_P;
#define PSTR(s) (s)
#define PROGMEM
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
#define strcasecmp_P strcasecmp
#define strncasecmp_P strncasecmp
#define strncmp_P strncmp
#define strncpy_P strncpy
#define EVALBOOLEAN(x) (strcasecmp(x,"true")==0||strcasecmp(x,"on")==0||strcasecmp(x,"1")==0)
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
#define HAS_REMOTE_TELEMETRY 0
#define SAT_DHW_SETPOINT_MAX 60
#define SAT_MAXTSET_MIN 20
#define SAT_MAXTSET_MAX 80
#define SAT_MINSTART_MIN 10
#define SAT_MINSTART_MAX SAT_MAXTSET_MAX
#define snprintf_P snprintf
static inline bool satMaxTSetInputOk(float v) { return v == 0.0f || v >= (float)SAT_MAXTSET_MIN; }
static std::string g_dbg;
static void dbgf(const char* fmt, ...) { char b[400]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof b, fmt, ap); va_end(ap); g_dbg += b; }
#define DebugTf(...) dbgf(__VA_ARGS__)
#define RESTDebugTf(...) dbgf(__VA_ARGS__)
#define DebugTln(x) dbgf("%s", reinterpret_cast<const char*>(x))
static bool settingsRebootPending() { return false; }
static bool settingsNotReadYet() { return false; }   // TASK-4019, the real one: test_read_settings_no_filesystem_4019.py
static bool restartNeedsPowerCut() { return false; }
static bool psramFound() { return true; }
static bool postStatistics(const char*, const char*, const char*) { return false; }   // TASK-3835, has its own test
static bool satBoilerHardwarePresent() { return false; }
static void diagRedactSetting(const char*, const char*, char* out, size_t n) { snprintf(out, n, "redacted"); }
static std::string g_body, g_answer;
static int g_status = 0;
static const char* bodyCompat() { return g_body.c_str(); }
static void sendApiError(int code, const __FlashStringHelper* m) { g_status = code; g_answer = reinterpret_cast<const char*>(m); }
static void webSend(int code, const __FlashStringHelper*, const __FlashStringHelper* m) { g_status = code; g_answer = reinterpret_cast<const char*>(m); }
static void webSend(int code, const __FlashStringHelper*, const char* m) { g_status = code; g_answer = m; }
@@JSON@@
@@CLAMP@@
static std::map<std::string, float> g_val;
static int g_updates = 0;
static void updateSetting(const char* field, const char* newValue) {
  std::string k; for (const char* p = field; *p; p++) k += (char)tolower((unsigned char)*p);
  g_updates++;
  @@SETTERS@@
}
@@REST@@
struct SatMqttCmdEntry { const char* cmd; const char* settingKey; };
static const SatMqttCmdEntry kSatMqttCmds[] = { @@NAMES@@ { nullptr, nullptr } };
#define memcpy_P memcpy
@@NAMEFN@@
static void satHandleControlMode(const char*) {}
static void satHandlePreset(const char*) {}
static void satHandleHeatingMode(const char*) {}
static void sendStoredSatSetting(const char*, const char*) { g_status = 200; g_answer = "stored"; }   // its text: test_sat_settings_answer_3023.py
static void postSat(const char* settingName, const char* val) {
  bool handled = false;
@@SAT@@
}
// one result per line: line ends inside the answer (the echoed body) or the debug text become spaces
static const char* flat(std::string& s) { for (char& c : s) if (c == '\r' || c == '\n') c = ' '; return s.c_str(); }
// stdin lines: <key> <start value> <JSON value token, verbatim to the end of the line>
int main() {
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    char key[64]; double start; int at = 0;
    if (sscanf(line, "%63s %lf %n", key, &start, &at) < 2) continue;
    std::string tok(line + at); while (!tok.empty() && (tok.back() == '\n' || tok.back() == '\r')) tok.pop_back();
    g_val.clear(); g_val[key] = (float)start; g_dbg.clear(); g_status = 0; g_updates = 0;
    g_body = std::string("{\"name\":\"") + key + "\",\"value\":" + tok + "}";
    if (key[0] == '/') {   // "/flow_offset=satflowoffset": POST /sat/settings/flow_offset, the value as the plain text
      std::string k(key + 1); const size_t eq = k.find('='); const std::string name = k.substr(0, eq); k = k.substr(eq + 1);
      g_val.clear(); g_val[k] = (float)start;
      postSat(name.c_str(), tok.c_str());
      printf("%s|%d|%.6g|%d|%s|%s\n", key, g_status, g_val[k], g_updates, flat(g_answer), flat(g_dbg));
      continue;
    }
    postSettings();
    const float viaPost = g_val[key];
    printf("%s|%d|%.6g|%d|%s|%s\n", key, g_status, viaPost, g_updates, flat(g_answer), flat(g_dbg));
  }
  return 0;
}
"""


class Harness:
    def __init__(self, setting, rest, mqtt):
        json_src = text(FW / "jsonStuff.ino")
        json_part = json_src[re.search(r"^static .*\bxjf\w+\(", json_src, re.M).start():json_src.index("// Convenience wrapper accepting Arduino String (delegates to const char* version)")]
        self.branches = float_branches(setting)
        setters = "\n  ".join('if (k == "%s") { g_val[k] = %s; return; }' % (k, call.replace(field, "g_val[k]"))
                              for k, (call, field) in sorted(self.branches.items()))
        clamp = cut(setting, "static float clampSettingFloat(") + cut(setting, "static float parseMaxTSetUser(")
        if "intSettings[]" in setting:   # TASK-3782: refuseSettingValue() checks whole numbers too
            clamp += (cut(setting, "static const char* const PROGMEM intSettings[]", "};\n") + cut(setting, "static bool isIntSetting(")
                      + cut(setting, "static bool isWholeNumberText("))
        if "static bool satBleMacValid(" in setting:   # TASK-3850: and the address of the chosen BLE sensor
            clamp += cut(setting, "static bool satBleMacValid(") + cut(setting, "const __FlashStringHelper* sensorAddressError(")
        start = re.search(r"^static const char.*knownSettings\[\] = \{", rest, re.M).start()
        rest_part = rest[start:rest.index("} // postSettings()", start)] + "}\n"
        src = CPP.replace("@@JSON@@", json_part).replace("@@CLAMP@@", clamp).replace("@@SETTERS@@", setters).replace("@@REST@@", rest_part)
        self.names = mqtt_names(mqtt)
        fn = cut(mqtt, "static const char* satMqttSettingKey(") if "static const char* satMqttSettingKey(" in mqtt else ""
        i = rest.index('strcasecmp_P(sub, PSTR("settings")) == 0')
        a = rest.index('    if (!val) { sendApiError(400, F("Missing value")); return; }', i)
        sat = rest[a:rest.index('  }\n  // --- TASK-586', a)]
        src = src.replace("@@NAMES@@", " ".join('{ "%s", "%s" },' % n for n in self.names)).replace("@@NAMEFN@@", fn).replace("@@SAT@@", sat)
        self.dir = tempfile.TemporaryDirectory(prefix="comma3733_")
        cpp = Path(self.dir.name) / "comma.cpp"
        cpp.write_text(src, encoding="utf-8")
        self.exe = base.compile_cpp(cpp, Path(self.dir.name) / "comma.exe")

    def post(self, rows):
        """rows: (key, start value, JSON token) -> [(status, stored, number of setter calls, answer, debug text)]"""
        p = subprocess.run([str(self.exe)], input="".join("%s %s %s\n" % r for r in rows), capture_output=True, text=True, timeout=60)
        out = []
        for ln in p.stdout.splitlines():
            _, status, stored, calls, answer, dbg = ln.split("|", 5)
            out.append((int(status), float(stored), int(calls), answer, dbg))
        if len(out) != len(rows):
            raise AssertionError("harness gave %d of %d rows: %s" % (len(out), len(rows), p.stdout[-500:] + p.stderr[-500:]))
        return out


class DecimalComma(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = Harness(text(SETTING), text(RESTAPI), text(MQTT))
        if cls.h.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def in_range(self, key):
        """A start value and another value with two decimals, both inside the real range of the setting."""
        if key == "satmaxsetpoint":
            return 40.0, 55.25
        args = self.h.branches[key][0].rstrip(")").split(",")
        num = {"(float)SAT_DHW_SETPOINT_MAX": 60.0, "(float)SAT_MINSTART_MAX": 80.0}
        lo, hi = [num.get(a.strip(), None) if a.strip() in num else float(a.strip().rstrip("f")) for a in args[-2:]]
        a, b = round(lo + (hi - lo) * 0.25, 3), round(lo + (hi - lo) * 0.69, 3)
        return a, b

    def test_the_scan_finds_every_named_field(self):
        self.assertEqual([k for k in NAMED if k not in self.h.branches], [])
        self.assertGreater(len(self.h.branches), 42)

    def test_the_reported_case(self):
        for tok in ('"0,69"', '"0.69"', '0.69', '"0.69 "', '" 0,69"'):
            status, stored, _, _, _ = self.h.post([("satminconsumption", 0.3, tok)])[0]
            self.assertEqual((status, round(stored, 4)), (200, 0.69), tok)

    def test_comma_and_point_store_the_same_in_every_float_setting(self):
        rows, want = [], []
        listed = re.search(r"floatSettings\[\] = \{(.*?)\};", text(RESTAPI), re.S)
        # two OT-Direct keys have a setter but cannot be posted; NAMED is the fallback for an older copy without the list
        for key in sorted(re.findall(r'"(\w+)"', listed.group(1)) if listed else NAMED):
            start, v = self.in_range(key)
            for tok in ('"%s"' % v, '"%s"' % str(v).replace(".", ",")):
                rows.append((key, start, tok))
                want.append(v)
        bad = ["%s %s -> %s" % (r[0], r[2], g[:2]) for r, w, g in zip(rows, want, self.h.post(rows))
               if g[0] != 200 or abs(g[1] - w) > 1e-3]
        self.assertEqual(bad, [])

    def test_what_works_today_keeps_working(self):
        for tok, want in (('".5"', 0.5), ('"5."', 5.0), ('"+2"', 2.0), ('"1e0"', 1.0), ('"1e3"', 8.0), ('3', 3.0), ('"-1"', 0.0), ('"99"', 8.0),
                          ('" 0.69"', 0.69), ('"0.69 "', 0.69), ('"0.69\\r\\n"', 0.69), ('"\\t0.69\\n"', 0.69)):
            status, stored, _, _, _ = self.h.post([("satminconsumption", 0.3, tok)])[0]
            self.assertEqual((status, round(stored, 4)), (200, want), tok)
        # 0 means "unknown" or "not chosen" for these: it stays a valid value (TASK-3784 for satboilerminpower)
        for key in ("satboilerminpower", "satmaxsetpoint"):
            for tok in ('"0"', '"0,0"', '0'):
                self.assertEqual(self.h.post([(key, 30.0, tok)])[0][:2], (200, 0.0), key + " " + tok)

    def test_not_a_number_is_refused_and_nothing_is_stored(self):
        toks = ['""', '" "', '","', '"abc"', '"1.234,5"', '"1,234.5"', '"0,6,9"', '"1,5,5"', '"-"', '"."', '"0.69x"', '"12 5"', '"nan"', '"inf"', 'true', '"%s"' % ("1" * 60 + "x")]
        rows = [(k, self.in_range(k)[0], t) for k in ("satminconsumption", "satcoefficient", "satmaxsetpoint", "locationlat") for t in toks]
        bad = []
        for r, g in zip(rows, self.h.post(rows)):
            if g[0] != 400 or abs(g[1] - float(r[1])) > 1e-4 or g[2] != 0:
                bad.append("%s %s -> status %d, stored %g, setter calls %d" % (r[0], r[2], g[0], g[1], g[2]))
        self.assertEqual(bad, [])

    def test_a_refused_place_is_not_in_the_answer_or_the_debug_text(self):
        status, _, _, answer, dbg = self.h.post([("locationlat", 1.5, '"52,0943x"')])[0]
        self.assertEqual(status, 400)
        self.assertNotIn("0943", answer + dbg)

    def sat_decimals(self):
        """[(name, setting key)] of every decimal setting that /sat/settings/<name> stores, read from the real chain."""
        chain = text(RESTAPI)
        chain = chain[chain.index('strcasecmp_P(sub, PSTR("settings")) == 0'):]
        chain = chain[:chain.index("Unknown setting name")]
        pairs = [(m.group(1), m.group(2).lower()) for m in re.finditer(r'PSTR\("(\w+)"\)\) == 0\) \{(?:(?!strcasecmp_P).)*?updateSetting\("(\w+)", val\)', chain, re.S)]
        return [p for p in pairs if p[1] in self.h.branches]

    def test_sat_settings_takes_a_comma_and_refuses_text_for_every_decimal_name(self):
        pairs = self.sat_decimals()
        self.assertGreater(len(pairs), 20)
        rows, want = [], []
        for name, key in pairs:
            start, v = self.in_range(key)
            for tok in (str(v), str(v).replace(".", ",")):
                rows.append(("/%s=%s" % (name, key), start, tok)); want.append((200, v))
            for tok in ("abc", "55abc", "1,5,5", "-"):
                rows.append(("/%s=%s" % (name, key), start, tok)); want.append((400, start))
        bad = ["%s %s -> %s" % (r[0], r[2], g[:3]) for r, w, g in zip(rows, want, self.h.post(rows)) if g[0] != w[0] or abs(g[1] - w[1]) > 1e-3]
        self.assertEqual(bad, [])

    def test_sat_settings_still_takes_text_for_other_names(self):
        for name, key in (("room_source", "satroomsource"), ("preset_sync_topic", "satpresetsynctopic")):
            self.assertEqual(self.h.post([("/%s=%s" % (name, key), 0, "a,b")])[0][0], 200, name)

    def test_text_settings_are_not_checked(self):
        for key in ("mqttbroker", "hostname", "webhookpayload"):
            status, _, calls, _, _ = self.h.post([(key, 0, '"a,b"')])[0]
            self.assertEqual((status, calls), (200, 1), key)


class SetterAlone(unittest.TestCase):
    """MQTT and /sat reach the setter without postSettings(): bad text keeps the stored value there."""

    def test_clamp_setting_float(self):
        src = ("#include <cmath>\n#include <cstdio>\n#include <cstdlib>\n#include <cstring>\nusing std::isfinite;\n"
               "#define F(s) s\n#define PSTR(s) s\n#define DebugTln(x) do{}while(0)\n#define DebugTf(...) do{}while(0)\n"
               "#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))\n"
               + cut(text(SETTING), "static float clampSettingFloat(")
               + 'int main(){ const char* t[] = {"0,69", "0.69", "abc", "", "0,69x", "1.234,5", "0.69\\r\\n", " 0,69 ", "-", ".", "nan", "1,5,5", "1e3"};\n'
                 ' for (const char* s : t) printf("%.4g\\n", clampSettingFloat(s, 3.0f, 0.0f, 8.0f)); }\n')
        with tempfile.TemporaryDirectory() as td:
            cpp = Path(td) / "c.cpp"
            cpp.write_text(src, encoding="utf-8")
            exe = base.compile_cpp(cpp, Path(td) / "c.exe")
            if exe is None:
                self.skipTest("no host C++ compiler")
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout.split()
        self.assertEqual(out, ["0.69", "0.69", "3", "3", "3", "3", "0.69", "0.69", "3", "3", "3", "3", "8"])


class Wiring(unittest.TestCase):
    def test_the_float_key_list_equals_the_setters(self):
        m = re.search(r"static const char\* const PROGMEM floatSettings\[\] = \{(.*?)\};", text(RESTAPI), re.S)
        self.assertIsNotNone(m, "floatSettings[] not found (const twice: the table itself must stay in flash)")
        listed = re.findall(r'"([^"]+)"', re.sub(r"//[^\n]*", "", m.group(1)))
        self.assertEqual(len(listed), len(set(listed)), "a key is listed twice")
        known = text(RESTAPI)
        known = known[known.index("knownSettings[] = {"):]
        known = {k.lower() for k in re.findall(r'"([^"]+)"', re.sub(r"//[^\n]*", "", known[:known.index("};")]))}
        self.assertEqual(sorted(listed), sorted(k for k in float_branches(text(SETTING)) if k in known))

    def test_the_sat_endpoint_does_not_parse_these_numbers_loosely(self):
        src = text(RESTAPI)
        for name in ("max_setpoint", "min_start_setpoint"):
            i = src.index('strcasecmp_P(settingName, PSTR("%s")) == 0' % name)
            part = src[i:src.index("handled = true", i)]
            self.assertNotIn("strtof(", part, name)
            self.assertIn("clampSettingFloat(val, NAN,", part, name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
