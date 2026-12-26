#!/usr/bin/env python3
"""The room error samples of the day that a filesystem update saved are still there after the start.

initSAT() loads /sat/sat_hcr.json and calls satCycleInit(). That function put the sample list back to empty, after the load.
The test compiles the real satHCRSaveState() and satHCRLoadState(), and the statements of the real satCycleInit() that touch the
heating curve data, and runs them in the order in which the real initSAT() calls them.

Not covered: the rest of satCycleInit(), the flash and the update itself (a bench step).
Old-vs-fix: OTGW_SRC_DIR points at another copy of src/OTGW-firmware.
Run: python tests/test_sat_hcr_samples_kept_at_start.py
"""
import os
import re
import tempfile
import subprocess
import unittest
from pathlib import Path

import hostcc

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("OTGW_SRC_DIR", ROOT / "src" / "OTGW-firmware"))
BOARDS_H = ROOT / "src" / "libraries" / "Platform" / "src" / "boards.h"
CYCLES = (SRC / "SATcycles.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
CONTROL = (SRC / "SATcontrol.ino").read_text(encoding="utf-8").replace("\r\n", "\n")


def func(src, head):
    m = re.search(r"^" + re.escape(head) + r"\s*\{.*?^\}\n", src, re.S | re.M)
    if not m:
        raise AssertionError("definition not found: " + head)
    return m.group(0)


def board(pattern):
    found = set(re.findall(pattern, BOARDS_H.read_text(encoding="utf-8"), re.M))
    if len(found) != 1:
        raise AssertionError("boards.h: %s gives %s" % (pattern, found))
    return found.pop()


def start_steps():
    """The two calls in the order of initSAT()."""
    calls = re.findall(r"^\s*(satHCRLoadState|satCycleInit)\(\);", func(CONTROL, "void initSAT()"), re.M)
    if sorted(calls) != ["satCycleInit", "satHCRLoadState"]:
        raise AssertionError("initSAT() calls: %s" % calls)
    return calls


def program():
    ring = re.findall(r"^static [^\n;(]*\b_hcr_(?:dailyMedian|head|count|samples|sHead|sCount)\b[^\n;]*;", CYCLES, re.M)
    if len(ring) != 6:
        raise AssertionError("heating curve variables: %s" % ring)
    init = [s for s in re.findall(r"^\s*([^/\n]*;)", func(CYCLES, "void satCycleInit()"), re.M) if "_hcr_" in s or "sHeatCurveRec" in s]
    return "".join([
        STUBS % {"days": board(r"^\s*#define HCR_DAYS\s+(\d+)"), "size": board(r"^\s*#define HCR_INTRADAY_SIZE\s+(\d+)"),
                 "idx": board(r"^\s*typedef\s+(\w+)\s+SAT_RING_IDX_T;")},
        "\n".join(ring), "\n",
        func(CYCLES, "static int16_t _hcrToMilli(float degrees)"),
        func(CYCLES, "void satHCRSaveState()"), func(CYCLES, "void satHCRLoadState()"),
        "static void satCycleInit() {\n", "\n".join(init), "\n}\n",
        MAIN.replace("START_STEPS", " ".join(c + "();" for c in start_steps())),
    ])


STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
#include <ctime>
#include <string>
using std::isnan;
#define HCR_DAYS %(days)s
#define HCR_INTRADAY_SIZE %(size)s
typedef %(idx)s SAT_RING_IDX_T;
#define SAT_TEXT_BUF 1024
#define PSTR(s) (s)
#define F(s) (s)
#define FPSTR(s) (s)
#define snprintf_P snprintf
#define SATDebugTf(...) ((void)0)
#define SATDebugTln(...) ((void)0)
#define strlcpy(d, s, n) snprintf(d, n, "%%s", s)
#define SAT_HCR_FILE "/sat/sat_hcr.json"
#define SAT_HCR_FILE_OLD "/sat_hcr.json"
static void satMigrateFile(const char*, const char*) {}
static char* dtostrf(double v, int w, unsigned p, char* out) { sprintf(out, "%%*.*f", w, (int)p, v); return out; }
static struct { struct { bool bSimulation; } sat; } settings;
static struct { struct { char sHeatCurveRec[13]; } sat; } state;
static char textBuf[SAT_TEXT_BUF];
struct SatTextBufLock { char* buf = textBuf; };
static std::string disk; static bool onDisk = false;
struct File {
  bool ok = false; bool writing = false;
  operator bool() const { return ok; }
  void print(const char* s) { if (writing) disk += s; }
  size_t readBytes(char* b, size_t n) { size_t k = disk.size() < n ? disk.size() : n; memcpy(b, disk.data(), k); return k; }
  void close() {}
};
static struct {
  File open(const char*, const char* mode, bool = false) {
    File f; f.writing = mode[0] == 'w';
    if (f.writing) { disk.clear(); onDisk = true; }
    f.ok = onDisk; return f;
  }
} LittleFS;
"""

MAIN = r"""
static void show(const char* what) {
  printf("%s days=%d samples=%d", what, (int)_hcr_count, (int)_hcr_sCount);
  for (int i = 0; i < (int)_hcr_sCount; i++) printf(" %d", (int)_hcr_samples[i]);
  printf("\n");
}
static void restart() {
  memset(_hcr_dailyMedian, 0, sizeof(_hcr_dailyMedian)); memset(_hcr_samples, 0, sizeof(_hcr_samples));
  _hcr_head = _hcr_count = 0; _hcr_sHead = _hcr_sCount = 0;
  START_STEPS
}
int main() {
  restart(); show("nofile");
  _hcr_count = 3; _hcr_head = 3; satHCRSaveState();
  restart(); show("nosamples");
  for (int i = 0; i < 40; i++) _hcr_samples[i] = (int16_t)(i * 50 - 1000);
  _hcr_sCount = _hcr_sHead = 40; satHCRSaveState();
  restart(); show("samples"); printf("head %d\n", (int)_hcr_sHead);
  satHCRSaveState(); restart(); show("again");
  return 0;
}
"""


WANT = " ".join(str(i * 50 - 1000) for i in range(40))


class SamplesAtStart(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(program(), encoding="utf-8")
        exe = hostcc.compile_cpp(cpp, Path(cls.tmp.name) / "t.exe", gcc_flags=("-w",), cl_flags=("/w", "/utf-8"), tail=4000)
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        cls.out = subprocess.run([str(exe)], capture_output=True, text=True, timeout=30, check=True).stdout.splitlines()

    def test_without_a_file_the_list_is_empty(self):
        self.assertEqual(self.out[0], "nofile days=0 samples=0")

    def test_a_file_without_samples_gives_an_empty_list(self):
        self.assertEqual(self.out[1], "nosamples days=3 samples=0")

    def test_the_samples_of_the_file_are_there_after_the_start(self):
        self.assertEqual(self.out[2], "samples days=3 samples=40 " + WANT)
        self.assertEqual(self.out[3], "head 40")   # the next sample goes behind them

    def test_a_second_restart_keeps_them_too(self):
        self.assertEqual(self.out[4], "again days=3 samples=40 " + WANT)


if __name__ == "__main__":
    unittest.main()
