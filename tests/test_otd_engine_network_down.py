#!/usr/bin/env python3
"""TASK-3521: the OT-Direct engine runs when the network is down.

On OT-Direct the ESP is the gateway. doBackgroundTasks() called loopOTDirect() only inside its isNetworkUp() block, so
after a WiFi loss no master frame left the unit for about 60 s (two 30 s reconnect attempts before the AP fallback), and
with wifinoportal on until WiFi returned. The OpenTherm spec asks for a frame at least every 1 s + 15 % (v4.2 p.26-27).

The code under test is REAL: doBackgroundTasks() (and runOTDirectEngine() when it exists) are cut out of
OTGW-firmware.ino and compiled on the host; every function they call is a stub that records the call. This proves the
call structure of doBackgroundTasks(), not the frame timing on the bus: that proof is the bench run of TASK-3521 AC1-AC3.

Old-vs-fix: OTGW_MAIN_INO points at another OTGW-firmware.ino (for example the parent commit's copy); the old file fails
test_engine_runs_without_network.
Run: python tests/test_otd_engine_network_down.py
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

FW = REPO / "src" / "OTGW-firmware"
MAIN = Path(os.environ.get("OTGW_MAIN_INO", FW / "OTGW-firmware.ino")).read_text(encoding="utf-8").replace("\r\n", "\n")


def braced(src, start_pat):
    m = re.search(start_pat, src, re.M)
    if not m:
        return None
    i, depth = src.index("{", m.end() - 1), 0
    for j in range(i, len(src)):
        if src[j] == "{":
            depth += 1
        elif src[j] == "}":
            depth -= 1
            if depth == 0:
                return src[m.start():j + 1]
    return None


# Everything doBackgroundTasks() calls, as recording stubs. The timers never fire (DUE() is false): the periodic
# housekeeping they guard is not what this test is about.
PROG = r"""
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#define HAS_DIRECT_OT 1
#define HAS_ETH_CAPABLE 0
#define MDNS_NEEDS_UPDATE 0
#define DECLARE_TIMER_SEC(name, ...) static bool name = false
#define DUE(name) (false && name)
static std::vector<std::string> g_calls;
static void rec(const char* n) { g_calls.push_back(n); }
#define connProbe(tag) rec("probe:" #tag)
enum HeapHealth { HEAP_OK, HEAP_CRITICAL };
struct { bool bSetupComplete; struct { bool bESPactive, bPICactive; } flash; } state;
static bool g_netUp = false, g_otdEnabled = true;
static bool isFlashing() { return state.flash.bESPactive || state.flash.bPICactive; }
static bool isNetworkUp() { return g_netUp; }
static bool isUplinkUp() { return g_netUp; }   // TASK-3617 edge input; the AP fallback is out of scope here
static bool isOTDirectEnabled() { return g_otdEnabled; }
static HeapHealth getHeapHealth() { return HEAP_OK; }
#define STUB(n) static void n() { rec(#n); }
STUB(feedWatchDog) STUB(loopWifi) STUB(telnetRelistenTick) STUB(loopEthernet) STUB(emergencyHeapRecovery)
STUB(loopLittleFSStatus) STUB(crashLogCacheLoop) STUB(handleEspFlashBackgroundTasks) STUB(handlePicFlashBackgroundTasks)
STUB(handleDebug) STUB(handleOTGWstream) STUB(handleMQTT) STUB(handleOTReplay) STUB(handlePICSerial)
STUB(handleOTDirectBridgeStream) STUB(loopOTDirect) STUB(handleWebSocket) STUB(handleWebserverListener) STUB(loopNTP)
STUB(yield)
static void netLinkEdgeTick(bool) { rec("netLinkEdgeTick"); }   // TASK-3617, covered by test_net_link_loss_services_3617.py

@@CODE@@

static int count(const char* n) { int c = 0; for (auto& s : g_calls) if (s == n) c++; return c; }
static int pos(const char* n) { for (size_t i = 0; i < g_calls.size(); i++) if (g_calls[i] == n) return (int)i; return -1; }

int main(int argc, char** argv) {
  // argv: setupComplete netUp otdEnabled espFlash picFlash
  state.bSetupComplete = argv[1][0] == '1';
  g_netUp = argv[2][0] == '1';
  g_otdEnabled = argv[3][0] == '1';
  state.flash.bESPactive = argv[4][0] == '1';
  state.flash.bPICactive = argv[5][0] == '1';
  doBackgroundTasks();
  printf("engine=%d bridge=%d mqtt=%d pic=%d probe=%d engine_after_pic=%d\n",
         count("loopOTDirect"), count("handleOTDirectBridgeStream"), count("handleMQTT"), count("handlePICSerial"),
         count("probe:CPROBE_POST_OTD"),
         (pos("loopOTDirect") > pos("handlePICSerial") && pos("handlePICSerial") >= 0) ? 1 : 0);
  return 0;
}
"""


class EngineWithoutNetwork(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        dbt = braced(MAIN, r"^void doBackgroundTasks\(\)\s*\{")
        assert dbt, "doBackgroundTasks() not found in OTGW-firmware.ino"
        helper = braced(MAIN, r"^static void runOTDirectEngine\(\)\s*\{") or ""
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cpp = d / "dbt.cpp"
        cpp.write_text(PROG.replace("@@CODE@@", helper + "\n" + dbt), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / ("dbt.exe" if os.name == "nt" else "dbt"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, setup=1, net=0, otd=1, esp=0, pic=0):
        out = subprocess.run([str(self.exe), str(setup), str(net), str(otd), str(esp), str(pic)],
                             capture_output=True, text=True, check=True).stdout
        return {k: int(v) for k, v in (kv.split("=") for kv in out.split())}

    def test_engine_runs_without_network(self):
        r = self.run_case(net=0)
        self.assertEqual(r["engine"], 1, "loopOTDirect() must run when the network is down (TASK-3521)")
        self.assertEqual(r["probe"], 1, "connProbe(CPROBE_POST_OTD) follows the engine")

    def test_network_services_stay_behind_the_gate(self):
        r = self.run_case(net=0)
        self.assertEqual(r["bridge"], 0, "the TCP 25238 bridge needs the network (AC6)")
        self.assertEqual(r["mqtt"], 0)
        self.assertEqual(r["pic"], 0, "the PIC path is not touched (AC6)")

    def test_network_up_runs_engine_once_after_pic_serial(self):
        r = self.run_case(net=1)
        self.assertEqual(r["engine"], 1, "exactly one engine pass per background pass")
        self.assertEqual(r["bridge"], 1)
        self.assertEqual(r["engine_after_pic"], 1, "position unchanged: after handlePICSerial()")

    def test_no_engine_while_flashing(self):
        for net in (0, 1):
            for esp, pic in ((1, 0), (0, 1)):
                with self.subTest(net=net, esp=esp, pic=pic):
                    self.assertEqual(self.run_case(net=net, esp=esp, pic=pic)["engine"], 0)

    def test_no_engine_when_otdirect_disabled(self):
        for net in (0, 1):
            with self.subTest(net=net):
                self.assertEqual(self.run_case(net=net, otd=0)["engine"], 0)

    def test_nothing_before_setup_complete(self):
        self.assertEqual(self.run_case(setup=0, net=0)["engine"], 0)


if __name__ == "__main__":
    unittest.main()
