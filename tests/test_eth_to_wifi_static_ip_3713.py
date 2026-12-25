#!/usr/bin/env python3
"""TASK-3713: an OTGW32 that falls back from the cable to WiFi keeps its fixed WiFi address.

startWiFi() sets the fixed address once per boot. switchToEthernet() powers the radio off (WIFI_OFF), and the Arduino
framework then forgets the address: STAClass::onDisable() runs destroyNetif(), which clears
ESP_NETIF_HAS_STATIC_IP_BIT. The next connect finds no such bit and calls config() without an address: DHCP
(STA.cpp, STAClass::connect()).

The test cuts the REAL switchToEthernet() and switchToWiFi() out of Ethernet.ino and the REAL applyWifiStaticIp() out
of networkStuff.ino, and runs boot, cable in, cable out against a WiFi model that forgets the address at WIFI_OFF.
The model is written from the framework source; it proves our calls and their order, not the framework or a cable.

Old-vs-fix: OTGW_ETH_INO points at another copy of Ethernet.ino; the one of dev fails test_fixed_address_*.
Run: python tests/test_eth_to_wifi_static_ip_3713.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_eth_switch_clears_ap_fallback_3630 import ETH, braced  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

NET = (REPO / "src" / "OTGW-firmware" / "networkStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
CALL = "  applyWifiStaticIp();"
FIXED = "192.0.2.10 192.0.2.1 192.0.2.255 192.0.2.53 -"   # .255 stands for the mask: the test only checks that each value arrives

PROG = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <string>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
static void DebugTln(const char *) {}
template <typename... A> static void DebugTf(const char *, A...) {}
enum NetMode { NET_WIFI, NET_ETHERNET };
enum { WIFI_OFF = 0, WIFI_STA = 1 };
enum { WIFI_SELF_ETHERNET = 1 };
struct { struct { NetMode eMode; bool bEthernetLink; bool bAPFallback; char sAPSSID[32]; } net; } state;
struct { char sHostname[41]; struct { char sStaticIp[16], sSubnet[16], sGateway[16], sDns1[16], sDns2[16]; } wifi; } settings;
struct IPAddress {
  std::string s = "-";
  bool fromString(const char *p) { int n = 0; for (const char *c = p; *c; c++) n += *c == '.'; s = p; return n == 3; }
};
// ---- the model of the framework: the fixed address lives as long as the station interface ----
struct WiFiModel {
  int m = WIFI_OFF; std::string fixed; int configs = 0;
  void mode(int n) { if (n == WIFI_OFF) fixed.clear(); m = n; }
  void config(IPAddress i, IPAddress g, IPAddress n, IPAddress d1, IPAddress d2) {
    configs++;
    if (m == WIFI_OFF) return;   // no interface to set it on
    fixed = i.s + " " + g.s + " " + n.s + " " + d1.s + " " + d2.s;
  }
  void begin() { printf("BEGIN|%s|configs=%d\n", m == WIFI_OFF ? "radio off" : fixed.empty() ? "dhcp" : fixed.c_str(), configs); configs = 0; }
  void disconnect() {}
  void setAutoReconnect(bool) {}
} WiFi;
static void platformWifiPreferStrongestAp() {}
static void wifiRadioOff() { WiFi.disconnect(); WiFi.mode(WIFI_OFF); }   // TASK-3723, tested in test_net_switch_model.py
static bool wifiRadioOn() { return false; }   // TASK-3718, tested in test_wifi_radio_stop_3718.py
static void wifiStartFreshAttempt() {}   // TASK-3724, tested in test_net_switch_model.py
static bool wifiStartPortalInstead() { return false; }   // TASK-3485: a network is stored here
static void wifiLinkMarkSelf(int) {}
static bool ethInitialized = false, ethModePubPending = false;
static uint32_t ethDnsKnown = 0;
static uint16_t ethDnsLostAtSwitch = 0, ethDnsFromGotIp = 0;
static void ethCountUp(uint16_t &c) { c++; }
static bool ethDnsRemember() { return false; }
static bool ethDnsRestoreIfLost() { return false; }
static void ethDnsRenewReset() {}
static void ethDnsRenewIfEmpty() {}
struct { uint32_t dnsServerIP() { return 1; } } Ethernet;
static void startMDNS(const char *) {}
static void startMQTT() {}
static void startWebSocket() {}
static void ethLossesClear() {}   // TASK-3485, tested in test_wire_return_30s_3485.py
@@BODY@@
int main(int argc, char **argv) {
  if (argc > 1 && argv[1][0]) {
    strcpy(settings.wifi.sStaticIp, argv[1]); strcpy(settings.wifi.sSubnet, "192.0.2.255");
    strcpy(settings.wifi.sGateway, "192.0.2.1"); strcpy(settings.wifi.sDns1, "192.0.2.53");
  }
  WiFi.mode(WIFI_STA); applyWifiStaticIp(); WiFi.begin();   // the steps of startWiFi() at boot
  for (int i = 0; i < 2; i++) { switchToEthernet(); switchToWiFi(); }   // the cable goes in and out, twice
  return 0;
}
"""


def run(eth, ip):
    parts = [braced(NET, r"^void applyWifiStaticIp\(\)\s*\{"), braced(eth, r"^static void switchToEthernet\(\)\s*\{"),
             braced(eth, r"^static void switchToWiFi\(\)\s*\{")]
    if None in parts:
        raise AssertionError("applyWifiStaticIp(), switchToEthernet() or switchToWiFi() not found")
    with tempfile.TemporaryDirectory() as d:
        cpp = Path(d) / "t3713.cpp"
        cpp.write_text(PROG.replace("@@BODY@@", "\n".join(parts)), encoding="utf-8")
        exe = compile_cpp(cpp, Path(d) / ("t3713.exe" if os.name == "nt" else "t3713"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        return subprocess.run([str(exe), ip], capture_output=True, text=True, check=True).stdout.splitlines()


class CableToWifi(unittest.TestCase):
    def test_fixed_address_is_set_again_before_every_connect(self):
        self.assertEqual(run(ETH, "192.0.2.10"), [f"BEGIN|{FIXED}|configs=1"] * 3)

    def test_dhcp_unit_never_calls_config(self):
        self.assertEqual(run(ETH, ""), ["BEGIN|dhcp|configs=0"] * 3)

    def test_mutant_call_after_begin(self):
        self.assertEqual(ETH.count(CALL), 1, "the call is not in Ethernet.ino")
        late = ETH.replace(CALL, "  ", 1).replace("  WiFi.begin();\n", "  WiFi.begin();\n" + CALL + "\n", 1)
        self.assertEqual(run(late, "192.0.2.10")[1].split("|")[1], "dhcp")

    def test_mutant_call_before_the_radio_is_on(self):
        self.assertEqual(ETH.count(CALL), 1, "the call is not in Ethernet.ino")
        early = ETH.replace(CALL, "  ", 1).replace("  WiFi.mode(WIFI_STA);\n", CALL + "\n  WiFi.mode(WIFI_STA);\n", 1)
        self.assertEqual(run(early, "192.0.2.10")[1].split("|")[1], "dhcp")


if __name__ == "__main__":
    unittest.main(verbosity=2)
