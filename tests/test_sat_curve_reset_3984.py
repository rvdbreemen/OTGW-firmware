#!/usr/bin/env python3
"""TASK-3984: 2.0.2 puts the heating curve slope back to the default 2.0 once, and the self-tune starts again.

Robert, 2026-12-30. Before TASK-3948 the self-tune counted night setback hours as "too warm" and could lower the slope down
to 0.1. A settings file without the marker SATcurvereset202 is from before that fix: the slope becomes 2.0 and the stored
window (/sat_tune.json) and step history (/sat_tune_steps.json) go. This holds for every stored slope, also with the self-tune
off (Robert, 2026-12-30: always). The marker is written with it, so it never happens twice.

The code under test is REAL, cut from the firmware sources: the setter lines and write lines of SATcoefficient,
SATcurveselftune and SATcurvereset202, clampSettingFloat(), the "[sat-curvereset-migrate:begin]" block of readSettings(), the
struct defaults of SATtypes.h, and satCurveTuneForgetStored() with satTuneFileRemove() and the two file names of
SATcontrol.ino. The host program plays the settings file and LittleFS. A real boot is for the bench.

Old-vs-fix: OTGW_SRC_DIR points at another src/OTGW-firmware. On 6f3481092 the block, the setter and the function are absent
and the reset cases go red.
Run: python tests/test_sat_curve_reset_3984.py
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
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))


def read(name):
    return (SRC / name).read_text(encoding="utf-8").replace("\r\n", "\n")


PRE = r"""
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <set>
#include <string>
#include <vector>
#include <utility>
#define PSTR(s) (s)
#define F(s) (s)
#define FPSTR(s) (s)
#define PROGMEM
#define strcasecmp_P strcasecmp
#ifdef _MSC_VER
#define strcasecmp _stricmp
#else
#include <strings.h>
#endif
#define EVALBOOLEAN(s) (strcasecmp(s, "true") == 0 || strcmp(s, "1") == 0)
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
using std::isfinite;
static void DebugTln(const char*) {}
static void DebugTf(const char*, ...) {}
struct Settings { struct { @DEFAULTS@ } sat; };
static Settings settings;
static bool settingsDirty = false;
static bool g_sawSatCurveResetKey = false;
static constexpr bool kSatCurveResetMarkerValue = true;
struct FakeFS {
  std::set<std::string> files;
  bool exists(const char* p) { return files.count(p) != 0; }
  bool remove(const char* p) { return files.erase(p) != 0; }
} LittleFS;
static int8_t _sat_tuneHistFor = 0;
static volatile bool _sat_tuneManualPending = false;
static void satCurveTuneNoteManualChange() { _sat_tuneManualPending = true; }
@TUNER@
typedef std::vector<std::pair<std::string, std::string>> File;
static void writeJsonBoolKV(File& f, const char* k, bool v) { f.push_back({k, v ? "true" : "false"}); }
static void writeJsonFloatKV(File& f, const char* k, float v, int = 2) {
  char b[16]; snprintf(b, sizeof b, "%.2f", v); f.push_back({k, b});
}
@CLAMP@
static void updateSetting(const char* field, const char* newValue) {
  if (false) {}
@SETTERS@
}
static void writeSettings(File& file) {
@WRITERS@
}
static void readSettings(const File& file) {
  settings = Settings();
  settingsDirty = false;
  g_sawSatCurveResetKey = false;
  for (auto& kv : file) updateSetting(kv.first.c_str(), kv.second.c_str());
@MIGRATE@
}
static bool hasKey(const File& f, const char* k) { for (auto& kv : f) if (kv.first == k) return true; return false; }
static void show(const char* tag, const File& f) {
  printf("%s slope=%.2f dirty=%d marker=%d window=%d steps=%d reload=%d empty=%d\n", tag, settings.sat.fHeatingCurveCoeff, settingsDirty ? 1 : 0,
         hasKey(f, "SATcurvereset202") ? 1 : 0, LittleFS.exists("/sat_tune.json") ? 1 : 0, LittleFS.exists("/sat_tune_steps.json") ? 1 : 0,
         _sat_tuneHistFor == -1 ? 1 : 0, _sat_tuneManualPending ? 1 : 0);
}
// arguments: the settings file as key=value, "-" = a new install; then the actions "boot" (load, and save when dirty), "tune=X" (the
// self-tune stores a slope and writes its two files) and "set=X" (the user stores a slope)
int main(int argc, char** argv) {
  File f;
  LittleFS.files = {"/sat_tune.json", "/sat_tune_steps.json", "/settings.ini"};
  int n = 0;
  for (int i = 1; i < argc; i++) {
    std::string a = argv[i];
    const size_t eq = a.find('=');
    const std::string k = a.substr(0, eq), v = eq == std::string::npos ? "" : a.substr(eq + 1);
    if (a == "-") { settings = Settings(); writeSettings(f); }
    else if (a == "boot") {
      _sat_tuneHistFor = 0; _sat_tuneManualPending = false;
      readSettings(f);
      char tag[16]; snprintf(tag, sizeof tag, "boot%d", ++n); show(tag, f);
      if (settingsDirty) { f.clear(); writeSettings(f); }
    }
    else if (k == "tune" || k == "set") {
      updateSetting("SATcoefficient", v.c_str());
      if (k == "tune") { LittleFS.files.insert("/sat_tune.json"); LittleFS.files.insert("/sat_tune_steps.json"); }
      f.clear(); writeSettings(f);
    }
    else f.push_back({k, v});
  }
  printf("other_file slope=0 dirty=0 marker=0 window=0 steps=0 reload=0 empty=%d\n", LittleFS.exists("/settings.ini") ? 1 : 0);
  return 0;
}
"""

KEYS = r"SAT(?:coefficient|curveselftune|curvereset202)"


def build():
    ss, sc, ty = read("settingStuff.ino"), read("SATcontrol.ino"), read("SATtypes.h")
    coeff = re.search(r"^\s*float\s+fHeatingCurveCoeff\s*=\s*([0-9.]+)f\s*;", ty, re.M)
    tune = re.search(r"^\s*bool\s+bCurveSelfTune\s*=\s*(\w+)\s*;", ty, re.M)
    clamp = re.search(r"^static float clampSettingFloat\(.*?^}\n", ss, re.S | re.M)
    assert coeff and tune and clamp, "a default or clampSettingFloat() not found"
    # one setter = its own "else if" up to the next one
    setters = "".join(m.group(0) for m in re.finditer(
        r'^  else if \(strcasecmp_P\(field, PSTR\("' + KEYS + r'"\)\).*?(?=^  else if )', ss, re.S | re.M))
    writers = "\n".join(l for l in ss.split("\n") if re.search(r'^  writeJson\w+KV\(file, F\("' + KEYS + r'"\)', l))
    assert 'PSTR("SATcoefficient")' in setters and 'PSTR("SATcurveselftune")' in setters, "setter not found"
    assert 'F("SATcoefficient")' in writers and 'F("SATcurveselftune")' in writers, "writer not found"
    blk = re.search(r"// \[sat-curvereset-migrate:begin\][^\n]*\n(.*?)// \[sat-curvereset-migrate:end\]", ss, re.S)
    tuner = "".join(re.search(r"^static const char %s\[\].*?\n" % n, sc, re.M).group(0) for n in ("SAT_CT_FILE", "SAT_CT_HIST_FILE"))
    for sig in (r"static void satTuneFileRemove\(\)", r"void satCurveTuneForgetStored\(\)"):
        m = re.search(r"^" + sig + r"\n\{.*?^}\n", sc, re.S | re.M)
        tuner += m.group(0) if m else ""
    return (PRE.replace("@DEFAULTS@", "float fHeatingCurveCoeff = %sf; bool bCurveSelfTune = %s;" % (coeff.group(1), tune.group(1)))
               .replace("@TUNER@", tuner).replace("@CLAMP@", clamp.group(0)).replace("@SETTERS@", setters)
               .replace("@WRITERS@", writers).replace("@MIGRATE@", blk.group(1) if blk else "  // no reset in this source"))


_tmp = None
_exe = None


def setUpModule():
    global _tmp, _exe
    _tmp = Path(tempfile.mkdtemp(prefix="sat_curve_reset_"))
    cpp = _tmp / "t.cpp"
    cpp.write_text(build(), encoding="utf-8")
    _exe = compile_cpp(cpp, _tmp / ("t.exe" if os.name == "nt" else "t"))
    if _exe is None:
        raise unittest.SkipTest("no host C++ compiler")


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(*args):
    out = subprocess.run([str(_exe), *args], capture_output=True, text=True, check=True).stdout
    res = {}
    for line in out.splitlines():
        tag, *kv = line.split()
        res[tag] = {k: float(v) for k, v in (x.split("=") for x in kv)}
    return res


OLD = ("SATcoefficient=0.10", "SATcurveselftune=true")   # a file of 2.0.1: no marker


class CurveReset(unittest.TestCase):
    def test_the_first_boot_resets_the_slope_and_the_self_tune(self):
        r = run(*OLD, "boot")
        b = r["boot1"]
        self.assertEqual((b["slope"], b["dirty"]), (2.0, 1), "the default, and a deferred save")
        self.assertEqual((b["window"], b["steps"]), (0, 0), "both files of the self-tune are gone")
        self.assertEqual((b["reload"], b["empty"]), (1, 1), "a tuner that runs drops what it holds in RAM too")
        self.assertEqual(r["other_file"]["empty"], 1, "no other file is touched")

    def test_the_second_boot_changes_nothing(self):
        b = run(*OLD, "boot", "boot")["boot2"]
        self.assertEqual((b["slope"], b["dirty"], b["marker"]), (2.0, 0, 1))

    def test_what_the_self_tune_does_after_the_reset_stays(self):
        b = run(*OLD, "boot", "tune=1.80", "boot", "boot")
        for n in ("boot2", "boot3"):
            self.assertEqual((b[n]["slope"], b[n]["dirty"], b[n]["window"], b[n]["steps"]), (1.8, 0, 1, 1), n)

    def test_a_slope_the_user_sets_after_the_reset_stays(self):
        b = run(*OLD, "boot", "set=0.60", "boot")["boot2"]
        self.assertEqual((b["slope"], b["dirty"]), (0.6, 0))

    def test_every_stored_slope_is_reset(self):
        for v in ("0.60", "1.40", "2.00", "3.50"):
            with self.subTest(slope=v):
                b = run("SATcoefficient=" + v, "SATcurveselftune=true", "boot")["boot1"]
                self.assertEqual((b["slope"], b["window"], b["steps"]), (2.0, 0, 0))

    def test_with_the_self_tune_off_it_happens_too_and_once(self):
        r = run("SATcoefficient=0.60", "SATcurveselftune=false", "boot", "set=0.60", "boot")
        self.assertEqual((r["boot1"]["slope"], r["boot1"]["window"], r["boot1"]["steps"], r["boot1"]["dirty"]), (2.0, 0, 0, 1))
        self.assertEqual((r["boot2"]["slope"], r["boot2"]["dirty"], r["boot2"]["marker"]), (0.6, 0, 1), "the user sets it again: it stays")

    def test_the_marker_counts_wherever_it_is_in_the_file(self):
        self.assertEqual(run("SATcurvereset202=true", "SATcoefficient=0.60", "boot")["boot1"]["slope"], 0.6)
        self.assertEqual(run("SATcoefficient=0.60", "SATcurvereset202=true", "boot")["boot1"]["slope"], 0.6)

    def test_a_file_without_the_self_tune_key(self):
        self.assertEqual(run("SATcoefficient=0.60", "boot")["boot1"]["slope"], 2.0)

    def test_a_new_install_has_the_marker_at_once(self):
        b = run("-", "boot")["boot1"]
        self.assertEqual((b["slope"], b["dirty"], b["marker"], b["window"]), (2.0, 0, 1, 1))

    def test_the_block_uses_the_default_of_the_struct(self):
        d = re.search(r"float\s+fHeatingCurveCoeff\s*=\s*([0-9.]+f)", read("SATtypes.h")).group(1)
        self.assertIn("settings.sat.fHeatingCurveCoeff = %s;" % d, read("settingStuff.ino"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
