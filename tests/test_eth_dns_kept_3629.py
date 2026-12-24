#!/usr/bin/env python3
"""TASK-3629: the Ethernet DNS server survives the switch away from WiFi.

Tester capture 2026-12-21 (fw 642): a cabled unit with stored but unreachable WiFi ran on Ethernet with DNS 0.0.0.0
until the DHCP renewal. Source reading (Arduino-esp32 3.3.5, IDF 5.5): lwIP keeps ONE global DNS table; the WiFi
station's (re)connect calls config(), which clears it (esp_netif_lwip.c dns_clear_servers), also when the entry came
from the Ethernet DHCP. switchToEthernet() called WiFi.disconnect() with auto-reconnect still on.

The fix under test (Ethernet.ino):
  C) switchToEthernet() turns auto-reconnect off before the disconnect, so no reconnect is started;
  A) the Ethernet DNS is remembered while it is set, and loopEthernet() puts it back when it reads 0.0.0.0.

LIMIT, stated plainly: the stubs MODEL that chain from the source reading (a disconnect with auto-reconnect on leads
to a reconnect that wipes the table). The test proves the real switchToEthernet() / loopEthernet() code reacts
correctly to that model; it does not prove the model is what the chip does. Real proof is a cabled unit with stored
but unreachable WiFi after a power cycle (field row TASK-3482).

Old-vs-fix: OTGW_ETH_INO points at another copy of Ethernet.ino.
Run: python tests/test_eth_dns_kept_3629.py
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

ETH = Path(os.environ.get("OTGW_ETH_INO", REPO / "src" / "OTGW-firmware" / "Ethernet.ino")).read_text(
    encoding="utf-8").replace("\r\n", "\n")

PROG = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
#define DECLARE_TIMER_SEC(...)
#define DUE(t) (true)
static void DebugTln(const char*) {}
enum NetMode { NET_WIFI, NET_ETHERNET };
enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP_STA = 3 };
enum { WIFI_SELF_ETHERNET = 1 };
enum { LinkOFF = 0, LinkON = 1 };
struct IPAddress {
  uint32_t v;
  IPAddress() : v(0) {}
  IPAddress(uint32_t x) : v(x) {}
  IPAddress(int a, int b, int c, int d) : v((uint32_t)a | ((uint32_t)b << 8) | ((uint32_t)c << 16) | ((uint32_t)d << 24)) {}
  operator uint32_t() const { return v; }
  bool operator==(const IPAddress& o) const { return v == o.v; }
  bool operator!=(const IPAddress& o) const { return v != o.v; }
};
struct {
  struct { NetMode eMode; bool bEthernetLink; bool bAPFallback; char sAPSSID[32]; } net;
  struct { bool bEthernetPresent; } hw;
  struct { bool bConnected; } mqtt;
} state;
struct { char sHostname[41]; struct { bool bStaticIP; } eth; } settings = {"OTGW2", {false}};
// TASK-3649: the got-IP callback comes along with the counters; this harness never fires it.
enum arduino_event_id_t { ARDUINO_EVENT_ETH_GOT_IP = 1 };
struct arduino_event_t { arduino_event_id_t event_id; };

// ---- the model: ONE global DNS slot; a disconnect with auto-reconnect on leaves a reconnect pending ----
static uint32_t g_dns = 0;
static bool g_autoReconnect = true, g_reconnectPending = false;
static int g_sets = 0, g_link = LinkON, g_dnsCalls = 0;
static bool g_lwipSlow = false;
static bool linkLwipSlow() { return g_lwipSlow; }   // TASK-3628: the lwIP thread owes an answer
struct WiFiStub {
  void setAutoReconnect(bool on) { g_autoReconnect = on; }
  void disconnect() { if (g_autoReconnect) g_reconnectPending = true; }
  void mode(int m) { (void)m; }
  void begin() {}
} WiFi;
static void modelRunPendingReconnect() { if (g_reconnectPending) { g_dns = 0; g_reconnectPending = false; } }
struct EthStub {
  IPAddress dnsServerIP() { g_dnsCalls++; return IPAddress(g_dns); }
  void setDnsServerIP(const IPAddress ip) { g_dnsCalls++; g_dns = ip.v; g_sets++; }
  int linkStatus() { return g_link; }
  bool hasIP() { return false; }   // TASK-3641: loopEthernet() asks for the address
  int maintain() { return 0; }
} Ethernet;
static bool ethHasAddress() { return Ethernet.hasIP(); }   // TASK-3832
static void wifiLinkMarkSelf(int) {}
static bool ethInitialized = false;
static bool ethModePubPending = false;
static void wifiStartFreshAttempt() {}   // TASK-3724, tested in test_net_switch_model.py
static bool wifiStartPortalInstead() { return false; }   // TASK-3485: a network is stored here
// TASK-3723: the real one (networkStuff.ino) also ends mDNS, tested in test_net_switch_model.py
static void wifiRadioOff() { WiFi.disconnect(); WiFi.mode(WIFI_OFF); }
static bool wifiRadioOn() { return false; }   // TASK-3718, tested in test_wifi_radio_stop_3718.py
static void startMDNS(const char*) {}
static void startMQTT() {}
static void startWebSocket() {}
static void platformWifiPreferStrongestAp() {}
static void applyWifiStaticIp() {}   // tested in test_eth_to_wifi_static_ip_3713.py
static void sendMQTTData(const char*, const char*, bool) {}
static bool startEthernet(uint16_t) { return false; }
// TASK-3641 renew helpers: tested in test_eth_dhcp_once_3641.py; here they only have to exist.
static void ethDnsRenewReset() {}
static void ethDnsRenewIfEmpty() {}
static void ethLossesClear() {}                     // TASK-3485: a steady link here (test_wire_return_30s_3485.py)
static bool ethLinkIsStable() { return true; }
static void ethLinkSeenDown() {}
static bool ethLinkIsUnstable() { return false; }
static bool ethHoldUpdate(bool) { return false; }   // TASK-3628: no held wire here (test_eth_dead_recovery_3628.py)
static bool ethResetBusy() { return false; }        // TASK-3740: no chip reset here (test_eth_chip_reset_3740.py)
static bool ethChipPoll(bool, bool, bool) { return false; }
// ADR-382, recorded: while the wire is in use none of the two may run
static int g_logSamples = 0, g_offWire = 0, g_onWire = 0;
static void ethLogSample() { g_logSamples++; }
static void ethKeepWifiDns() { (state.net.eMode == NET_ETHERNET ? g_onWire : g_offWire)++; }
void ethAwayPoll(bool, bool) { (state.net.eMode == NET_ETHERNET ? g_onWire : g_offWire)++; }
@@COUNTERS@@
@@HELPERS@@
@@SWITCH_ETH@@
@@SWITCH_WIFI@@
@@LEAVE@@
@@LOOP@@
#ifndef HAVE_GOTIP
static void ethOnGotIp(arduino_event_t *) {}
#endif
static const uint32_t DNS1 = 0x023C0A0A, DNS2 = 0x033C0A0A;   // synthetic
static void reset() {
  state.net.eMode = NET_WIFI; state.hw.bEthernetPresent = true; state.mqtt.bConnected = false;
  g_autoReconnect = true; g_reconnectPending = false; g_sets = 0; g_link = LinkON; g_dns = DNS1;
}
int main() {
  // 1. boot race: DHCP gave the DNS, then the switch; the model runs whatever reconnect the switch left pending.
  reset(); switchToEthernet();
  int pend = g_reconnectPending ? 1 : 0;
  modelRunPendingReconnect();
  printf("race_pending=%d race_dns_kept=%d ", pend, g_dns == DNS1);
  // 2. the table is wiped later by any other path: the next loop pass puts the DNS back.
  reset(); switchToEthernet(); g_reconnectPending = false; loopEthernet();
  g_dns = 0; loopEthernet();
  printf("wipe_restored=%d wipe_sets=%d ", g_dns == DNS1, g_sets);
  // 3. a renewal that brings another DNS server replaces the remembered one.
  g_dns = DNS2; loopEthernet(); g_dns = 0; loopEthernet();
  printf("renew_restored=%d ", g_dns == DNS2);
  // 3b. TASK-3649: the server of the got-IP event is older than the one a renewal brought (a renewal with the same
  //     address posts no event). After a wipe the newer one comes back, not the old copy.
  g_dns = DNS1; arduino_event_t ev = {ARDUINO_EVENT_ETH_GOT_IP}; ethOnGotIp(&ev); loopEthernet();
  g_dns = DNS2; loopEthernet(); g_dns = 0; loopEthernet();
  printf("newer_than_gotip=%d ", g_dns == DNS2);
  // 4. a DNS that is set is never written.
  reset(); switchToEthernet(); g_reconnectPending = false; g_sets = 0; loopEthernet(); loopEthernet();
  printf("steady_sets=%d ", g_sets);
  // 5. nothing remembered (never had a DNS): nothing is written. The cable loss first empties what scenario 4 remembered,
  //    through the real switchToWiFi(), so this starts like a boot.
  g_link = LinkOFF; loopEthernet(); loopEthernet();   // two down samples: the TASK-3641 debounce
  reset(); g_dns = 0; switchToEthernet(); g_reconnectPending = false; loopEthernet();
  printf("none_sets=%d none_dns0=%d ", g_sets, g_dns == 0);
  // 6. back on WiFi the remembered server is forgotten and auto-reconnect is on again.
  reset(); switchToEthernet(); g_reconnectPending = false; loopEthernet();
  g_link = LinkOFF; loopEthernet(); loopEthernet();       // cable lost (two down samples, TASK-3641): switchToWiFi()
  int backWifi = state.net.eMode == NET_WIFI, ar = g_autoReconnect ? 1 : 0;
  state.net.eMode = NET_ETHERNET; g_link = LinkON; g_dns = 0; g_sets = 0; loopEthernet();
  printf("wifi_back=%d wifi_autoreconnect=%d forgot_sets=%d ", backWifi, ar, g_sets);
  // 7. the lwIP thread owes an answer: no DNS call that would wait for it; when it answers again the DNS is put back.
  reset(); switchToEthernet(); g_reconnectPending = false; loopEthernet();
  g_dns = 0; g_dnsCalls = 0; g_lwipSlow = true; loopEthernet(); loopEthernet();
  int slowCalls = g_dnsCalls;
  g_lwipSlow = false; loopEthernet();
  printf("slow_calls=%d after_slow_restored=%d ", slowCalls, g_dns == DNS1);
  // 8. a cable pulled in that state is still noticed.
  g_lwipSlow = true; g_link = LinkOFF; loopEthernet(); loopEthernet();
  printf("slow_cable_back_on_wifi=%d ", state.net.eMode == NET_WIFI);
  loopEthernet();   // now off the wire
  printf("off_wire_calls=%d on_wire_calls=%d log_samples=%d\n", g_offWire, g_onWire, g_logSamples);
  return 0;
}
"""


