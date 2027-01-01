#!/usr/bin/env python3
"""USB --migrate lost the restored settings.ini and the SAT state files (bench .63, beta.516, 2026-12-02).

Two defects, both on the HTTP upload path the flash tool uses after the migration flash:

A. /sat/sat_preset.json and /sat/sat_hcr.json uploads failed: handleFileUpload() opened "/sat/x.json" for writing on a
   fresh filesystem that has no /sat directory. fsEnsureParentDirs() now creates every missing parent first.
B. settings.ini was uploaded fine, but the RAM settings kept their boot defaults, and the next writeSettings() (the 2 s
   flush, doRestart() before the tool's /ReBoot, or a direct write) wrote them over the uploaded file. After an upload of
   settings.ini, writeSettings() is skipped until the next boot (settingsNoteFileReplaced / settingsWriteBlocked).
   The upload goes to /settings.upl and replaces settings.ini only when it arrived whole (fsCommitTempFile, the real one from
   helperStuff.ino): a failed or aborted upload leaves the old file and writes keep going. The path match is canonical and
   exact (/Settings.ini no, /x/../settings.ini yes). While blocked, POST /api/v2/settings answers 409 and device/info shows
   settings_reboot_pending.

C. TASK-3865: a settings.ini with everything on one line was accepted and put every setting on its default at the next boot,
   because readSettings() reads line by line and skips a line of 255 characters or more. The upload is now refused (400 with
   a reason) when the loader cannot read the hostname line and at least one other setting; the old settings.ini stays.

Real code under test, compiled on the host: the "// [fs-upload-mkdir]" and "// [settings-upload-commit]" blocks and fsCanonicalPath of
FSexplorer.ino, the "// [settings-file-guard]" block of settingStuff.ino and fsCommitTempFile of helperStuff.ino (fake LittleFS). Wiring (writeSettings starts with the guard, the upload handler calls it for
/settings.ini only, readSettings clears it) is checked on the real sources.
Old-vs-fix: OTGW_FSEXPLORER_INO=<old FSexplorer.ino> OTGW_SETTINGSTUFF_INO=<old settingStuff.ino> python tests/test_migrate_settings_upload_guard.py
Run: python tests/test_migrate_settings_upload_guard.py
"""
import json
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

HELPER = Path(os.environ.get("OTGW_HELPERSTUFF_INO", SRC / "helperStuff.ino"))
HP = HELPER.read_text(encoding="utf-8").replace("\r\n", "\n")


def canon_fn(src):
    i = src.index("static bool fsCanonicalPath(")
    j = src.index("\n}\n", i) + 3
    return src[i:j]


