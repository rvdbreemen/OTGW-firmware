#!/usr/bin/env python3
"""TASK-3641: the Ethernet DHCP client is started once; the 5 s poll never restarts it.

Field report (tester capture 2026-12-21, fw 2.0.0-beta.697): about 2 s after the first DHCP ACK the gateway sent a
DHCPRELEASE, ran DHCP again, and the DNS servers stayed 0.0.0.0 until the lease renewed.

Source reading (EthernetESP32 1.0.2, Arduino-esp32 3.3.5, esp-idf 9bb7aa84fe, esp-lwip fd432e4e):
  - begin(mac, timeout) waits at most `timeout` for an address and the DHCP client keeps running (Ethernet.cpp:50-63);
  - begin() on an interface that exists calls config(INADDR_NONE) first (Ethernet.cpp:51-52), which stops the DHCP
    client (NetworkInterface.cpp:517): lwIP sends DHCPRELEASE for a bound lease (dhcp.c dhcp_release_and_stop) and the
    DNS table is cleared (esp_netif_lwip.c:1987, :1619);
  - lwIP writes the DNS servers when the ACK arrives and binds the address only after its conflict check
    (dhcp.c:1920-1927), so there is a gap of some seconds between "DNS set" and "has an address";
  - a WiFi association starts the WiFi DHCP client (esp_netif_handlers.c:48-49), which clears the one shared DNS table
    (esp_netif_lwip.c:1619);
  - at link-up the IDF starts the Ethernet DHCP client by itself (the same handler); at link-down it stops it.

LIMIT, stated plainly: the stub below MODELS the library and lwIP from that reading. The test runs the REAL
startEthernet(), initEthernet(), loopEthernet(), switchToEthernet() and switchToWiFi() of Ethernet.ino against the
model. It proves our code no longer restarts DHCP and recovers a lost DNS table in the model; it does not prove the
chip behaves like the model. The IDF part (DHCP at link-up) is read, not run. Real proof: a wired OTGW32 whose DHCP
server log shows no DHCPRELEASE at boot.

Old-vs-fix: OTGW_ETH_INO points at another copy of Ethernet.ino.
Run: python tests/test_eth_dhcp_once_3641.py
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

ETH = Path(os.environ.get("OTGW_ETH_INO", REPO / "src" / "OTGW-firmware" / "Ethernet.ino")).read_text(
    encoding="utf-8").replace("\r\n", "\n")

STUBS = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdarg>
#include <string>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
#define DECLARE_TIMER_SEC(...)
#define DUE(t) (true)
#define PIN_SPI_SCK 1
#define PIN_SPI_MISO 2
#define PIN_SPI_MOSI 3
static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
static void modelRun();
static bool g_inPass = false; static uint32_t g_passDelay = 0;
static void delay(uint32_t n) { if (g_inPass) g_passDelay += n; g_ms += n; modelRun(); }
static void DebugTln(const char *s) { printf("LOG|%u|%s\n", (unsigned)g_ms, s); }
static void DebugTf(const char *fmt, ...) {
  char b[200]; va_list ap; va_start(ap, fmt); vsnprintf(b, sizeof(b), fmt, ap); va_end(ap);
  size_t n = strlen(b); while (n && (b[n - 1] == '\n' || b[n - 1] == '\r')) b[--n] = 0;
  printf("LOG|%u|%s\n", (unsigned)g_ms, b);
}
enum NetMode { NET_WIFI, NET_ETHERNET };
enum { WIFI_OFF = 0, WIFI_STA = 1 };
enum { WIFI_SELF_ETHERNET = 1 };
enum { LinkOFF = 0, LinkON = 1 };
enum { EthernetNoHardware = 0, EthernetHardwareFound = 1 };
struct IPAddress {
  uint32_t v;
  IPAddress() : v(0) {}
  IPAddress(uint32_t x) : v(x) {}
  IPAddress(int a, int b, int c, int d) : v((uint32_t)a | ((uint32_t)b << 8) | ((uint32_t)c << 16) | ((uint32_t)d << 24)) {}
  operator uint32_t() const { return v; }
  bool operator==(const IPAddress &o) const { return v == o.v; }
  bool operator!=(const IPAddress &o) const { return v != o.v; }
  bool fromString(const char *s) { v = (uint32_t)strtoul(s, nullptr, 16); return true; }   // the test stores hex
  std::string toString() const { return "addr"; }
};
#define INADDR_NONE IPAddress()
struct {
  struct { NetMode eMode; bool bEthernetLink; bool bAPFallback; char sAPSSID[32]; } net;
  struct { bool bEthernetPresent; } hw;
  struct { bool bConnected; } mqtt;
} state;
struct {
  char sHostname[41];
  struct { bool bStaticIP; char sIPaddress[16], sGateway[16], sSubnet[16], sDNS[16]; } eth;
} settings = {"OTGW2", {false, "0a0a0a0a", "0a0a0a01", "00ffffff", "0"}};

// ---- the model: one interface, one DHCP client, ONE shared DNS table ------------------------------------------
static const uint32_t DNS_ETH = 0x023C0A0A, DNS_WIFI = 0x093C0A0A;   // synthetic
enum Dhcp { D_OFF, D_WAIT_ACK, D_CHECK, D_BOUND };
static Dhcp     g_dhcp = D_OFF;
static bool     g_link = true, g_netif = false, g_static = false, g_hasIP = false, g_wifiOn = true;
static uint32_t g_ackDelay = 800, g_checkDelay = 900, g_ackAt = 0, g_bindAt = 0;
static uint32_t g_ackDns = DNS_ETH;        // what option 6 of the ACK carries (0: the server sends none)
static uint32_t g_dns = 0;
static uint32_t g_linkUpAt = 0, g_linkDownAt = 0, g_wifiAssocAt = 0, g_wifiAckDelay = 0, g_wifiAckAt = 0;
static int      g_begins = 0, g_configs = 0, g_releases = 0, g_acks = 0, g_dhcpStarts = 0, g_dnsSets = 0;
static void dhcpStart() { g_dhcp = D_WAIT_ACK; g_ackAt = g_ms + g_ackDelay; g_dhcpStarts++; }
static void modelRun() {
  if (g_linkDownAt && g_ms >= g_linkDownAt) {   // IDF: netif down stops the client and drops the address
    g_linkDownAt = 0; g_link = false; g_dhcp = D_OFF; if (!g_static) g_hasIP = false;
  }
  if (g_linkUpAt && g_ms >= g_linkUpAt) {       // IDF: the connected action starts the client (read, not run)
    g_linkUpAt = 0; g_link = true; if (g_netif && !g_static) dhcpStart();
  }
  if (g_dhcp == D_WAIT_ACK && g_ms >= g_ackAt) { g_acks++; g_dns = g_ackDns; g_dhcp = D_CHECK; g_bindAt = g_ackAt + g_checkDelay; }
  if (g_dhcp == D_CHECK && g_ms >= g_bindAt) { g_dhcp = D_BOUND; g_hasIP = true; }
  if (g_wifiAssocAt && g_ms >= g_wifiAssocAt) { // a WiFi association clears the shared table
    if (g_wifiOn) { g_dns = 0; g_wifiAckAt = g_ms + g_wifiAckDelay; }
    g_wifiAssocAt = 0;
  }
  if (g_wifiAckAt && g_ms >= g_wifiAckAt) { if (g_wifiOn) g_dns = DNS_WIFI; g_wifiAckAt = 0; }
}
struct WiFiStub {
  void setAutoReconnect(bool) {}
  void disconnect() { g_wifiOn = false; }
  void mode(int m) { g_wifiOn = (m != WIFI_OFF); }
  void begin() {}
} WiFi;
struct esp_netif_obj; typedef struct esp_netif_obj esp_netif_t;
struct SPIClass { SPIClass(int = 0) {} void begin(int, int, int) {} };
#define FSPI 0
struct W5500Driver { W5500Driver(int = 0, int = 0, int = 0) {} void setSPI(SPIClass &) {} void setSpiFreq(int) {} void setPhyAddress(int) {} };
struct EthStub {
  void init(W5500Driver &) {}
  bool config(IPAddress ip = IPAddress()) {     // NetworkInterface::config(INADDR_NONE): stop, clear, start
    g_configs++;
    if ((uint32_t)ip != 0) return true;
    if (g_dhcp == D_BOUND) g_releases++;
    g_dhcp = D_OFF; g_hasIP = false; g_dns = 0;
    if (g_link) dhcpStart();
    return true;
  }
  int begin(uint8_t *, unsigned long timeout) {
    g_begins++;
    if (g_netif) config(); else { g_netif = true; if (g_link) dhcpStart(); }
    if (timeout) { const uint32_t t0 = millis(); while (!g_hasIP && (millis() - t0) < timeout) delay(10); }
    return g_hasIP ? 1 : 0;
  }
  void begin(uint8_t *, IPAddress, IPAddress dns, IPAddress, IPAddress) {
    g_begins++; g_netif = true; g_static = true; g_hasIP = true; g_dhcp = D_OFF; g_dns = dns.v;
    const uint32_t t0 = millis(); while (!g_link && (millis() - t0) < 3000) delay(10);
  }
  bool hasIP() { return g_hasIP; }
  int linkStatus() { return g_link ? LinkON : LinkOFF; }
  int hardwareStatus() { return EthernetHardwareFound; }
  IPAddress localIP() { return IPAddress(g_hasIP ? 0x0A0A0A0A : 0); }
  IPAddress gatewayIP() { return IPAddress(0x010A0A0A); }
  esp_netif_t *netif() { return nullptr; }
  IPAddress dnsServerIP() { return IPAddress(g_dns); }
  void setDnsServerIP(const IPAddress ip) { g_dns = ip.v; g_dnsSets++; }
  int maintain() { return 0; }
} Ethernet;
struct EspStub { uint64_t getEfuseMac() { return 0x112233445566ULL; } } ESP;
static void wifiLinkMarkSelf(int) {}
static void startMDNS(const char *) {}
static void startMQTT() {}
static void startWebSocket() {}
static void platformWifiPreferStrongestAp() {}
static void sendMQTTData(const char *, const char *, bool) {}
static SPIClass ethSPI(FSPI);
static W5500Driver w5500Driver(0, 0, 0);
static uint8_t ethMac[6] = {0};
static bool ethInitialized = false;
static bool ethModePubPending = false;
static void deriveEthMAC() {}
"""