def counters(eth_text):
    """TASK-3641: the device/info counters and the link debounce state are plain statics; take them as they are."""
    m = re.search(r"^static uint16_t ethBeginCalls.*?^static uint8_t ethLinkDownSamples[^\n]*\n", eth_text, re.M | re.S)
    if m:
        return m.group(0)
    m = re.search(r"^static uint16_t ethBeginCalls.*?^static void ethCountUp[^\n]*\n", eth_text, re.M | re.S)
    return m.group(0) if m else ""


def build(eth_text, workdir, name):
    parts = {
        "@@COUNTERS@@": ("#define HAVE_GOTIP\n" if "ethOnGotIp" in eth_text else "") + counters(eth_text),
        "@@HELPERS@@": "\n".join(filter(None, (
            re.search(r"^static IPAddress ethDnsKnown[^\n]*\n", eth_text, re.M) and
            re.search(r"^static IPAddress ethDnsKnown[^\n]*\n", eth_text, re.M).group(0),
            braced(eth_text, r"^static (?:void|bool) ethDnsRemember\(\)\s*\{"),
            braced(eth_text, r"^static (?:void|bool) ethDnsRestoreIfLost\(\)\s*\{")))),
        "@@LEAVE@@": braced(eth_text, r"^void ethLeaveLostWire\(\)\s*\{"),   # TASK-3740
        "@@SWITCH_ETH@@": braced(eth_text, r"^static void switchToEthernet\(\)\s*\{"),
        "@@SWITCH_WIFI@@": braced(eth_text, r"^static void switchToWiFi\(\)\s*\{"),
        "@@LOOP@@": braced(eth_text, r"^void loopEthernet\(\)\s*\{"),
    }
    src = PROG
    for k, v in parts.items():
        if v is None:
            raise AssertionError(f"{k} not found in Ethernet.ino")
        src = src.replace(k, v)
    cpp = Path(workdir) / f"{name}.cpp"
    cpp.write_text(src, encoding="utf-8")
    exe = compile_cpp(cpp, Path(workdir) / (f"{name}.exe" if os.name == "nt" else name))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip()
    return out, dict(kv.split("=", 1) for kv in out.split())


