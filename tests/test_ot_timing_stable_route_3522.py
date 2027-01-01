#!/usr/bin/env python3
"""TASK-3522 AC1: a stable build has no /api/v2/debug/ottiming, a prerelease build has it.

The real route code (the start of handleDebugDump in restAPI.ino, up to the snapshot of the full debug dump) is compiled twice: with the real
version.h as it is on dev, and with version.h after the edit that the release flow makes (.claude/skills/release-2x/SKILL.md: the
_VERSION_PRERELEASE define becomes a comment). On a release commit, where that edit is done already, the first header is made by undoing it.
The handler block of OTDirect.ino goes through the preprocessor with the same two headers.

What a stable build answers: a GET falls through to the general debug dump (as for any unknown word behind /debug/), a POST gets 405.
The stubs only record what was called. Not covered: a complete stable firmware image. Needs MSVC (same vcvars lookup as the other host tests).
Run: python tests/test_ot_timing_stable_route_3522.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import hostcc  # noqa: E402

REPO = HERE.parent
FW = REPO / "src" / "OTGW-firmware"
SKILL = REPO / ".claude" / "skills" / "release-2x" / "SKILL.md"

ROUTE_GUARD = "#if defined(_VERSION_PRERELEASE) && HAS_DIRECT_OT\n  if (wc > 4 && strcasecmp_P(words[4], PSTR(\"ottiming\"))"
HANDLER_GUARD = "#if defined(_VERSION_PRERELEASE)\n// TASK-3522 timing endpoint begin"

STUBS = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#define HAS_DIRECT_OT 1
#define PSTR(s) s
#define F(s) s
#define strcasecmp_P _stricmp
static const size_t API_WORD_LEN = 32;
enum HTTPMethod { HTTP_GET, HTTP_POST };
static void handleDebugFlags(const char[][API_WORD_LEN], uint8_t, HTTPMethod)     { std::puts("flags"); }
static void handleDebugRestGate(const char[][API_WORD_LEN], uint8_t, HTTPMethod)  { std::puts("restgate"); }
static void handleDebugCbufProbe(const char[][API_WORD_LEN], uint8_t, HTTPMethod) { std::puts("cbufprobe"); }
static void handleDebugPsramHold(const char[][API_WORD_LEN], uint8_t, HTTPMethod) { std::puts("psramhold"); }
static void handleDebugOtTiming(HTTPMethod)   { std::puts("ottiming"); }
static void sendApiMethodNotAllowed(const char*) { std::puts("405"); }
static bool checkHttpAuth()                   { return true; }
static uint32_t platformMaxFreeBlock()        { return 100000; }
static void sendApiBusyLowHeap()              { std::puts("503"); }
"""

MAIN = r"""
  std::puts("full dump");
}
int main(int, char** argv) {
  char words[8][API_WORD_LEN] = {"", "api", "v2", "debug"};
  strcpy_s(words[4], argv[1]);
  handleDebugDump(words, 5, argv[2][0] == 'P' ? HTTP_POST : HTTP_GET, "");
  return 0;
}
"""


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


def prerelease_version(header: str) -> str:
    """version.h as on dev. On a release commit the define is a comment already: undo that, so that both builds are tested there too."""
    out, n = re.subn(r"(?m)^(?://)?#define _VERSION_PRERELEASE (?=\S)", "#define _VERSION_PRERELEASE ", header)
    if n != 1:
        raise AssertionError(f"_VERSION_PRERELEASE is in {n} define lines of version.h, in use or as a comment")
    return out


def stable_version(header: str) -> str:
    """The edit of the release flow: the define becomes a comment."""
    out, n = re.subn(r"(?m)^#define _VERSION_PRERELEASE ", "//#define _VERSION_PRERELEASE ", header)
    if n != 1:
        raise AssertionError(f"_VERSION_PRERELEASE is defined {n} times in version.h")
    return out


def route_code(rest: str) -> str:
    a = rest.rindex("static void handleDebugDump(const char words[]")   # the first one is the prototype
    return rest[a:rest.index("  // Freeze every volatile input ONCE", a)]


def handler_code(otd: str) -> str:
    """The #if block around the handler, up to the end of the handler."""
    a = otd.rindex("#if", 0, otd.index("// TASK-3522 timing endpoint begin"))
    return otd[a:otd.index("// TASK-3522 timing endpoint end", a)] + "\n#endif\n"