PRE_SS = r"""
#include <atomic>
#include <cstdio>
#include <cctype>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <iterator>
#include <map>
#include <string>
#include <vector>
#define F(x) x
#define PSTR(x) x
#define PROGMEM
#define pgm_read_byte(p) (*(const unsigned char*)(p))
#define strcmp_P strcmp
#define SETTINGS_FILE "/settings.ini"
#define SETTINGS_UPLOAD_FILE "/settings.upl"
static std::vector<std::string> g_log;
static void DebugTln(const char* s) { g_log.push_back(s); }
static bool settingsDirty = true;
static bool s_uploadUnreadable = false;
static unsigned char pendingSideEffects = 5;
static void noteUploadedBoardMode() {}   // TASK-4019: called for a settings.ini that was not read at start-up, not under test here
// fake flash: path -> content
static std::map<std::string, std::string> g_flash;
struct File { bool ok = false; size_t sz = 0; const std::string* s = nullptr; size_t pos = 0;
  explicit operator bool() const { return ok; } size_t size() const { return sz; } void close() {}
  int available() const { return s ? (int)(s->size() - pos) : 0; }
  size_t read(uint8_t* b, size_t n) { size_t k = 0; while (k < n && available()) b[k++] = (uint8_t)(*s)[pos++]; return k; }
  size_t readBytesUntil(char t, char* b, size_t n) { size_t k = 0; while (k < n && available()) { char c = (*s)[pos++]; if (c == t) break; b[k++] = c; } return k; } };
struct { File open(const char* p, const char*) { File f; auto it = g_flash.find(p); if (it != g_flash.end()) { f.ok = true; f.sz = it->second.size(); f.s = &it->second; } return f; }
  bool exists(const char* p) { return g_flash.count(p) > 0; }
  bool remove(const char* p) { return g_flash.erase(p) > 0; }
  bool rename(const char* a, const char* b) { auto it = g_flash.find(a); if (it == g_flash.end()) return false; g_flash[b] = it->second; g_flash.erase(a); return true; } } LittleFS;
"""
MID_SS = r"""
static const char GOOD[] = "{\n  \"hostname\": \"OTGW\",\n  \"MQTTenable\": true\n}\n";
static int loaderCount(const char* path) {
  File file = LittleFS.open(path, "r");
  int applied = 0;
  static char lineBuf[256]; static char keyBuf[64]; static char valueBuf[201];
@@LOADER@@
  return applied;
}
static int g_writes = 0;
static bool writeSettings() { if (settingsWriteBlocked()) return true; g_writes++; return true; }
static void show(const char* tag, bool r) {
  printf("%s ret=%d settings=%s upl=%d blocked=%d dirty=%d writes=%d\n", tag, (int)r, g_flash["/settings.ini"] == GOOD ? "NEW" : g_flash["/settings.ini"].c_str(),
         (int)g_flash.count("/settings.upl"), (int)settingsRebootPending(), (int)settingsDirty, g_writes);
}
int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "";
  if (mode == "paths") {
    for (int i = 2; i < argc; i++) printf("%d", (int)fsIsSettingsPath(argv[i]));
    printf("\n"); return 0;
  }
  g_flash["/settings.ini"] = "OLD";
  if (mode == "file") {   // TASK-3865: upload a real file; loader = the settings that readSettings() would apply from it
    std::ifstream in(argv[2], std::ios::binary);
    const std::string up((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
    g_flash["/settings.upl"] = up;
    const int loader = loaderCount("/settings.upl");
    const bool r = settingsUploadCommit(true, up.size());
    printf("ret=%d kept=%d replaced=%d upl=%d blocked=%d loader=%d\n", (int)r, (int)(g_flash["/settings.ini"] == "OLD"),
           (int)(g_flash["/settings.ini"] == up), (int)g_flash.count("/settings.upl"), (int)settingsRebootPending(), loader);
    return 0;
  }
  g_flash["/settings.upl"] = GOOD;
  if (mode == "ok") { bool r = settingsUploadCommit(true, strlen(GOOD)); writeSettings(); show("ok", r); }
  else if (mode == "failed") { bool r = settingsUploadCommit(false, strlen(GOOD)); writeSettings(); show("failed", r); }
  else if (mode == "short") { bool r = settingsUploadCommit(true, 999); writeSettings(); show("short", r); }   // arrived size != declared size
  else if (mode == "plain") { writeSettings(); show("plain", true); }
  return 0;
}
"""



def c_function(src, head):
    i = src.index(head)
    return src[i:src.index("\n}\n", i) + 3]


def loader_loop():
    """The line loop of readSettings() itself, with updateSetting() counted instead of applied."""
    i = SS.index("  while (file.available()) {", SS.index("void readSettings(bool show)"))
    body = SS[i:SS.index("\n  }\n", i) + 5]
    a = body.index('      if (strcasecmp_P(keyBuf, PSTR("SATcyclesperhour"))')
    b = body.index("      updateSetting(keyBuf, valueBuf);")
    return (body[:a] + body[b:]).replace("updateSetting(keyBuf, valueBuf);", "applied++;").replace("yield();", "")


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
    fct = HP[HP.index("// --- fsCommitTempFile start"):HP.index("// --- fsCommitTempFile end")]
    mid = MID_SS.replace("@@LOADER@@", loader_loop())
    src = (PRE_SS + c_function(SS, "static bool parseJsonKVLine(") + block(SS, "settings-file-guard") + fct + canon_fn(FS) + block(FS, "settings-upload-commit") + mid)
    (_tmp / "ss" / "t.cpp").write_text(src, encoding="utf-8")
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


class SettingsUploadCommit(unittest.TestCase):
    def test_a_whole_upload_replaces_the_file_and_blocks_later_writes(self):
        self.assertEqual(run(_exe_ss, "ok"), "ok ret=1 settings=NEW upl=0 blocked=1 dirty=0 writes=0",
                         "settings.ini is the uploaded file, the temp is gone, the write after it was skipped")

    def test_a_failed_upload_keeps_the_old_file_and_writes_go_on(self):
        self.assertEqual(run(_exe_ss, "failed"), "failed ret=0 settings=OLD upl=0 blocked=0 dirty=1 writes=1")

    def test_a_short_upload_is_refused_by_the_size_check_and_unblocks(self):
        self.assertEqual(run(_exe_ss, "short"), "short ret=0 settings=OLD upl=0 blocked=0 dirty=1 writes=1")

    def test_without_an_upload_every_write_goes_through(self):
        self.assertEqual(run(_exe_ss, "plain"), "plain ret=1 settings=OLD upl=1 blocked=0 dirty=1 writes=1")


