#!/usr/bin/env python3
"""TASK-3759: clearing the stored WiFi keeps the station object that received data points to, and really erases.

REAL code, cut out of networkStuff.ino and Ethernet.ino by test_net_switch_model.py: resetWiFiSettings(), wifiRadioOn(),
wifiRadioOff(), loopWifi() with its state machine, startWiFi(), the AP fallback, switchToEthernet(), loopEthernet().
MODEL (test_net_switch_model.py plus the text that this file puts into the generated program), from arduino-esp32 3.3.5,
WiFiManager 2.0.17 and the ESP-IDF header:
- WiFi.disconnect(off, erase): the driver disconnect, a wait while the station is still connected, the erase, and only
  then STA.end() (STA.cpp:527-559, WiFiSTA.cpp:132-140). An erase that fails ends the call before STA.end().
- STA.end() destroys the station object when no access point is open (WiFiGeneric.cpp:516-530 and 312-335).
- The erase is refused while the station connects (esp_wifi.h, esp_wifi_set_config(): ESP_ERR_WIFI_STATE).
- The disconnect event (STA.cpp:131-165): no reconnect after our own disconnect (reason 8). After any other reason one
  reconnect for the first failure since boot, also with the automatic reconnect off; later ones only when it is on.
- A router that goes away gives the same event with reason 200, BEACON_TIMEOUT, not 8 (STA.cpp:77 and 142-160).
- A reconnect reads the stored network and writes it back (STA.cpp:334-338).
"hold=N" keeps N received packets of the WiFi connection, "release=1" frees them. Freeing a packet of a destroyed object
prints DEAD; on a unit that is the jump to address 0 of the crash in the task notes.
"loop=N" runs N passes of the real loopWifi() while the web task waits for the disconnect, and one per 100 ms of delay().
"event=R" delivers a disconnect event with reason R between the driver disconnect and the erase. "split=1" stops the next
reconnect between its read and its write until the erase is done. Both are forced worst cases, not a measured timing.

LIMIT, stated plainly: the test does not prove how often these orders happen on a unit, that the closed WiFi driver frees
a held packet without trouble after the disconnect, that the start event arrives within delay(500), or that the erase
reached the flash. The bench answers those (AC3, AC4).

The test calls the function through its own type, so it compiles for the old void version and for the bool version.
Old-vs-fix: OTGW_ETH_INO and OTGW_NET_INO point at other copies of the two sources.
Run: python tests/test_wifi_clear_3759.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_net_switch_model as m  # noqa: E402

# ---- put in front of the WiFi model: the other tasks, the event handler of the core, the driver call that erases ----
TASKS = r"""
void loopWifi();
static int clearOf(void (*f)()) { f(); return -1; }                // the old function has no result
static int clearOf(bool (*f)()) { return f() ? 1 : 0; }
static bool g_web = false, g_wait = false;                         // the web task runs the clear / waits in WiFi.disconnect()
static int  g_reason = 8, g_loop = 0, g_event = 0, g_refuse = 0;
static bool g_auto = true, g_first = false, g_busy = false, g_split = false, g_writeBack = false;
static void loopPass() { const bool w = g_web; g_web = false; printf("LOOP|%.1f\n", sec()); loopWifi(); g_web = w; }
static void staConnect() {                                         // STA.cpp:334-345: reads the config, writes it back, connects
  if (g_split && g_wait) { g_split = false; g_writeBack = g_saved; return; }
  g_busy = g_saved && g_wifiStatus != WL_CONNECTED;                // no stored network: esp_wifi_connect() fails
}
static void staEvent(int reason) {                                 // STA.cpp:150-165
  bool again = false;
  if (reason == 8) {}                                              // ASSOC_LEAVE, our own disconnect
  else if (g_first) { g_first = false; again = true; }
  else if (g_auto && (reason == 200 || reason == 201)) again = true;   // BEACON_TIMEOUT, NO_AP_FOUND (STA.cpp:77-78)
  printf("EVENT|%.1f|%d|%s\n", sec(), reason, again ? "reconnect" : "nothing");
  if (again) staConnect();
}
static bool setConfigEmpty() {                                     // esp_wifi_set_config() with an empty network
  if (g_busy && g_wifiStatus != WL_CONNECTED) { printf("REFUSED|%.1f|the station connects\n", sec()); return false; }
  if (g_refuse > 0) { g_refuse--; printf("REFUSED|%.1f|other error\n", sec()); return false; }
  g_saved = false; printf("ERASED|%.1f\n", sec());
  if (g_writeBack) { g_writeBack = false; g_saved = g_busy = true; printf("WRITTENBACK|%.1f\n", sec()); }
  return true;
}
"""
OLD_DISCONNECT = m.MODEL[m.MODEL.index("  bool disconnect(bool off = false"):m.MODEL.index("  bool mode(int m) {")]
DISCONNECT = r"""
  bool disconnect(bool off = false, bool erase = false, unsigned long = 100) {
    const bool was = g_wifiStatus == WL_CONNECTED;
    if (was) mdns.disable(M_STA);
    if (g_stopped) return false;                                    // STA.cpp:528: fails on a stopped radio, before the erase
    FakeWiFi::disconnect(); g_busy = false;                         // ends a connect attempt too
    if (was) staEvent(g_reason);
    if (g_web) {                                                    // the other tasks run before the erase
      g_wait = true;
      if (g_event) { const int r = g_event; g_event = 0; staEvent(r); }
      if (was) for (int i = 0; i < g_loop; i++) loopPass();         // STA.cpp:536-538 waits only when it was connected
      g_wait = false;
    }
    if (erase && !setConfigEmpty()) return false;                   // WiFiSTA.cpp:133: then no STA.end() either
    if (off) wifiMode(g_mode & ~1);
    return true; }
