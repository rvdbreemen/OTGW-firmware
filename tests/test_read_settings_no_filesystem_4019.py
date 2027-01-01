#!/usr/bin/env python3
"""TASK-4019: readSettings() ends when settings.ini cannot be made, and a file it could not read stays as it is.

Without a settings.ini, readSettings() writes one from the defaults and calls itself to read it. On 2.x it did not look
at the result of that write, so with a filesystem that does not mount (or is full) it called itself without end: a stack
overflow on the loop task and a reboot loop. 1.x has the same guard since 5264568c8.

With that guard the boot goes on with defaults in RAM, and later boot steps mount the filesystem again. When that works,
the user's settings.ini is there while RAM holds defaults: no admin password, no MQTT, no fixed IP address. The file must
then not be overwritten, not be sent to anybody, and not be lost in a filesystem upload, until a restart reads it.

The test compiles the REAL code of settingStuff.ino and helperStuff.ino against a small LittleFS in memory:
- readSettings() from its first line up to the point where it opens settings.ini for reading (after that point it only
  parses; that part is not under test), with the real SettingsLoadScope;
- the real first and last part of writeSettings() (open the temp file, commit, report), with one line in the place of
  the 200 settings keys;
- the real fsCommitTempFile();
- the real [settings-file-guard] block;
- the real lines after the parse that say "RAM follows the file again";
- the real [settings-access] block of FSexplorer.ino, which decides who gets, deletes or replaces settings.ini, with the
  real fsCanonicalPath();
- the real noteUploadedBoardMode() (FSexplorer.ino) and restartNeedsPowerCut() (OTGW-firmware.h), for the DIYLESS board.
So "a failed write gives false" is part of what runs here, not an assumption of the stub.

LittleFS in memory follows the Arduino core 3.3.5 (vfs_api.cpp): exists(), open() and rename() fail when nothing is
mounted. On a full filesystem print() counts the bytes (they are in a 4 KB buffer) and close() drops the error, so the
file is short and only fsCommitTempFile() sees it.

Not covered: the rest of the boot without a filesystem, and the chip itself. The handlers that call these parts (file
server, upload, settings call, filesystem upload) are read from the source, not run.

OTGW_SETTINGSTUFF_INO and OTGW_FSEXPLORER_INO point at other copies (old-vs-fix). The source from before this task fails
tests 1, 2, 5 to 9 and 11 to 13; with only the guard of 1.x tests 6, 8, 9, 11 and 13 fail. Test 10 reads a header, so it
always tests the source tree.

Run: python tests/test_read_settings_no_filesystem_4019.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hostcc  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "OTGW-firmware"
INO = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", SRC / "settingStuff.ino"))
FSX = Path(os.environ.get("OTGW_FSEXPLORER_INO", SRC / "FSexplorer.ino"))

NO_END = 3   # exit code of the host program when readSettings() keeps calling itself


def text(path):
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def cut(s, begin, end, with_end=False):
    """The text from begin up to end. Both must be there once, so a moved anchor fails instead of testing nothing."""
    assert s.count(begin) == 1, "anchor found %d times: %r" % (s.count(begin), begin)
    i = s.index(begin)
    j = s.find(end, i)
    assert j > i, "end anchor not found: %r" % end
    return s[i:j + (len(end) if with_end else 0)]


PRELUDE = r"""
#include <cctype>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <atomic>
#define F(x) x
#define PSTR(x) x
#define DebugT(x) do{}while(0)
#define DebugTln(x) do{}while(0)
#define Debugln(x) do{}while(0)
#define DebugTf(...) do{}while(0)
#define SETTINGS_FILE "/settings.ini"
#define SETTINGS_TMP_FILE "/settings.tmp"
#define SETTINGS_UPLOAD_FILE "/settings.upl"
#define strcasecmp_P hostStrcasecmp
static int hostStrcasecmp(const char* a, const char* b) {
  for (; *a && tolower((unsigned char)*a) == tolower((unsigned char)*b); a++, b++) {}
  return tolower((unsigned char)*a) - tolower((unsigned char)*b);
}

static int boardModeReads = 0;   // how often the settings file was opened for reading outside readSettings()
static std::map<std::string, std::string> disk;
static bool mounted = true, full = false;
static int existsCalls = 0, writeOpens = 0, parsed = 0;

