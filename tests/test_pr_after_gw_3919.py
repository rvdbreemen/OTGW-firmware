#!/usr/bin/env python3
"""TASK-3919: after the PIC accepts GW=0 or GW=1, read the gateway mode back at once.

The real requestGatewayModeReadback() is cut from OTGW-Core.ino and compiled with stubs for the PIC state,
the port-25238 client guard and the command queue. The hook itself is checked in checkCommandResponse().
Old-vs-fix: OTGW_CORE_INO=<old OTGW-Core.ino> python tests/test_pr_after_gw_3919.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

CORE_INO = Path(os.environ.get("OTGW_CORE_INO", REPO / "src" / "OTGW-firmware" / "OTGW-Core.ino"))
CORE = CORE_INO.read_text(encoding="utf-8").replace("\r\n", "\n")


def body(src, signature):
    i = src.index(signature)
    return src[i:src.index("\n}\n", i) + 3]


class GatewayModeReadback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        fn = body(CORE, "static void requestGatewayModeReadback()")
        stub = r"""
#include <cstdio>
#include <cstring>
#include <cstdlib>
struct { struct { bool bAvailable; } pic; } state;
static bool g_hold = false, g_queued = false;
static int g_n = 0; static char g_cmd[16]; static bool g_force = false;
static bool otgwStreamClientHoldsPIC() { return g_hold; }
static bool cmdQueueHasPR(char) { return g_queued; }
static void addCommandToQueue(const char* b, int l, bool force) {
  g_n++; strncpy(g_cmd, b, l); g_cmd[l] = 0; g_force = force;
}
""" + fn + r"""
int main(int argc, char** argv) {
  state.pic.bAvailable = atoi(argv[1]) != 0;
  g_hold = atoi(argv[2]) != 0;
  g_queued = atoi(argv[3]) != 0;
  requestGatewayModeReadback();
  printf("n=%d cmd=%s force=%d\n", g_n, g_n ? g_cmd : "-", (int)g_force);
  return 0;
}
"""
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(stub, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, avail, hold, queued):
        r = subprocess.run([str(self.exe), str(int(avail)), str(int(hold)), str(int(queued))],
                           capture_output=True, text=True, check=True)
        return r.stdout.strip()

    def test_reads_the_mode_at_once(self):
        self.assertEqual(self.run_case(1, 0, 0), "n=1 cmd=PR=M force=1")

    def test_no_extra_pr_m_with_a_port_25238_client(self):
        self.assertEqual(self.run_case(1, 1, 0), "n=0 cmd=- force=0")

    def test_no_duplicate_when_pr_m_already_waits(self):
        self.assertEqual(self.run_case(1, 0, 1), "n=0 cmd=- force=0")

    def test_no_readback_without_a_pic(self):
        self.assertEqual(self.run_case(0, 0, 0), "n=0 cmd=- force=0")

    def test_check_command_response_hooks_gw_zero_or_one(self):
        fn = body(CORE, "void checkCommandResponse(const char *buf, unsigned int len){")
        self.assertIn("if (!rejected && cmd[0] == 'G' && cmd[1] == 'W')", fn)
        self.assertIn("gw[0] == '0' || gw[0] == '1'", fn)
        self.assertIn("requestGatewayModeReadback();", fn)
        self.assertLess(fn.index("const bool rejected"), fn.index("requestGatewayModeReadback();"))




class GatewayModeMinuteTick(unittest.TestCase):
    """TASK-3919 AC3: a 60 s tick a few ms early must not skip the minute's PR=M."""

    @classmethod
    def setUpClass(cls):
        fn = body(CORE, "void queryOTGWgatewaymode(){")
        stub = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cstdint>
#define PSTR(x) x
#define F(x) x
#define OTDebugTf(...) do {} while (0)
#define OTDebugTln(...) do {} while (0)
struct { struct { bool bAvailable = true; } pic; struct { bool bGatewayModeKnown = true; } otBus; } state;
static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
static bool otgwStreamClientHoldsPIC() { return false; }
static int g_n = 0; static char g_cmd[16]; static bool g_force = false;
static void addCommandToQueue(const char* b, int l, bool force) {
  g_n++; strncpy(g_cmd, b, l); g_cmd[l] = 0; g_force = force;
}
""" + fn + r"""
int main() {
  state.pic.bAvailable = true; state.otBus.bGatewayModeKnown = true;
  g_ms = 100000; queryOTGWgatewaymode(); int n1 = g_n;
  g_ms = 150000; queryOTGWgatewaymode(); int n2 = g_n;
  g_ms = 159995; queryOTGWgatewaymode(); int n3 = g_n;
  printf("n=%d,%d,%d cmd=%s force=%d\n", n1, n2, n3, g_cmd, (int)g_force);
  return 0;
}
"""
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "minute.cpp"
        cpp.write_text(stub, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "minute.exe")
        if not cls.exe:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_a_few_ms_early_does_not_skip_the_minute_query(self):
        r = subprocess.run([str(self.exe)], capture_output=True, text=True, check=True)
        self.assertEqual(r.stdout.strip(), "n=1,1,2 cmd=PR=M force=1")

if __name__ == "__main__":
    unittest.main(verbosity=2)