class StableRoute(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cc = hostcc.choose()
        if not cls.cc:
            raise unittest.SkipTest("no host compiler")
        cls.d = Path(tempfile.mkdtemp(prefix="ottiming_route_"))
        cls.addClassCleanup(shutil.rmtree, cls.d, True)
        cls.rest, cls.otd, cls.version = read(FW / "restAPI.ino"), read(FW / "OTDirect.ino"), prerelease_version(read(FW / "version.h"))
        cls.n = 0
        cls.pre = cls.build(cls.version, cls.rest)
        cls.stable = cls.build(stable_version(cls.version), cls.rest)

    @classmethod
    def preprocess(cls, cpp: Path) -> str:
        """The source text that is left after the #if lines."""
        name, path = cls.cc
        cmd = f'call "{path}" >nul && cl /nologo /EP "{cpp.name}"' if name == "cl" else [path, "-std=c++17", "-E", "-P", cpp.name]
        r = subprocess.run(cmd, shell=name == "cl", cwd=cls.d, capture_output=True, text=True)
        if r.returncode:
            raise AssertionError("host preprocess failed:\n" + r.stdout[-3000:] + r.stderr[-1000:])
        return r.stdout

    @classmethod
    def build(cls, version: str, rest: str) -> Path:
        cls.n += 1
        cpp = cls.d / f"route{cls.n}.cpp"
        cpp.write_text(version + STUBS + route_code(rest) + MAIN, encoding="utf-8")
        return hostcc.compile_cpp(cpp, cpp.with_suffix(".exe"), gcc_flags=("-w",), cl_flags=("/W0",))

    @classmethod
    def has_handler(cls, version: str, otd: str) -> bool:
        cls.n += 1
        cpp = cls.d / f"handler{cls.n}.cpp"
        cpp.write_text(version + handler_code(otd), encoding="utf-8")
        return "void handleDebugOtTiming(" in cls.preprocess(cpp)

    @staticmethod
    def call(exe: Path, word: str, method: str = "GET") -> str:
        return subprocess.run([str(exe), word, method], capture_output=True, text=True, check=True).stdout.strip()

    def test_the_release_flow_makes_the_edit_this_test_assumes(self):
        self.assertIn("s|^#define _VERSION_PRERELEASE |//#define _VERSION_PRERELEASE |", read(SKILL))

    def test_prerelease_build_has_the_route_and_the_handler(self):
        self.assertEqual([self.call(self.pre, "ottiming", m) for m in ("GET", "POST")], ["ottiming", "ottiming"])
        self.assertTrue(self.has_handler(self.version, self.otd))

    def test_stable_build_has_no_route(self):
        self.assertEqual(self.call(self.stable, "ottiming", "GET"), self.call(self.stable, "nosuchword", "GET"))
        self.assertEqual([self.call(self.stable, "ottiming", m) for m in ("GET", "POST")], ["full dump", "405"])

    def test_stable_build_has_no_handler(self):
        self.assertFalse(self.has_handler(stable_version(self.version), self.otd))

    def test_mutant_route_guard_removed_is_caught(self):
        m = self.rest.replace(ROUTE_GUARD, ROUTE_GUARD.replace("defined(_VERSION_PRERELEASE) && ", ""), 1)
        self.assertNotEqual(m, self.rest)
        self.assertEqual(self.call(self.build(stable_version(self.version), m), "ottiming"), "ottiming")

    def test_mutant_handler_guard_removed_is_caught(self):
        m = self.otd.replace(HANDLER_GUARD, HANDLER_GUARD.replace("defined(_VERSION_PRERELEASE)", "1"), 1)
        self.assertNotEqual(m, self.otd)
        self.assertTrue(self.has_handler(stable_version(self.version), m))

    def test_an_empty_define_would_keep_the_route(self):
        # defined() is true for an empty macro, so the release edit has to remove the define and not only its value
        empty = re.sub(r"(?m)^#define _VERSION_PRERELEASE .*$", "#define _VERSION_PRERELEASE", self.version)
        self.assertEqual(self.call(self.build(empty, self.rest), "ottiming"), "ottiming")


if __name__ == "__main__":
    unittest.main(verbosity=2)