REFUSED = "ret=0 kept=1 replaced=0 upl=0 blocked=0"
ACCEPTED = "ret=1 kept=0 replaced=1 upl=0 blocked=1"
KEYS = [("hostname", "OTGW"), ("MQTTenable", True), ("MQTTbroker", "broker.example"), ("MQTTbrokerPort", 1883)]
KEYS += [("SATsensorarea%d" % i, "") for i in range(8)] + [("OTDoverridehb", True), ("SATpwmswitchmargin", 3.0)]


def upload(data):
    p = _tmp / "upload.bin"
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    out, loader = run(_exe_ss, "file", str(p)).split(" loader=")
    return out, int(loader)


class UnreadableSettingsFile(unittest.TestCase):
    """TASK-3865."""
    def refused(self, data, loader):
        self.assertEqual(upload(data), (REFUSED, loader))

    def accepted(self, data, loader):
        self.assertEqual(upload(data), (ACCEPTED, loader))

    def test_everything_on_one_line_is_refused(self):
        text = json.dumps(dict(KEYS))
        self.assertGreater(len(text), 255)
        self.refused(text, 0)
        self.refused(text + "\n", 0)

    def test_a_short_file_on_one_line_is_refused(self):
        self.refused('{"hostname":"OTGW","MQTTenable":true}', 1)   # the loader would take the first setting only

    def test_a_file_without_settings_is_refused(self):
        self.refused("", 0)
        self.refused("{\n}\n", 0)
        self.refused("<html>\n<body class=\"x\">\nhello\n</html>\n", 0)
        self.refused(json.dumps(dict(KEYS), indent=2).encode("utf-16"), 0)
        self.refused(json.dumps(dict(KEYS), indent=2).replace("\n", "\r"), 0)

    def test_a_file_without_a_known_setting_is_refused(self):
        self.refused("{}", 0)
        self.refused('{\n  "name": "other device",\n  "port": 80\n}\n', 2)
        self.refused('{\n  "name": "hostname",\n  "my hostname": 1,\n  "hostnames": 2\n}\n', 3)
        self.refused("my settings\nhostname: OTGW\nMQTT: on\n", 0)

    def test_the_layout_of_this_firmware_is_accepted(self):
        text = "{\n" + ",\n".join('  "%s": %s' % (k, json.dumps(v)) for k, v in KEYS) + "\n}\n"
        self.accepted(text, len(KEYS))
        self.accepted(text.replace("\n", "\r\n"), len(KEYS))      # saved again by a Windows editor

    def test_the_layout_of_the_first_1x_releases_is_accepted(self):
        self.accepted(json.dumps(dict(KEYS), indent=2), len(KEYS))   # serializeJsonPretty(), no newline at the end

    def test_one_long_line_between_good_lines_is_accepted(self):
        keys = KEYS[:3] + [("WebhookPayload", '"' * 200)] + KEYS[3:]   # 400 characters after escaping: the loader skips it today too
        self.accepted(json.dumps(dict(keys), indent=2), len(KEYS))

    def test_the_line_limit_is_the_one_of_the_loader(self):
        def line(n):
            return '  "a": "' + "x" * (n - 9) + '"'
        self.assertEqual(len(line(254)), 254)
        host = '  "hostname": "OTGW",\n'
        self.accepted(host + line(254) + "\n", 2)
        self.refused(host + line(255) + "\n", 1)
        self.refused(line(254) + "\n" + '"hostname": "' + "x" * 300 + '"\n' + line(254), 2)
        self.assertIn("static char lineBuf[256];", SS)

    def test_saved_files_of_real_units(self):
        d = os.environ.get("OTGW_SETTINGS_SAMPLES")
        if not d:
            self.skipTest("OTGW_SETTINGS_SAMPLES not set (the files hold passwords and stay local)")
        files = [Path(p) for p in Path(d).read_text(encoding="utf-8").splitlines() if p.strip()]
        self.assertGreater(len(files), 0)
        for n, f in enumerate(files):
            with self.subTest(n=n):
                data = f.read_bytes()
                settings = len(re.findall(rb'^\s*"[^"\n]+"\s*:', data, re.M))
                self.assertGreater(settings, 1)
                self.assertEqual(upload(data), (ACCEPTED, settings))   # none of them is lost


