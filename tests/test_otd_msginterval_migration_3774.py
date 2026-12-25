#!/usr/bin/env python3
"""TASK-3774 (ADR-378): a stored MI= of 100, the old default, becomes 1000 once; every other value stays.

Every save wrote OTDmsginterval, so a stored 100 cannot be told from a choice. The marker key OTDmsginterval1000 says that the change was done;
a 100 that is set after it stays.

REAL code: the setter lines, the writer lines, the migration block of readSettings() and the default in OTDirecttypes.h, with the harness of
tests/test_otd_oh_default_migration.py. FAKE: the file (a list of keys and values). Not covered: LittleFS and the deferred save itself.
Old-vs-fix: run this file on a tree from before the change; there is no migration block and the default is 100.
Run: python tests/test_otd_msginterval_migration_3774.py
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
import test_otd_oh_default_migration as oh  # noqa: E402

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <utility>
#include <vector>
#define PSTR(s) (s)
#define F(s) (s)
#define strcasecmp_P strcasecmp
#ifdef _MSC_VER
#define strcasecmp _stricmp
#endif
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
static void DebugTln(const char*) {}
struct Settings { struct { @DEFAULT@ } otd; };
static Settings settings;
static bool settingsDirty = false, g_sawOtdMsgIntervalMarkerKey = false;
static constexpr bool kOtdOhMarkerValue = true;
typedef std::vector<std::pair<std::string, std::string>> File;
static void writeJsonBoolKV(File& f, const char* k, bool v) { f.push_back({k, v ? "true" : "false"}); }
static void writeJsonIntKV(File& f, const char* k, int v) { f.push_back({k, std::to_string(v)}); }
static void updateSetting(const char* field, const char* newValue) {
  if (false) {}
@SETTERS@
}
static void writeSettings(File& file) {
@WRITERS@
}
static void readSettings(const File& file) {
  settings = Settings(); settingsDirty = false; g_sawOtdMsgIntervalMarkerKey = false;
  for (auto& kv : file) updateSetting(kv.first.c_str(), kv.second.c_str());
@MIGRATE@
}
static void boot(const char* tag, File& f) {   // read, then the deferred save when something changed
  readSettings(f); printf("%s=%u,%d ", tag, (unsigned)settings.otd.iMsgInterval, settingsDirty ? 1 : 0);
  if (settingsDirty) { f.clear(); writeSettings(f); }
}
// argv[1]: the stored value or "none"; argv[2]: "marker" or "-"; argv[3]: a value set between the two boots, or "-"
int main(int, char** argv) {
  File f;
  if (strcmp(argv[1], "none")) f.push_back({"OTDmsginterval", argv[1]});
  if (!strcmp(argv[2], "marker")) f.push_back({"OTDmsginterval1000", "true"});
  boot("first", f);
  if (strcmp(argv[3], "-")) { updateSetting("OTDmsginterval", argv[3]); f.clear(); writeSettings(f); }
  boot("second", f);
  return 0;
}
"""


def build():
    ss, ty = oh.read(oh.SS), oh.read(oh.TYPES)
    m = re.search(r"^\s*uint16_t\s+iMsgInterval\s*=\s*\d+\s*;", ty, re.M)
    assert m, "iMsgInterval default not found in OTDirecttypes.h"
    setters = oh.lines_with(ss, r'PSTR\("OTDmsginterval(1000)?"\)\)\s*==\s*0\)')
    writers = oh.lines_with(ss, r'writeJson(Bool|Int)KV\(file, F\("OTDmsginterval(1000)?"\)')
    assert "iMsgInterval" in setters and "iMsgInterval" in writers, "OTDmsginterval setter or writer not found"
    blk = re.search(r"// \[otd-msginterval-migrate:begin\][^\n]*\n(.*?)// \[otd-msginterval-migrate:end\]", ss, re.S)
    return (PRE.replace("@DEFAULT@", m.group(0).strip()).replace("@SETTERS@", setters).replace("@WRITERS@", writers)
               .replace("@MIGRATE@", blk.group(1) if blk else ""))


class MsgIntervalMigration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="otd_mi_mig_")
        cls.addClassCleanup(shutil.rmtree, cls.tmp, ignore_errors=True)
        cpp = Path(cls.tmp) / "t.cpp"
        cpp.write_text(build(), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp) / ("t.exe" if os.name == "nt" else "t"))
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, stored, marker="-", then="-"):
        out = subprocess.run([str(self.exe), stored, marker, then], capture_output=True, text=True, check=True).stdout
        return {k: tuple(int(x) for x in v.split(",")) for k, v in (p.split("=") for p in out.split())}

    def test_a_stored_100_becomes_1000_once(self):
        self.assertEqual(self.go("100"), {"first": (1000, 1), "second": (1000, 0)}, "the second start changes nothing")

    def test_another_value_stays(self):
        self.assertEqual(self.go("300"), {"first": (300, 1), "second": (300, 0)})

    def test_a_100_that_is_set_afterwards_stays(self):
        self.assertEqual(self.go("100", "marker")["first"], (100, 0))
        self.assertEqual(self.go("100", then="100")["second"], (100, 0))

    def test_the_default_is_1000(self):
        self.assertEqual(self.go("none")["first"][0], 1000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
