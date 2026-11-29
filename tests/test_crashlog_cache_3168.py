#!/usr/bin/env python3
"""TASK-3168: GET /api/v2/device/crashlog must not read flash on the async_tcp task.

Field case (gruijter, beta.474, 28 Nov 2026, core dump decoded against the beta.474 elf): the task watchdog fired on loopTask while
async_tcp sat in spi_flash_disable_interrupts_caches_and_other_cpu, called from esp_flash_read <- lfs_stat <- VFSImpl::open
("/reboot_log.txt") <- readLatestCrashLog (helperStuff.ino) <- sendDeviceCrashLog (restAPI.ino) <- GET /api/v2/device/crashlog. The
TASK-1899 gate did not see it: the LittleFS call sits in a helper, not in restAPI.ino.

What this test runs (the REAL code, nothing re-implemented):
- readLatestCrashLog() and the new crashLogCacheRefresh/Get/FileChanged/Loop are cut out of src/OTGW-firmware/helperStuff.ino and compiled
  on the host with the stubs of tests/test_crashlog_coredump.py, except that the fake LittleFS counts every open() per task context
  (the harness sets which task is "running": loop or async_tcp).
- sendDeviceCrashLog() in restAPI.ino is checked as text: it must call crashLogCacheGet() and must not call readLatestCrashLog() or LittleFS.
The old code fails twice: the helper cut has no crashLogCacheGet (compile error) and the handler body calls readLatestCrashLog().
OTGW_HELPER_INO and OTGW_REST_INO point at older copies (`git show 7d2063993:<path>`) for the red run.

Run: python tests/test_crashlog_cache_3168.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402
from test_crashlog_coredump import STUBS  # noqa: E402
from test_rest_no_littlefs_on_async_tcp import blank_comments_and_strings  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
HELPER_INO = Path(os.environ.get("OTGW_HELPER_INO", REPO / "src" / "OTGW-firmware" / "helperStuff.ino"))
REST_INO = Path(os.environ.get("OTGW_REST_INO", REPO / "src" / "OTGW-firmware" / "restAPI.ino"))
FW_H = REPO / "src" / "OTGW-firmware" / "OTGW-firmware.h"

OLD_LITTLEFS = "struct { File open(const char *, const char *) { File f; f.ok = true; f.data = g_file; return f; } } LittleFS;"
NEW_LITTLEFS = """
enum { CTX_LOOP = 0, CTX_ASYNC = 1 };
static int g_ctx = CTX_LOOP;
static int g_opens[2] = {0, 0};
struct { File open(const char *, const char *) { g_opens[g_ctx]++; File f; f.ok = true; f.data = g_file; return f; } } LittleFS;
// the GCC atomic builtins are shimmed in STUBS (tests/test_crashlog_coredump.py): the seqlock logic is what is checked here
"""

MAIN = r"""
static const char *CRASH =
  "2026-11-28 20:49:36 - reboot cause: Task watchdog (6) \r\n"
  "Core dump: async_tcp pc=0x40376363 elf=bd350a4f bt=0x40376363\r\n"
  "2026-11-28 20:50:10 - reboot cause: Software reset (3) \r\n";
static const char *CRASH2 =
  "2026-11-29 01:00:00 - reboot cause: Exception/panic (4) \r\n"
  "Core dump: loopTask pc=0x42012345 elf=abcdef01 bt=0x42000000\r\n";
