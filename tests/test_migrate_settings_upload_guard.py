#!/usr/bin/env python3
"""USB --migrate lost the restored settings.ini and the SAT state files (bench .63, beta.516, 2026-12-02).

Two defects, both on the HTTP upload path the flash tool uses after the migration flash:

A. /sat/sat_preset.json and /sat/sat_hcr.json uploads failed: handleFileUpload() opened "/sat/x.json" for writing on a
   fresh filesystem that has no /sat directory. fsEnsureParentDirs() now creates every missing parent first.
B. settings.ini was uploaded fine, but the RAM settings kept their boot defaults, and the next writeSettings() (the 2 s
   flush, doRestart() before the tool's /ReBoot, or a direct write) wrote them over the uploaded file. After an upload of
   settings.ini, writeSettings() is skipped until the next boot (settingsNoteFileReplaced / settingsWriteBlocked).

Real code under test: the "// [fs-upload-mkdir:begin/end]" block of FSexplorer.ino and the "// [settings-file-guard:begin/end]"
block of settingStuff.ino, compiled on the host. Wiring (writeSettings starts with the guard, the upload handler calls it for
/settings.ini only, readSettings clears it) is checked on the real sources.
Old-vs-fix: OTGW_FSEXPLORER_INO=<old FSexplorer.ino> OTGW_SETTINGSTUFF_INO=<old settingStuff.ino> python tests/test_migrate_settings_upload_guard.py
Run: python tests/test_migrate_settings_upload_guard.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = REPO / "src" / "OTGW-firmware"
FS_INO = Path(os.environ.get("OTGW_FSEXPLORER_INO", SRC / "FSexplorer.ino"))
SS_INO = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", SRC / "settingStuff.ino"))
FS = FS_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
SS = SS_INO.read_text(encoding="utf-8").replace("\r\n", "\n")


def block(src, name):
    m = re.search(r"// \[%s:begin\][^\n]*\n(.*?)// \[%s:end\]" % (name, name), src, re.S)
    assert m, "block %s not found (code from before the fix?)" % name
    return m.group(1)


PRE_FS = r"""
#include <cstdio>
#include <cstring>
#include <set>
#include <string>
#include <vector>
struct { std::set<std::string> dirs; std::vector<std::string> made;
  bool exists(const char* p) { return dirs.count(p) > 0; }
  bool mkdir(const char* p) { dirs.insert(p); made.push_back(p); return true; } } LittleFS;
"""
MAIN_FS = r"""
int main(int argc, char** argv) {
  LittleFS.dirs.insert("/i18n");
  for (int i = 1; i < argc; i++) fsEnsureParentDirs(argv[i]);
  for (auto& d : LittleFS.made) printf("%s ", d.c_str());
  printf("\n");
  return 0;
}
"""

PRE_SS = r"""
#include <cstdio>
#include <cstring>
#include <vector>
#include <string>
#define F(x) x
static std::vector<std::string> g_log;
static void DebugTln(const char* s) { g_log.push_back(s); }
static bool settingsDirty = true;
static unsigned char pendingSideEffects = 5;
"""
MAIN_SS = r"""
static int g_writes = 0;
static bool writeSettings() { if (settingsWriteBlocked()) return true; g_writes++; return true; }
int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "";
  writeSettings();                                   // normal: written
  if (mode == "upload_then_write") { settingsNoteFileReplaced(); writeSettings(); writeSettings(); }
  printf("writes=%d dirty=%d side=%d logged=%d\n", g_writes, (int)settingsDirty, (int)pendingSideEffects, (int)g_log.size());
  return 0;
}
"""

_tmp = None
_exe_fs = None
_exe_ss = None


def setUpModule():
    global _tmp, _exe_fs, _exe_ss
    _tmp = Path(tempfile.mkdtemp(prefix="migrate_guard_"))
    exe = "t.exe" if os.name == "nt" else "t"
    (_tmp / "fs").mkdir()
    (_tmp / "fs" / "t.cpp").write_text(PRE_FS + block(FS, "fs-upload-mkdir") + MAIN_FS, encoding="utf-8")
    _exe_fs = compile_cpp(_tmp / "fs" / "t.cpp", _tmp / "fs" / exe)
    (_tmp / "ss").mkdir()
    (_tmp / "ss" / "t.cpp").write_text(PRE_SS + block(SS, "settings-file-guard") + MAIN_SS, encoding="utf-8")
    _exe_ss = compile_cpp(_tmp / "ss" / "t.cpp", _tmp / "ss" / exe)
    if _exe_fs is None or _exe_ss is None:
        raise unittest.SkipTest("no C++ compiler")


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(exe, *args):
    return subprocess.run([str(exe), *args], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


class UploadCreatesParentDirs(unittest.TestCase):
    def test_sat_files_get_their_directory(self):
        self.assertEqual(run(_exe_fs, "/sat/sat_preset.json", "/sat/sat_hcr.json"), "/sat")   # once: the second finds it

    def test_nested_path_creates_every_level_in_order(self):
        self.assertEqual(run(_exe_fs, "/a/b/c.json"), "/a /a/b")

    def test_root_file_and_existing_dir_make_nothing(self):
        self.assertEqual(run(_exe_fs, "/settings.ini", "/i18n/nl.json"), "")


class SettingsWriteGuard(unittest.TestCase):
    def test_write_is_skipped_after_a_settings_upload(self):
        self.assertEqual(run(_exe_ss, "upload_then_write"), "writes=1 dirty=0 side=0 logged=2",
                         "one normal write, then the two writes after the upload are skipped (and logged); dirty and side effects cleared")

    def test_without_upload_every_write_goes_through(self):
        self.assertEqual(run(_exe_ss, "plain"), "writes=1 dirty=1 side=5 logged=0")


class Wiring(unittest.TestCase):
    def test_write_settings_starts_with_the_guard(self):
        i = SS.index("bool writeSettings(bool show)")
        body = SS[i:i + 900]
        self.assertIn("if (settingsWriteBlocked()) return true;", body)
        self.assertLess(body.index("settingsWriteBlocked"), body.index("LittleFS.open(SETTINGS_TMP_FILE"))

    def test_read_settings_clears_the_guard(self):
        i = SS.index("void readSettings(bool show)")
        self.assertIn("settingsFileReplaced = false;", SS[i:i + 400])

    def test_the_upload_handler_notes_only_settings_ini_and_makes_the_dirs_first(self):
        i = FS.index("void handleFileUpload(")
        body = FS[i:i + 3200]
        a = body.index("fsEnsureParentDirs(fullname.c_str());")
        b = body.index('LittleFS.open(fullname, "w")')
        c = body.index("settingsNoteFileReplaced()")
        self.assertTrue(a < b < c, "mkdir, then open, then the settings.ini note")
        self.assertRegex(body, r"strcasecmp_P\(fullname\.c_str\(\), PSTR\(SETTINGS_FILE\)\) == 0\) settingsNoteFileReplaced\(\)")
        self.assertIn("s_uploadOk &&", body[c - 80:c])


if __name__ == "__main__":
    unittest.main(verbosity=2)
