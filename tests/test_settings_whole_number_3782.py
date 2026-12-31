#!/usr/bin/env python3
"""TASK-3782: a value that is not a whole number is refused for a whole-number setting; the current value stays.

atoi("abc") and atoi("") are 0, so before this such a text was stored as 0 or as the lowest allowed value.

HOST evidence, on the REAL code cut out of the sources and compiled:
  - from settingStuff.ino: the start of updateSetting() (debug line and check, up to the change detection), intSettings[],
    isIntSetting(), isWholeNumberText() and parseJsonKVLine(), the line reader of settings.ini;
  - from restAPI.ino: postSettings(), refuseSettingValue(), the routes /sat/target and /sat/externaltemp with their handlers from
    SATcontrol.ino, the name-to-setting part of POST /api/v2/sat/settings/<name> and the
    POST part of /api/v2/otdirect/settings.
Behind the check stands a stub that stores atoi(value), as every one of these setters does.
NOT run here: the web server, the file system, the range limits of the setters and the rest of updateSetting().

Red on the old code: OTGW_SETTING_INO, OTGW_RESTAPI_INO and OTGW_MQTT_INO point at older copies.
Run: python tests/test_settings_whole_number_3782.py
"""
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import test_settings_decimal_comma_3733 as dec
from test_settings_decimal_comma_3733 import MQTT, RESTAPI, SETTING, base, cut, text

START = "void updateSetting(const char *field, const char *newValue)"
# stored through atoi() but not in the list: "true" is a valid value for this switch
NOT_WHOLE = {"satpvboostenabled"}
# type "i" in the GET but not in the list: takes names too (satRoomSourceParse)
WORDS = {"satroomsource"}


def no_comments(s):
    return re.sub(r"//[^\n]*", "", s)


def whole_setters(setting):
    """Lower-case names of every updateSetting() branch that reads its value with atoi()/atol(); all names of a branch count."""
    body = no_comments(setting[setting.index(START):])
    body = body[:re.search(r"^\}", body, re.M).start()]
    parts = re.split(r"\n\s*(?:else )?if \((?=(?:strcasecmp_P\(field|strncasecmp_P\(field))", body)
    out = set()
    for p in parts:
        if re.search(r"ato[il]\(newValue\)", p):
            out |= {n.lower() for n in re.findall(r'strcasecmp_P\(field, PSTR\("(\w+)"\)\) ?== ?0', "strcasecmp_P(field" + p.split("strcasecmp_P(field", 1)[-1])}
    return out


def listed(setting):
    m = re.search(r"static const char\* const PROGMEM intSettings\[\] = \{(.*?)\};", setting, re.S)
    return re.findall(r'"(\w+)"', no_comments(m.group(1))) if m else []


