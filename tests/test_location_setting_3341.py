#!/usr/bin/env python3
"""TASK-3341 slice A (ADR-336): the location is a general setting, settings.location.fLat/fLon, and every name a telemetry decoder or
dashboard reads stays as it is.

What the fix does, and what this file proves on the REAL code, cut from the firmware sources and compiled on the host:

  1. settings.location.fLat/fLon replace settings.sat.fWeatherLat/fWeatherLon (Locationtypes.h, ADR-051 section). ini keys
     locationlat / locationlon (2 decimals). The old ini keys SATweatherlat / SATweatherlon stay as aliases and are dual-written, so a
     downgrade keeps the location. When a file holds both pairs the NEW key wins, in either line order (explicit rule through
     g_sawLocationLat/Lon, not line order). The same alias holds for REST POST (satweatherlat in lower case) and for the MQTT
     command (it calls updateSetting("SATweatherlat", ...)). A runtime write through the old name is not blocked by an earlier
     new key in the file.
  2. ui_locationoptout = true clears the location to 0,0 inside updateSetting(), on every path (REST, MQTT, file load).
  3. A location change calls weatherLocationChanged() once, and the opt-out clearing also sends the two EV_SETTING items (the
     location is a change although the field that was written is the opt-out). Nothing is sent when nothing changed.
  4. One translation function, rtel::locationWireName(), maps locationlat/lon and satweatherlat/lon (any case) to the wire names
     SATweatherlat/SATweatherlon. remoteTelemetryEvSetting() applies it, so the change emit point and the snapshot emit point share
     it. The snapshot holds an old key back until the end of the file and drops it when the new key was in the file, so
     dual-write never gives two pairs (rtel::SnapshotLocation). consent_ver stays 1.
  5. REST GET returns both pairs, POST accepts the new keys and the aliases, the MQTT topics sat/weather_lat|lon are unchanged.

Compiled programs: P1 = the setter lines, the opt-out block, locationChangedApply() and clampSettingFloat() from settingStuff.ino with
stubs around them (the host program plays the settings file and the REST/MQTT writes); P1w = the four writer lines; POLD = the two
setter lines of the parser at e737f1596 (the downgrade); P2 = RemoteTelemetrySnapshot.h (the wire names and the snapshot hold-back).
The host cannot boot LittleFS or run the web UI: the file, the web UI save and the telemetry task are covered on the bench and by
slice B.

Old-vs-fix: OTGW_SETTINGSTUFF_INO and OTGW_SNAPSHOT_H point at another copy (git show e737f1596:...). On that code every behaviour
case fails: nothing reads locationlat, no hook, no translation.

Run: python tests/test_location_setting_3341.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"
SS = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", FW / "settingStuff.ino"))
SNAP = Path(os.environ.get("OTGW_SNAPSHOT_H", FW / "RemoteTelemetrySnapshot.h"))
LOCTYPES = FW / "Locationtypes.h"

# The parser of the release before this change (settingStuff.ino at e737f1596, lines 1378-1379): what a downgraded unit runs.
OLD_PARSER_LINES = (
    'else if (strcasecmp_P(field, PSTR("SATweatherlat")) == 0)    settings.sat.fWeatherLat = clampSettingFloat(newValue, settings.sat.fWeatherLat, -90.0f, 90.0f);\n'
    'else if (strcasecmp_P(field, PSTR("SATweatherlon")) == 0)    settings.sat.fWeatherLon = clampSettingFloat(newValue, settings.sat.fWeatherLon, -180.0f, 180.0f);\n'
)


def read(p):
    return Path(p).read_text(encoding="utf-8", errors="replace").replace("\r\n", "\n")


def lines_with(src, pattern):
    return "\n".join(line for line in src.split("\n") if re.search(pattern, line))


def function_text(src, header_regex):
    """A top-level function: from its header line to the first line that is only '}' (optionally with a // comment)."""
    m = re.search(header_regex + r".*?^\}[^\n]*\n", src, re.S | re.M)
    return m.group(0) if m else ""


def setter_block(ss, name):
    """The `else if (... "<name>") == 0) { ... }` block of updateSetting(), from its first line to the closing brace at two spaces."""
    m = re.search(r'^  else if \(strcasecmp_P\(field, PSTR\("%s"\)\)\s*==\s*0\) \{\n.*?^  \}[^\n]*\n(?=(?:#[^\n]*\n)?  else if \()' % name, ss, re.S | re.M)
    return m.group(0) if m else ""


LOC_KEYS = r'(locationlat|locationlon|SATweatherlat|SATweatherlon)'

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#ifdef _MSC_VER
#define strcasecmp _stricmp
#else
#include <strings.h>
#endif
#define PSTR(x) x
#define F(x) x
#define DebugTf(...) ((void)0)
#define DebugTln(...) ((void)0)
#define constrain(a, lo, hi) ((a) < (lo) ? (lo) : ((a) > (hi) ? (hi) : (a)))
#define EVALBOOLEAN(x) (strcasecmp((x), "true") == 0 || strcmp((x), "1") == 0 || strcasecmp((x), "on") == 0)
#define HAS_REMOTE_TELEMETRY 1
static int strcasecmp_P(const char* a, const char* b) { return strcasecmp(a, b); }
static std::string g_ev;             // EV_SETTING items in order: "field=value;"
static void remoteTelemetryEvSetting(const char* f, const char* v) { g_ev += std::string(f) + "=" + v + ";"; }
static int g_moved = 0;              // weatherLocationChanged() calls
static int g_bumps = 0;              // remoteTelemetryLocationChanged() calls: the device record generation (ADR-337)
static void remoteTelemetryLocationChanged() { g_bumps++; }
%WEATHER_STUB%
struct File { std::string out; };
static std::string g_ini;
static void writeJsonFloatKV(File&, const char* key, float value, unsigned decimals = 2) {
  char b[40]; snprintf(b, sizeof b, "%.*f", (int)decimals, (double)value); g_ini += std::string(key) + "=" + b + ";";
}
%LOCTYPE%
struct SatLegacy { float fWeatherLat = 0.0f, fWeatherLon = 0.0f; };   // only the code from before the change reads these
struct UiS { bool bLocationOptOut = false; };
struct Sett { LocationSection location; UiS ui; SatLegacy sat; };
static Sett settings;
static bool g_loadingSettingsFile = false;
static bool g_sawLocationLat = false, g_sawLocationLon = false;
"""

MAIN = r"""
static void updateLocation(const char* field, const char* newValue) {
  const float locLatWas = settings.location.fLat, locLonWas = settings.location.fLon;
  bool locationCleared = false;
  (void)locationCleared; (void)locLatWas; (void)locLonWas;
  if (false) {}
%CASCADE%
  else { return; }
  locationChangedApply(locLatWas, locLonWas, locationCleared);
}
static void state(const char* tag) {
  printf("%s lat=%.5f lon=%.5f optout=%d moved=%d bumps=%d ev=[%s] oldlat=%.5f\n", tag, (double)settings.location.fLat, (double)settings.location.fLon,
         (int)settings.ui.bLocationOptOut, g_moved, g_bumps, g_ev.c_str(), (double)settings.sat.fWeatherLat);
  g_ev.clear();
}
static void writeIni() {
  File file;
  g_ini.clear();
%WRITER%
  printf("ini [%s]\n", g_ini.c_str());
}
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    if (a == "reset") { g_sawLocationLat = false; g_sawLocationLon = false; g_loadingSettingsFile = false; continue; }
    if (a == "write") { writeIni(); continue; }
    size_t c = a.find(':'), q = a.find('=');
    std::string mode = a.substr(0, c), key = a.substr(c + 1, q - c - 1), val = a.substr(q + 1);
    g_loadingSettingsFile = (mode == "load");
    updateLocation(key.c_str(), val.c_str());
    g_loadingSettingsFile = false;
    state(a.c_str());
  }
  return 0;
}
"""

OLD_MAIN = r"""
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    size_t q = a.find('='); std::string key = a.substr(0, q), val = a.substr(q + 1);
    const char* field = key.c_str(); const char* newValue = val.c_str();
    if (false) {}