static const char *NOCRASH = "2026-11-28 20:50:10 - reboot cause: Software reset (3) \r\n";
static void show(const char *tag, bool ok, const char *s, const char *d) { printf("%s|%d|%s|%s|loop=%d|async=%d\n", tag, ok ? 1 : 0, s, d, g_opens[0], g_opens[1]); }
int main() {
  char s[160], d[REBOOT_LOG_LINE_MAX];
  // 1. before any refresh: nothing cached, no flash read from the async task
  g_ctx = CTX_ASYNC;
  bool ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("empty", ok, s, d);
  // 2. boot: the loop task fills the cache (this is the only flash read)
  g_file = CRASH; g_ctx = CTX_LOOP;
  crashLogCacheRefresh();
  show("after_refresh", false, "", "");
  // 3. the REST handler path: many requests on async_tcp, zero flash opens
  g_ctx = CTX_ASYNC;
  for (int i = 0; i < 50; i++) ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("rest_x50", ok, s, d);
  // 4. a refresh is running right now (odd generation): the handler answers 'none' and never waits or reads flash
  s_crashGen = s_crashGen + 1;
  ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("mid_refresh", ok, s, d);
  s_crashGen = s_crashGen - 1;
  // 5. the file manager deletes/uploads another file: no refresh; the reboot log: a refresh on the NEXT loop pass only
  g_file = CRASH2; g_ctx = CTX_ASYNC;
  crashLogCacheFileChanged("/settings.ini");
  g_ctx = CTX_LOOP; crashLogCacheLoop();
  g_ctx = CTX_ASYNC; ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("other_file", ok, s, d);                         // still the old pair
  crashLogCacheFileChanged("reboot_log.txt");
  ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("file_changed_before_loop", ok, s, d);           // the flag alone changes nothing (async task, no flash)
  g_ctx = CTX_LOOP; crashLogCacheLoop();
  g_ctx = CTX_ASYNC; ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("after_loop", ok, s, d);                         // the new pair
  // 6. a log without a crash entry
  g_file = NOCRASH; g_ctx = CTX_LOOP; crashLogCacheRefresh();
  g_ctx = CTX_ASYNC; ok = crashLogCacheGet(s, sizeof(s), d, sizeof(d));
  show("no_crash", ok, s, d);
  return 0;
}
"""


def handler_body(src: str, name: str) -> str:
    s = src.replace("\r\n", "\n")
    m = re.search(r"\b" + re.escape(name) + r"\s*\([^;{}]*\)\s*\{", s)
    if not m:
        raise AssertionError(name + " not found in " + str(REST_INO))
    blank = blank_comments_and_strings(s)   # braces in comments and strings do not count
    i, depth = m.end() - 1, 0
    for j in range(i, len(blank)):
        if blank[j] == "{":
            depth += 1
        elif blank[j] == "}":
            depth -= 1
            if depth == 0:
                return s[i:j + 1]
    raise AssertionError("unbalanced braces in " + name)


class CrashLogCache(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.helper = HELPER_INO.read_text(encoding="utf-8")
        a = cls.helper.find("static bool rebootLogClockValid")
        b = cls.helper.find("bool updateRebootLog(", a + 1)
        if a < 0 or b < 0:
            raise AssertionError("rebootLogClockValid() ... updateRebootLog() not found in helperStuff.ino")
        if "crashLogCacheGet" not in cls.helper[a:b]:
            raise AssertionError("crashLogCacheGet() is not in helperStuff.ino: the crash-log route still reads flash on async_tcp (TASK-3168)")
        fw = FW_H.read_text(encoding="utf-8")
        m = re.search(r"^#define\s+REBOOT_LOG_LINE_MAX\s+(\d+)", fw, re.M)
        defs = f"#define REBOOT_LOG_LINE_MAX {m.group(1)}\n" if m else ""
        assert OLD_LITTLEFS in STUBS, "the LittleFS stub of test_crashlog_coredump.py changed: update this test"
        stubs = STUBS.replace(OLD_LITTLEFS, NEW_LITTLEFS)
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(defs + stubs + cls.helper[a:b] + "\n" + MAIN, encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        cls.rows = {}
        if exe:
            out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=60).stdout
            for line in out.splitlines():
                tag, ok, s, d, lp, asy = line.split("|")
                cls.rows[tag] = (ok == "1", s, d, int(lp.split("=")[1]), int(asy.split("=")[1]))
        cls.exe = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def need(self):
        if not self.exe:
            self.skipTest("no host C++ compiler")

    def test_nothing_cached_before_the_first_refresh_and_no_flash_read(self):
        self.need()
        ok, s, d, lp, asy = self.rows["empty"]
        self.assertFalse(ok)
        self.assertEqual((lp, asy), (0, 0))

    def test_boot_refresh_is_the_only_flash_read_and_it_runs_on_the_loop_task(self):
        self.need()
        _, _, _, lp, asy = self.rows["after_refresh"]
        self.assertEqual((lp, asy), (1, 0))

    def test_fifty_rest_requests_read_the_pair_from_ram_without_a_single_flash_open_on_async_tcp(self):
        self.need()
        ok, s, d, lp, asy = self.rows["rest_x50"]
        self.assertTrue(ok)
        self.assertIn("Task watchdog", s)
        self.assertIn("Core dump: async_tcp pc=0x40376363 elf=bd350a4f", d)
        self.assertEqual(asy, 0, "flash opened on the async_tcp task")
        self.assertEqual(lp, 1, "the loop task read the file once, not per request")

    def test_a_refresh_in_flight_gives_none_and_never_reads_flash(self):
        self.need()
        ok, s, d, lp, asy = self.rows["mid_refresh"]
        self.assertFalse(ok)
        self.assertEqual((s, d, asy), ("", "", 0))

    def test_file_manager_changes_refresh_on_the_loop_task_only(self):
        self.need()
        # another file: nothing is read, the old pair stays
        ok, s, d, lp, asy = self.rows["other_file"]
        self.assertTrue(ok); self.assertIn("Task watchdog", s); self.assertEqual((lp, asy), (1, 0))
        # the reboot log changed: the flag alone reads nothing and changes nothing
        ok, s, d, lp, asy = self.rows["file_changed_before_loop"]
        self.assertTrue(ok); self.assertIn("Task watchdog", s); self.assertEqual((lp, asy), (1, 0))
        # the next loop pass reads once and the new pair is served
        ok, s, d, lp, asy = self.rows["after_loop"]
        self.assertTrue(ok); self.assertIn("Exception/panic", s); self.assertIn("Core dump: loopTask", d)
        self.assertEqual((lp, asy), (2, 0))

    def test_a_log_without_a_crash_entry_gives_none(self):
        self.need()
        ok, s, d, lp, asy = self.rows["no_crash"]
        self.assertFalse(ok)
        self.assertEqual((s, d, asy), ("", "", 0))

    def test_the_rest_handler_serves_the_cache_and_has_no_flash_call(self):
        # Red on 7d20639: sendDeviceCrashLog called readLatestCrashLog (the field crash).
        body = handler_body(REST_INO.read_text(encoding="utf-8"), "sendDeviceCrashLog")
        code = "\n".join(l for l in body.splitlines() if not l.lstrip().startswith("//"))
        self.assertIn("crashLogCacheGet(", code)
        self.assertNotIn("readLatestCrashLog(", code)
        self.assertNotIn("LittleFS.", code)


if __name__ == "__main__":
    unittest.main()
