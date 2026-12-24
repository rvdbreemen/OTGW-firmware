#!/usr/bin/env python3
"""TASK-3630: switchToEthernet() clears the AP fallback state.

Tester capture 2026-12-21 (fw 642): a unit that booted with stored but unreachable WiFi started the SoftAP fallback
(startAPFallback(), networkStuff.ino) and then switched to Ethernet. switchToEthernet() (Ethernet.ino) powered the
radio down but left state.net.bAPFallback / sAPSSID set, so device/info reported "AP Mode" and the AP ssid, /api
reported apfallback=true, and the OLED kept the AP config page while the unit ran on the wire.

The test cuts the REAL switchToEthernet() out of Ethernet.ino, compiles it on the host with stubs and checks that
after an AP-fallback boot the switch leaves bAPFallback false and sAPSSID empty, and that the rest of the switch
(mode, link flag, service restarts) still happens.

Old-vs-fix: OTGW_ETH_INO points at another copy of Ethernet.ino; the parent commit's file fails test_clears_ap_flag.
Run: python tests/test_eth_switch_clears_ap_fallback_3630.py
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

ETH = Path(os.environ.get("OTGW_ETH_INO", REPO / "src" / "OTGW-firmware" / "Ethernet.ino")).read_text(
    encoding="utf-8").replace("\r\n", "\n")


def braced(text, start_pat):
    m = re.search(start_pat, text, re.M)
    if not m:
        return None
    i, depth = text.index("{", m.end() - 1), 0
    for j in range(i, len(text)):
        if text[j] == "{":
            depth += 1
        elif text[j] == "}":
            depth -= 1
            if depth == 0:
                return text[m.start():j + 1]
    return None


PROG = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
static void DebugTln(const char*) {}
enum NetMode { NET_WIFI, NET_ETHERNET };
enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP_STA = 3 };
enum { WIFI_SELF_ETHERNET = 1 };
struct { struct { NetMode eMode; bool bEthernetLink; bool bAPFallback; char sAPSSID[32]; } net; } state;
struct { char sHostname[41]; } settings = {"OTGW2"};
static int g_mode = WIFI_AP_STA, g_disc = 0, g_self = 0, g_mdns = 0, g_mqtt = 0, g_ws = 0;
struct WiFiStub { void disconnect() { g_disc++; } void mode(int m) { g_mode = m; } void setAutoReconnect(bool) {} } WiFi;
static bool ethDnsRemember() { return false; }        // TASK-3629 helper, tested in test_eth_dns_kept_3629.py
static bool ethDnsRestoreIfLost() { return false; }   // TASK-3649 helpers, tested in test_eth_dhcp_once_3641.py
static void ethDnsRenewIfEmpty() {}
// TASK-3641 counter and renew reset, tested in test_eth_dhcp_once_3641.py; here they only have to exist.
struct EthStub { uint32_t dnsServerIP() { return 0; } } Ethernet;
static uint16_t ethDnsLostAtSwitch = 0, ethDnsFromGotIp = 0;
static void ethCountUp(uint16_t &c) { if (c != 0xFFFF) c++; }
static void ethDnsRenewReset() {}
static void wifiLinkMarkSelf(int) { g_self++; }
static bool ethInitialized = false;
static bool ethModePubPending = false;
// TASK-3723: the real one (networkStuff.ino) also ends mDNS, tested in test_net_switch_model.py
static void wifiRadioOff() { WiFi.disconnect(); WiFi.mode(WIFI_OFF); }
static bool wifiRadioOn() { return false; }   // TASK-3718, tested in test_wifi_radio_stop_3718.py
static void startMDNS(const char*) { g_mdns++; }
static void startMQTT() { g_mqtt++; }
static void startWebSocket() { g_ws++; }
static void ethLossesClear() {}   // TASK-3485, tested in test_wire_return_30s_3485.py
@@BODY@@
int main() {
  state.net.eMode = NET_WIFI;
  state.net.bAPFallback = true;                       // boot went through startAPFallback()
  strcpy(state.net.sAPSSID, "OTGW-ABCDEF");
  switchToEthernet();
  printf("ap=%d ssid=[%s] mode=%d eth=%d link=%d init=%d off=%d mdns=%d mqtt=%d ws=%d pend=%d\n",
         state.net.bAPFallback ? 1 : 0, state.net.sAPSSID, (int)state.net.eMode, state.net.eMode == NET_ETHERNET,
         state.net.bEthernetLink ? 1 : 0, ethInitialized ? 1 : 0, g_mode == WIFI_OFF, g_mdns, g_mqtt, g_ws,
         ethModePubPending ? 1 : 0);
  return 0;
}
"""


class SwitchToEthernetClearsApFallback(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        body = braced(ETH, r"^static void switchToEthernet\(\)\s*\{")
        if body is None:
            raise AssertionError("switchToEthernet() not found in Ethernet.ino")
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        cpp = d / "t3630.cpp"
        cpp.write_text(PROG.replace("@@BODY@@", body), encoding="utf-8")
        exe = compile_cpp(cpp, d / ("t3630.exe" if os.name == "nt" else "t3630"))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        cls.out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout.strip()
        cls.f = dict(kv.split("=", 1) for kv in re.sub(r"ssid=\[[^\]]*\]", "", cls.out).split())
        cls.ssid = re.search(r"ssid=\[([^\]]*)\]", cls.out).group(1)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_clears_ap_flag(self):
        self.assertEqual(self.f["ap"], "0", self.out)

    def test_clears_ap_ssid(self):
        self.assertEqual(self.ssid, "", self.out)

    def test_rest_of_switch_unchanged(self):
        for k in ("eth", "link", "init", "off", "mdns", "mqtt", "ws", "pend"):
            self.assertEqual(self.f[k], "1", f"{k}: {self.out}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
