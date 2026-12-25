#!/usr/bin/env python3
"""TASK-3339 U3b (ADR-363, ADR-335 Decision 2): on a board that can be an OTGW32 the hardware mode is resolved BEFORE
startWiFi(); on every other board (a Classic: LOLIN module or a persisted board mode 1/3) the order of today stays, so
the PIC is not probed or reset before the WiFi setup portal.

The test cuts the REAL order block out of setup() (between the markers [boot-net-order:start] and [boot-net-order:end]
in OTGW-firmware.ino) plus the real bootStartWiFi(), compiles them on the host with stubs that log the call order, and
runs both board kinds. Mutants edit the real text and must turn a check red.

NOT proven here: the time the PIC probe takes before startWiFi() on a real OTGW32 (unmeasured: no cabled or free bench
unit, 2026-12-21), that resolveHardwareMode() itself behaves the same when it runs before the WiFi phase (its body is
unchanged and pinned by tests/test_board_detect_persist_gate.py; the boot canary of the build shows it on a unit), and
isOtgw32HardwarePossible() itself (tests/test_w5500_otdirect_only_on_otgw32.py).
Run: python tests/test_boot_hw_before_wifi_3339.py   (OTGW_INO points at another copy)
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
from test_eth_switch_clears_ap_fallback_3630 import braced  # noqa: E402

INO = Path(os.environ.get("OTGW_INO", REPO / "src" / "OTGW-firmware" / "OTGW-firmware.ino"))
START, END = "// [boot-net-order:start]", "// [boot-net-order:end]"

PROG = r"""
#include <cstdio>
#include <cstring>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
#define HAS_RUNTIME_HW_DETECT @@RT@@
#define HAS_DIRECT_OT 1
static char g_log[64]; static void L(const char* s) { strcat(g_log, s); }
static bool g_hwPossible = false, g_wire = false;
struct { struct { bool bAPFallback; char sAPSSID[32]; } net; struct { unsigned long iBootBlkPreWifi; } heapdiag; } state;   // heapdiag: TASK-3652 boot sample
static unsigned long platformMaxFreeBlock() { return 7668; }
struct { char sHostname[41]; int iBoardMode; } settings = {"OTGW2", 0};
static void setupPICQueues() {}   // its place in this order: tests/test_pic_tasks_not_in_otdirect.py
static bool isOtgw32HardwarePossible() { L("q"); return g_hwPossible; }
static void startWiFi(const char*, int, bool force) { L(force ? "W!" : "W"); }
static void bootHeapPhase(const char*) { L("h"); }
static void SetupDebugf(const char*, ...) {}
static void resolveHardwareMode(bool) { L("R"); }
static void detectPIC() { L("P"); }
static void initOTDirect() { L("D"); }
#define HAS_ETH_CAPABLE 1
static void bootGuardBegin() { L("g"); }
static void bootGuardBoard() { L("b"); }
static void wifiCheckStoredRead() {}
static bool bootTakesWire(bool) { L("c"); return g_wire; }
@@START_FN@@
static void order(bool earlyI2c, bool forceWifiPortal) {
  (void)earlyI2c;
@@BLOCK@@
}
int main() {
  g_hwPossible = false; g_log[0] = 0; order(true, false); printf("classic=%s ", g_log);
  g_hwPossible = true;  g_log[0] = 0; order(true, false); printf("otgw32=%s ", g_log);
  g_hwPossible = true;  g_log[0] = 0; order(true, true);  printf("otgw32force=%s ", g_log);
  g_wire = true; g_log[0] = 0; order(true, false); printf("wire=%s\n", g_log);
  return 0;
}
"""


def run(src, workdir, name, runtime_detect=1):
    a, b = src.find(START), src.find(END)
    if a < 0 or b < a:
        return None
    fn = braced(src, r"^static void bootStartWiFi\(bool forcePortal\)\s*\{")
    if fn is None:
        return None
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text(PROG.replace("@@RT@@", str(runtime_detect)).replace("@@START_FN@@", fn)
                   .replace("@@BLOCK@@", src[a:b]), encoding="utf-8")
    exe = compile_cpp(cpp, Path(workdir) / (f"{name}.exe" if os.name == "nt" else name))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip()
    return dict(kv.split("=", 1) for kv in out.split())


class Order(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        cls.tmp = tempfile.TemporaryDirectory()
        cls.f = run(cls.src, cls.tmp.name, "order")
        cls.fixed = run(cls.src, cls.tmp.name, "fixed", runtime_detect=0)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def need(self):
        self.assertIsNotNone(self.f, "the [boot-net-order] block or bootStartWiFi() is not in OTGW-firmware.ino")
        return self.f

    def test_a_classic_keeps_wifi_before_the_pic_probe(self):
        # q = the hardware check, W = startWiFi, h = the heap phase mark, R = resolveHardwareMode
        self.assertEqual(self.need()["classic"], "qWhR")

    def test_a_possible_otgw32_resolves_the_hardware_before_wifi(self):
        self.assertEqual(self.need()["otgw32"], "qgRbcWh")   # g = the guard, b = the guard once the board is known, c = the wait (ADR-369)

    def test_a_boot_on_the_cable_does_not_start_wifi(self):
        self.assertEqual(self.need()["wire"], "qgRbc")

    def test_the_forced_portal_flag_reaches_startwifi_in_both_orders(self):
        self.assertEqual(self.need()["otgw32force"], "qgRbcW!h")

    def test_a_fixed_board_build_keeps_todays_order(self):
        self.need()
        self.assertEqual(self.fixed["classic"], "WhPD")
        self.assertEqual(self.fixed["otgw32"], "WhPD")

    def test_one_resolve_call_and_the_block_sits_after_the_oled_bring_up(self):
        self.need()
        self.assertEqual(self.src.count("resolveHardwareMode(earlyI2c);"), 1)
        a, b = self.src.find(START), self.src.find(END)
        self.assertTrue(a < self.src.find("resolveHardwareMode(earlyI2c);") < b)
        self.assertLess(self.src.find("initOLEDBeforeDetect();"), a)
        self.assertLess(self.src.find("platformInstallGpioIsrService") if "platformInstallGpioIsrService" in self.src else 0, a)
        self.assertEqual(self.src.count("startWiFi(CSTR(settings.sHostname), 240, forcePortal);"), 1)
        self.assertEqual(self.src.count("initEthernet();"), 1)


class Mutants(unittest.TestCase):
    src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def mutant(self, old, new, name):
        self.assertIn(old, self.src, "mutant anchor not found")
        with tempfile.TemporaryDirectory() as d:
            return run(self.src.replace(old, new, 1), d, name)

    def test_hardware_first_on_every_board_goes_red(self):
        f = self.mutant("const bool hwFirst = isOtgw32HardwarePossible();", "const bool hwFirst = (isOtgw32HardwarePossible(), true);", "m1")
        self.assertNotEqual(f["classic"], "qWhR")

    def test_wifi_first_on_every_board_goes_red(self):
        f = self.mutant("const bool hwFirst = isOtgw32HardwarePossible();", "const bool hwFirst = (isOtgw32HardwarePossible(), false);", "m2")
        self.assertNotEqual(f["otgw32"], "qgRbcWh")

    def test_startwifi_twice_goes_red(self):
        f = self.mutant("  if (hwFirst && !bootTakesWire(forceWifiPortal)) bootStartWiFi(forceWifiPortal);", "  bootStartWiFi(forceWifiPortal);", "m3")
        self.assertNotEqual(f["classic"], "qWhR")

    def test_startwifi_dropped_on_the_otgw32_path_goes_red(self):
        f = self.mutant("  if (hwFirst && !bootTakesWire(forceWifiPortal)) bootStartWiFi(forceWifiPortal);", "", "m4")
        self.assertNotEqual(f["otgw32"], "qgRbcWh")


if __name__ == "__main__":
    unittest.main(verbosity=2)
