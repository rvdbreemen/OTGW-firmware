#!/usr/bin/env python3
"""TASK-3892 (Robert 2026-12-26: less debug text in a remote telemetry record): the lines of the MQTT gate, one per value
for every publish or skip, were 89 % of the debug bytes of a record. Telnet keeps them, the record leaves them out unless
the telemetry mode asks for mqttgate.

1. Compiles the real CoreMQTTDebugTf macro and coreMQTTDebugOn() of OTGW-Core.ino (the GNU statement expression is
   rewritten to do/while, because the host compiler does not know it) against a sink that honours the mute, and checks the
   four combinations of the user's flag and the telemetry mode.
2. Every "MQTT gate" and "MQTT bit" line goes through that macro, and nothing in that code asks the user's flag alone.
3. The lines that the analysis reads (SATTUNEH, uploads and losses) are not in this category.
Red on 20c8f1080: with the flag on, as in every prerelease build, the lines were recorded whatever the mode said.
OTGW_SRC_DIR=<dir> runs it against another copy of src/OTGW-firmware.
Run: python tests/test_telemetry_mqttgate_not_recorded_3892.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", HERE.parent / "src" / "OTGW-firmware"))
CORE = (SRC / "OTGW-Core.ino").read_text(encoding="utf-8")
LINE = re.compile(r'(\w+)\(PSTR\("(MQTT gate |MQTT bit\[)')

HARNESS = r"""
#include <cstdio>
#define HAS_REMOTE_TELEMETRY 1
#define PSTR(s) (s)
#define DBGREC_MQTTGATE (1u << 8)
struct { struct { bool bMQTTGate; } debug; } state;
static unsigned recMask = 0;
static bool muted = false;
static int telnetLines = 0, recordLines = 0, argCalls = 0;
static bool remoteTelemetryRecords(unsigned bit) { return (recMask & bit) != 0; }
#define DEBUG_REC(bit) remoteTelemetryRecords(bit)
static void remoteTelemetryMute(bool on) { muted = on; }
static void sink(bool telnet, const char *, int) { if (telnet) telnetLines++; if (!muted) recordLines++; }
#define DebugTfX(t, ...) sink((t), __VA_ARGS__)
#define DebugTf(...) sink(true, __VA_ARGS__)
#define DEBUG_GATED(member, bit, s, ...) \
  do { const bool _dbgT = state.debug.member; if (_dbgT || DEBUG_REC(bit)) s(_dbgT, __VA_ARGS__); } while (0)
@CODE@
static int arg() { argCalls++; return 1; }
int main() {
  for (int flag = 0; flag < 2; flag++)
    for (int rec = 0; rec < 2; rec++) {
      state.debug.bMQTTGate = flag != 0;
      recMask = rec ? (1u << 8) : ~(1u << 8);
      muted = false;
      telnetLines = recordLines = argCalls = 0;
      CoreMQTTDebugTf(PSTR("x"), arg());
      const bool leak = muted;
      printf("%d%d %d %d %d %d\n", flag, rec, telnetLines, recordLines, argCalls, (int)leak);
    }
  return 0;
}
"""


def macro_code():
    a = CORE.index("// =====================[ MQTT throttle helpers ]")
    b = CORE.index("static char mqttPublishSourceTag", a)
    code = CORE[a:b].replace("\r\n", "\n")
    return code.replace("({", "do {").replace("})", "} while (0)")


class Macro(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "m.cpp"
        cpp.write_text(HARNESS.replace("@CODE@", macro_code()), encoding="utf-8")
        exe = compile_cpp(cpp, Path(cls.tmp.name) / ("m.exe" if os.name == "nt" else "m"))
        if exe is None:
            raise unittest.SkipTest("no host compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.split("\n")
        cls.r = {x.split()[0]: tuple(int(v) for v in x.split()[1:]) for x in out if x}

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_flag_on_default_mode_is_telnet_only(self):
        self.assertEqual(self.r["10"], (1, 0, 1, 0), "telnet, record, arguments evaluated, mute left on")

    def test_flag_on_and_asked_for_goes_to_both(self):
        self.assertEqual(self.r["11"], (1, 1, 1, 0))

    def test_flag_off_and_asked_for_is_recorded_only(self):
        self.assertEqual(self.r["01"], (0, 1, 1, 0))

    def test_flag_off_default_mode_costs_nothing(self):
        self.assertEqual(self.r["00"], (0, 0, 0, 0))


class Sites(unittest.TestCase):
    def test_every_line_goes_through_the_macro(self):
        found = [m.group(1) for m in LINE.finditer(CORE)]
        self.assertGreaterEqual(len(found), 13)
        self.assertEqual(set(found), {"CoreMQTTDebugTf"})

    def test_the_flag_alone_gates_nothing(self):
        # with the flag alone a full or custom mode would miss the line on a build where telnet does not show it
        self.assertNotRegex(CORE, r"if \(!?state\.debug\.bMQTTGate\)")
        self.assertEqual(len(re.findall(r"if \(!?coreMQTTDebugOn\(\)\)", CORE)), 6)

    def test_lines_the_analysis_reads_are_not_in_this_category(self):
        for path in sorted(SRC.glob("*.ino")) + sorted(SRC.glob("*.h")):
            for line in path.read_text(encoding="utf-8").splitlines():
                if "CoreMQTTDebugTf(" in line and "#define" not in line and "//" not in line.split("CoreMQTTDebugTf(")[0]:
                    self.assertRegex(line, LINE, path.name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
