#!/usr/bin/env python3
"""TASK-3114: a PS=1 summary f8.8 field must never write past valueBuf[12] in publishPSSummaryFieldValue().

The test cuts the real publishPSSummaryFieldValue() and its parse helpers out of OTGW-Core.ino and compiles them
with AddressSanitizer. dtostrf() is stubbed like the Arduino one (no size argument, sprintf "%*.*f"), so a value
with 9+ integer digits or a large exponent writes past the 12-byte stack buffer and ASan aborts.

Red on the old code: test_huge_values_rejected (stack-buffer-overflow on 1111111110 / 1e30 / -1e30).
Controls (green before and after): in-range f8.8 values such as 21.50, -12.25 and 127.99 are still published.
The fuzz harness named in the task (tests/test_fuzz_ot_line_bridge.py) never landed on dev; this test covers its
known finding instead.
Old-vs-fix: OTGW_SRC_DIR points at another copy of src/OTGW-firmware.
Run: python tests/test_ps_summary_f88_overflow.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(os.environ.get("OTGW_SRC_DIR", ROOT / "src/OTGW-firmware"))


def cut(src, sig, optional=False):
    m = re.search(re.escape(sig) + r"\s*\{", src)
    if not m:
        if optional:
            return ""
        raise AssertionError(f"definition not found: {sig}")
    depth = 0
    for i in range(m.end() - 1, len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if depth == 0:
            return src[m.start():i + 1]
    raise AssertionError(f"unbalanced braces after {sig}")


PRELUDE = r"""#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#include <cmath>
#include <climits>
#define PSTR(s) s
#define DebugTf(...) do {} while (0)
enum { ot_f88, ot_s16, ot_u16, ot_s8s8, ot_u8u8, ot_u8, ot_flag8flag8 };
enum { OT_VALSRC_SUMMARY = 1 };
struct { int type; } OTlookupitem;
struct {
  int Texhaust, TdhwSetUBTdhwSetLB, MaxTSetUBMaxTSetLB, MaxCapacityMinModLevel, ControlSetpointVH,
      RelativeVentilation, Statusflags, StatusVH;
  uint16_t RBPflags;
} OTcurrentSystemState;
static bool sRBPflagsKnown = false;   // TASK-3580: publishPSSummaryFieldValue() sets it
static uint16_t currentTrackedSeconds() { return 1; }
static bool is_msgid_valid_for_master_topic_in_ps_summary(decltype(OTlookupitem)&) { return true; }
static void sendMQTTData(const char* topic, const char* value) { std::printf("%s=%s\n", topic, value); }
static void setMsgLastUpdated(uint8_t, uint16_t) {}
static void updatePSSummaryFloatState(uint8_t, float) {}
static void updatePSSummaryU16State(uint8_t, uint16_t) {}
static void recordValueSource(uint8_t, int) {}
static void publishPSSummarySplitBytes(const char*, const char*, const char*, const char*, const char*) {}
static int publishCombinedStatusState(uint8_t, uint8_t) { return 0; }
static int publishCombinedStatusVHState(uint8_t, uint8_t) { return 0; }
static uint16_t publishRBPFlagsState(uint8_t, uint8_t, uint8_t, uint8_t) { return 0; }
static bool parsePSSummaryS8S8(const char*, int8_t&, int8_t&) { return false; }
static bool parsePSSummaryU8U8(const char*, uint8_t&, uint8_t&) { return false; }
static bool parsePSSummaryFlag8Flag8(const char*, uint8_t&, uint8_t&) { return false; }
static char* itoa(int v, char* b, int) { std::sprintf(b, "%d", v); return b; }
static char* utoa(unsigned v, char* b, int) { std::sprintf(b, "%u", v); return b; }
// Arduino dtostrf takes no buffer size.
static char* dtostrf(double v, signed char w, unsigned char p, char* b) { std::sprintf(b, "%*.*f", w, p, v); return b; }
"""

MAIN = r"""
int main(int argc, char** argv) {
  for (int i = 1; i < argc; i++) {
    OTlookupitem.type = ot_f88;
    if (!publishPSSummaryFieldValue(24, ot_f88, "Tr", argv[i])) std::printf("rejected=%s\n", argv[i]);
  }
  return 0;
}
"""


def run(values):
    cc = next((c for c in ("g++", "clang++") if shutil.which(c)), None)
    if cc is None:
        raise unittest.SkipTest("no C++ compiler")
    core = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8")
    parts = [
        cut(core, "static bool parseStrictSignedLong(const char *text, long minValue, long maxValue, long &value)"),
        cut(core, "static bool parseStrictUnsignedLong(const char *text, unsigned long maxValue, unsigned long &value)"),
        cut(core, "static bool parseStrictFloat(const char *text, float &value)"),
        cut(core, "static bool parsePSSummaryF88(const char *text, float &value)", optional=True),
        cut(core, "static bool publishPSSummaryFieldValue(uint8_t msgid, uint8_t valueType, const char *label, const char *rawField)"),
    ]
    code = PRELUDE + "\n".join(p for p in parts if p) + MAIN
    with tempfile.TemporaryDirectory() as d:
        cpp, exe = Path(d) / "t.cpp", Path(d) / "t"
        cpp.write_text(code)
        r = subprocess.run([cc, "-std=c++17", "-w", "-g", "-fsanitize=address", "-fno-omit-frame-pointer",
                            "-o", str(exe), str(cpp)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError(r.stderr[-3000:])
        return subprocess.run([str(exe), *values], capture_output=True, text=True,
                              env={**os.environ, "ASAN_OPTIONS": "detect_leaks=0"})


class PsSummaryF88(unittest.TestCase):
    def test_in_range_values_published(self):
        r = run(["21.50", "-12.25", "127.99", "-128.00", "0"])
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertEqual(r.stdout.split(), ["Tr=21.50", "Tr=-12.25", "Tr=127.99", "Tr=-128.00", "Tr=0.00"])

    def test_huge_values_rejected(self):
        bad = ["1111111110", "1e30", "-1e30", "128", "-128.5", "nan", "inf"]
        r = run(bad)
        self.assertEqual(r.returncode, 0, "crash or ASan report:\n" + r.stderr[-2000:])
        self.assertEqual(r.stdout.split(), [f"rejected={v}" for v in bad])


if __name__ == "__main__":
    unittest.main()