%OLD%
  }
  printf("lat=%.5f lon=%.5f\n", (double)settings.sat.fWeatherLat, (double)settings.sat.fWeatherLon);
  return 0;
}
"""


def cut(ss, header_regex, stub):
    text = function_text(ss, header_regex)
    return text if text else stub


def loc_type_source():
    if LOCTYPES.exists():
        return '#include "%s"' % LOCTYPES.as_posix()
    return "struct LocationSection { float fLat = 0.0f, fLon = 0.0f; };   // Locationtypes.h does not exist (code from before the change)"


def build_p1(mutate=None, helper=None):
    ss = read(SS)
    weather = "static void weatherLocationChanged() { g_moved++; }"   # counts the calls; code without a hook never calls it
    clamp = cut(ss, r"^static float clampSettingFloat\(", "")
    blocked = cut(ss, r"^static bool locationPlaceBlocked\(", "static bool locationPlaceBlocked(const char*) { return false; }   // not in the source")
    apply_fn = cut(ss, r"^static void locationChangedApply\(", "static void locationChangedApply(float, float, bool) { }   // not in the source")
    cascade = "".join(setter_block(ss, k) for k in ("locationlat", "locationlon", "SATweatherlat", "SATweatherlon"))
    optout = setter_block(ss, "ui_locationoptout") or lines_with(ss, r'PSTR\("ui_locationoptout"\)\)\s*==\s*0\)')   # the one-line form is the code from before
    cascade += "\n" + optout
    writer = lines_with(ss, r'writeJsonFloatKV\(file, F\("%s"\)' % LOC_KEYS)
    if mutate:
        cascade, writer, apply_fn = mutate(cascade, writer, apply_fn)
    if helper:   # (old, new) text inside the opt-out helper
        assert blocked.count(helper[0]) == 1, "mutant anchor not found exactly once: " + helper[0][:70]
        blocked = blocked.replace(helper[0], helper[1])
    src = STUBS.replace("%WEATHER_STUB%", weather).replace("%LOCTYPE%", loc_type_source())
    src += "\n" + clamp + "\n" + blocked + "\n" + apply_fn + "\n"
    src += MAIN.replace("%CASCADE%", cascade).replace("%WRITER%", writer)
    return src


_tmp = None
_exes = {}


def compile_text(tag, text):
    cpp = _tmp / ("%s.cpp" % tag)
    cpp.write_text(text, encoding="utf-8")
    return compile_cpp(cpp, _tmp / ("%s.exe" % tag if os.name == "nt" else tag))


def build_old_program():
    ss = read(SS)
    clamp = function_text(ss, r"^static float clampSettingFloat\(")
    if not clamp:
        clamp = ("static float clampSettingFloat(const char* n, float cur, float lo, float hi) "
                 "{ float v = strtof(n, nullptr); return std::isfinite(v) ? constrain(v, lo, hi) : cur; }")
    stubs = STUBS.replace("%WEATHER_STUB%", "").replace("%LOCTYPE%", "struct LocationSection { float fLat = 0.0f, fLon = 0.0f; };")
    return stubs + "\n" + clamp + "\n" + OLD_MAIN.replace("%OLD%", OLD_PARSER_LINES)


def setUpModule():
    global _tmp
    _tmp = Path(tempfile.mkdtemp(prefix="loc3341_"))
    exe = compile_text("p1", build_p1())
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    _exes["p1"] = exe
    _exes["old"] = compile_text("old", build_old_program())


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(exe, *tokens):
    return subprocess.run([str(exe)] + list(tokens), capture_output=True, text=True, check=True).stdout.strip().split("\n")


def parse_state(line):
    d = dict(re.findall(r"(\w+)=([^\s\[]+)", line.split(" ", 1)[1]))
    d["ev"] = re.search(r"ev=\[([^\]]*)\]", line).group(1)
    return d


def states(exe, *tokens):
    return [parse_state(l) for l in run(exe, *tokens) if not l.startswith("ini ")]


def last(exe, *tokens):
    return states(exe, *tokens)[-1]


def ini_of(*tokens):
    out = run(_exes["p1"], *tokens, "write")
    ini = [l for l in out if l.startswith("ini ")][-1]
    return dict(kv.split("=") for kv in re.search(r"\[(.*)\]", ini).group(1).split(";") if kv)


def near(testcase, got, want, places=4):
    testcase.assertAlmostEqual(float(got), want, places=places)


class Setter(unittest.TestCase):
    """P1: the real setter lines, the real clamp, the real locationChangedApply()."""

    def test_new_keys_set_the_location(self):
        s = last(_exes["p1"], "set:locationlat=52.37", "set:locationlon=4.89")
        near(self, s["lat"], 52.37)
        near(self, s["lon"], 4.89)

    def test_rest_alias_in_lower_case_sets_the_location(self):
        s = last(_exes["p1"], "set:satweatherlat=51.5", "set:satweatherlon=5.1")
        near(self, s["lat"], 51.5)
        near(self, s["lon"], 5.1)

    def test_mqtt_command_name_sets_the_location(self):
        s = last(_exes["p1"], "set:SATweatherlat=48.2", "set:SATweatherlon=16.37")
        near(self, s["lat"], 48.2)
        near(self, s["lon"], 16.37)

    def test_clamp_is_kept(self):
        s = last(_exes["p1"], "set:locationlat=95", "set:locationlon=-200")
        near(self, s["lat"], 90.0)
        near(self, s["lon"], -180.0)

    def test_new_key_wins_when_it_comes_first(self):
        s = last(_exes["p1"], "reset", "load:locationlat=52.4", "load:SATweatherlat=10.0")
        near(self, s["lat"], 52.4)

    def test_new_key_wins_when_it_comes_last(self):
        s = last(_exes["p1"], "reset", "load:SATweatherlat=10.0", "load:locationlat=52.4")
        near(self, s["lat"], 52.4)

    def test_new_key_wins_per_axis(self):
        s = last(_exes["p1"], "reset", "load:locationlat=52.4", "load:SATweatherlat=10.0", "load:SATweatherlon=7.5", "load:locationlon=4.9")
        near(self, s["lat"], 52.4)
        near(self, s["lon"], 4.9)

    def test_file_with_old_keys_only_is_read(self):
        s = last(_exes["p1"], "reset", "load:SATweatherlat=52.37021", "load:SATweatherlon=4.89")
        near(self, s["lat"], 52.37021, 5)
        near(self, s["lon"], 4.89)

    def test_one_axis_new_other_axis_old(self):
        s = last(_exes["p1"], "reset", "load:locationlat=52.4", "load:SATweatherlon=4.9")
        near(self, s["lat"], 52.4)
        near(self, s["lon"], 4.9)

    def test_old_name_at_runtime_is_not_blocked_by_the_file(self):
        s = last(_exes["p1"], "reset", "load:locationlat=52.4", "set:satweatherlat=48.0")
        near(self, s["lat"], 48.0)

    def test_opt_out_clears_the_location(self):
        st = states(_exes["p1"], "set:locationlat=52.4", "set:locationlon=4.9", "set:ui_locationoptout=true")
        near(self, st[1]["lat"], 52.4)                       # the location was set before the opt-out
        s = st[2]
        near(self, s["lat"], 0.0)
        near(self, s["lon"], 0.0)
        self.assertEqual(s["optout"], "1")

    def test_opt_out_clears_through_the_old_name_too(self):
        st = states(_exes["p1"], "set:satweatherlat=52.4", "set:satweatherlon=4.9", "set:ui_locationoptout=true")
        near(self, st[1]["lat"], 52.4)
        near(self, st[1]["lon"], 4.9)
        near(self, st[2]["lat"], 0.0)
        near(self, st[2]["lon"], 0.0)

    def test_opt_out_while_loading_the_file_clears_it(self):
        st = states(_exes["p1"], "reset", "load:locationlat=52.4", "load:locationlon=4.9", "load:ui_locationoptout=true")
        near(self, st[1]["lat"], 52.4)
        near(self, st[2]["lat"], 0.0)
        near(self, st[2]["lon"], 0.0)

    def test_a_file_with_the_opt_out_first_drops_its_place(self):
        # writeSettings() puts ui_locationoptout before locationlat; an upgrade file can hold both (the old firmware left the place)
        st = states(_exes["p1"], "reset", "load:ui_locationoptout=true", "load:locationlat=52.4", "load:locationlon=4.9")
        for s_ in st[1:]:
            near(self, s_["lat"], 0.0)
            near(self, s_["lon"], 0.0)
        self.assertEqual(st[-1]["optout"], "1")

    def test_the_file_gives_the_same_result_in_either_line_order(self):
        a = last(_exes["p1"], "reset", "load:ui_locationoptout=true", "load:locationlat=52.4", "load:locationlon=4.9")
        b = last(_exes["p1"], "reset", "load:locationlat=52.4", "load:locationlon=4.9", "load:ui_locationoptout=true")
        self.assertEqual((a["lat"], a["lon"], a["optout"]), (b["lat"], b["lon"], b["optout"]))

    def test_old_keys_in_a_file_with_the_opt_out_are_dropped_as_well(self):
        s_ = last(_exes["p1"], "reset", "load:ui_locationoptout=true", "load:SATweatherlat=52.4", "load:SATweatherlon=4.9")
        near(self, s_["lat"], 0.0)
        near(self, s_["lon"], 0.0)

    def test_a_place_write_while_opted_out_is_ignored_on_every_path(self):
        # REST (lower case alias), MQTT command (SATweatherlat) and the new keys all reach the same setters
        for key in ("locationlat", "satweatherlat", "SATweatherlat"):
            st = states(_exes["p1"], "set:locationlat=52.4", "set:ui_locationoptout=true", "set:%s=48.0" % key)
            near(self, st[2]["lat"], 0.0)
            near(self, st[2]["lon"], 0.0)
            self.assertEqual(st[2]["optout"], "1", key)

    def test_the_ui_order_sets_the_place(self):
        # v2.js locSave() after the change: the opt-out is cleared FIRST, then latitude and longitude
        st = states(_exes["p1"], "set:locationlat=52.4", "set:ui_locationoptout=true", "set:ui_locationoptout=false",
                    "set:satweatherlat=48.0", "set:satweatherlon=5.1")
        near(self, st[-1]["lat"], 48.0)
        near(self, st[-1]["lon"], 5.1)
        self.assertEqual(st[-1]["optout"], "0")

    def test_the_order_of_the_dialog_before_the_change_loses_the_place(self):
        # latitude, longitude, then the opt-out false: the two writes are ignored. This is why the UI posts the opt-out first.
        st = states(_exes["p1"], "set:locationlat=52.4", "set:ui_locationoptout=true", "set:satweatherlat=48.0", "set:satweatherlon=5.1",
                    "set:ui_locationoptout=false")
        near(self, st[-1]["lat"], 0.0)
        self.assertEqual(st[-1]["optout"], "0")

    def test_a_retained_write_delivered_again_after_opting_out_again_leaves_it_out(self):
        # a retained set/<node>/sat/weather_lat is delivered at every reconnect; it must never end or beat the opt-out
        st = states(_exes["p1"], "set:ui_locationoptout=true", "set:locationlat=48.0", "set:ui_locationoptout=false", "set:locationlat=48.0",
                    "set:ui_locationoptout=true", "set:locationlat=48.0")
        near(self, st[3]["lat"], 48.0)                 # the place that the user chose after switching the opt-out off
        near(self, st[4]["lat"], 0.0)                  # the opt-out empties it
        near(self, st[5]["lat"], 0.0)                  # the re-delivered write changes nothing
        self.assertEqual(st[5]["optout"], "1")

    def test_writing_zero_while_opted_out_changes_nothing(self):
        st = states(_exes["p1"], "set:locationlat=52.4", "set:ui_locationoptout=true", "set:satweatherlat=0")
        self.assertEqual(st[2]["optout"], "1")
        near(self, st[2]["lat"], 0.0)
        self.assertEqual(st[2]["moved"], st[1]["moved"])   # no weather hook for a write that was ignored

    def test_opt_out_false_does_not_bring_the_location_back(self):
        st = states(_exes["p1"], "set:locationlat=52.4", "set:ui_locationoptout=true", "set:ui_locationoptout=false")
        near(self, st[0]["lat"], 52.4)
        near(self, st[2]["lat"], 0.0)
        self.assertEqual(st[2]["optout"], "0")


class Hooks(unittest.TestCase):
    """The weather hook and the EV_SETTING items of the opt-out clearing."""

    def test_a_change_calls_the_weather_hook_once(self):
        s = last(_exes["p1"], "set:locationlat=52.4")
        self.assertEqual(s["moved"], "1")

    def test_a_second_change_calls_it_again(self):
        s = last(_exes["p1"], "set:locationlat=52.4", "set:locationlon=4.9")
        self.assertEqual(s["moved"], "2")

    def test_the_same_value_calls_nothing(self):
        s = last(_exes["p1"], "set:locationlat=52.4", "set:locationlat=52.4")
        self.assertEqual(s["moved"], "1")

    def test_the_alias_calls_the_hook_as_well(self):
        s = last(_exes["p1"], "set:satweatherlat=52.4")
        self.assertEqual(s["moved"], "1")

    def test_opt_out_sends_the_two_location_items_under_the_wire_names(self):
        s = last(_exes["p1"], "set:locationlat=52.4", "set:locationlon=4.9", "set:ui_locationoptout=true")
        self.assertEqual(s["ev"], "SATweatherlat=0;SATweatherlon=0;")
        self.assertEqual(s["moved"], "3")

    def test_a_change_bumps_the_device_record_generation_once_on_every_path(self):
        # ADR-337 decision 2: web UI and REST (the new keys and the alias), MQTT command (SATweatherlat), file load, opt-out
        for key in ("locationlat", "satweatherlat", "SATweatherlat"):
            self.assertEqual(last(_exes["p1"], "set:%s=52.4" % key)["bumps"], "1", key)
        self.assertEqual(last(_exes["p1"], "set:locationlat=52.4", "set:locationlon=4.9")["bumps"], "2")
        self.assertEqual(last(_exes["p1"], "reset", "load:locationlat=52.4")["bumps"], "1")

    def test_the_opt_out_that_empties_a_place_bumps_the_generation(self):
        s = last(_exes["p1"], "set:locationlat=52.4", "set:locationlon=4.9", "set:ui_locationoptout=true")
        self.assertEqual(s["bumps"], s["moved"])
        self.assertEqual(s["bumps"], "3")

    def test_no_change_no_bump(self):
        self.assertEqual(last(_exes["p1"], "set:locationlat=52.4", "set:locationlat=52.4")["bumps"], "1")
        self.assertEqual(last(_exes["p1"], "set:ui_locationoptout=true")["bumps"], "0")
        # a write that is ignored while opted out, and a 0 written while opted out, change nothing
        self.assertEqual(last(_exes["p1"], "set:ui_locationoptout=true", "set:locationlat=48.0", "set:satweatherlat=0")["bumps"], "0")

    def test_opt_out_with_no_location_sends_no_location_items(self):
        s = last(_exes["p1"], "set:ui_locationoptout=true")
        self.assertEqual(s["ev"], "")
        self.assertEqual(s["moved"], "0")


class Writer(unittest.TestCase):
    """P1w: the four writer lines, and the parser of the release before this change."""

    def test_both_pairs_are_written_at_four_decimals(self):
        # coordinator order 2026-12-12 (architect second read of TASK-3423): 4 decimals, about 11 m, on all four lines
        ini = ini_of("set:locationlat=52.37021", "set:locationlon=4.89123")
        self.assertEqual(ini, {"locationlat": "52.3702", "locationlon": "4.8912", "SATweatherlat": "52.3702", "SATweatherlon": "4.8912"})

    def test_a_place_posted_with_more_decimals_is_accepted_and_the_file_keeps_four(self):
        ini = ini_of("set:locationlat=-33.868820", "set:locationlon=151.209296")
        self.assertEqual(ini, {"locationlat": "-33.8688", "locationlon": "151.2093", "SATweatherlat": "-33.8688", "SATweatherlon": "151.2093"})

    def test_the_text_is_the_float_printed_with_four_decimals_for_every_longitude(self):
        # the recorder reads this text: it has to be %.4f of the float32 in RAM, also for |lon| >= 128.15 where five decimals showed
        # float32 noise; and the text has to read back to the very same float32 (poc-dev: half a float32 step is below half a 4-decimal step)
        import random
        import struct
        rnd = random.Random(3341)
        vals = ["%.6f" % rnd.uniform(-90.0, 90.0) for _ in range(150)] + ["%.6f" % rnd.uniform(-180.0, 180.0) for _ in range(150)]
        lat_vals, lon_vals = vals[:150], vals[150:]
        f32 = lambda v: struct.unpack("f", struct.pack("f", float(v)))[0]
        toks = []
        for a, b in zip(lat_vals, lon_vals):
            toks += ["reset", "set:locationlat=" + a, "set:locationlon=" + b, "write"]
        out = run(_exes["p1"], *toks)
        inis = [dict(kv.split("=") for kv in re.search(r"\[(.*)\]", l).group(1).split(";") if kv) for l in out if l.startswith("ini ")]
        self.assertEqual(len(inis), 150)
        back = []
        for ini, a, b in zip(inis, lat_vals, lon_vals):
            self.assertEqual(ini["locationlat"], "%.4f" % f32(a), a)
            self.assertEqual(ini["locationlon"], "%.4f" % f32(b), b)
            self.assertEqual(ini["SATweatherlat"], ini["locationlat"])
            self.assertEqual(ini["SATweatherlon"], ini["locationlon"])
            back += ["reset", "load:locationlat=" + ini["locationlat"], "load:locationlon=" + ini["locationlon"]]
        for s, a, b in zip(states(_exes["p1"], *back)[1::2], lat_vals, lon_vals):
            self.assertAlmostEqual(float(s["lat"]), f32(a), places=4)
            self.assertAlmostEqual(float(s["lon"]), f32(b), places=4)

    def test_a_downgrade_reads_the_same_location(self):
        ini = ini_of("set:locationlat=52.37021", "set:locationlon=4.89123")
        tokens = ["%s=%s" % (k, v) for k, v in ini.items()]
        out = run(_exes["old"], *tokens)[-1]
        d = dict(re.findall(r"(\w+)=(\S+)", out))
        near(self, d["lat"], 52.37021, 4)
        near(self, d["lon"], 4.89123, 4)

    def test_the_file_the_fix_writes_reads_back_to_the_same_location(self):
        ini = ini_of("set:locationlat=52.37021", "set:locationlon=4.89123")
        tokens = ["reset"] + ["load:%s=%s" % (k, v) for k, v in ini.items()]
        s = last(_exes["p1"], *tokens)
        near(self, s["lat"], 52.3702, 4)
        near(self, s["lon"], 4.8912, 4)

    def test_writing_what_was_read_gives_the_same_file(self):
        ini = ini_of("set:locationlat=-33.868820", "set:locationlon=151.209296")
        again = ini_of("reset", *["load:%s=%s" % (k, v) for k, v in ini.items()])
        self.assertEqual(again, ini)

    def test_the_old_parser_lines_are_the_ones_at_e737f1596(self):
        try:
            old = subprocess.run(["git", "-C", str(REPO), "show", "e737f1596:src/OTGW-firmware/settingStuff.ino"], capture_output=True,
                                 text=True, check=True).stdout.replace("\r\n", "\n")
        except (OSError, subprocess.CalledProcessError):
            self.skipTest("e737f1596 is not in this clone")
        for line in OLD_PARSER_LINES.strip().split("\n"):
            self.assertIn(re.sub(r"\s+", " ", line), re.sub(r"[ \t]+", " ", old))


class Wire(unittest.TestCase):
    """P2: the real RemoteTelemetrySnapshot.h."""

    P2 = r"""