MAIN = r"""
static uint32_t g_maxPass = 0, g_switchAt = 0;
static void pass() {
  const NetMode before = state.net.eMode;
  g_inPass = true; g_passDelay = 0; loopEthernet(); g_inPass = false;
  if (g_passDelay > g_maxPass) g_maxPass = g_passDelay;
  if (before == NET_WIFI && state.net.eMode == NET_ETHERNET && g_switchAt == 0) g_switchAt = g_ms;
}
// The loop: model time in 100 ms steps, loopEthernet() does its work every 5 s (DUE is always true here).
static void runTo(uint32_t ms) {
  while (g_ms < ms) { g_ms += 100; modelRun(); if (g_ms % 5000 == 0) pass(); }
}
int main(int argc, char **argv) {
  if (argc < 2) return 2;
  const char *sc = argv[1];
  state.net.eMode = NET_WIFI;
  if (!strcmp(sc, "boot_slow")) {            // the address comes 1.7 s after the driver start: after the 1 s wait of boot
    initEthernet(); if (state.net.eMode == NET_ETHERNET) g_switchAt = g_ms; runTo(120000);
  } else if (!strcmp(sc, "boot_fast")) {     // the address comes within the 1 s wait
    g_ackDelay = 200; g_checkDelay = 300; initEthernet(); if (state.net.eMode == NET_ETHERNET) g_switchAt = g_ms; runTo(60000);
  } else if (!strcmp(sc, "boot_very_slow")) {// the conflict check takes 6 s: longer than any wait in our code
    g_checkDelay = 6000; initEthernet(); runTo(120000);
  } else if (!strcmp(sc, "boot_round_over_2s")) {   // every DHCP round takes 2.3 s: longer than the old 2 s wait of the poll
    g_checkDelay = 1500; initEthernet(); runTo(120000);
  } else if (!strcmp(sc, "static_no_cable")) {   // a fixed address and never a cable: an address alone is no reason to switch
    settings.eth.bStaticIP = true; g_link = false; initEthernet(); runTo(120000);
  } else if (!strcmp(sc, "static_boot")) {       // a fixed address with the cable in
    settings.eth.bStaticIP = true; initEthernet(); if (state.net.eMode == NET_ETHERNET) g_switchAt = 1; runTo(120000);
  } else if (!strcmp(sc, "wifi_gap_round2")) {   // WiFi associates 6.0 s after the driver start, WiFi's own answer is slow
    g_wifiAssocAt = 6000 + 0; g_wifiAckDelay = 8000; initEthernet(); runTo(600000);
  } else if (!strcmp(sc, "wifi_gap_round1")) {   // WiFi associates in the check gap of the first lease
    g_wifiAssocAt = 1000; g_wifiAckDelay = 8000; initEthernet(); runTo(600000);
  } else if (!strcmp(sc, "link_later")) {    // no cable at boot, plugged in after 60 s
    g_link = false; g_linkUpAt = 60000; initEthernet(); runTo(180000);
  } else if (!strcmp(sc, "cable_out_and_in")) {
    initEthernet(); runTo(60000); g_linkDownAt = 61000; g_linkUpAt = 90000; runTo(89000);
    printf("MODE_OUT|%d\n", state.net.eMode == NET_WIFI ? 1 : 0);
    g_switchAt = 0; runTo(180000);
  } else if (!strcmp(sc, "static_later")) {  // a fixed address, the cable comes after 60 s
    settings.eth.bStaticIP = true; g_link = false; g_linkUpAt = 60000; initEthernet(); runTo(180000);
  } else if (!strcmp(sc, "no_dns_option")) { // the DHCP server sends no DNS servers at all
    g_ackDns = 0; initEthernet(); runTo(600000);
  } else if (!strcmp(sc, "static_no_dns")) {
    settings.eth.bStaticIP = true; initEthernet(); g_dns = 0; runTo(300000);
  } else {
    return 3;
  }
  printf("SUM|begins=%d|configs=%d|releases=%d|acks=%d|starts=%d|eth=%d|dns=%lu|maxpass=%u|switchat=%u|hasip=%d\n",
         g_begins, g_configs, g_releases, g_acks, g_dhcpStarts, state.net.eMode == NET_ETHERNET ? 1 : 0,
         (unsigned long)g_dns, (unsigned)g_maxPass, (unsigned)g_switchAt, g_hasIP ? 1 : 0);
  return 0;
}
"""
DNS_ETH, DNS_WIFI = 0x023C0A0A, 0x093C0A0A