struct File {
  std::string path; bool ok = false, writing = false; size_t at = 0;
  explicit operator bool() const { return ok; }
  size_t print(const char* s) { if (!ok || !writing) return 0; if (!full) disk[path] += s; at += strlen(s); return strlen(s); }
  size_t position() const { return at; }
  size_t size() const { return ok ? disk[path].size() : 0; }
  bool available() const { return ok && at < disk[path].size(); }
  int read() { return disk[path][at++]; }
  size_t readBytesUntil(char t, char* b, size_t n) {
    size_t k = 0; while (k < n && available()) { char c = (char)read(); if (c == t) break; b[k++] = c; } return k;
  }
  void close() { ok = false; }
};
struct FS {
  bool exists(const char* p) {
    // Each round of readSettings() looks for settings.ini once. Two rounds are enough; 50 means it does not end.
    if (!strcmp(p, SETTINGS_FILE) && ++existsCalls >= 50) { std::printf("readSettings() does not end\n"); std::exit(%d); }
    return mounted && disk.count(p);
  }
  File open(const char* p, const char* mode) {
    File f; f.path = p;
    if (*mode == 'w') { writeOpens++; if (mounted) { disk[p] = ""; f.ok = f.writing = true; } }
    else { f.ok = mounted && disk.count(p); if (f.ok && !strcmp(p, SETTINGS_FILE)) boardModeReads++; }
    return f;
  }
  bool rename(const char* a, const char* b) {
    if (!mounted || !disk.count(a)) return false;
    disk[b] = disk[a]; disk.erase(a); return true;
  }
  bool remove(const char* p) { return mounted && disk.erase(p) > 0; }
} LittleFS;
struct { void write(int) {} } debugTelnet;

