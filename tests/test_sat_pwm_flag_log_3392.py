#!/usr/bin/env python3
"""TASK-3392 AC2: every write of /sat_pwm_state.json leaves one telnet line, so the bench can count flash writes per heating-off.

  "SAT: PWM flag saved to flash (pwm=N)"                       the file was written
  "SAT: PWM flag NOT saved, file open failed (pwm=N)"          once per failure: satPwmSaveStep() tries again on every pass
  "SAT: PWM flag NOT saved, K of 9 bytes written (pwm=N)"      a short write
A save of the value that is already on flash writes nothing and logs nothing.

The code under test is REAL: the "// --- satPwmFlag" block of SATcontrol.ino, compiled on the host with a fake LittleFS that
counts opens for writing. The fake covers the filesystem only: how often the loop asks for a save is not tested here.
Old-vs-fix: OTGW_SATCONTROL_INO=<old SATcontrol.ino> python tests/test_sat_pwm_flag_log_3392.py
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

SAT_INO = Path(os.environ.get("OTGW_SATCONTROL_INO", REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"))
SAT = SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#define PROGMEM
#define PSTR(x) x
#define FPSTR(x) x
#define F(x) x
#define SATDebugTf(...) printf(__VA_ARGS__)
static std::string g_file;
static bool g_openFails = false;
static size_t g_room = 99;      // bytes the filesystem still takes
struct File { bool ok = false; bool wr = false; explicit operator bool() const { return ok; }
  size_t readBytes(char* b, size_t n) { size_t k = g_file.size() < n ? g_file.size() : n; memcpy(b, g_file.data(), k); return k; }
  void close() {}
  size_t print(const char* s) { size_t n = strlen(s); if (n > g_room) n = g_room; g_file.assign(s, n); printf("WRITE [%s]\n", g_file.c_str()); return n; } };
struct { File open(const char*, const char* m) { File f; f.wr = m[0] == 'w'; f.ok = f.wr ? !g_openFails : !g_file.empty(); return f; } } LittleFS;
"""
MAIN = r"""
int main(int argc, char** argv) {
  g_file = "{\"pwm\":0}";
  satLoadPwmEnabled();
  for (int i = 1; i < argc; i++) {
    const std::string a = argv[i];
    if (a == "on") satSavePwmEnabled(true);
    else if (a == "off") satSavePwmEnabled(false);
    else if (a == "break") g_openFails = true;
    else if (a == "repair") g_openFails = false;
    else if (a == "short") g_room = 4;
  }
  return 0;
}
"""

_tmp = None
_exe = None


def setUpModule():
    global _tmp, _exe
    m = re.search(r"// --- satPwmFlag begin\n(.*?)// --- satPwmFlag end", SAT, re.S)
    assert m, "satPwmFlag block not found"
    _tmp = Path(tempfile.mkdtemp(prefix="pwm_flag_log_"))
    cpp = _tmp / "t.cpp"
    cpp.write_text(PRE + m.group(1) + MAIN, encoding="utf-8")
    _exe = compile_cpp(cpp, _tmp / ("t.exe" if os.name == "nt" else "t"))
    if _exe is None:
        raise unittest.SkipTest("no C++ compiler")


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(*steps):
    out = subprocess.run([str(_exe), *steps], capture_output=True, text=True, check=True, timeout=60).stdout
    return [line.strip() for line in out.splitlines() if line.strip()]


ON = ['WRITE [{"pwm":1}]', "SAT: PWM flag saved to flash (pwm=1)"]
OFF = ['WRITE [{"pwm":0}]', "SAT: PWM flag saved to flash (pwm=0)"]


class PwmFlagLog(unittest.TestCase):
    def test_one_line_per_write_with_the_value(self):
        self.assertEqual(run("on", "off", "on"), ON + OFF + ON)

    def test_an_unchanged_value_writes_and_logs_nothing(self):
        self.assertEqual(run("off", "off"), [])
        self.assertEqual(run("on", "on", "on"), ON)

    def test_a_failed_open_is_logged_once_and_the_retry_still_writes(self):
        failed = ["SAT: PWM flag NOT saved, file open failed (pwm=1)"]
        self.assertEqual(run("break", "on", "on", "on"), failed)
        self.assertEqual(run("break", "on", "on", "repair", "on", "on"), failed + ON)

    def test_a_short_write_does_not_say_saved(self):
        self.assertEqual(run("short", "on"), ['WRITE [{"pw]', "SAT: PWM flag NOT saved, 4 of 9 bytes written (pwm=1)"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