CPP_TAIL = r"""
static bool hasArgCompat(const char* n);
static const char* argCompat(const char* n);
static std::map<std::string, std::string> g_args;
static bool hasArgCompat(const char* n) { return g_args.count(n) != 0; }
static const char* argCompat(const char* n) { return g_args[n].c_str(); }
static void sendOTDirectStatus() { g_status = 200; }
static void postOtd() {
@@OTD@@
}
@@HEATING@@
static size_t testStrlcpy(char* d, const char* s, size_t n) { size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l; }
#define strlcpy testStrlcpy
#define strstr_P strstr
@@EXTRACT@@
#undef strlcpy
static bool hasArgCompat(const __FlashStringHelper* n) { return hasArgCompat(reinterpret_cast<const char*>(n)); }
static const char* argCompat(const __FlashStringHelper* n) { return argCompat(reinterpret_cast<const char*>(n)); }
static void sendApiMethodNotAllowed(const __FlashStringHelper*) { g_status = 405; }
enum SATPreset { SAT_PRESET_NONE };
static SATPreset satPresetForValue(float) { return SAT_PRESET_NONE; }
static const char* satGetPresetName(SATPreset) { return ""; }
#define SATDebugTf(...) do {} while (0)
#define SATTraceTf(...) do {} while (0)
static unsigned long millis() { return 1; }
static struct { struct { float fExternalTemp; bool bExternalTempValid; unsigned long iExternalTempLastMs; } sat; } state;
static bool _sat_frostExtSeen; static float _sat_frostExtTemp; static unsigned long _sat_frostExtMs;
@@HANDLERS@@
static void satHandleEnabled(const char* v) { g_updates++; g_val["satenabled"] = EVALBOOLEAN(v) ? 1.0f : 0.0f; }   // as SATcontrol.ino: anything else is off
static const int HTTP_POST = 1, HTTP_PUT = 2;
static void satRoute(const char* sub) {   // the real blocks of handleSAT(), with the body as the only input
  const int method = HTTP_POST; const int wc = 5; const char* words[6] = {"", "", "", "", "", ""};
  if (strcasecmp(sub, "target") == 0) @@TARGET@@
  else if (strcasecmp(sub, "externaltemp") == 0) @@EXTTEMP@@
  else if (strcasecmp(sub, "enable") == 0) @@ENABLE@@
}
// stdin: <route> <key> <start value>|<text to the end of the line>; routes: set, post, ini, otd, sat:<name> (plain body), satjson:<name>, route:<target|externaltemp|enable>
int main() {
  char line[512];
  while (fgets(line, sizeof line, stdin)) {
    char route[64], key[64]; int start, at = 0;
    if (sscanf(line, "%63s %63s %d|%n", route, key, &start, &at) < 3) continue;
    std::string tok(line + at); while (!tok.empty() && (tok.back() == '\n' || tok.back() == '\r')) tok.pop_back();
    g_val.clear(); g_val[key] = start; g_dbg.clear(); g_answer.clear(); g_status = 0; g_updates = 0; g_sawSatZoneCountKey = false;
    const std::string r(route);
    if (r == "set") updateSetting(key, tok.c_str());
    else if (r == "post") { g_body = std::string("{\"name\":\"") + key + "\",\"value\":" + tok + "}"; postSettings(); }
    else if (r == "ini") {
      char k[64], v[201]; const std::string l = std::string("  \"") + key + "\": " + tok;
      g_loadingSettingsFile = true;   // as readSettings() does
      if (parseJsonKVLine(l.c_str(), k, sizeof k, v, sizeof v)) updateSetting(k, v);
      g_loadingSettingsFile = false;
    }
    else if (r == "otd") {
      g_args.clear(); std::string rest(tok);
      while (!rest.empty()) { size_t a = rest.find('&'); std::string one = rest.substr(0, a); rest = a == std::string::npos ? "" : rest.substr(a + 1);
        size_t e = one.find('='); g_args[one.substr(0, e)] = one.substr(e + 1); }
      postOtd();
    }
    else if (r.compare(0, 6, "route:") == 0) {
      g_args.clear(); g_args["plain"] = tok; state.sat.fExternalTemp = (float)start; state.sat.bExternalTempValid = false;
      satRoute(r.c_str() + 6);
      if (r == "route:externaltemp") { g_val[key] = state.sat.fExternalTemp; g_updates = state.sat.bExternalTempValid; }
    }
    else if (r.compare(0, 8, "satjson:") == 0) {
      char v[64]; const char* got = satExtractPostValue(tok.c_str(), v, sizeof v);
      postSat(r.substr(8).c_str(), got);
    }
    else postSat(r.substr(4).c_str(), tok.c_str());
    printf("%s|%d|%g|%d|%d|%s|%s\n", key, g_status, (double)g_val[key], g_updates, (int)g_sawSatZoneCountKey, flat(g_answer), flat(g_dbg));
  }
  return 0;
}
"""


