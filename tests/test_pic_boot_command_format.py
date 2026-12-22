#!/usr/bin/env python3
"""TASK-3480 (GitHub #713): configured PIC boot commands use the same format rule as the REST command path.

sendPICBootCommands() (OTGW-Core.ino) used its own check: two letters and '='. TASK-1709 widened the REST rule to
otgwCommandFormatOk() (OTGW-firmware.h): a letter, then a letter or digit, then '='. So boot commands such as C2=
and H2= were logged as "skipped invalid" and never reached the PIC.

The test cuts the real sendPICBootCommands() and the real otgwCommandFormatOk() out of the sources and compiles
them with g++; settings, the debug macro and addCommandToQueue() are recording stubs.

Red on the old code: test_digit_second_char_is_queued (C2=, H2= skipped).
Controls (green before and after): two-letter commands are queued; malformed ones (3A=1, X=1, C2) are skipped.
Old-vs-fix: OTGW_SRC_DIR points at another copy of src/OTGW-firmware.
Run: python tests/test_pic_boot_command_format.py
"""
import os
import re
import subprocess
import tempfile
import unittest
from pathlib import Path

import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("OTGW_SRC_DIR", ROOT / "src/OTGW-firmware"))


def cut(src, sig):
    m = re.search(re.escape(sig) + r"\s*\{", src)
    if not m:
        raise AssertionError(f"definition not found: {sig}")
    depth = 0
    for i in range(m.end() - 1, len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if depth == 0:
            return src[m.start():i + 1]
    raise AssertionError(f"unbalanced braces after {sig}")


PRELUDE = r"""#include <cstdio>
#include <cstring>
#include <cctype>
#include <string>
#include <vector>
#define PSTR(s) s
#define CSTR(s) (s)
#define OTDebugTf(...) do {} while (0)
static std::vector<std::string> g_queued;
static void addCommandToQueue(const char* c, size_t n, bool) { g_queued.push_back(std::string(c, n)); }
static bool isPICEnabled() { return true; }
struct { struct { bool bEnable; char sCommands[129]; } picBoot; } settings;
// MSVC and glibc before 2.38 have no strlcpy; the own name avoids a clash where the C library has it.
#define strlcpy otgw_test_strlcpy
static size_t strlcpy(char* d, const char* s, size_t n) {
  size_t l = strlen(s);
  if (n) { size_t c = l >= n ? n - 1 : l; memcpy(d, s, c); d[c] = 0; }
  return l;
}
"""

MAIN = r"""
int main(int argc, char** argv) {
  settings.picBoot.bEnable = true;
  std::snprintf(settings.picBoot.sCommands, sizeof settings.picBoot.sCommands, "%s", argv[1]);
  sendPICBootCommands();
  for (auto& q : g_queued) std::printf("%s\n", q.c_str());
  return 0;
}
"""


def queued(commands):
    core = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8")
    hdr = (SRC / "OTGW-firmware.h").read_text(encoding="utf-8")
    fmt = cut(hdr, "inline bool otgwCommandFormatOk(const char* s, size_t len)").replace("inline ", "static ", 1)
    code = PRELUDE + fmt + "\n" + cut(core, "void sendPICBootCommands()") + MAIN
    with tempfile.TemporaryDirectory() as d:
        cpp, exe = Path(d) / "t.cpp", Path(d) / "t"
        cpp.write_text(code)
        exe = hostcc.compile_cpp(cpp, exe, gcc_flags=("-w",), cl_flags=("/w",))
        if exe is None:
            raise unittest.SkipTest("no C++ compiler")
        out = subprocess.run([str(exe), commands], capture_output=True, text=True, check=True).stdout
    return out.split()


class PicBootCommandFormat(unittest.TestCase):
    def test_digit_second_char_is_queued(self):
        self.assertEqual(queued("C2=30;H2=1"), ["C2=30", "H2=1"])

    def test_two_letter_commands_still_queued(self):
        self.assertEqual(queued("GW=1;SC=12:00/1;ms=1"), ["GW=1", "SC=12:00/1", "ms=1"])

    def test_malformed_commands_skipped(self):
        self.assertEqual(queued("3A=1;X=1;C2;2C=5;GW=R"), ["GW=R"])

    def test_boot_path_uses_shared_rule(self):
        body = cut((SRC / "OTGW-Core.ino").read_text(encoding="utf-8"), "void sendPICBootCommands()")
        self.assertIn("otgwCommandFormatOk(", body)


if __name__ == "__main__":
    unittest.main()