class HostnameIsInEveryFile(unittest.TestCase):
    """TASK-3865: the check stands on this line, so writeSettings() must keep writing it."""
    def test_write_settings_writes_it_first(self):
        body = SS[SS.index("bool writeSettings(bool show)"):]
        first = re.search(r"writeJson\w+KV\(file, F\(\"(\w+)\"\)", body)
        self.assertEqual(first.group(1), "hostname")


class SettingsPathMatch(unittest.TestCase):
    def test_exact_canonical_match(self):
        self.assertEqual(run(_exe_ss, "paths", "/settings.ini", "/Settings.ini", "/x/../settings.ini", "//settings.ini",
                             "/sat/settings.ini", "/settings.ini.bak", "/settings.upl"), "1011000",
                         "yes: plain, //, /x/..; no: other case, other dir, .bak, the temp name")


class Wiring(unittest.TestCase):
    def test_write_settings_starts_with_the_guard_and_rechecks_before_the_commit(self):
        i = SS.index("bool writeSettings(bool show)")
        body = SS[i:i + 900]
        self.assertIn("if (settingsWriteBlocked()) return true;", body)
        self.assertLess(body.index("settingsWriteBlocked"), body.index("LittleFS.open(SETTINGS_TMP_FILE"))
        j = SS.index("if (!fsCommitTempFile(SETTINGS_TMP_FILE, SETTINGS_FILE")
        pre = SS[j - 400:j]
        self.assertIn("if (settingsWriteBlocked()) { LittleFS.remove(SETTINGS_TMP_FILE); return true; }", pre)

    def test_the_flag_is_atomic_and_cleared_by_read_settings(self):
        self.assertIn("static std::atomic<bool> settingsFileReplaced{false};", SS)
        i = SS.index("void readSettings(bool show)")
        self.assertIn("settingsFileReplaced = false;", SS[i:i + 400])

    def test_the_upload_handler_goes_through_the_temp_file(self):
        i = FS.index("void handleFileUpload(")
        body = FS[i:FS.index("\n}\n", i)]   # the whole function: a counted window breaks on every line that is added
        a = body.index("if (fsIsSettingsPath(fullname.c_str())) fullname = SETTINGS_UPLOAD_FILE;")
        b = body.index("fsEnsureParentDirs(fullname.c_str());")
        c = body.index('LittleFS.open(fullname, "w")')
        d = body.index("request->_tempFile.close();")
        e = body.index("s_uploadOk = settingsUploadCommit(s_uploadOk, index + len);")
        self.assertTrue(a < b < c < d < e, "temp name, mkdir, open, close, then commit")
        self.assertNotIn("strcasecmp_P(fullname", body, "no case-insensitive raw match any more")

    def test_post_settings_answers_409_while_a_reboot_is_pending(self):
        RA = (SRC / "restAPI.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        i = RA.index("void postSettings()")
        body = RA[i:i + 1200]
        self.assertLess(body.index("settingsRebootPending()"), body.index("bodyCompat()"))
        self.assertIn("sendApiError(409,", body[body.index("settingsRebootPending()"):body.index("bodyCompat()")])
        self.assertIn('je.field(F("settings_reboot_pending"), live->settingsReboot);', RA)
        self.assertRegex(RA, r"settingsReboot\s*=\s*settingsRebootPending\(\);")

    def test_a_refused_file_answers_400_with_the_reason_and_both_pages_show_it(self):
        i = FS.index('server.on("/upload", HTTP_POST,')
        body = FS[i:FS.index("handleFileUpload);", i)]
        self.assertLess(body.index("checkHttpAuth()"), body.index("webSendP(400"))
        self.assertLess(body.index("webSendP(400"), body.index("webSendStatus(507)"))
        self.assertIn("s_uploadUnreadable = false;", body)
        page = (SRC / "data" / "FSexplorer.html").read_text(encoding="utf-8")
        self.assertIn("alert('Upload failed! ' + (xhr.status == 400 ? xhr.responseText : ''));", page)
        v2 = (SRC / "data" / "v2.js").read_text(encoding="utf-8")
        self.assertIn("else if (r.status === 400) { r.text().then(function (why) { bleToast(t('adv.fs_upload_failed_status', { status: why }), true); }); }", v2)

    def test_the_upload_temp_is_removed_at_boot_and_not_readable(self):
        BOOT = (SRC / "OTGW-firmware.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertIn("LittleFS.remove(SETTINGS_UPLOAD_FILE)", BOOT)
        self.assertIn("strcasecmp_P(sp, PSTR(SETTINGS_UPLOAD_FILE)) == 0", FS)


if __name__ == "__main__":
    unittest.main(verbosity=2)