class Harness(dec.Harness):
    def __init__(self, setting, rest, mqtt):
        src = {}
        real = base.compile_cpp
        base.compile_cpp = lambda cpp, exe: src.setdefault("cpp", Path(cpp)) and None   # only the text of the decimal harness is needed
        try:
            super().__init__(setting, rest, mqtt)
        finally:
            base.compile_cpp = real
        code = src["cpp"].read_text(encoding="utf-8")
        code = code[:code.index("// stdin lines: <key>")]
        # the generated dispatch makes room for the real start of updateSetting(), with a store behind it
        a = code.index("static void updateSetting(const char* field, const char* newValue) {")
        b = code.index("\n}\n", a) + 3
        s = setting.index(START)
        head = setting[s:setting.index("  // TASK-564: per-field no-op detection", s)]
        helpers = "" if "intSettings[]" not in setting else (
            cut(setting, "static const char* const PROGMEM intSettings[]", "};\n") + cut(setting, "static bool isIntSetting(") + cut(setting, "static bool isWholeNumberText("))
        if "static bool satBleMacValid(" in setting:   # TASK-3850
            helpers += cut(setting, "static bool satBleMacValid(") + cut(setting, "const __FlashStringHelper* sensorAddressError(")
        store = ('  g_updates++; std::string k; for (const char* p = field; *p; p++) k += (char)tolower((unsigned char)*p);\n'
                 '  if (k == "satzonecount") g_sawSatZoneCountKey = true;\n  g_val[k] = (float)%s;\n}\n')
        store %= '((k == "otdsetbacktemp" || k == "satflowoffset" || k == "sattargettemp") ? clampSettingFloat(newValue, NAN, -INFINITY, INFINITY) : atoi(newValue))'
        if "intSettings[]" in setting and helpers in code:
            code = code.replace(helpers, "")
            a = code.index("static void updateSetting(const char* field, const char* newValue) {")
            b = code.index("\n}\n", a) + 3
        code = code[:a] + "static bool g_sawSatZoneCountKey = false, g_loadingSettingsFile = false;\n" + helpers + "static " + head + store + cut(setting, "static bool parseJsonKVLine(") + code[b:]
        sat = text(dec.FW / "SATcontrol.ino")
        handlers = cut(sat, "bool satHandleTargetTemp(const char* value)") + cut(sat, "bool satHandleExternalTemp(const char* value, bool retained)").replace("bool retained)", "bool retained = false)", 1)

        def block(sub):
            a = rest.index("{\n", rest.index('strcasecmp_P(sub, PSTR("%s")) == 0' % sub))
            return rest[a:rest.index("\n  }\n", a) + 4]

        i = rest.index('hasArgCompat("setbacktemp")')
        otd = rest[rest.rindex("{\n", 0, i) + 2:rest.index("sendOTDirectStatus();", i)] + "sendOTDirectStatus();"
        tail = (CPP_TAIL.replace("@@OTD@@", otd).replace("@@HANDLERS@@", handlers).replace("@@TARGET@@", block("target")).replace("@@EXTTEMP@@", block("externaltemp")).replace("@@ENABLE@@", block("enable")).replace("@@EXTRACT@@", cut(rest, "static const char* satExtractPostValue("))
                .replace("@@HEATING@@", cut(text(dec.FW / "SATcontrol.ino"), "void satHandleHeatingMode(const char* value)")))
        code = code.replace("static void satHandleHeatingMode(const char*) {}", "void satHandleHeatingMode(const char*);")
        self.code = "#define HAS_RUNTIME_HW_DETECT 1\n" + code + tail   # as in the esp32-combo build: boardmode can be posted
        cpp = Path(self.dir.name) / "whole.cpp"
        cpp.write_text(self.code, encoding="utf-8")
        self.exe = base.compile_cpp(cpp, Path(self.dir.name) / "whole.exe")

    def run(self, rows):
        """rows: (route, key, start, text) -> [(status, stored, setter calls, zone key seen, answer, debug)]"""
        p = subprocess.run([str(self.exe)], input="".join("%s %s %d|%s\n" % r for r in rows), capture_output=True, text=True, timeout=60)
        out = []
        for ln in p.stdout.splitlines():
            _, status, stored, calls, seen, answer, dbg = ln.split("|", 6)
            out.append((int(status), float(stored), int(calls), int(seen), answer, dbg))
        if len(out) != len(rows):
            raise AssertionError("harness gave %d of %d rows: %s" % (len(out), len(rows), p.stdout[-400:] + p.stderr[-400:]))
        return out


BAD = ["", " ", "abc", "5abc", "12 5", "5.7", "5,7", "1e3", "-", "+", ".", ".0", "--5", "0x10", "true", "null", "nan", "1.000", "1,000", "5.0.0"]
GOOD = [("5", 5), ("0", 0), ("-1", -1), ("+7", 7), (" 8", 8), ("8 ", 8), ("5.0", 5), ("5.00", 5), ("5,0", 5), ("5.", 5), ("007", 7), ("86400", 86400), ("255", 255)]


