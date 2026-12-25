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
#include <cstdlib>
#include <string>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
#define DECLARE_TIMER_SEC(...)
#define DUE(t) (true)
#define PIN_SPI_SCK 1
#define PIN_SPI_MISO 2
#define PIN_SPI_MOSI 3
#define PIN_SPI_RST 4
enum { OUTPUT = 1, LOW = 0, HIGH = 1 };   // TASK-3628: the reset pulse, tested in test_eth_dead_recovery_3628.py
static void pinMode(int, int) {}
static void digitalWrite(int, int) {}
static void delayMicroseconds(uint32_t) {}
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
  int operator[](int i) const { return (v >> (8 * i)) & 0xFF; }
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
// A stored WiFi network that no longer exists: the Arduino library retries the connect after every failed scan
// (STA.cpp:152-164, NO_AP_FOUND is reconnectable at :78) and every connect runs config() on the station, which clears
// the shared DNS table (STA.cpp:340, esp_netif_lwip.c:1987, :2091, :1619). No association is needed. Read, not run.
static uint32_t g_wifiRetryEvery = 0, g_wifiRetryNext = 0;
static int      g_wifiWipes = 0;
static int      g_begins = 0, g_configs = 0, g_releases = 0, g_acks = 0, g_dhcpStarts = 0, g_dnsSets = 0;
static int      g_renews = 0, g_renewSent = 0;
static uint32_t g_renewAckAt = 0, g_renewAckDelay = 100;
static bool     g_renewNoNetif = false;
static int      g_renewLose = 0;          // TASK-3649: the answers to the first N renews get lost on the way
static uint32_t g_dnsBackAt = 0;          // model time the table got a server again after the switch (the truth)
// TASK-3649: the Arduino got-IP event. arduino-esp32 3.3.5 posts it when the address is bound and runs every callback
// in one task, in order (NetworkEvents.cpp:108-140). The model calls the callback at the bind, synchronously.
enum arduino_event_id_t { ARDUINO_EVENT_ETH_GOT_IP = 1, ARDUINO_EVENT_ETH_DISCONNECTED = 2, ARDUINO_EVENT_ETH_CONNECTED = 3 };
struct arduino_event_t { arduino_event_id_t event_id; };
static void (*g_gotIpCb)(arduino_event_t *) = nullptr;
static int g_gotIpEvents = 0;
struct NetworkStub {
  int onEvent(void (*cb)(arduino_event_t *), arduino_event_id_t id) {   // TASK-3628 registers a second one, for the disconnect
    if (id == ARDUINO_EVENT_ETH_GOT_IP) g_gotIpCb = cb;
    return 1;
  }
} Network;
static void dhcpStart() { g_dhcp = D_WAIT_ACK; g_ackAt = g_ms + g_ackDelay; g_dhcpStarts++; }
static void modelRun() {
  if (g_linkDownAt && g_ms >= g_linkDownAt) {   // IDF: netif down stops the client and drops the address
    g_linkDownAt = 0; g_link = false; g_dhcp = D_OFF; if (!g_static) g_hasIP = false;
  }
  if (g_linkUpAt && g_ms >= g_linkUpAt) {       // IDF: the connected action starts the client (read, not run)
    g_linkUpAt = 0; g_link = true; if (g_netif && !g_static) dhcpStart();
  }
  if (g_dhcp == D_WAIT_ACK && g_ms >= g_ackAt) { g_acks++; g_dns = g_ackDns; g_dhcp = D_CHECK; g_bindAt = g_ackAt + g_checkDelay; }
  if (g_dhcp == D_CHECK && g_ms >= g_bindAt) {
    g_dhcp = D_BOUND; g_hasIP = true;
    if (g_gotIpCb) { arduino_event_t ev = {ARDUINO_EVENT_ETH_GOT_IP}; g_gotIpEvents++; g_gotIpCb(&ev); }
  }
  if (g_renewAckAt && g_ms >= g_renewAckAt) {   // the ACK in the renewing state: DNS written again, no conflict check
    g_renewAckAt = 0; if (g_dhcp == D_BOUND) g_dns = g_ackDns;
  }
  if (g_wifiRetryEvery && g_wifiOn && g_ms >= g_wifiRetryNext) { g_dns = 0; g_wifiWipes++; g_wifiRetryNext = g_ms + g_wifiRetryEvery; }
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
// The platform shim around lwIP dhcp_renew(): one request for the lease we hold; nothing is released or removed.
static bool platformDhcpRenew(esp_netif_t *) {
  g_renews++;
  if (g_renewNoNetif || g_dhcp != D_BOUND) return false;
  g_renewSent++;
  if (g_renewSent > g_renewLose) g_renewAckAt = g_ms + g_renewAckDelay;   // else the answer is lost
  return true;
}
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
  bool config(IPAddress, IPAddress, IPAddress, IPAddress dns) {   // a fixed address (TASK-3339): stops the DHCP client, no wait
    g_static = true; g_hasIP = true; g_dhcp = D_OFF; g_dns = dns.v; return true;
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
static bool ethOffByGuard() { return false; }   // TASK-3339, tested in test_boot_guard_3339.py
static void bootGuardDrop() {}
// TASK-3723: the real one (networkStuff.ino) also ends mDNS, tested in test_net_switch_model.py
static void wifiRadioOff() { WiFi.disconnect(); WiFi.mode(WIFI_OFF); }
static bool wifiRadioOn() { return false; }   // TASK-3718, tested in test_wifi_radio_stop_3718.py
static void startMDNS(const char *) {}
static void startMQTT() {}
static void startWebSocket() {}
static void platformWifiPreferStrongestAp() {}
static void applyWifiStaticIp() {}   // tested in test_eth_to_wifi_static_ip_3713.py
static void sendMQTTData(const char *, const char *, bool) {}
static SPIClass ethSPI(FSPI);
static W5500Driver w5500Driver(0, 0, 0);
static uint8_t ethMac[6] = {0};
static bool ethInitialized = false;
static bool ethModePubPending = false;
static void wifiStartFreshAttempt() {}   // TASK-3724, tested in test_net_switch_model.py
static bool wifiStartPortalInstead() { return false; }   // TASK-3485: a network is stored here
static void deriveEthMAC() {}
static void deriveEthMAC(uint8_t *) {}
// TASK-3740: no chip reset here (test_eth_chip_reset_3740.py)
static void ethResetInit(const uint8_t *) {}
static bool ethResetBusy() { return false; }
static bool ethChipPoll(bool, bool, bool) { return false; }
// ADR-382, recorded: how often, and how often while the wire was in use
static unsigned g_logSamples = 0, g_keptDns = 0, g_awayPolls = 0, g_onWire = 0;
static void ethLogSample() { g_logSamples++; }
static void ethKeepWifiDns() { g_keptDns++; if (state.net.eMode == NET_ETHERNET) g_onWire++; }
void ethAwayPoll(bool, bool) { g_awayPolls++; if (state.net.eMode == NET_ETHERNET) g_onWire++; }
"""

MAIN = r"""
static uint32_t g_maxPass = 0, g_switchAt = 0;
// TASK-3641: the three device/info counters; the old code has none, so read them through a macro that the test
// defines only when the code declares them.
#ifndef ETH_COUNTERS
static unsigned ethBeginCalls = 9999, ethDnsRenewsTotal = 9999, ethDnsLostAtSwitch = 9999;
#endif
#ifndef ETH_BLIPS
static unsigned ethLinkBlips = 9999;   // TASK-3641 debounce counter; older code has none
#endif
#ifndef ETH_GOTIP
static unsigned ethDnsFromGotIp = 9999, ethDnsRestoreMs = 9999;   // TASK-3649; older code has none
#endif
static uint32_t g_leftAt = 0;          // first poll that took the unit OFF the wire
static void pass() {
  const NetMode before = state.net.eMode;
  g_inPass = true; g_passDelay = 0; loopEthernet(); g_inPass = false;
  if (g_passDelay > g_maxPass) g_maxPass = g_passDelay;
  if (before == NET_WIFI && state.net.eMode == NET_ETHERNET && g_switchAt == 0) g_switchAt = g_ms;
  if (before == NET_ETHERNET && state.net.eMode == NET_WIFI && g_leftAt == 0) g_leftAt = g_ms;
}
// The loop: model time in 100 ms steps, loopEthernet() does its work every 5 s (DUE is always true here).
static void runTo(uint32_t ms) {
  while (g_ms < ms) {
    g_ms += 100; modelRun(); if (g_ms % 5000 == 0) pass();
    if (g_switchAt && !g_dnsBackAt && g_dns != 0 && state.net.eMode == NET_ETHERNET) g_dnsBackAt = g_ms;
  }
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
  } else if (!strcmp(sc, "wifi_retry_no_ap")) {   // the stored network is gone: a connect attempt every 3 s until WIFI_OFF
    g_wifiRetryEvery = 3000; g_wifiRetryNext = 3000; initEthernet(); runTo(300000);
    printf("WIPES|%d\n", g_wifiWipes);
  } else if (!strcmp(sc, "wifi_gap_round1")) {   // WiFi associates in the check gap of the first lease
    g_wifiAssocAt = 1000; g_wifiAckDelay = 8000; initEthernet(); runTo(600000);
  } else if (!strcmp(sc, "link_later")) {    // no cable at boot, plugged in after 60 s
    g_link = false; g_linkUpAt = 60000; initEthernet(); runTo(180000);
  } else if (!strcmp(sc, "cable_out_and_in")) {
    initEthernet(); runTo(60000); g_linkDownAt = 61000; g_linkUpAt = 90000; runTo(89000);
    printf("MODE_OUT|%d\n", state.net.eMode == NET_WIFI ? 1 : 0);
    g_switchAt = 0; runTo(180000);
  } else if (!strcmp(sc, "blip_one_sample")) {   // the link reads down at exactly one poll (65 s), up again at 67 s
    initEthernet(); runTo(60000); g_linkDownAt = 61000; g_linkUpAt = 67000; runTo(180000);
  } else if (!strcmp(sc, "hour_blip_no_ap")) {
    // An hour on the wire, then the link reads down at one poll only. The IDF drops the address at the down event and
    // starts DHCP again at the up event (read, not run). Every round takes 2.3 s (longer than the old 2 s wait), and
    // the stored WiFi network does not exist (a connect attempt every 3 s while the radio is on).
    g_checkDelay = 1500; g_wifiRetryEvery = 3000; g_wifiRetryNext = 3000;
    initEthernet(); runTo(3600000); const int wipesBefore = g_wifiWipes;
    g_linkDownAt = 3601000; g_linkUpAt = 3606000; g_switchAt = 0; runTo(3900000);
    printf("WIPES_AFTER_HOUR|%d\n", g_wifiWipes - wipesBefore);
  } else if (!strcmp(sc, "static_later")) {  // a fixed address, the cable comes after 60 s
    settings.eth.bStaticIP = true; g_link = false; g_linkUpAt = 60000; initEthernet(); runTo(180000);
  } else if (!strcmp(sc, "no_dns_option")) { // the DHCP server sends no DNS servers at all
    g_ackDns = 0; initEthernet(); runTo(600000);
  } else if (!strcmp(sc, "static_no_dns")) {     // a fixed address without any DNS server: there is no lease to renew
    settings.eth.bStaticIP = true; strcpy(settings.eth.sGateway, "0"); initEthernet(); g_dns = 0; ethDnsKnown = 0; runTo(300000);
  } else if (!strcmp(sc, "no_dns_then_cable_again")) {   // the limit counts per switch to the wire
    g_ackDns = 0; initEthernet(); runTo(200000); g_linkDownAt = 201000; g_linkUpAt = 230000; runTo(500000);
  } else if (!strcmp(sc, "dns_lost_later")) {    // a server was seen first: that is the restore of TASK-3629, not a renew
    initEthernet(); runTo(60000); g_dns = 0; runTo(300000);
  } else if (!strcmp(sc, "renew_lost")) {        // TASK-3649: cleared in the check gap, the first N renew answers lost
    g_renewLose = (argc > 2) ? atoi(argv[2]) : 0;
    g_wifiAssocAt = 1000; g_wifiAckDelay = 8000; initEthernet(); runTo(400000);
  } else if (!strcmp(sc, "restored_then_silent")) {   // switch 1 repaired by a renew; switch 2 gets no answer at all
    g_wifiAssocAt = 1000; g_wifiAckDelay = 8000; initEthernet(); runTo(60000);
    g_ackDns = 0; g_renewLose = 1000; g_linkDownAt = 61000; g_linkUpAt = 90000; runTo(400000);
  } else if (!strcmp(sc, "flap_no_dns")) {       // TASK-3649: no DNS option and a link that flaps: switch, lose, switch
    g_ackDns = 0; initEthernet(); runTo(20000);
    for (uint32_t t = 20000; t < 140000; t += 30000) { g_linkDownAt = t + 1000; g_linkUpAt = t + 16000; runTo(t + 30000); }
    runTo(600000);
  } else if (!strcmp(sc, "renew_no_interface")) {
    g_ackDns = 0; g_renewNoNetif = true; initEthernet(); runTo(600000);
  } else {
    return 3;
  }
  printf("SUM|begins=%d|configs=%d|releases=%d|acks=%d|starts=%d|eth=%d|dns=%lu|maxpass=%u|switchat=%u|hasip=%d|renews=%d|sent=%d|dnssets=%d|c_begins=%u|c_renews=%u|c_lost=%u|leftat=%u|c_blips=%u|c_gotip=%u|c_restorems=%u|dnsbackat=%u|gotipev=%d|logs=%u|keptdns=%u|away=%u|onwire=%u\n",
         g_begins, g_configs, g_releases, g_acks, g_dhcpStarts, state.net.eMode == NET_ETHERNET ? 1 : 0,
         (unsigned long)g_dns, (unsigned)g_maxPass, (unsigned)g_switchAt, g_hasIP ? 1 : 0, g_renews, g_renewSent, g_dnsSets,
         (unsigned)ethBeginCalls, (unsigned)ethDnsRenewsTotal, (unsigned)ethDnsLostAtSwitch, (unsigned)g_leftAt, (unsigned)ethLinkBlips,
         (unsigned)ethDnsFromGotIp, (unsigned)ethDnsRestoreMs, (unsigned)g_dnsBackAt, g_gotIpEvents, g_logSamples, g_keptDns, g_awayPolls, g_onWire);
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
    c, d = src.find("// [eth-chip-reset:start]"), src.find("// [eth-chip-reset:end]")   # TASK-3740
    return src[a:c] + src[d:b] if a < c < d < b else src[a:b]


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "e.cpp"
        counters = "#define ETH_COUNTERS\n" if "ethDnsLostAtSwitch" in ETH else ""
        counters += "#define ETH_BLIPS\n" if "ethLinkBlips" in ETH else ""
        counters += "#define ETH_GOTIP\n" if "ethDnsFromGotIp" in ETH else ""
        if "ethAwayPutBack(" in ETH:   # ADR-404, tested in test_restart_before_emergency_3832.py
            counters += "struct EthAwayStub { int away; }; static EthAwayStub* ethReset = nullptr; static void ethAwayPutBack(int&) {}\n"
        cpp.write_text(STUBS + "static bool linkLwipSlow() { return false; }   // TASK-3628\n" + counters + cut(ETH) + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("e.exe" if os.name == "nt" else "e"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_sc(self, sc, *args):
        out = subprocess.run([str(self.exe), sc, *map(str, args)], capture_output=True, text=True, check=True).stdout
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
        r = self.run_sc("static_no_cable")
        s = r["SUM"]
        self.assertEqual((s["eth"], s["begins"], s["hasip"]), (0, 1, 1), "switched on the static bit without a link")
        # Not only the end state: a switch at boot that the next poll undoes would still drop WiFi for 5 s.
        self.assertEqual(self.logs(r, "switching to Ethernet"), [], "the wire was taken without a link, even if briefly")

    def test_static_address_is_configured_once(self):
        s = self.run_sc("static_boot")["SUM"]
        self.assertEqual((s["begins"], s["configs"], s["eth"], s["switchat"]), (1, 0, 1, 1))

    def test_wifi_association_during_the_second_round_cannot_empty_the_dns_table(self):
        # The timing of the field report as the model reproduces it on the old code: release at the 5 s poll, the
        # second ACK, a WiFi association in its check gap, the switch with an empty table.
        s = self.run_sc("wifi_gap_round2")["SUM"]
        self.assertEqual(s["releases"], 0)
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the unit runs on the wire without a DNS server")

    def test_the_calls_for_a_wire_that_is_not_in_use(self):
        """ADR-382: the log samples at every check; the DNS server of WiFi and the watch of the wire only off the wire."""
        for sc in ("link_later", "cable_out_and_in"):
            with self.subTest(sc=sc):
                s = self.run_sc(sc)["SUM"]
                self.assertGreater(s["keptdns"], 0)
                self.assertGreater(s["away"], 0)
                self.assertGreater(s["logs"], s["keptdns"])
                self.assertEqual(s["onwire"], 0)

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
        # Debounce: down at 61 s; the poll at 65 s is the first down sample, the poll at 70 s the second one.
        self.assertEqual(s["leftat"], 70000, "the switch to WiFi must wait for the second down sample")
        self.assertEqual(self.logs(r, "link lost, falling back to WiFi"), [70000])
        self.assertEqual(s["c_blips"], 0, "a real loss is not a blip")
        self.assertEqual((s["begins"], s["releases"]), (1, 0))
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the cable was not taken again")

    def test_static_address_with_a_late_cable(self):
        s = self.run_sc("static_later")["SUM"]
        self.assertEqual((s["begins"], s["configs"], s["releases"], s["starts"]), (1, 0, 0, 0))
        self.assertEqual(s["eth"], 1)
        self.assertGreaterEqual(s["switchat"], 60000)


class EmptyDnsTableRenewsTheLease(Base):
    """Part B: on the wire with DHCP, an address, no DNS server and none remembered: ask the lease again (a renew).
    Never a restart of the client: no release, the address stays. Schedule per switch to the wire (TASK-3649): the
    first renew at the switch, then one per 5 s poll for 60 s (12), then at most 3 more a minute apart (15)."""

    FAST = [5000 + 5000 * k for k in range(12)]   # the switch is at the poll of 5 s
    SLOW = [120000, 180000, 240000]

    def test_wifi_association_in_the_gap_of_the_only_round_is_repaired_at_the_switch(self):
        # Part A cannot prevent this one: the table is cleared between the ACK and the address, before the switch,
        # and the got-IP copy is taken at the bind, so it holds nothing either.
        r = self.run_sc("wifi_gap_round1")
        s = r["SUM"]
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the unit stays on the wire without a DNS server")
        self.assertEqual((s["renews"], s["sent"]), (1, 1), "one renew repairs it and no second one follows")
        self.assertEqual((s["releases"], s["configs"], s["begins"], s["hasip"]), (0, 0, 1, 1), "the address was touched")
        self.assertEqual(self.logs(r, "lease renew"), [5000], "the first renew comes at the switch itself")
        self.assertLessEqual(s["dnsbackat"] - s["switchat"], 1000, "Robert 2026-12-21: back within 60 s, sooner is better")
        self.assertEqual(s["c_restorems"], 5000, "measured at the next 5 s check")

    def test_a_wifi_network_that_is_gone_is_restored_from_the_got_ip_copy_without_a_renew(self):
        # The beta.702 boot: the table was full at the bind, a failing station reconnect wiped it before the switch.
        r = self.run_sc("wifi_retry_no_ap")
        s = r["SUM"]
        self.assertEqual(r["WIPES"], "1", "the model must wipe once between the bind (1.7 s) and the switch (5 s)")
        self.assertEqual(s["gotipev"], 1)
        self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH), "the unit stays on the wire without a DNS server")
        self.assertEqual((s["renews"], s["releases"], s["hasip"]), (0, 0, 1), "the copy made the renew unneeded")
        self.assertEqual(s["dnsbackat"], s["switchat"], "the server is back in the same pass as the switch")
        self.assertEqual((s["c_begins"], s["c_renews"], s["c_lost"], s["c_gotip"], s["c_restorems"]), (1, 0, 1, 1, 0))

    def test_a_network_without_dns_option_gets_the_fast_then_slow_schedule_and_keeps_its_address(self):
        r = self.run_sc("no_dns_option")
        s = r["SUM"]
        self.assertEqual(self.logs(r, "lease renew"), self.FAST + self.SLOW)
        self.assertEqual((s["renews"], s["releases"], s["configs"], s["begins"], s["hasip"], s["eth"]), (15, 0, 0, 1, 1, 1))
        self.assertEqual(s["c_restorems"], 0, "no server ever came back: 0, and eth_current_dns reads 0.0.0.0")

    def test_the_limit_counts_per_switch_to_the_wire(self):
        # Switch at 5 s: 12 fast and 2 slow (120 s, 180 s) before the cable goes at 201 s (off the wire at 210 s);
        # the cable is back at 230 s, the switch at 235 s, then the full 15 again.
        r = self.run_sc("no_dns_then_cable_again")
        s = r["SUM"]
        self.assertEqual((s["renews"], s["releases"], s["begins"]), (14 + 15, 0, 1))
        second = [t for t in self.logs(r, "lease renew") if t >= 235000]
        self.assertEqual(second, [235000 + 5000 * k for k in range(12)] + [350000, 410000, 470000])

    def test_lost_renew_answers_still_restore_within_60_s(self):
        # Robert 2026-12-21: "binnen 60 seconden herstelt, liever sneller". The answers to the first N renews are lost
        # (N = 0..11); the 12th try of the fast phase still falls inside 60 s. LIMIT: the server answers in the end.
        for n in range(12):
            with self.subTest(lost=n):
                r = self.run_sc("renew_lost", n)
                s = r["SUM"]
                self.assertEqual((s["eth"], s["dns"]), (1, DNS_ETH))
                self.assertEqual(s["renews"], n + 1, "renews must stop once the server is back")
                self.assertLessEqual(s["dnsbackat"] - s["switchat"], 60000)
                self.assertLessEqual(s["dnsbackat"] - s["switchat"], 5000 * n + 1000)

    def test_after_60_s_without_answer_the_slow_cadence_takes_over(self):
        r = self.run_sc("renew_lost", 13)          # try 14 is answered: the 2nd slow try at 180 s
        s = r["SUM"]
        self.assertEqual(self.logs(r, "lease renew"), self.FAST + [120000, 180000])
        self.assertEqual((s["dns"], s["renews"]), (DNS_ETH, 14))

    def test_a_switch_without_answer_does_not_show_the_restore_time_of_an_earlier_switch(self):
        # Coordinator point (c): the counters must show a unit left without DNS. A time from switch 1 next to
        # eth_current_dns 0.0.0.0 after switch 2 would say the opposite.
        s = self.run_sc("restored_then_silent")["SUM"]
        self.assertEqual((s["eth"], s["dns"]), (1, 0))
        self.assertEqual(s["c_restorems"], 0)
        self.assertEqual(s["renews"], 1 + 15)

    def test_a_flapping_link_never_asks_more_than_once_per_poll(self):
        # The DHCP server sees at most one renew per 5 s check, whatever the link does: every switch restarts the
        # schedule, but a switch happens only at a check and the schedule never asks twice in one check.
        r = self.run_sc("flap_no_dns")
        times = self.logs(r, "lease renew")
        switches = self.logs(r, "switching to Ethernet")
        self.assertGreaterEqual(len(switches), 5, "the scenario must flap")
        self.assertTrue(all(b - a >= 5000 for a, b in zip(times, times[1:])), times)
        for i, t0 in enumerate(switches):
            t1 = switches[i + 1] if i + 1 < len(switches) else 10 ** 9
            self.assertLessEqual(len([t for t in times if t0 <= t < t1]), 15, "more than one schedule per switch")
        self.assertEqual(r["SUM"]["releases"], 0)

    def test_a_static_address_is_never_renewed(self):
        s = self.run_sc("static_no_dns")["SUM"]
        self.assertEqual((s["eth"], s["dns"], s["renews"]), (1, 0, 0))

    def test_a_server_seen_before_is_restored_not_renewed(self):
        s = self.run_sc("dns_lost_later")["SUM"]
        self.assertEqual((s["dns"], s["renews"], s["dnssets"]), (DNS_ETH, 0, 1))

    def test_no_renew_while_dhcp_gave_a_server_or_before_the_wire_is_taken(self):
        for sc in ("boot_slow", "boot_fast", "boot_very_slow", "link_later", "static_no_cable", "wifi_gap_round2"):
            with self.subTest(sc=sc):
                self.assertEqual(self.run_sc(sc)["SUM"]["renews"], 0)

    def test_a_renew_that_cannot_be_sent_is_counted_and_said(self):
        r = self.run_sc("renew_no_interface")
        self.assertEqual((r["SUM"]["renews"], r["SUM"]["sent"]), (15, 0))
        self.assertEqual(len([t for _, t in r["LOG"] if "lease renew" in t and "not sent" in t]), 15)


class LinkLossDebounce(Base):
    """The design proposal says the wire must be lost for more than 5 s before the unit falls back to WiFi. The poll
    samples the link every 5 s, so one down sample is not 5 s of loss: only the second consecutive one switches."""

    def test_one_down_sample_does_not_switch(self):
        r = self.run_sc("blip_one_sample")
        s = r["SUM"]
        self.assertEqual(s["leftat"], 0, "one down sample took the unit off the wire")
        self.assertEqual(self.logs(r, "link lost, falling back to WiFi"), [])
        self.assertEqual((s["eth"], s["hasip"], s["dns"], s["releases"]), (1, 1, DNS_ETH, 0))
        self.assertEqual(s["c_blips"], 1, "the suppressed sample must be counted for device/info")
        self.assertEqual(len(self.logs(r, "link down at one check")), 1)

    def test_an_hour_on_the_wire_and_one_down_sample_with_the_stored_network_gone(self):
        r = self.run_sc("hour_blip_no_ap")
        s = r["SUM"]
        self.assertEqual(s["leftat"], 0, "the unit left the wire on one down sample")
        self.assertEqual((s["eth"], s["hasip"], s["releases"], s["begins"]), (1, 1, 0, 1))
        self.assertEqual(s["dns"], DNS_ETH)
        self.assertEqual(r["WIPES_AFTER_HOUR"], "0", "the WiFi radio came on and cleared the DNS table")
        self.assertEqual(s["c_blips"], 1)


class CountersForDeviceInfo(Base):
    """Telnet misses the boot (no client yet), so the outcome must be readable afterwards: three counters since boot
    in /api/v2/device/info. eth_begins must read 1; eth_dns_renews and eth_dns_lost_at_switch tell A from B."""

    def counters(self, sc):
        s = self.run_sc(sc)["SUM"]
        return (s["c_begins"], s["c_renews"], s["c_lost"])

    def test_a_clean_boot_reads_1_0_0(self):
        for sc in ("boot_slow", "boot_fast", "boot_very_slow", "boot_round_over_2s", "link_later", "wifi_gap_round2"):
            with self.subTest(sc=sc):
                self.assertEqual(self.counters(sc), (1, 0, 0))

    def test_dns_cleared_before_the_switch_shows_as_lost_and_renewed(self):
        self.assertEqual(self.counters("wifi_gap_round1"), (1, 1, 1))

    def test_a_network_without_dns_counts_every_switch_and_every_try(self):
        self.assertEqual(self.counters("no_dns_option"), (1, 15, 1))
        self.assertEqual(self.counters("no_dns_then_cable_again"), (1, 29, 2))

    def test_a_renew_that_was_not_sent_still_counts_as_a_try(self):
        self.assertEqual(self.counters("renew_no_interface"), (1, 15, 1))

    def test_a_clean_boot_has_no_got_ip_restore_and_no_restore_time(self):
        for sc in ("boot_slow", "boot_fast", "link_later", "wifi_gap_round2", "static_boot"):
            with self.subTest(sc=sc):
                s = self.run_sc(sc)["SUM"]
                self.assertEqual((s["c_gotip"], s["c_restorems"]), (0, 0))

    def test_a_static_address_counts_its_one_begin(self):
        self.assertEqual(self.counters("static_boot"), (1, 0, 0))


class DeviceInfoFields(unittest.TestCase):
    """The three counters are plain integers in device/info, inside the Ethernet block, frozen in the snapshot."""

    @classmethod
    def setUpClass(cls):
        cls.rest = (REPO / "src" / "OTGW-firmware" / "restAPI.ino").read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_fields_are_emitted_next_to_eth_current_dns_from_the_snapshot(self):
        a = self.rest.find('je.field(F("eth_current_dns")')
        self.assertGreater(a, 0)
        block = self.rest[a:self.rest.find("#endif", a)]
        for name, member in (("eth_begins", "snap->ethBegins"), ("eth_dns_renews", "snap->ethDnsRenews"),
                             ("eth_dns_lost_at_switch", "snap->ethDnsLostAtSwitch"),
                             ("eth_link_blips", "snap->ethLinkBlips"),
                             ("eth_dns_from_gotip", "snap->ethDnsFromGotIp"),
                             ("eth_dns_restore_ms", "snap->ethDnsRestoreMs")):
            self.assertIn('je.field(F("%s"), %s)' % (name, member), block)

    def test_snapshot_members_are_integers_filled_from_the_counters(self):
        for member, counter in (("ethBegins", "ethBeginCalls"), ("ethDnsRenews", "ethDnsRenewsTotal"),
                                ("ethDnsLostAtSwitch", "ethDnsLostAtSwitch"), ("ethLinkBlips", "ethLinkBlips"),
                                ("ethDnsFromGotIp", "ethDnsFromGotIp"), ("ethDnsRestoreMs", "ethDnsRestoreMs")):
            self.assertRegex(self.rest, r"uint(16|32)_t\s+%s;" % member)
            self.assertIn("snap->%s = %s;" % (member, counter), self.rest)


class RenewShimSource(unittest.TestCase):
    """The lwIP call lives in the Platform library, under the core lock, and only for a lease that is in use."""

    @classmethod
    def setUpClass(cls):
        cls.plat = Path(os.environ.get("OTGW_PLATFORM_H", REPO / "src" / "libraries" / "Platform" / "src" /
                                       "platform_esp32.h")).read_text(encoding="utf-8").replace("\r\n", "\n")

    def shim(self):
        a = self.plat.find("// [eth-dhcp-renew:start]")
        b = self.plat.find("// [eth-dhcp-renew:end]")
        self.assertTrue(0 <= a < b, "platformDhcpRenew() block not found in platform_esp32.h")
        return "\n".join(l for l in self.plat[a:b].split("\n") if not l.lstrip().startswith("//"))   # code, no comments

    def test_renew_runs_under_the_core_lock_for_a_supplied_address_only(self):
        body = self.shim()
        lock, chk, ren, unlock = (body.find(x) for x in ("LOCK_TCPIP_CORE();", "dhcp_supplied_address(", "dhcp_renew(",
                                                         "UNLOCK_TCPIP_CORE();"))
        self.assertTrue(0 <= lock < chk < ren < unlock, "order must be: lock, lease in use, renew, unlock")
        for banned in ("dhcp_release", "dhcp_stop", "dhcp_start", "esp_netif_dhcpc_stop", "esp_netif_dhcpc_start"):
            self.assertNotIn(banned, body)

    def test_no_lwip_dhcp_call_in_the_sketch(self):
        for ino in sorted((REPO / "src" / "OTGW-firmware").glob("*.ino")):
            text = ino.read_text(encoding="utf-8", errors="replace")
            for name in ("dhcp_renew(", "dhcp_supplied_address(", "esp_netif_dhcpc_stop(", "esp_netif_dhcpc_start("):
                self.assertNotIn(name, text, "%s calls %s" % (ino.name, name))

    def test_the_poll_and_the_renew_never_call_config_or_begin(self):
        a = ETH.find("void loopEthernet()")
        self.assertGreater(a, 0)
        body = ETH[a:ETH.find("String getEthernetIPString() {")]
        for banned in ("Ethernet.begin(", "Ethernet.config(", "startEthernet("):
            self.assertNotIn(banned, body)


if __name__ == "__main__":
    unittest.main(verbosity=2)