class EthernetDnsKept(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.out, cls.f = build(ETH, cls.tmp.name, "t3629")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_switch_leaves_no_reconnect_pending(self):
        self.assertEqual(self.f["race_pending"], "0", self.out)

    def test_dns_survives_the_switch(self):
        self.assertEqual(self.f["race_dns_kept"], "1", self.out)

    def test_wiped_dns_is_put_back_by_the_loop(self):
        self.assertEqual(self.f["wipe_restored"], "1", self.out)
        self.assertEqual(self.f["wipe_sets"], "1", self.out)

    def test_renewed_dns_replaces_the_remembered_one(self):
        self.assertEqual(self.f["renew_restored"], "1", self.out)

    def test_a_renewed_server_beats_the_copy_of_the_got_ip_event(self):
        self.assertEqual(self.f["newer_than_gotip"], "1", self.out)

    def test_no_dns_call_while_lwip_owes_an_answer(self):
        """TASK-3628: the DNS shims wait for the lwIP thread without a limit; the loop must not enter them then."""
        self.assertEqual(self.f["slow_calls"], "0", self.out)
        self.assertEqual(self.f["after_slow_restored"], "1", self.out)
        self.assertEqual(self.f["slow_cable_back_on_wifi"], "1", self.out)

    def test_the_wifi_server_is_only_kept_off_the_wire(self):
        """ADR-382: ethKeepWifiDns() and ethAwayPoll() write the one DNS table too, so never while the wire is in use."""
        self.assertEqual(self.f["on_wire_calls"], "0", self.out)
        self.assertGreater(int(self.f["off_wire_calls"]), 0, self.out)
        self.assertGreater(int(self.f["log_samples"]), 10, self.out)

    def test_set_dns_is_never_written(self):
        self.assertEqual(self.f["steady_sets"], "0", self.out)

    def test_nothing_remembered_nothing_written(self):
        self.assertEqual(self.f["none_sets"], "0", self.out)
        self.assertEqual(self.f["none_dns0"], "1", self.out)

    def test_back_on_wifi_forgets_and_restores_autoreconnect(self):
        self.assertEqual(self.f["wifi_back"], "1", self.out)
        self.assertEqual(self.f["wifi_autoreconnect"], "1", self.out)
        self.assertEqual(self.f["forgot_sets"], "0", self.out)


class Mutants(unittest.TestCase):
    """Each mutant removes one half of the fix from the real source; the matching test must then fail."""

    def run_mutant(self, pattern, name):
        mutated, n = re.subn(pattern, "", ETH, count=1, flags=re.M)
        self.assertEqual(n, 1, f"mutant anchor not found: {pattern}")
        with tempfile.TemporaryDirectory() as d:
            return build(mutated, d, name)

    def test_mutant_no_autoreconnect_off(self):
        out, f = self.run_mutant(r"^\s*WiFi\.setAutoReconnect\(false\);[^\n]*\n", "m1")
        self.assertEqual(f["race_pending"], "1", out)

    def test_mutant_no_restore_in_loop(self):
        body = braced(ETH, r"^void loopEthernet\(\)\s*\{")
        self.assertIn("ethDnsRestoreIfLost();", body)
        mutated = ETH.replace(body, body.replace("ethDnsRestoreIfLost();", "", 1))
        with tempfile.TemporaryDirectory() as d:
            out, f = build(mutated, d, "m2")
        self.assertEqual(f["wipe_restored"], "0", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
