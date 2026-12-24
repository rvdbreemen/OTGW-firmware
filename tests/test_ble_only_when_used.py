#!/usr/bin/env python3
"""The BLE scanner starts only for a sensor the user chose, or for a search the user started.

The BLE stack costs about 48 kB of internal heap and is not freed before a restart. The test cuts the REAL bleActive(),
bleNeeded(), satBLEInit(), satBLERescanRequest() and satBLELoop() out of SATble.ino, compiles them on the host with a
stubbed NimBLE, and runs each kind of installation through a boot (satBLEInit) and the loop (satBLELoop).
NOT proven here: the heap that is saved, and that a search finds a sensor on a unit (bench).
Run: python tests/test_ble_only_when_used.py   (OTGW_SATBLE_INO points at another copy, for old against new)
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
from test_ble_nopsram_refuse import function_body  # noqa: E402

INO = Path(os.environ.get("OTGW_SATBLE_INO", REPO / "src" / "OTGW-firmware" / "SATble.ino"))

PROG = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#define F(s) (s)
#define PSTR(s) (s)
#define snprintf_P snprintf
#define SAT_BLE_MAX_ROSTER 8
#define BLE_SCAN_MAX_RESULTS 0
#define BLE_SCAN_INTERVAL_MS 160
#define BLE_SCAN_WINDOW_MS 80
#define DebugTln(...) ((void)0)
#define DebugTf(...) ((void)0)
#define SATBLEDebugTf(...) ((void)0)
static uint32_t g_ms = 1000, g_free = 200000; static bool g_psram = true, g_initOk = true; static int g_inits = 0;
static uint32_t millis() { return g_ms; }
static uint32_t platformFreeHeap() { return g_free; } [[maybe_unused]] static uint32_t platformMaxFreeBlock() { return g_free / 2; }
static bool psramFound() { return g_psram; }
struct Sat { bool bBleEnable = true; int iBleInterval = 30; char sBleMAC[18] = ""; char sSensorArea[4][18] = {{0}};
  char sBleMac[8][18] = {{0}}; char sBleLabel[8][24] = {{0}}; char sBleBindkey[8][33] = {{0}}; };
static struct { Sat sat; } settings;
struct NimBLEScan { template<class T> void setScanCallbacks(T*, bool) {} void setActiveScan(bool) {} void setMaxResults(int) {}
  void setInterval(int) {} void setWindow(int) {} void start(int, bool, bool) {} } g_scan;
struct NimBLEDevice { static bool init(const char*) { g_inits++; return g_initOk; } static NimBLEScan* getScan() { return &g_scan; } };
static int _bleScanCallbacks; static NimBLEScan* _pBLEScan;
static uint32_t _bleLastPublishMs, _bleStatsLastMs, _bleStartRetryMs; static bool _bleInitialized, _bleRosterDirty, _bleSearchWanted, _bleStartFailed;
static uint32_t _bleAdCount, _bleAcceptCount, _bleFilterRejCount, _bleUnknownCount, _bleNoSlotCount;
static void updateSetting(const char*, const char*) {} static void satBLEPruneByNameFilter() {} static void satBLEUpdateState() {}
@@DEFS@@
@@FNS@@
static void state(const char* n) { printf("%s=%s ", n, bleScanState()); }
static void fresh() { settings.sat = Sat(); g_psram = g_initOk = true; g_free = 200000; g_ms = 1000; g_inits = 0;
  _bleInitialized = _bleSearchWanted = _bleStartFailed = false; _bleStartRetryMs = 0; _bleLastPublishMs = 0; }
static void show(const char* n) { satBLEInit(); satBLELoop(); satBLELoop(); printf("%s=%d%s ", n, (int)_bleInitialized, g_inits > 1 ? "!" : ""); }
int main() {
  Sat& s = settings.sat;
  fresh(); show("nothing_chosen");
  fresh(); strcpy(s.sBleMac[0], "AA:BB:CC:DD:EE:01"); show("roster_only");
  fresh(); strcpy(s.sSensorArea[1], "28FF641E8216034A"); show("area_ds18b20");
  fresh(); strcpy(s.sBleMAC, "AA:BB:CC:DD:EE:01"); show("pinned");
  fresh(); strcpy(s.sSensorArea[3], "AA:BB:CC:DD:EE:01"); show("area_ble");
  fresh(); strcpy(s.sBleMac[7], "AA:BB:CC:DD:EE:01"); strcpy(s.sBleLabel[7], "Room"); show("named");
  fresh(); strcpy(s.sBleMac[2], "AA:BB:CC:DD:EE:01"); strcpy(s.sBleBindkey[2], "00"); show("keyed");
  fresh(); strcpy(s.sBleLabel[2], "left over"); show("name_without_sensor");
  fresh(); strcpy(s.sBleMAC, "AA:BB:CC:DD:EE:01"); s.bBleEnable = false; show("pinned_ble_off");
  fresh(); strcpy(s.sBleMAC, "AA:BB:CC:DD:EE:01"); g_psram = false; show("pinned_no_psram");
  fresh(); g_psram = false; satBLERescanRequest(); show("search_no_psram");
  fresh(); satBLEInit(); satBLELoop(); satBLERescanRequest(); satBLELoop(); satBLELoop(); printf("search=%d ", (int)_bleInitialized);
  fresh(); satBLEInit(); satBLELoop(); g_free = 30000; satBLERescanRequest(); satBLELoop(); satBLELoop(); printf("search_low_heap=%d/%d ", (int)_bleInitialized, g_inits);
  g_free = 200000; satBLELoop(); printf("too_soon=%d ", (int)_bleInitialized); g_ms += 60001; satBLELoop(); printf("retry=%d ", (int)_bleInitialized);
  fresh(); g_initOk = false; strcpy(s.sBleMAC, "AA:BB:CC:DD:EE:01"); satBLEInit(); printf("failed_start=%d ", (int)_bleInitialized);
  g_ms += 60001; satBLELoop(); g_ms += 60001; satBLELoop(); printf("starts_after_failure=%d ", g_inits - 1);
  fresh(); state("s_idle"); satBLERescanRequest(); state("s_starting");
  g_free = BLE_LATE_START_MIN_FREE - 1; satBLELoop(); state("s_low"); g_free = BLE_LATE_START_MIN_FREE; g_ms += 60001; satBLELoop(); state("s_running");
  fresh(); g_initOk = false; satBLERescanRequest(); satBLELoop(); state("s_failed");
  fresh(); s.bBleEnable = false; satBLERescanRequest(); satBLELoop(); state("s_off");
  fresh(); g_psram = false; satBLERescanRequest(); satBLELoop(); state("s_no_psram");
  return 0;
}
"""