def cut(src):
    a = src.find("static bool ethBegun")           # TASK-3641: the once-flag and the link-and-address helper come along
    if a < 0:
        a = src.find("static bool startEthernet(")   # the old code has neither
    b = src.find("String getEthernetIPString() {")
    if a < 0 or b < 0:
        raise AssertionError("Ethernet.ino: startEthernet() .. getEthernetIPString() not found")
    return src[a:b]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "e.cpp"
        cpp.write_text(STUBS + cut(ETH) + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("e.exe" if os.name == "nt" else "e"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_sc(self, sc):
        out = subprocess.run([str(self.exe), sc], capture_output=True, text=True, check=True).stdout
        rows = {"LOG": []}
        for line in out.splitlines():
            parts = line.split("|")
            if parts[0] == "LOG":
                rows["LOG"].append((int(parts[1]), "|".join(parts[2:])))
            elif parts[0] == "SUM":
                rows["SUM"] = {p.split("=")[0]: int(p.split("=")[1]) for p in parts[1:]}
            else:
                rows[parts[0]] = parts[1]
        return rows

    def logs(self, r, needle):
        return [t for t, s in r["LOG"] if needle in s]


class DhcpStartedOnce(Base):
    """Part A: no begin() from the poll, so no release, no second DHCP round and no wait inside a loop pass."""

    def test_slow_dhcp_at_boot_is_not_released(self):
        s = self.run_sc("boot_slow")["SUM"]
        self.assertEqual(s["releases"], 0, "a bound lease was released by our own second begin()")
        self.assertEqual((s["begins"], s["acks"], s["starts"]), (1, 1, 1), "DHCP ran more than once")
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH))
        self.assertLessEqual(s["switchat"], 5000, "the wire was not taken at the first poll after the address")

    def test_fast_dhcp_switches_in_setup(self):
        s = self.run_sc("boot_fast")["SUM"]
        self.assertEqual((s["releases"], s["begins"], s["eth"], s["dns"]), (0, 1, 1, DNS_ETH))
        self.assertLessEqual(s["switchat"], 1000)

    def test_a_long_conflict_check_does_not_loop_on_releases(self):
        # Old code: every 5 s poll restarted DHCP before the 6 s check could finish, so the wire was never taken.
        s = self.run_sc("boot_very_slow")["SUM"]
        self.assertEqual((s["releases"], s["begins"], s["acks"]), (0, 1, 1))
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the wire was never taken")

    def test_a_round_longer_than_two_seconds_does_not_release_without_end(self):
        # Old code: the poll's 2 s wait ended before the bind, so every 5 s it released the lease that had just bound.
        s = self.run_sc("boot_round_over_2s")["SUM"]
        self.assertEqual((s["releases"], s["begins"], s["acks"]), (0, 1, 1))
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH))

    def test_no_config_call_on_the_dhcp_path(self):
        for sc in ("boot_slow", "boot_fast", "boot_very_slow", "boot_round_over_2s", "link_later", "cable_out_and_in"):
            with self.subTest(sc=sc):
                self.assertEqual(self.run_sc(sc)["SUM"]["configs"], 0, "config() stops the DHCP client")

    def test_static_address_without_a_cable_never_switches(self):
        s = self.run_sc("static_no_cable")["SUM"]
        self.assertEqual((s["eth"], s["begins"], s["hasip"]), (0, 1, 1), "switched on the static bit without a link")

    def test_static_address_is_configured_once(self):
        s = self.run_sc("static_boot")["SUM"]
        self.assertEqual((s["begins"], s["configs"], s["eth"], s["switchat"]), (1, 0, 1, 1))

    def test_wifi_association_during_the_second_round_cannot_empty_the_dns_table(self):
        # The timing of the field report as the model reproduces it on the old code: release at the 5 s poll, the
        # second ACK, a WiFi association in its check gap, the switch with an empty table.
        s = self.run_sc("wifi_gap_round2")["SUM"]
        self.assertEqual(s["releases"], 0)
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the unit runs on the wire without a DNS server")

    def test_no_loop_pass_waits_on_dhcp(self):
        for sc in ("boot_slow", "boot_very_slow", "link_later", "cable_out_and_in"):
            with self.subTest(sc=sc):
                self.assertEqual(self.run_sc(sc)["SUM"]["maxpass"], 0, "a loop pass waited inside loopEthernet()")

    def test_cable_plugged_in_after_boot_is_taken(self):
        # Relies on the IDF starting DHCP at link-up (esp_netif_handlers.c:48-49): read, not run.
        s = self.run_sc("link_later")["SUM"]
        self.assertEqual((s["begins"], s["releases"], s["starts"]), (1, 0, 1))
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH))
        self.assertLessEqual(s["switchat"] - 60000, 1700 + 5000)

    def test_cable_out_and_in_again(self):
        r = self.run_sc("cable_out_and_in")
        s = r["SUM"]
        self.assertEqual(r["MODE_OUT"], "1", "the cable loss did not switch to WiFi")
        self.assertEqual((s["begins"], s["releases"]), (1, 0))
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the cable was not taken again")

    def test_static_address_with_a_late_cable(self):
        s = self.run_sc("static_later")["SUM"]
        self.assertEqual((s["begins"], s["configs"], s["releases"], s["starts"]), (1, 0, 0, 0))
        self.assertEqual(s["eth"], 1)
        self.assertGreaterEqual(s["switchat"], 60000)


if __name__ == "__main__":
    unittest.main(verbosity=2)