static size_t hostStrlcpy(char* d, const char* s, size_t n) {
  size_t l = strlen(s); if (n) { size_t c = l < n - 1 ? l : n - 1; memcpy(d, s, c); d[c] = 0; } return l;
}
#define strlcpy hostStrlcpy
struct {
  char sHostname[41] = "OTGW", sHTTPpasswd[41] = "";
  uint8_t iBoardMode = 0;
  struct { char sUniqueid[41] = ""; } mqtt;
  struct { bool bBleEnable = true; } sat;
} settings;
static const char* getUniqueId() { return "otgw-A1B2C3D4E5F6"; }
static bool psramFound() { return false; }
static int nvsSyncs = 0, webSent = 0;
static void safebootSyncNvs(const char*, const char*) { nvsSyncs++; }
static void webSendP(int code, const char*, const char*) { webSent = code; }
#define strstr_P strstr
#define HAS_RUNTIME_HW_DETECT 1
struct { struct { bool bDiyless = false, bDiylessUploaded = false; } hw; } state;
static bool isDiylessModulePossible() { return true; }
static bool isPICEnabled() { return false; }
static void fsOtaRtcDropSettings() {}
static std::atomic<bool> settingsDirty{false};
static std::atomic<uint8_t> pendingSideEffects{0};
static bool settingsJsonFirstEntry = false;
static void applyBleNoPsramDefault(bool psram) { if (!psram) settings.sat.bBleEnable = false; }
bool writeSettings(bool show);
void readSettings(bool show);
""" .replace("%d", str(NO_END))

MAIN = r"""
static const char OWN[] = "{\n  \"hostname\": \"mine\",\n  \"httppasswd\": \"secret\"\n}\n";
#define CHECK(c) do { if (!(c)) { std::printf("FAIL line %d: %s\n", __LINE__, #c); bad++; } } while (0)
int main(int argc, char** argv) {
  int bad = 0;
  const std::string what = argc > 1 ? argv[1] : "";
  const bool show = argc > 2;
  if (what == "fresh") {
    readSettings(show);
    CHECK(parsed == 1); CHECK(writeOpens == 1); CHECK(existsCalls == 2);
    CHECK(disk.count(SETTINGS_FILE) == 1); CHECK(disk.count(SETTINGS_TMP_FILE) == 0);
    CHECK(settings.mqtt.sUniqueid[0] == 0);   // filled after the parse, not on this path
  } else if (what == "present") {
    disk[SETTINGS_FILE] = "{\n}\n";
    readSettings(show);
    CHECK(parsed == 1); CHECK(writeOpens == 0); CHECK(existsCalls == 1);
  } else if (what == "unmounted" || what == "full") {
    mounted = what != "unmounted"; full = !mounted ? false : true;
    readSettings(show);
    CHECK(existsCalls == 1); CHECK(writeOpens == 1); CHECK(parsed == 0);
    CHECK(disk.empty());                      // no settings.ini and no temp file left behind
    CHECK(!strcmp(settings.mqtt.sUniqueid, "otgw-A1B2C3D4E5F6"));
    CHECK(!settings.sat.bBleEnable);          // the default for a board without PSRAM still holds
    CHECK(!settingsDirty);                    // only defaults in RAM: nothing to save yet
  } else if (what == "keeps-id") {
    mounted = false; strlcpy(settings.mqtt.sUniqueid, "mine", sizeof(settings.mqtt.sUniqueid));
    readSettings(show);
    CHECK(!strcmp(settings.mqtt.sUniqueid, "mine"));
  } else if (what == "late-mount" || what == "late-mount-rest") {
    // The user's file is on flash, the mount fails at readSettings() and works a moment later in the same boot.
    disk[SETTINGS_FILE] = OWN; mounted = false;
    readSettings(show);
    mounted = true;
    if (what == "late-mount-rest") settingsFileUnread();   // the loop task looks before anything is written
    else CHECK(writeSettings(show));                       // "nothing to do", so no retry every 2 s
    CHECK(settingsRebootPending());                        // the settings call answers 409 instead of losing a change
    CHECK(writeSettings(show)); CHECK(writeSettings(show));
    CHECK(disk[SETTINGS_FILE] == OWN); CHECK(disk.size() == 1);
    CHECK(nvsSyncs == 0);                                  // the password in NVS (safeboot) stays too
    CHECK(boardModeReads <= 1);                            // one look for the board mode, not one per write
    CHECK(!restartNeedsPowerCut());                        // this file chooses no board, so a restart is fine
    readSettings(show);                                    // the restart
    CHECK(parsed == 1); CHECK(!settingsRebootPending());
    CHECK(writeSettings(show)); CHECK(disk[SETTINGS_FILE] != OWN); CHECK(nvsSyncs == 1);
  } else if (what == "late-mount-no-file") {
    // Nothing to protect: the first write makes the file, and the writes after it must land as well.
    mounted = false; readSettings(show); mounted = true;
    CHECK(writeSettings(show)); CHECK(disk.count(SETTINGS_FILE) == 1);
    disk[SETTINGS_FILE] = "first write";
    CHECK(!settingsRebootPending());
    CHECK(writeSettings(show)); CHECK(disk[SETTINGS_FILE] != "first write");
    CHECK(!settingsRebootPending()); CHECK(nvsSyncs == 2);
  } else if (what == "never-mounted") {
    // Without a filesystem a user can still set a password or MQTT in RAM for this boot: no 409.
    disk[SETTINGS_FILE] = OWN; mounted = false;
    readSettings(show);
    CHECK(!writeSettings(show)); CHECK(!settingsFileUnread()); CHECK(!settingsRebootPending());
    CHECK(nvsSyncs == 0);
  } else if (what == "serve") {
    const char* three[] = {SETTINGS_FILE, SETTINGS_TMP_FILE, SETTINGS_UPLOAD_FILE, "/Settings.INI", "//x/.././settings.ini", "settings.ini", "/../settings.ini"};
    disk[SETTINGS_FILE] = OWN; mounted = false;
    readSettings(show);
    mounted = true;
    for (const char* p : three) { webSent = 0; CHECK(settingsAccessRefused(p)); CHECK(webSent == 503); CHECK(settingsUploadRefused(p)); }
    webSent = 0;
    for (const char* p : {"/v2.html.gz", "/sat/settings.ini", "/settings.ini.bak"}) { CHECK(!settingsAccessRefused(p)); CHECK(!settingsUploadRefused(p)); }
    readSettings(show);                                    // read now: the password is known, the login decides
    for (const char* p : three) { CHECK(!settingsAccessRefused(p)); CHECK(!settingsUploadRefused(p)); }
    CHECK(webSent == 0);
  } else if (what == "deleted-then-read") {
    // The unread file was seen and is gone after that; telnet 'q' reads the settings again. A blocked write that answers
    // true must not start the endless round again.
    disk[SETTINGS_FILE] = OWN; mounted = false;
    readSettings(show);
    mounted = true; CHECK(settingsFileUnread() || !settingsRebootPending());
    disk.erase(SETTINGS_FILE); existsCalls = 0;
    readSettings(show);
    CHECK(parsed == 1); CHECK(disk.count(SETTINGS_FILE) == 1); CHECK(!settingsRebootPending());
  } else if (what == "upload-no-file") {
    // A filesystem that mounted late and holds no settings.ini: a user can put a copy back.
    mounted = false; readSettings(show); mounted = true;
    CHECK(!settingsUploadRefused(SETTINGS_FILE)); CHECK(!restartNeedsPowerCut());
  } else if (what == "diyless") {
    // ADR-370: a DIYLESS board hangs after a software restart. RAM says "board mode auto", only the unread file knows better.
    disk[SETTINGS_FILE] = std::string("{\n  \"hostname\": \"mine\",\n  \"boardmode\": ") + argv[2] + "\n}\n"; mounted = false;
    readSettings(false);
    CHECK(!restartNeedsPowerCut());                        // no filesystem: nobody can know
    mounted = true; settingsFileUnread();
    CHECK(restartNeedsPowerCut() == (argv[2][0] == '4'));
  } else { std::printf("unknown case\n"); return 9; }
  CHECK(!g_loadingSettingsFile);              // SettingsLoadScope is closed on this exit too
  return bad ? 1 : 0;
}
"""


def access_block():
    """Who gets, deletes or replaces settings.ini. A source from before the protection refuses nobody here."""
    fs = text(FSX)
    if "// [settings-access:begin]" not in fs:
        return "static bool settingsAccessRefused(const char *) { return false; }\nstatic bool settingsUploadRefused(const char *) { return false; }\n"
    return cut(fs, "static bool fsCanonicalPath(", "\n}\n", with_end=True) + cut(fs, "// [settings-access:begin]", "// [settings-access:end]")


def board_mode_function():
    return cut(text(FSX), "static void noteUploadedBoardMode()\n{", "\n}\n", with_end=True)


def power_cut_block():
    return cut(text(SRC / "OTGW-firmware.h"), "// [restart-power-cut:begin]", "// [restart-power-cut:end]")


def program():
    s = text(INO)
    helper = text(SRC / "helperStuff.ino")
    commit = cut(helper, "bool fsCommitTempFile(const char *tmpPath", "// --- fsCommitTempFile end")
    scope = cut(s, "static bool g_loadingSettingsFile = false;", "static bool g_sawOnboardedKey")
    head = cut(s, "bool writeSettings(bool show)\n{", "  writeJsonStringKV(file, F(\"hostname\")")
    tail = cut(s, "  size_t tail = file.print(F(\"\\n}\\n\"));", "} // writeSettings()", with_end=True)
    read = cut(s, "void readSettings(bool show)\n{", "  File file = LittleFS.open(SETTINGS_FILE, \"r\");")
    guard = cut(s, "// [settings-file-guard:begin]", "// [settings-file-guard:end]")
    parse_end = s.index("  // Loading from file must NOT trigger a rewrite")
    done = s[s.rindex("  file.close();", 0, parse_end):s.index("  pendingSideEffects = 0;", parse_end)] + "  pendingSideEffects = 0;"
    assert done.count("\n") < 8, "the lines after the parse moved: look at the cut"
    new = "settingsFileUnread" in guard
    flags = sorted(set(re.findall(r"\b(g_\w+) = false;", read)))
    assert flags, "readSettings() resets no flags any more: look at the cut"
    return "\n".join([
        PRELUDE, power_cut_block(), board_mode_function(), commit, scope, "".join("static bool %s = false;\n" % f for f in flags), guard,
        # a source from before the protection has no such functions: then nothing is unread and everything is sent
        "" if new else "static bool settingsFileUnread() { return false; }\nstatic bool settingsNotReadYet() { return false; }\n",
        head, '  file.print("  \\"hostname\\": \\"OTGW\\"");\n', tail,
        read, '  File file = LittleFS.open(SETTINGS_FILE, "r");\n', done, "  parsed++;\n}\n",
        access_block(), MAIN])


class ReadSettingsWithoutAFile(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "read_settings.cpp"
        cpp.write_text(program(), encoding="utf-8")
        cls.exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "read_settings.exe")

    def run_case(self, *args):
        if self.exe is None:
            self.skipTest("no host C++ compiler")
        r = subprocess.run([str(self.exe), *args], capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, "%s: exit %d\n%s" % (" ".join(args), r.returncode, r.stdout))

    def test_1_not_mounted_ends_with_the_defaults(self):
        self.run_case("unmounted")
        self.run_case("unmounted", "show")

    def test_2_full_filesystem_ends_with_the_defaults(self):
        self.run_case("full")
        self.run_case("full", "show")

    def test_3_first_boot_writes_the_file_and_reads_it_once(self):
        self.run_case("fresh")
        self.run_case("fresh", "show")

    def test_4_an_existing_file_is_read_without_a_write(self):
        self.run_case("present")

    def test_5_a_unique_id_in_ram_stays(self):
        self.run_case("keeps-id")

    def test_6_a_file_that_was_not_read_is_not_overwritten(self):
        self.run_case("late-mount")
        self.run_case("late-mount-rest")

    def test_7_without_a_file_every_later_write_lands(self):
        self.run_case("late-mount-no-file")
        self.run_case("never-mounted")

    def test_12_a_deleted_file_does_not_start_the_endless_round_again(self):
        self.run_case("deleted-then-read")

    def test_13_a_diyless_board_gets_no_software_restart(self):
        self.run_case("diyless", "4")
        self.run_case("diyless", "1")

    def test_8_nobody_gets_deletes_or_replaces_a_file_that_was_not_read(self):
        self.run_case("serve")
        self.run_case("upload-no-file")


class Wiring(unittest.TestCase):
    """What only the source can show: who calls the protection, and in which order."""

    def test_9_the_settings_call_and_device_info_read_flags_only(self):
        """Both run on async_tcp, where a LittleFS lookup starved the loop task into the watchdog (TASK-1899)."""
        s = text(INO)
        for head in ("bool settingsRebootPending()\n{", "bool settingsNotReadYet()\n{"):
            self.assertNotIn("LittleFS", cut(s, head, "\n}\n"))
        ra = text(SRC / "restAPI.ino")
        gate = ra[ra.index("void postSettings()"):]
        gate = gate[gate.index("if (settingsRebootPending()) {"):gate.index("bodyCompat()")]
        self.assertIn('if (settingsNotReadYet()) sendApiError(409, F("Not saved: settings.ini was not read at start-up; ', gate)
        # the loop task looks: after the last mount of the boot, before the web server starts, and every 10 s
        fs = text(SRC / "FSexplorer.ino")
        setup = fs[fs.index("\nvoid setupFSexplorer(){"):]
        self.assertTrue(setup.startswith("\nvoid setupFSexplorer(){\n  LittleFS.begin();\n  settingsFileUnread();"))
        self.assertIn("settingsFileUnread();", cut(text(SRC / "helperStuff.ino"), "\nvoid loopLittleFSStatus() {", "\n}\n"))

    def test_11_get_delete_and_upload_ask_first(self):
        fs = text(FSX)
        get = cut(fs, "bool handleFile(String&& rawPath)\n{", "\n}")
        ask = "if (settingsAccessRefused(canon)) return true;"
        self.assertLess(get.index(ask), get.index("const char *sp = canon;"))
        for name, ask, act in (
                ("handleFile, delete", 'if (settingsAccessRefused(argCompat("delete"))) return true;', 'LittleFS.remove(argCompat("delete"));'),
                ("listfiles, delete", "if (settingsAccessRefused(deletePath)) return;", "LittleFS.remove(deletePath)"),
                ("upload", "if (s_uploadRefused) return;", 'request->_tempFile = LittleFS.open(fullname, "w");')):
            self.assertEqual((fs.count(ask), fs.count(act)), (1, 1), name)
            self.assertLess(fs.index(ask), fs.index(act), name)
        self.assertLess(fs.index("s_uploadRefused = settingsUploadRefused(fullname.c_str());"), fs.index("if (s_uploadRefused) return;"))
        # the pages show the text of a 400 only (TASK-3865)
        done = fs[fs.index('server.on("/upload", HTTP_POST,'):]
        done = done[:done.index("handleFileUpload);")]
        self.assertIn('if (refused) {   // TASK-4019\n        webSendP(400, PSTR("text/plain"), PSTR("Not restored: settings.ini was not read', done)

    def test_10_a_filesystem_upload_is_refused_while_the_file_is_unread(self):
        """The upload puts settings back from RAM, and RAM holds defaults. Refused before anything is touched."""
        up = text(SRC / "OTGW-ModUpdateServer-esp32.h")
        self.assertEqual(up.count("} else if (settingsFileUnread()) {"), 1, "no refusal for a settings.ini that was not read")
        refuse = up.index("} else if (settingsFileUnread()) {")
        self.assertIn('fsRefusal = "settings.ini was not read at start-up', up[refuse:up.index("\n      }\n", refuse)])
        self.assertLess(refuse, up.index("      if (fsRefusal) {"))
        for step in ("fsWriterPauseAndFlush(2000)", "        _keepFiles();", "        fsOtaRtcFill();", "        LittleFS.end();"):
            self.assertLess(refuse, up.index(step), step)


if __name__ == "__main__":
    unittest.main(verbosity=2)
