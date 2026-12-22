#!/usr/bin/env python3
"""TASK-3178: satRestoreControlMode() says once, at the restart, which of three starts it is.

A filesystem update used to drop /sat_pwm_state.json, so a unit that was in PWM came back in continuous and nothing said why.
The restart now narrates (telnet/SAT narration, not a new setting):
  "Restart: saved PWM flag, PWM resumed"        the file says {"pwm":1}
  "Restart: saved PWM flag off, continuous"     the file exists and says {"pwm":0}
  "Restart: no saved PWM flag, continuous"      no file (a fresh filesystem, or one that lost it)

The code under test is REAL: the "// --- satPwmFlag" block and satRestoreControlMode() of SATcontrol.ino, compiled on the host
with a fake LittleFS and a recording satSetControlMode()/satNarrate_P().
Old-vs-fix: OTGW_SATCONTROL_INO=<old SATcontrol.ino> python tests/test_sat_pwm_restore_narration_3178.py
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
#include <cstdio>
#include <cstring>
#include <cstdlib>
#include <map>
#include <string>
#include <vector>
#define PROGMEM
#define PSTR(x) x
#define FPSTR(x) x
#define F(x) x
#define SATDebugTf(...) ((void)0)   // TASK-3392: the save logs each write
typedef const char* PGM_P;
enum SATControlMode { SAT_MODE_OFF = 0, SAT_MODE_CONTINUOUS = 1, SAT_MODE_PWM = 2 };
static struct { struct { SATControlMode eControlMode = SAT_MODE_OFF; } sat; } state;
static std::map<std::string, std::string> g_files;
struct File { bool ok = false; std::string data; explicit operator bool() const { return ok; }
  size_t readBytes(char* b, size_t n) { size_t k = data.size() < n ? data.size() : n; memcpy(b, data.data(), k); return k; }
  void close() {} template <class T> size_t print(T) { return 0; } };
struct { File open(const char* p, const char*) { File f; auto it = g_files.find(p); if (it != g_files.end()) { f.ok = true; f.data = it->second; } return f; } } LittleFS;
static std::vector<std::string> g_narrated;
static void satNarrate_P(PGM_P m) { g_narrated.push_back(m); }
static std::vector<int> g_modes;
static void satSetControlMode(SATControlMode m) { g_modes.push_back((int)m); state.sat.eControlMode = m; }
"""
MAIN = r"""
int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "";
  if (mode == "on") g_files["/sat_pwm_state.json"] = "{\"pwm\":1}";
  if (mode == "off") g_files["/sat_pwm_state.json"] = "{\"pwm\":0}";
  satRestoreControlMode();
  printf("mode=%d set=%d narrated=%d [%s]\n", (int)state.sat.eControlMode, (int)g_modes.size(), (int)g_narrated.size(),
         g_narrated.empty() ? "" : g_narrated[0].c_str());
  return 0;
}
"""

_tmp = None
_exe = None


def setUpModule():
    global _tmp, _exe
    m = re.search(r"// --- satPwmFlag begin\n(.*?)// --- satPwmFlag end", SAT, re.S)
    assert m, "satPwmFlag block not found"
    i = SAT.index("static void satRestoreControlMode()")
    j = SAT.index("\n}\n", i) + 3
    src = PRE + m.group(1) + "\n" + SAT[i:j] + MAIN
    _tmp = Path(tempfile.mkdtemp(prefix="pwm_restore_"))
    cpp = _tmp / "t.cpp"
    cpp.write_text(src, encoding="utf-8")
    _exe = compile_cpp(cpp, _tmp / ("t.exe" if os.name == "nt" else "t"))
    if _exe is None:
        raise unittest.SkipTest("no C++ compiler")


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(mode):
    return subprocess.run([str(_exe), mode], capture_output=True, text=True, check=True, timeout=60).stdout.strip()


class RestoreNarration(unittest.TestCase):
    def test_saved_pwm_flag_resumes_pwm_and_says_so(self):
        self.assertEqual(run("on"), "mode=2 set=1 narrated=1 [Restart: saved PWM flag, PWM resumed]")

    def test_saved_flag_off_stays_continuous_and_says_so(self):
        self.assertEqual(run("off"), "mode=1 set=0 narrated=1 [Restart: saved PWM flag off, continuous]")

    def test_missing_file_stays_continuous_and_says_so(self):
        self.assertEqual(run("none"), "mode=1 set=0 narrated=1 [Restart: no saved PWM flag, continuous]")


if __name__ == "__main__":
    unittest.main(verbosity=2)