#include <cstdio>
#include <cstring>
#include <string>
#include "%HDR%"
static std::string g_out;
static void emit(const char* k, const char* v) { g_out += std::string(rtel::locationWireName(k)) + "=" + v + ";"; }
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    if (a.rfind("wire:", 0) == 0) { printf("%s\n", rtel::locationWireName(a.c_str() + 5)); continue; }
    // snap:key=val,key=val: the snapshot loop of remoteTelemetrySettingsSnapshot()
    rtel::SnapshotLocation loc;
    g_out.clear();
    std::string s = a.substr(5); size_t pos = 0;
    while (pos < s.size()) {
      size_t e = s.find(',', pos); if (e == std::string::npos) e = s.size();
      std::string kv = s.substr(pos, e - pos); size_t q = kv.find('=');
      std::string k = kv.substr(0, q), v = kv.substr(q + 1);
      if (!loc.hold(k.c_str(), v.c_str())) emit(k.c_str(), v.c_str());
      pos = e + 1;
    }
    loc.release([](const char* k, const char* v) { emit(k, v); });
    printf("%s\n", g_out.c_str());
  }
  return 0;
}
"""

    @classmethod
    def setUpClass(cls):
        cls.exe = compile_text("p2", cls.P2.replace("%HDR%", SNAP.as_posix())) if "locationWireName" in read(SNAP) else None

    def need(self):
        if self.exe is None:
            self.fail("RemoteTelemetrySnapshot.h has no rtel::locationWireName / SnapshotLocation (code from before the change)")

    def test_every_spelling_gets_the_old_wire_name(self):
        self.need()
        names = ["locationlat", "LocationLat", "LOCATIONLAT", "satweatherlat", "SATweatherlat", "SatWeatherLat"]
        out = run(self.exe, *["wire:" + n for n in names])
        self.assertEqual(out, ["SATweatherlat"] * len(names))
        names = ["locationlon", "LocationLon", "satweatherlon", "SATweatherlon"]
        out = run(self.exe, *["wire:" + n for n in names])
        self.assertEqual(out, ["SATweatherlon"] * len(names))

    def test_other_names_are_untouched(self):
        self.need()
        names = ["SATweatherenable", "SATweatherinterval", "_snapshot", "locationx", "ui_locationoptout", "latitude", "locationlatx"]
        self.assertEqual(run(self.exe, *["wire:" + n for n in names]), names)

    def test_snapshot_with_both_pairs_gives_one_pair_new_values_win(self):
        self.need()
        for order in ("locationlat=52.4,locationlon=4.9,SATweatherlat=52.37021,SATweatherlon=4.89123",
                      "SATweatherlat=52.37021,SATweatherlon=4.89123,locationlat=52.4,locationlon=4.9"):
            got = run(self.exe, "snap:" + order)[0]
            self.assertEqual(sorted(x for x in got.split(";") if x), ["SATweatherlat=52.4", "SATweatherlon=4.9"], order)

    def test_snapshot_of_an_old_file_still_reports_the_old_keys(self):
        self.need()
        got = run(self.exe, "snap:SATweatherlat=52.37021,SATweatherlon=4.89123")[0]
        self.assertEqual(sorted(x for x in got.split(";") if x), ["SATweatherlat=52.37021", "SATweatherlon=4.89123"])

    def test_snapshot_with_one_new_axis_and_one_old_axis(self):
        self.need()
        got = run(self.exe, "snap:locationlat=52.4,SATweatherlat=52.37021,SATweatherlon=4.89123")[0]
        self.assertEqual(sorted(x for x in got.split(";") if x), ["SATweatherlat=52.4", "SATweatherlon=4.89123"])

    def test_snapshot_passes_every_other_line_straight_through_in_order(self):
        self.need()
        got = run(self.exe, "snap:a=1,SATweatherlat=5,b=2,locationlat=6,c=3")[0]
        self.assertEqual(got, "a=1;b=2;SATweatherlat=6;c=3;")


class Sources(unittest.TestCase):
    """The wiring that the compiled programs cannot see: the host program replaces updateSetting(), readSettings() and the telemetry
    task, so each joint is pinned in the real text."""

    def test_location_section_exists_and_is_in_the_settings(self):
        self.assertTrue(LOCTYPES.exists(), "Locationtypes.h missing")
        t = read(LOCTYPES)
        self.assertRegex(t, r"struct LocationSection\s*\{")
        self.assertRegex(t, r"float\s+fLat\s*=\s*0\.0f;")
        self.assertRegex(t, r"float\s+fLon\s*=\s*0\.0f;")
        hdr = read(FW / "OTGW-firmware.h")
        self.assertIn('#include "Locationtypes.h"', hdr)
        self.assertRegex(hdr, r"LocationSection\s+location;")

    def test_the_old_fields_are_gone_everywhere(self):
        hits = []
        for p in sorted(FW.glob("*")):
            if p.suffix in (".ino", ".h", ".cpp") and re.search(r"\bf[W]eatherL(at|on)\b", read(p)):
                hits.append(p.name)
        self.assertEqual(hits, [], "settings.sat.fWeatherLat/Lon must be replaced by settings.location everywhere")

    def test_update_setting_wiring(self):
        ss = read(SS)
        body = ss[ss.index("void updateSetting("):]
        body = body[:body.index("} // updateSetting()")]
        i_decl = body.find("const float locLatWas = settings.location.fLat")
        i_flag = body.find("bool locationCleared = false;")
        i_fp = body.find("settingsFingerprint(&settings, sizeof(settings)) == settingsFp")
        i_call = body.find("locationChangedApply(locLatWas, locLonWas, locationCleared);")
        self.assertTrue(0 <= i_decl < i_fp < i_call, "the hook must run after the no-op check, with the value from before the cascade")
        self.assertTrue(0 <= i_flag < i_fp)
        self.assertNotIn("optOutCleared", body, "a place write never ends the opt-out; only ui_locationoptout=false does")
        self.assertNotIn("locationPlaceEndsOptOut", read(SS), "a place write never ends the opt-out; only ui_locationoptout=false does")
        self.assertLess(body.find('PSTR("locationlat")'), i_fp)

    def test_read_settings_resets_the_per_load_flags(self):
        ss = read(SS)
        self.assertIn("static bool g_sawLocationLat", ss)
        self.assertIn("static bool g_sawLocationLon", ss)
        rs = ss[ss.index("void readSettings("):]
        head = rs[:rs.index("updateSetting(keyBuf")]
        self.assertIn("g_sawLocationLat = false;", head)
        self.assertIn("g_sawLocationLon = false;", head)

    def test_the_change_emit_point_goes_through_the_shared_translation(self):
        dev = read(FW / "RemoteTelemetryDevice.h")
        i = dev.index("void remoteTelemetryEvSetting(")
        body = dev[i:i + 700]
        self.assertIn("field = rtel::locationWireName(field);", body)
        self.assertLess(body.index("locationWireName"), body.index("diagRedactSetting("), "translate before the redaction")
        self.assertIn("remoteTelemetryEvSetting(key, val)", read(FW / "settingStuff.ino") + dev, "the snapshot still calls the same function")

    def test_the_snapshot_holds_old_keys_back(self):
        dev = read(FW / "RemoteTelemetryDevice.h")
        i = dev.index("static void remoteTelemetrySettingsSnapshot()")
        body = dev[i:i + 2200]
        self.assertIn("rtel::SnapshotLocation", body)
        self.assertIn(".hold(key, val)", body)
        self.assertIn(".release(", body)

    def test_no_event_ever_carries_the_new_names(self):
        for name in ("RemoteTelemetryDevice.h", "RemoteTelemetryEvents.h", "localRecording.h"):
            t = read(FW / name)
            self.assertNotRegex(t, r'"locationlat"|"locationlon"', name + " must not name the new keys as wire names")

    def test_consent_version_is_unchanged(self):
        self.assertRegex(read(FW / "RemoteTelemetryPolicy.h"), r"CONSENT_VER_CURRENT\s*=\s*1;")

    def test_rest_get_and_post(self):
        rest = read(FW / "restAPI.ino")
        wl = rest[rest.index("knownSettings"):rest.index("static bool isKnownSetting")]
        for k in ("locationlat", "locationlon", "satweatherlat", "satweatherlon"):
            self.assertIn('"%s"' % k, wl, k + " not POST-able")
            self.assertRegex(rest, r'addNum\(F\("%s"\)' % k, k + " not in GET")
        self.assertRegex(rest, r"settings\.location\.fLat")
        self.assertRegex(rest, r"settings\.location\.fLon")

    def test_mqtt_topics_and_command_names_are_unchanged(self):
        m = read(FW / "MQTTstuff.ino")
        self.assertRegex(m, r'\{\s*"weather_lat",\s*nullptr,\s*_satWeatherLatCmd\s*\}')
        self.assertRegex(m, r'\{\s*"weather_lon",\s*nullptr,\s*_satWeatherLonCmd\s*\}')
        self.assertIn('_satSetCoordinate(v, "SATweatherlat", -90.0f, 90.0f)', m)
        self.assertIn('_satSetCoordinate(v, "SATweatherlon", -180.0f, 180.0f)', m)

    def test_writer_writes_the_new_pair_first_then_the_old_pair(self):
        ss = read(SS)
        w = [m.group(1) for m in re.finditer(r'writeJsonFloatKV\(file, F\("(locationlat|locationlon|SATweatherlat|SATweatherlon)"\)', ss)]
        self.assertEqual(w, ["locationlat", "locationlon", "SATweatherlat", "SATweatherlon"])


# ---------------------------------------------------------------- mutants: each one change of the real text must turn at least one case red
def must_replace(text, old, new):
    assert text.count(old) == 1, "mutant anchor not found exactly once: " + old[:70]
    return text.replace(old, new)


def p1_failures(exe):
    """Behaviour cases of the setter and the writer for one compiled P1; returns the names that fail."""
    def lat(s):
        return float(s["lat"])
    cases = [
        ("new_first", ["reset", "load:locationlat=52.4", "load:SATweatherlat=10.0"], lambda s: abs(lat(s) - 52.4) < 1e-4),
        ("new_last", ["reset", "load:SATweatherlat=10.0", "load:locationlat=52.4"], lambda s: abs(lat(s) - 52.4) < 1e-4),
        ("alias_at_runtime", ["reset", "load:locationlat=52.4", "set:satweatherlat=48.0"], lambda s: abs(lat(s) - 48.0) < 1e-4),
        ("old_only_file", ["reset", "load:SATweatherlat=52.37021"], lambda s: abs(lat(s) - 52.37021) < 1e-4),
        ("optout_clears", ["set:locationlat=52.4", "set:locationlon=4.9", "set:ui_locationoptout=true"], lambda s: lat(s) == 0 and float(s["lon"]) == 0),
        ("optout_items", ["set:locationlat=52.4", "set:locationlon=4.9", "set:ui_locationoptout=true"], lambda s: s["ev"] == "SATweatherlat=0;SATweatherlon=0;"),
        ("hook_once", ["set:locationlat=52.4"], lambda s: s["moved"] == "1"),
        ("same_value_no_hook", ["set:locationlat=52.4", "set:locationlat=52.4"], lambda s: s["moved"] == "1" and s["bumps"] == "1"),
        ("bump_once", ["set:locationlat=52.4"], lambda s: s["bumps"] == "1"),
        ("file_drops_place_while_opted_out", ["reset", "load:ui_locationoptout=true", "load:locationlat=52.4"], lambda s: lat(s) == 0),
        ("place_write_ignored_while_opted_out", ["set:ui_locationoptout=true", "set:locationlat=52.4"], lambda s: lat(s) == 0 and s["optout"] == "1"),
        ("alias_write_ignored_while_opted_out", ["set:ui_locationoptout=true", "set:satweatherlat=52.4"], lambda s: lat(s) == 0 and s["optout"] == "1"),
        ("ui_order_sets_place", ["set:ui_locationoptout=true", "set:ui_locationoptout=false", "set:locationlat=48.0"], lambda s: abs(lat(s) - 48.0) < 1e-4),
    ]
    bad = [name for name, tokens, ok in cases if not ok(last(exe, *tokens))]
    out = run(exe, "set:locationlat=52.37021", "set:locationlon=4.89123", "write")
    ini = dict(kv.split("=") for kv in re.search(r"\[(.*)\]", [l for l in out if l.startswith("ini ")][-1]).group(1).split(";") if kv)
    if ini != {"locationlat": "52.3702", "locationlon": "4.8912", "SATweatherlat": "52.3702", "SATweatherlon": "4.8912"}:
        bad.append("writer")
    return bad


class SetterMutants(unittest.TestCase):
    def check(self, tag, mutate, helper=None):
        exe = compile_text("m_" + tag, build_p1(mutate, helper))
        self.assertEqual(p1_failures(_exes["p1"]), [], "the unmutated code must pass every case")
        self.assertTrue(p1_failures(exe), "mutant %s was not caught" % tag)

    def test_mutant_new_key_does_not_mark_itself(self):
        self.check("nomark", lambda c, w, a: (must_replace(c, "g_sawLocationLat = true;", ""), w, a))

    def test_mutant_old_name_ignored_even_at_run_time(self):
        self.check("aliasblocked", lambda c, w, a: (must_replace(c, "if (!(g_loadingSettingsFile && g_sawLocationLat) && ",
                                                                 "if (!g_sawLocationLat && "), w, a))

    def test_mutant_old_name_always_wins(self):
        self.check("oldwins", lambda c, w, a: (must_replace(c, "if (!(g_loadingSettingsFile && g_sawLocationLat) && ",
                                                            "if (true && "), w, a))

    def test_mutant_opt_out_does_not_clear(self):
        self.check("noclear", lambda c, w, a: (must_replace(c, "      settings.location.fLat = 0.0f;\n", ""), w, a))

    def test_mutant_opt_out_clear_not_reported(self):
        self.check("noreport", lambda c, w, a: (must_replace(c, "locationCleared = true;", ""), w, a))

    def test_mutant_the_opt_out_only_blocks_while_loading(self):
        self.check("loadonly", lambda c, w, a: (c, w, a), helper=("  if (!settings.ui.bLocationOptOut) return false;", "  if (!(g_loadingSettingsFile && settings.ui.bLocationOptOut)) return false;"))

    def test_mutant_the_opt_out_never_blocks(self):
        self.check("neverblocks", lambda c, w, a: (c, w, a), helper=("  if (!settings.ui.bLocationOptOut) return false;", "  return false;"))

    def test_mutant_no_weather_hook(self):
        self.check("nohook", lambda c, w, a: (c, w, must_replace(a, "  weatherLocationChanged();", "  ;")))

    def test_mutant_no_generation_bump(self):
        self.check("nobump", lambda c, w, a: (c, w, must_replace(a, "  remoteTelemetryLocationChanged();", "  ;")))

    def test_mutant_hook_on_an_unchanged_location(self):
        self.check("alwayshook", lambda c, w, a: (c, w, must_replace(a, "  if (settings.location.fLat == latWas && settings.location.fLon == lonWas) return;\n", "")))

    def test_mutant_writer_drops_the_old_keys(self):
        self.check("noold", lambda c, w, a: (c, "\n".join(l for l in w.split("\n") if "SATweather" not in l), a))

    def test_mutant_writer_new_keys_at_five_decimals(self):
        self.check("dec5", lambda c, w, a: (c, must_replace(w, 'F("locationlat"), settings.location.fLat, 4)', 'F("locationlat"), settings.location.fLat, 5)'), a))

    def test_mutant_writer_new_keys_back_at_two_decimals(self):
        self.check("dec2", lambda c, w, a: (c, must_replace(w, 'F("locationlon"), settings.location.fLon, 4)', 'F("locationlon"), settings.location.fLon)'), a))

    def test_mutant_writer_legacy_keys_at_five_decimals(self):
        self.check("legacy5", lambda c, w, a: (c, must_replace(w, 'F("SATweatherlat"), settings.location.fLat, 4)', 'F("SATweatherlat"), settings.location.fLat, 5)'), a))


class WireMutants(unittest.TestCase):
    def build(self, tag, mutate):
        h = _tmp / ("snap_%s.h" % tag)
        h.write_text(mutate(read(SNAP)), encoding="utf-8")
        return compile_text("w_" + tag, Wire.P2.replace("%HDR%", h.as_posix()))

    def failures(self, exe):
        bad = []
        if run(exe, "wire:locationlat", "wire:satweatherlon") != ["SATweatherlat", "SATweatherlon"]:
            bad.append("wire")
        if sorted(x for x in run(exe, "snap:locationlat=52.4,locationlon=4.9,SATweatherlat=1,SATweatherlon=2")[0].split(";") if x) != \
                ["SATweatherlat=52.4", "SATweatherlon=4.9"]:
            bad.append("both_pairs")
        if sorted(x for x in run(exe, "snap:SATweatherlat=1,SATweatherlon=2")[0].split(";") if x) != ["SATweatherlat=1", "SATweatherlon=2"]:
            bad.append("old_only")
        return bad

    def check(self, tag, mutate):
        self.assertEqual(self.failures(self.build("ok_" + tag, lambda t: t)), [])
        self.assertTrue(self.failures(self.build(tag, mutate)), "mutant %s was not caught" % tag)

    def test_mutant_new_names_go_out_as_they_are(self):
        self.check("nowire", lambda t: must_replace(t, 'return axis == 1 ? "SATweatherlat" : axis == 2 ? "SATweatherlon" : field;', "return field;"))

    def test_mutant_old_keys_are_not_held_back(self):
        self.check("nohold", lambda t: must_replace(t, "    return true;\n  }\n  // After the last line", "    return false;\n  }\n  // After the last line"))

    def test_mutant_old_keys_come_out_even_when_the_new_key_was_there(self):
        self.check("alwaysrelease", lambda t: must_replace(t, "if (haveOld_[i] && !sawNew_[i])", "if (haveOld_[i])"))

    def test_mutant_old_only_file_loses_its_location(self):
        self.check("neverrelease", lambda t: must_replace(t, "if (haveOld_[i] && !sawNew_[i])", "if (false)"))


if __name__ == "__main__":
    unittest.main()