"""
STEPS = r"""else if (!strcmp(k, "resetwifi")) {
      g_web = true; g_quiet = false; const int r = clearOf(resetWiFiSettings); g_quiet = true; g_web = false;
      printf("CLEAR|%.1f|%s\n", sec(), r < 0 ? "void" : r ? "true" : "false"); }
    else if (!strcmp(k, "loop")) g_loop = n;
    else if (!strcmp(k, "event")) g_event = n;
    else if (!strcmp(k, "first")) g_first = n;
    else if (!strcmp(k, "split")) g_split = n;
    else if (!strcmp(k, "refuse")) g_refuse = n;
    else if (!strcmp(k, "joined")) WiFi.status();                   // the core sets the status itself, no caller needed
"""


def program():
    """The program of test_net_switch_model.py with the station driver and the other tasks added."""
    cut = m.func

    def either(text, head, optional=False):   # the shared file asks for the void version
        if head == "void resetWiFiSettings(void)\n":
            return cut(text, head, True) or cut(text, "bool resetWiFiSettings(void)\n", optional)
        return cut(text, head, optional)
    with mock.patch.object(m, "func", either):
        src = m.program()
    src = m.one(src, "struct ModelWiFi : FakeWiFi {\n", TASKS + "struct ModelWiFi : FakeWiFi {\n")
    src = m.one(src, OLD_DISCONNECT, DISCONNECT)
    src = m.one(src, "if (!on || !g_saved || g_stopped) g_connectAt = 0; }", "if (!on || !g_saved || g_stopped) g_connectAt = 0; staConnect(); }")
    src = m.one(src, "if (!n && g_wifiStatus == WL_CONNECTED) WiFi.disconnect();",
                "if (!n && g_wifiStatus == WL_CONNECTED) { g_reason = 200; WiFi.disconnect(); g_reason = 8; }")
    sta = "" if "bool enableSTA(" in src else "  bool enableSTA(bool on) { wifiMode(on ? g_mode | 1 : g_mode & ~1); return true; }\n"
    src = m.one(src, "  void setAutoReconnect(bool) {}\n", "  void setAutoReconnect(bool on) { g_auto = on; }\n" + sta)
    src = m.one(src, "static void delay(uint32_t ms) { g_ms += ms; }",
                "static void delay(uint32_t ms) { for (; g_web && g_loop && ms >= 100; ms -= 100) { g_ms += 100; loopPass(); } g_ms += ms; }")
    src = m.one(src, "void resetSettings() { wifiMode(g_mode | 1); WiFi.disconnect(true, true); }",
                "void resetSettings() { wifiMode(g_mode | 1); delay(500); WiFi.disconnect(true, true); }")   # WiFiManager.cpp:2640-2647
    return m.one(src, "else if (!strcmp(k, \"resetwifi\")) resetWiFiSettings();\n", STEPS)


WIFI_UP = "stored=1 router=1 boot=1 run=10 "


class ClearTheStoredWifi(m.NetSwitch):
    prog = None

    @classmethod
    def setUpClass(cls):
        if cls.prog is None:
            cls.dir = tempfile.TemporaryDirectory()
            cls.addClassCleanup(cls.dir.cleanup)
            cpp = Path(cls.dir.name) / "clear.cpp"
            cpp.write_text(program(), encoding="utf-8")
            cls.prog = m.compile_cpp(cpp, cpp.with_suffix(".exe" if os.name == "nt" else ""))
        if cls.prog is None:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, steps):
        r = subprocess.run([str(self.prog), *steps.split()], capture_output=True, text=True, timeout=60)
        self.out = steps + "\n" + r.stdout
        self.assertEqual(r.returncode, 0, self.out + r.stderr)
        return [ln.split("|") for ln in r.stdout.splitlines()]

    def of(self, rows, kind):
        return [r for r in rows if r[0] == kind]

    def events(self, rows):
        return [r[2:] for r in self.of(rows, "EVENT")]

    def not_erased_lines(self, rows):
        return [r for r in self.of(rows, "LOG") if "NOT erased" in r[2]]

    def erased(self, rows):
        """No destroyed object was used, the network is gone, and the function does not say otherwise."""
        self.assertEqual(self.of(rows, "DEAD"), [], self.out)
        end = self.shown(rows, "end")
        self.assertEqual(end["saved"], "0", "the network is still stored: " + self.out)
        self.assertIn(self.of(rows, "CLEAR")[0][2], ("true", "void"), self.out)
        self.assertEqual(self.not_erased_lines(rows), [], self.out)
        return end

    # 1. on WiFi
    def test_on_wifi_received_data_is_released_after_the_clear(self):
        rows = self.go(WIFI_UP + "show=wifi hold=3 resetwifi=1 release=1 show=end")
        self.assertEqual(self.shown(rows, "wifi")["sta"], "1", self.out)
        self.assertEqual([r[2] for r in self.of(rows, "RELEASE")], ["3"], self.out)
        self.erased(rows)

    # 2. own access point open. The old code passes too: with an access point open STA.end() leaves the object alone.
    def test_own_access_point_open_and_the_router_away(self):
        rows = self.go(WIFI_UP + "hold=3 router=0 run=90 show=ap resetwifi=1 release=1 show=end")
        self.assertEqual(self.shown(rows, "ap")["ap"], "1", self.out)
        self.assertEqual(self.erased(rows)["ap"], "1", self.out)

    # TASK-3881: our access point closes in the pass after the address, so the clear comes in the one pass with both.
    def test_own_access_point_open_and_the_router_back(self):
        rows = self.go(WIFI_UP + "router=0 run=90 router=1 run=3 joined=1 show=ap hold=3 resetwifi=1 release=1 show=end")
        ap = self.shown(rows, "ap")
        self.assertEqual((ap["ap"], ap["sta"]), ("1", "1"), self.out)
        self.assertEqual(self.erased(rows)["ap"], "1", self.out)

    # 3. on the cable with a stopped radio
    def test_on_the_cable(self):
        rows = self.go(WIFI_UP + "hold=3 cable=1 run=10 show=cable resetwifi=1 release=1 show=end")
        cable = self.shown(rows, "cable")
        self.assertEqual((cable["net"], cable["stopped"], cable["saved"]), ("cable", "1", "1"), self.out)
        self.erased(rows)

    # 4. another task starts a connect attempt during the clear
    def test_loop_task_reconnects_while_the_clear_waits(self):
        rows = self.go(WIFI_UP + "hold=3 loop=2 resetwifi=1 release=1 show=end")
        self.assertTrue(self.of(rows, "LOOP"), self.out)
        self.erased(rows)

    def test_first_failed_attempt_since_boot_reconnects_with_the_automatic_reconnect_off(self):
        # the router is away at boot, so the first failure since boot arrives during the clear
        rows = self.go("stored=1 router=0 boot=1 run=2 first=1 event=201 resetwifi=1 show=end")
        self.assertEqual(self.events(rows), [["201", "reconnect"]], self.out)
        self.erased(rows)

    def test_automatic_reconnect_does_not_write_the_old_network_back(self):
        rows = self.go(WIFI_UP + "router=0 run=5 first=0 event=201 split=1 resetwifi=1 show=end")
        self.assertEqual([r[0] for r in self.events(rows)], ["200", "201"], self.out)
        self.assertEqual(self.events(rows)[0][1], "reconnect", "the station must be busy with a reconnect: " + self.out)
        self.erased(rows)

    # 5. an erase that keeps failing
    def failed(self, rows):
        self.assertEqual(self.of(rows, "DEAD"), [], self.out)
        self.assertEqual(self.shown(rows, "end")["saved"], "1", self.out)
        self.assertEqual(self.of(rows, "CLEAR")[0][2], "false", self.out)
        self.assertEqual(len(self.not_erased_lines(rows)), 1, self.out)

    def test_an_erase_that_keeps_failing_is_reported(self):
        self.failed(self.go(WIFI_UP + "hold=3 refuse=99 resetwifi=1 release=1 show=end"))

    def test_a_radio_that_does_not_start_on_the_cable_is_reported(self):
        self.failed(self.go(WIFI_UP + "hold=3 cable=1 run=10 startfails=99 resetwifi=1 release=1 show=end"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