EXPECT = {
    "nothing_chosen": "0", "roster_only": "0", "area_ds18b20": "0", "name_without_sensor": "0",
    "pinned": "1", "area_ble": "1", "named": "1", "keyed": "1",
    "pinned_ble_off": "0", "pinned_no_psram": "0", "search_no_psram": "0",
    "search": "1", "search_low_heap": "0/0", "too_soon": "0", "retry": "1", "failed_start": "0", "starts_after_failure": "0",
    # what GET /api/v2/sat/ble/discovery reports as scan_state
    "s_idle": "idle", "s_starting": "starting", "s_low": "low_memory", "s_running": "running", "s_failed": "failed", "s_off": "off", "s_no_psram": "off",
}
FNS = ("static inline bool bleActive()", "static bool bleNeeded()", "void satBLEInit()", "void satBLERescanRequest()", "void satBLELoop()", "static const char* bleScanState()")


def run(src):
    fns = [function_body(src, sig) for sig in FNS]
    defs = "\n".join(ln for ln in src.splitlines() if ln.startswith("#define BLE_LATE_START_"))
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "ble.cpp"
        cpp.write_text(PROG.replace("@@DEFS@@", defs).replace("@@FNS@@", "\n".join(fns)), encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / "ble.exe")
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
    return dict(kv.split("=", 1) for kv in out.split())


class OnlyWhenUsed(unittest.TestCase):
    src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_each_installation(self):
        self.assertEqual(run(self.src), EXPECT)

    def test_mutant_roster_counts_as_used_goes_red(self):
        old = "if (settings.sat.sBleLabel[i][0] != '\\0' || settings.sat.sBleBindkey[i][0] != '\\0') return true;"
        self.assertIn(old, self.src)
        self.assertEqual(run(self.src.replace(old, "return true;"))["roster_only"], "1")

    def test_mutant_low_memory_not_reported_goes_red(self):
        old = "if (_bleStartRetryMs != 0) return \"low_memory\";"
        self.assertEqual(self.src.count(old), 1)
        self.assertNotEqual(run(self.src.replace(old, ""))["s_low"], EXPECT["s_low"])

    def test_the_discovery_answer_carries_the_state(self):
        self.assertIn('je.field(F("scan_state"),         bleScanState());', self.src)

    def test_the_limit_is_the_accepted_number(self):
        # ADR-365 names it. test_each_installation runs one byte below it (low_memory) and exactly on it (running).
        lines = [ln.split()[:3] for ln in self.src.splitlines() if ln.startswith("#define BLE_LATE_START_MIN_FREE")]
        self.assertEqual(lines, [["#define", "BLE_LATE_START_MIN_FREE", "60000"]])
        checks = [ln.strip() for ln in self.src.splitlines() if "platformFreeHeap() <" in ln]
        self.assertEqual(checks, ["if (platformFreeHeap() < BLE_LATE_START_MIN_FREE) {"])

    def test_mutant_limit_one_byte_off_goes_red(self):
        old = "platformFreeHeap() < BLE_LATE_START_MIN_FREE"
        self.assertNotEqual(run(self.src.replace(old, "platformFreeHeap() <= BLE_LATE_START_MIN_FREE"))["s_running"], EXPECT["s_running"])
        self.assertNotEqual(run(self.src.replace(old, "platformFreeHeap() + 1 < BLE_LATE_START_MIN_FREE"))["s_low"], EXPECT["s_low"])

    def test_mutant_no_heap_floor_goes_red(self):
        old = "platformFreeHeap() < BLE_LATE_START_MIN_FREE"
        self.assertEqual(self.src.count(old), 1)
        self.assertNotEqual(run(self.src.replace(old, "false"))["search_low_heap"], EXPECT["search_low_heap"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