class WholeNumber(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.setting = text(SETTING)
        cls.h = Harness(cls.setting, text(RESTAPI), text(MQTT))
        if cls.h.exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the code does not compile")
        cls.keys = sorted(whole_setters(cls.setting) - NOT_WHOLE)

    def check(self, rows, want):
        got = self.h.run(rows)
        self.assertEqual(["%s -> %s" % (r, g[:3]) for r, w, g in zip(rows, want, got) if not w(g)], [])
        return got

    def test_the_scan_finds_the_setters(self):
        self.assertEqual(len(self.keys), 44, self.keys)   # 44 with satconfirmtimeout and satstopreason (ADR-439)

    def test_every_setting_keeps_its_value_when_the_text_is_not_a_whole_number(self):
        rows = [("set", k, 42, t) for k in self.keys for t in BAD]
        self.check(rows, [lambda g: g[1] == 42 and g[2] == 0] * len(rows))

    def test_whole_numbers_are_stored_as_before(self):
        rows = [("set", k, 42, t) for k in self.keys for t, _ in GOOD]
        self.check(rows, [lambda g, v=v: g[1] == v and g[2] == 1 for _ in self.keys for _, v in GOOD])

    def test_after_stop_takes_0_and_1_and_refuses_other_text(self):
        """TASK-3738: both choices still get through on every route; an empty or broken text never sets the default. 42 = untouched."""
        k = "satafterstop"
        good = [(r, k, 42, t, v) for v in (0, 1) for r, t in (("set", "%d" % v), ("post", "%d" % v), ("post", '"%d"' % v),
                                                             ("sat:after_stop", "%d" % v), ("ini", "%d," % v))]
        self.check([g[:4] for g in good], [lambda g, v=g[4]: g[0] in (0, 200) and g[1] == v and g[2] == 1 for g in good])
        bad = [("set", k, 42, ""), ("set", k, 42, "5abc"), ("post", k, 42, '""'), ("post", k, 42, '"5abc"'),
               ("sat:after_stop", k, 42, "5abc"), ("ini", k, 42, '"",'), ("ini", k, 42, '"5abc",')]
        self.check(bad, [lambda g: g[0] in (0, 400) and g[1] == 42 and g[2] == 0] * len(bad))

    def test_a_switch_and_a_text_setting_are_not_checked(self):
        rows = [("set", k, 42, "true") for k in ("satpvboostenabled", "satroomsource", "mqttenable", "hostname")]
        self.check(rows, [lambda g: g[2] == 1] * len(rows))

    def test_rest_answers_400_and_stores_nothing(self):
        known = no_comments(text(RESTAPI)); known = known[known.index("knownSettings[] = {"):]; known = known[:known.index("};")]
        keys = [k for k in self.keys if '"%s"' % k in known]
        self.assertEqual(len(keys), 39, keys)   # 39 with satconfirmtimeout (ADR-439); satstopreason is internal
        rows = [("post", k, 42, t) for k in keys for t in ('""', '"abc"', '"5abc"', '"5.7"', "5.7", "true")]
        for g in self.check(rows, [lambda g: g[0] == 400 and g[1] == 42 and g[2] == 0] * len(rows)):
            self.assertEqual(g[4], "value must be a whole number, such as 30; 5.7 and 1.000 are refused")
        rows = [("post", k, 42, t) for k in keys for t in ("7", '"7"', '"7.0"')]
        self.check(rows, [lambda g: g[0] == 200 and g[1] == 7] * len(rows))

    def test_sat_settings_answers_400(self):
        names = [(n, k.lower()) for n, k in self.h.names if k.lower() in self.keys]
        chain = text(RESTAPI); chain = chain[chain.index('strcasecmp_P(sub, PSTR("settings")) == 0'):]; chain = chain[:chain.index("Unknown setting name")]
        names = [(n, k) for n, k in names if 'PSTR("%s")' % n in chain]
        self.assertGreater(len(names), 7)
        self.check([("sat:" + n, k, 42, "5abc") for n, k in names], [lambda g: g[0] == 400 and g[1] == 42] * len(names))
        self.check([("sat:" + n, k, 42, "5.0") for n, k in names], [lambda g: g[0] != 400 and g[1] == 5] * len(names))

    def test_sat_settings_reads_the_whole_text_of_a_json_body(self):
        for name, key, body, ok, stored in (
                ("interval", "satinterval", '{"value":"30,7"}', False, 42), ("interval", "satinterval", '{"value":"1,000"}', False, 42),
                ("interval", "satinterval", '{"value":""}', False, 42), ("interval", "satinterval", '{"value": "30"}', True, 30),
                ("interval", "satinterval", '{"value":30,"x":1}', True, 30), ("interval", "satinterval", '{"value":30}', True, 30),
                ("flow_offset", "satflowoffset", '{"value":"0,69"}', True, 0.69), ("flow_offset", "satflowoffset", '{"value":0.69}', True, 0.69)):
            g = self.h.run([("satjson:" + name, key, 42, body)])[0]
            self.assertEqual((g[0] != 400, round(g[1], 3)), (ok, stored), body)

    def test_target_and_room_temperature_routes(self):
        for sub, key in (("target", "sattargettemp"), ("externaltemp", "externaltemp")):
            for body in ('{"value":"20,5"}', '{"value": "20,5", "x": 1}', '{"value":""}', "20,5"):
                with self.subTest(route=sub, body=body):
                    self.assertEqual(self.h.run([("route:" + sub, key, 18, body)])[0][:3], (400, 18.0, 0))
            for body in ('{"value":20.5}', '{"value":"20.5"}', '{"a":1,"value":20.5,"b":2}', '{"a":"x","value":"20.5","b":"y"}', "20.5"):
                with self.subTest(route=sub, body=body):
                    self.assertEqual(self.h.run([("route:" + sub, key, 18, body)])[0][:3], (200, 20.5, 1))

    def test_a_broken_body_does_not_switch_sat_off(self):
        for body in ('{"value":"1}', '{"value":"1', '{"value":"', '{"value":"true}'):
            with self.subTest(body=body):
                self.assertEqual(self.h.run([("route:enable", "satenabled", 1, body)])[0][:3], (400, 1.0, 0))
        for body, want in (('{"value":"1"}', 1), ('{"value":1}', 1), ('{"value":true}', 1), ('{"value":\t"1"}', 1), ('{"value":\t1}', 1), ("1", 1), ("on", 1),
                           ('{"value":"0"}', 0), ('{"value":0}', 0), ('{"value":"off","x":1}', 0), ("0", 0)):
            with self.subTest(body=body):
                self.assertEqual(self.h.run([("route:enable", "satenabled", 1 - want, body)])[0][:3], (200, float(want), 1))

    def test_every_sat_route_gets_the_whole_text(self):
        """The routes beside /settings use the same reader: they refuse a comma, so they must see it."""
        with_reader = len(re.findall(r"satExtractPostValue\(argCompat", text(RESTAPI)))
        self.assertEqual(with_reader, 11, "a route was added or removed: check what it does with a comma")

    def test_heating_mode_takes_its_words_and_refuses_other_text(self):
        for t, status_ok, stored in (("eco", True, 1), ("Comfort", True, 0), ("1", True, 1), ("abc", False, 42), ("0.5", False, 42)):
            g = self.h.run([("sat:heating_mode", "satheatingmode", 42, t)])[0]
            self.assertEqual((g[0] != 400, g[1]), (status_ok, stored), t)

    def test_ot_direct_settings_refuse_the_whole_request(self):
        for args in ("ventsetpoint=abc", "setbacktemp=16.5&ventsetpoint=", "ventsetpoint=20&setbacktemp=abc", "ventenable=1&ventsetpoint=5.7"):
            g = self.h.run([("otd", "otdventsetpoint", 42, args)])[0]
            self.assertEqual(g[:3], (400, 42.0, 0), args)
        self.assertEqual(self.h.run([("otd", "otdventsetpoint", 42, "ventsetpoint=20&setbacktemp=16,5")])[0][:3], (200, 20.0, 2))

    def test_settings_ini_lines(self):
        """What a stored line does at boot; 42 stands for the default in RAM."""
        same = [("1883,", 1883), ("-1,", -1), ("255", 255), ('"1883",', 1883), ("0,", 0)]
        rows = [("ini", k, 42, t) for k in self.keys for t, _ in same]
        self.check(rows, [lambda g, v=v: g[1] == v for _ in self.keys for _, v in same])
        rows = [("ini", k, 42, t) for k in self.keys for t in ('"",', "null,", '"abc",', "5.7,", "true,")]
        for r, g in zip(rows, self.check(rows, [lambda g: g[1] == 42 and g[2] == 0] * len(rows))):
            self.assertIn("not a whole number", g[5])
            self.assertIn(r[1], g[5])
        self.check([("ini", "mqttbrokerport", 42, ",")], [lambda g: g[1] == 42 and g[2] == 0])

    def test_a_refused_zone_count_still_counts_as_present(self):
        """readSettings() gives an install without the key one extra room (TASK-3102); a damaged value is not a missing key."""
        self.assertEqual(self.h.run([("ini", "satzonecount", 0, '"",')])[0][1:4], (0.0, 0, 1))

    def test_the_debug_line_does_not_repeat_the_text(self):
        g = self.h.run([("set", "mqttinterval", 42, "secret-text")])[0]
        self.assertNotIn("secret-text", g[4] + g[5])


class Wiring(unittest.TestCase):
    def test_the_list_equals_the_setters(self):
        names = listed(text(SETTING))
        self.assertEqual(len(names), len(set(names)), "a key is listed twice")
        self.assertEqual(sorted(names), sorted(whole_setters(text(SETTING)) - NOT_WHOLE))

    def test_every_whole_number_of_the_get_is_listed(self):
        shown = set(re.findall(r'addInt\(F\("(\w+)"\),[^\n]*"i"', text(RESTAPI)))
        self.assertGreater(len(shown), 30)
        self.assertEqual(sorted(shown - set(listed(text(SETTING))) - WORDS), [])

    def test_the_check_stands_before_the_change_detection(self):
        s = text(SETTING); s = s[s.index(START):]
        self.assertIn("isIntSetting(field) && !isWholeNumberText(newValue)", s[:s.index("settingsFingerprint(&settings")])


if __name__ == "__main__":
    unittest.main(verbosity=2)
