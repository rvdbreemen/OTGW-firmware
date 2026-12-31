#!/usr/bin/env python3
"""TASK-3135 (architect second read, M4 on OT-Direct): a bridge line that waits in the OT-Direct text ring stays a bridge line.

ADR-302 decision 8: port 25238 bridge traffic is not recorded. handleOTDirectBridgeStream() sets otdBridgeLine around
sendPICSerial() so handleOTDirectCommand() records no EV_OTD_CMD and mutes its debug line. But when the line has to wait
in the otdCmdTextRing (older commands queued and a master request in flight), otdCmdTextDrain() runs it later, when the
flag is long gone: the raw bridge text was recorded as EV_OTD_CMD and printed into the stream.

The ring entry now carries the flag (set in otdCmdTextPush from otdBridgeLine) and the drain sets otdBridgeLine per entry
around handleOTDirectCommand() and restores it afterwards (so a drain called from the bridge path does not mark an older
REST command as bridge either).

The code under test is REAL: the "// --- otdCmdTextRing" block of OTDirect.ino, compiled on the host (same harness shape as
tests/test_otd_loop_task_commands.py). handleOTDirectCommand() is a stand-in that records otdBridgeLine as it sees it.
Old-vs-fix: OTGW_OTD_INO=<old OTDirect.ino> python tests/test_otd_ring_bridge_flag_3135.py
Run: python tests/test_otd_ring_bridge_flag_3135.py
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

OTD_INO = Path(os.environ.get("OTGW_OTD_INO", REPO / "src" / "OTGW-firmware" / "OTDirect.ino"))
OTD = OTD_INO.read_text(encoding="utf-8").replace("\r\n", "\n")

PRE = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include <mutex>
#include <string>
#include <vector>
static struct { struct { uint16_t iCmdRingDropped = 0; } otd; } state;
#define PIC_CMD_MAX_LEN 15
struct portMUX_TYPE { std::mutex m; };
#define portMUX_INITIALIZER_UNLOCKED {}
#define portENTER_CRITICAL(x) ((x)->m.lock())
#define portEXIT_CRITICAL(x) ((x)->m.unlock())
static bool otMasterRequestActive = false;
static volatile bool otdBridgeLine = false;
struct Ran { std::string text; bool bridgeSeen; };
static std::vector<Ran> g_ran;
static void otOverrideNoteCommand(const char*, int) {}
static void reportCommandDropped(const char*) {}   // TASK-3904; tested in test_otd_loop_task_commands.py
static void clearCommandDropped() {}
bool handleOTDirectCommand(const char* buf, int len, bool satOwn = false) {
  g_ran.push_back({std::string(buf, len), (bool)otdBridgeLine}); return true;
}
"""

MAIN = r"""
static void dump(const char* tag) {
  printf("%s", tag);
  for (auto& r : g_ran) printf(" %s:%s", r.text.c_str(), r.bridgeSeen ? "bridge" : "plain");
  printf(" flag_after=%d\n", (int)otdBridgeLine); g_ran.clear();
}
int main(int argc, char** argv) {
  const std::string mode = argc > 1 ? argv[1] : "";
  if (mode == "waiting_bridge_line") {     // REST command, then a bridge line (flag set around the push), drained later with the flag off
    otdCmdTextPush("CS=20", 5, false);
    otdBridgeLine = true; otdCmdTextPush("PR=A", 4, false); otdBridgeLine = false;
    otdCmdTextPush("CS=21", 5, false);
    otdCmdTextDrain(); dump("ran");
  } else if (mode == "drain_from_bridge_path") {   // drain called while the flag is on (sendPICSerial from the bridge): older REST entry stays plain
    otdCmdTextPush("GW=R", 4, false);
    otdBridgeLine = true; otdCmdTextDrain(); dump("ran");
  }
  return 0;
}
"""

_tmp = None
_exe = None


def setUpModule():
    global _tmp, _exe
    m = re.search(r"// --- otdCmdTextRing begin\n(.*?)// --- otdCmdTextRing end", OTD, re.S)
    assert m, "ring block not found"
    src = PRE + m.group(1) + MAIN
    _tmp = Path(tempfile.mkdtemp(prefix="otd_bridge_"))
    cpp = _tmp / "t.cpp"
    cpp.write_text(src, encoding="utf-8")
    _exe = compile_cpp(cpp, _tmp / ("t.exe" if os.name == "nt" else "t"))
    if _exe is None:
        raise unittest.SkipTest("no C++ compiler")


def tearDownModule():
    if _tmp:
        shutil.rmtree(_tmp, ignore_errors=True)


def run(mode):
    return subprocess.run([str(_exe), mode], capture_output=True, text=True, check=True, timeout=60).stdout.splitlines()


class RingKeepsTheBridgeFlag(unittest.TestCase):
    def test_a_waiting_bridge_line_runs_as_a_bridge_line(self):
        self.assertEqual(run("waiting_bridge_line")[0], "ran CS=20:plain PR=A:bridge CS=21:plain flag_after=0")

    def test_a_drain_from_the_bridge_path_does_not_mark_older_commands(self):
        self.assertEqual(run("drain_from_bridge_path")[0], "ran GW=R:plain flag_after=1",
                         "the flag is restored to what the caller had (on), the older REST command saw it off")

    def test_the_handler_still_checks_the_flag_before_recording(self):
        i = OTD.index("bool handleOTDirectCommand(const char* buf, int len, bool satOwn) {")
        body = OTD[i:i + 1200]
        self.assertIn("if (!otdBridgeLine) remoteTelemetryEvOtdCmd(", body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
