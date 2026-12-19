#!/usr/bin/env python3
"""TASK-3537: the boardmode hint of setup() must not touch flash (NVS) on the boot path.

Background (bench unit .76, an OTGW32): beta.654 boots, beta.655 (5606f947e, TASK-3531) does not, and beta.655 with the
two NVS accesses of that commit removed does (n=1 each; the mechanism is not known). Those accesses are
bootBoardModeHint() (Preferences.begin("otgw-board") at the top of setup(), before LittleFS and readSettings) and
storeBoardModeHint() (a Preferences write, also called from the boardmode setter while readSettings() parses
settings.ini). setup() has a recorded precedent for an early flash access that hangs without a panic (TASK-1919,
comment in OTGW-firmware.ino at LittleFS.begin()).

Design (RTC_NOINIT record with a magic word, like g_rtcRebootReason in helperStuff.ino): the hint lives in RTC memory.
Contract of the fix, which this test pins down:
  * the hint code sits between the markers  // [board-hint:begin]  and  // [board-hint:end]  in OTGW-firmware.ino;
  * nothing before LittleFS.begin( in setup(), and nothing between the markers, uses Preferences, prefs. or nvs_;
  * behaviour of the real two functions: no valid record (power-on garbage) -> 0xFF; store(4) -> 4; store(0) -> 0;
    a record with a valid magic and a value outside 0..4 -> 0xFF.

What this does not prove: that a unit boots (bench), the warm-boot skip on real DIYLESS hardware, or the mechanism of the
hang. T1 and T2 are red on 5606f947e (no markers, NVS in setup()) and green on the fix.

OTGW_FIRMWARE_INO points at another copy of OTGW-firmware.ino (for example the 5606f947e blob for the red run).
Run (this laptop has no host C++ compiler, so use WSL, TASK-3538):
  MSYS2_ARG_CONV_EXCL='*' wsl.exe -e python3 /mnt/<drive>/<path-to-repo>/tests/test_board_hint_no_nvs_3537.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INO = Path(os.environ.get("OTGW_FIRMWARE_INO", ROOT / "src/OTGW-firmware/OTGW-firmware.ino"))
FLASH_TOKENS = re.compile(r"\bPreferences\b|\bprefs\s*\.|\bnvs_[a-z_]+\s*\(")


def read() -> str:
    return INO.read_text(encoding="utf-8")


def strip_comments(s: str) -> str:
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    return re.sub(r"//[^\n]*", "", s)


def setup_before_littlefs(src: str) -> str:
    m = re.search(r"\nvoid setup\(\)\s*\{", src)
    assert m, "void setup() not found"
    j = src.find("LittleFS.begin(", m.end())
    assert j > 0, "LittleFS.begin( not found in setup()"
    return src[m.end():j]


def hint_block(src: str) -> str:
    i, j = src.find("// [board-hint:begin]"), src.find("// [board-hint:end]")
    if i < 0 or j < 0 or j < i:
        raise AssertionError("// [board-hint:begin] / // [board-hint:end] markers not found")
    return src[i:j]


def callees_of_hint_functions(src: str) -> str:
    """Bodies of bootBoardModeHint()/storeBoardModeHint() wherever they are defined (also without markers)."""
    out = []
    for name in ("bootBoardModeHint", "storeBoardModeHint"):
        m = re.search(r"\n[A-Za-z_][\w ]*\b" + name + r"\s*\([^)]*\)\s*\{", src)
        assert m, f"{name}() definition not found"
        depth = 0
        for k in range(m.end() - 1, len(src)):
            depth += {"{": 1, "}": -1}.get(src[k], 0)
            if depth == 0:
                out.append(src[m.start():k + 1])
                break
    return "\n".join(out)


class T1NoFlashOnBootPath(unittest.TestCase):
    def test_setup_before_littlefs_has_no_nvs(self):
        body = strip_comments(setup_before_littlefs(read()))
        hits = FLASH_TOKENS.findall(body)
        self.assertEqual(hits, [], f"flash/NVS access before LittleFS.begin() in setup(): {hits}")

    def test_hint_functions_have_no_nvs(self):
        body = strip_comments(callees_of_hint_functions(read()))
        hits = FLASH_TOKENS.findall(body)
        self.assertEqual(hits, [], f"NVS access in the board-mode hint functions: {hits}")

    def test_hint_is_called_from_setup_before_littlefs(self):
        # the early I2C gate needs the hint before readSettings(); a read after LittleFS would make the gate useless
        self.assertIn("bootBoardModeHint()", setup_before_littlefs(read()))


def compiler():
    for cc in ("g++", "clang++"):
        if shutil.which(cc):
            return cc
    return None


DRIVER = r"""
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#define RTC_NOINIT_ATTR
struct Preferences {                      // trap: the hint must never construct this
  Preferences() { std::printf("NVS-TOUCHED\n"); std::exit(7); }
  bool begin(const char*, bool) { return false; }
  uint8_t getUChar(const char*, uint8_t d) { return d; }
  void putUChar(const char*, uint8_t) {}
  void end() {}
};
%s
int main(int argc, char** argv) {
  const char* init = argv[1];
  if (!std::strcmp(init, "garbage"))  std::memset(&g_rtcBoardHint, 0xA5, sizeof(g_rtcBoardHint));
  else if (!std::strcmp(init, "zero")) std::memset(&g_rtcBoardHint, 0, sizeof(g_rtcBoardHint));
  else if (!std::strcmp(init, "badvalue")) { g_rtcBoardHint.magic = BOARD_HINT_MAGIC; g_rtcBoardHint.mode = 9; }
  for (int i = 2; i < argc; i++) {
    if (!std::strcmp(argv[i], "get")) std::printf("%%d\n", (int)bootBoardModeHint());
    else storeBoardModeHint((uint8_t)std::atoi(argv[i]));
  }
  return 0;
}
"""


class T2Behaviour(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = compiler()
        if not cc:
            raise unittest.SkipTest("no host C++ compiler (run in WSL, TASK-3538)")
        block = hint_block(read())
        cls.dir = tempfile.TemporaryDirectory()
        cpp, cls.exe = Path(cls.dir.name) / "hint.cpp", Path(cls.dir.name) / "hint"
        cpp.write_text(DRIVER % block, encoding="utf-8")
        r = subprocess.run([cc, "-std=c++17", "-o", str(cls.exe), str(cpp)], capture_output=True, text=True)
        if r.returncode != 0:
            raise AssertionError("host compile failed:\n" + r.stderr[-3000:])

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def run_ops(self, init, *ops):
        r = subprocess.run([str(self.exe), init, *ops], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, f"driver failed (7 = NVS touched): {r.stdout} {r.stderr}")
        return [int(x) for x in r.stdout.split()]

    def test_power_on_garbage_gives_no_hint(self):
        self.assertEqual(self.run_ops("garbage", "get"), [255])
        self.assertEqual(self.run_ops("zero", "get"), [255])

    def test_store_then_get(self):
        self.assertEqual(self.run_ops("garbage", "4", "get", "0", "get", "3", "get"), [4, 0, 3])

    def test_valid_magic_with_value_out_of_range_gives_no_hint(self):
        self.assertEqual(self.run_ops("badvalue", "get"), [255])

    def test_store_of_a_value_out_of_range_gives_no_hint(self):
        self.assertEqual(self.run_ops("garbage", "9", "get"), [255])


if __name__ == "__main__":
    sys.exit(unittest.main())
