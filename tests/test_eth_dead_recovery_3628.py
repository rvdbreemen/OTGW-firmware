#!/usr/bin/env python3
"""TASK-3628 (ADR-364 point 5): the recovery steps after a dead verdict on the wired link.

One program holds the REAL code of both sides: Ethernet.ino (startEthernet() .. loopEthernet(), the hold and the
gateway helpers) and networkStuff.ino (the WiFi state machine with the dead-link check, and loopWifiPortal()). The two
loops run every 100 ms as in doBackgroundTasks(). The stubs of test_wifi_deadlink.py are reused; the W5500, the
events, the portal object and the radio are modelled here. doRestart() ends the process and prints the RTC words. The
next boot is a new process that gets them as arguments, with the kind of reset.

The steps: record and armed gateway first; stored WiFi = hold the wire and switch; no stored WiFi, or two failed
attempts after that switch = restart, at most 3 without an hour of a live wire. Each rule has a mutant.

Old-vs-fix: OTGW_FW_DIR points at another src/OTGW-firmware. Code without the recovery steps compiles and goes red.

Not covered: the real radio, chip, events and reset pulse; WiFi.mode() that never returns because the lwIP thread hangs
(then the 30 s watchdog resets the unit: here only what the boot after such a reset does); startWiFi() itself, which
is modelled in boot() (its stored-WiFi flag is tested in test_wifi_skip_portal.py). No cabled unit on our bench.

Run: python tests/test_eth_dead_recovery_3628.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_wifi_deadlink as dl  # noqa: E402
from test_eth_switch_clears_ap_fallback_3630 import braced  # noqa: E402

ETH = Path(os.environ.get("OTGW_ETH_INO", dl.FW_DIR / "Ethernet.ino")).read_text(encoding="utf-8").replace("\r\n", "\n")
NET = dl.NET_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
HDR = (dl.FW_DIR / "OTGW-firmware.h").read_text(encoding="utf-8").replace("\r\n", "\n")
MIN = 60
BOOT = 20                    # setup() ends here on the model clock
GW, OTHER_GW = 0x0105A8C0, 0x0205A8C0
SILENT = 1   # TASK-3740: the chip reset for the silent wire comes first and has a record number too
ETH_MAGIC = 0x4F544544
REASON = "Ethernet: link up but no traffic"


def swap(text, old, new):
    if text.count(old) != 1:
        raise AssertionError("anchor found %d times: %s" % (text.count(old), old[:80]))
    return text.replace(old, new)


def stubs():
    s = dl.STATE_STUBS.replace("@TIMERS@", dl.TIMERS)
    s = swap(s, "struct NetState { NetMode eMode = NET_WIFI; bool bAPFallback = false; };",
             "struct NetState { NetMode eMode = NET_WIFI; bool bAPFallback = false; bool bEthernetLink = false; char sAPSSID[32] = \"\"; };\n"
             "struct HwState { bool bEthernetPresent = false; };\n"
             "struct EthSettings { bool bStaticIP = false; const char *sIPaddress = \"\", *sGateway = \"\", *sSubnet = \"\", *sDNS = \"\"; };")
    s = swap(s, "struct State { NetState net;", "struct State { HwState hw; NetState net;")
    s = swap(s, "struct Settings { MqttSettings mqtt;", "struct Settings { EthSettings eth; MqttSettings mqtt;")
    s = swap(s, "struct FakeWiFi {\n", """enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP = 2 };
static bool g_radio = true;
static void onSwitchToWifi();
// TASK-3718: esp_wifi_stop() and esp_wifi_start(). The mode stays "station", so mode(WIFI_STA) starts nothing.
static bool platformWifiRadioStop() { g_radio = false; g_wifiStatus = WL_DISCONNECTED; g_connectAt = 0; return true; }
static bool platformWifiRadioStart() { g_radio = true; return true; }
struct FakeWiFi {
  int getMode() { return WIFI_STA; }
  bool mode(int m) { if (m == WIFI_STA) onSwitchToWifi(); return true; }
  void setAutoReconnect(bool) {}
  void scanDelete() {}
  void persistent(bool) {}
""")
    s = swap(s, "  void begin() { g_begins++; ", "  void begin() { g_begins++; if (!g_radio) return; ")
    s = swap(s, "struct FakePortal { int unused; };",
             "struct FakePortal { bool process() { return false; } bool getConfigPortalActive() { return true; }\n"
             "  ~FakePortal() { ev(\"portal_stopped\"); } };")
    s = swap(s, "static void loopWifiPortal() { g_portalTicks++; }\n", "static void loopWifiPortal();\n#define OWN_START_WIFI 1\n")
    s = swap(s, "    if (g_ethTraffic) g_probeMask |=", "    if (wireArp()) g_probeMask |= 0x80;\n    if (wireEcho()) g_probeMask |=")
    s = swap(s, "static FakeWiFi WiFi;\n", "static FakeWiFi WiFi;\nstatic bool wireEcho();\nstatic bool wireArp();\n")
    s = swap(s, "static void startMQTT() {}\n", "static int g_mqttStarts = 0;\nstatic void startMQTT() { g_mqttStarts++; }\n")
    s = swap(s, "static uint32_t linkProbeWiredGateway() { return g_ethGateway; }\n", "uint32_t linkProbeWiredGateway();\n")
    s = swap(s, "static esp_netif_t *linkProbeWiredNetif() { return (esp_netif_t *)&g_ethGateway; }\n",
             "esp_netif_t *linkProbeWiredNetif();\n")
    return "#define REAL_ETHERNET 1\n#include <deque>\n" + s


ETH_STUBS = r"""
// ---- the wired side: link, address, events, reset pin -------------------------------------------
static void delay(uint32_t n) { g_ms += n; }
enum { LinkOFF = 0, LinkON = 1 };
enum { EthernetNoHardware = 0, EthernetHardwareFound = 1 };
struct IPAddress {
  uint32_t v;
  IPAddress(uint32_t x = 0) : v(x) {}
  IPAddress(int, int, int, int) : v(0) {}
  operator uint32_t() const { return v; }
  bool operator==(const IPAddress &o) const { return v == o.v; }
  int operator[](int i) const { return (v >> (8 * i)) & 0xFF; }
  bool fromString(const char *) { v = 1; return true; }
  std::string toString() const { return "addr"; }
};
static bool g_link = true, g_ethHasIp = false, g_ethBegun = false;   // g_link: the view of the library, set by its events
static bool g_cable = true;                                          // the cable itself
enum arduino_event_id_t { ARDUINO_EVENT_ETH_GOT_IP = 1, ARDUINO_EVENT_ETH_DISCONNECTED = 2, ARDUINO_EVENT_ETH_CONNECTED = 3 };
struct arduino_event_t { arduino_event_id_t event_id; };
typedef void (*EventCb)(arduino_event_t *);
static EventCb g_cb[4] = {nullptr, nullptr, nullptr, nullptr};
struct NetworkStub { int onEvent(EventCb cb, arduino_event_id_t id) { g_cb[id] = cb; return 1; } } Network;
static void fire(arduino_event_id_t id) { arduino_event_t e = {id}; if (g_cb[id]) g_cb[id](&e); }

// ---- TASK-3740: the W5500, the ESP-IDF driver (esp_eth.c, esp_eth_mac_w5500.c at 9bb7aa84fe) and the event queue
typedef int esp_err_t;
enum { ESP_OK = 0, ESP_FAIL = -1, ESP_ERR_INVALID_STATE = 0x103 };
typedef const char *esp_event_base_t;
typedef void *esp_eth_handle_t;
typedef void (*esp_event_handler_t)(void *, esp_event_base_t, int32_t, void *);
#define ESP_EVENT_DEFINE_BASE(id) esp_event_base_t const id = #id
#define ESP_EVENT_ANY_ID (-1)
static ESP_EVENT_DEFINE_BASE(ETH_EVENT);
enum { ETHERNET_EVENT_START, ETHERNET_EVENT_STOP, ETHERNET_EVENT_CONNECTED, ETHERNET_EVENT_DISCONNECTED };
static void bad(const char *what) { printf("BAD|%u|%s\n", (unsigned)(g_ms / 1000), what); }
static void drv(const char *what) { printf("DRV|%u|%s\n", (unsigned)g_ms, what); }

// The chip. LOST = its registers fell back to the reset values (a supply dip); ZEROS, ONES = it does not answer; RX_STUCK =
// good registers, nothing comes in; TX_STUCK = good registers, frames come in and nothing goes out. A reset pulse cures it.
enum { CHIP_OK, CHIP_LOST, CHIP_ZEROS, CHIP_ONES, CHIP_RX_STUCK, CHIP_TX_STUCK };
static int     g_fault = CHIP_OK;
static bool    g_faultStays = false, g_quietNet = false, g_gwPings = true, g_initOk = true, g_regBad = false;
static uint8_t g_ownMac[6] = {0};
static int     g_pulses = 0, g_calls = 0;     // driver calls in this loop pass
static uint32_t g_driverSeenMs = 0;
// TASK-3831: what the PHY of the chip reports in PHYCFGR with a cable in: bit 0 link, bit 1 100 Mbit/s, bit 2 full duplex.
static uint8_t  g_phy = 7;
// A lease that is lost while the link stays up: the address in lwIP is empty at once, the library's flag only when ESP-IDF
// sends "lost IP", 120 s later (esp_netif_lwip.c:1465 and 1476, CONFIG_ESP_NETIF_IP_LOST_TIMER_INTERVAL).
static bool     g_leaseGone = false;
static uint32_t g_lostIpAt = 0;
static bool chipAnswers() { return g_fault != CHIP_ZEROS && g_fault != CHIP_ONES; }
static void chipDefaults() { memset(g_chip, 0, sizeof(g_chip)); g_chip[0][0x39] = 4; g_chip[0][0x2E] = 0xB8; g_chip[1][0x1E] = 2; }
static void chipInit()  { g_chip[1][0] = 0xB4; g_chip[1][0x1E] = 16; g_chip[0][0x18] = 0; g_chip[1][3] = 0; }
static void chipOpen()  { if (g_initOk) { g_chip[0][0x18] = 1; g_chip[1][3] = 0x42; } }
static void chipClose() { g_chip[0][0x18] = 0; g_chip[1][3] = 0; }
static bool chipPasses(bool out) {
  if (!chipAnswers() || g_fault == CHIP_RX_STUCK || (out && g_fault == CHIP_TX_STUCK)) return false;
  return (g_chip[1][0] & 0x0F) == 4 && g_chip[1][0x1E] == 16 && g_chip[0][0x18] == 1 && g_chip[1][3] == 0x42
      && memcmp(&g_chip[0][9], g_ownMac, 6) == 0;
}
static void setFault(int f) { g_fault = f; if (f == CHIP_LOST) chipDefaults(); }
static void rxPointer(unsigned n) {   // Sn_RX_RD, high byte first
  const uint16_t v = (uint16_t)((g_chip[1][0x28] << 8 | g_chip[1][0x29]) + n);
  g_chip[1][0x28] = (uint8_t)(v >> 8); g_chip[1][0x29] = (uint8_t)v;
}
struct W5500DriverStub {
  template <class T> void setSPI(T &) {} void setSpiFreq(int) {} void setPhyAddress(int) {}
  bool read(uint32_t offset, uint32_t control, void *data, uint32_t size) {   // true = error, as the library
    if (g_driverRuns) g_driverSeenMs = g_ms;      // the read gate refuses once the driver task stood still for 5 s
    else if (g_ms - g_driverSeenMs >= 6000) bad("SPI read while the driver task may hold the lock");
    if ((control != 0 && control != 8) || offset + size > 64) { bad("register address"); return true; }
    if (!chipAnswers()) memset(data, g_fault == CHIP_ONES ? 0xFF : 0x00, size);
    else {
      memcpy(data, &g_chip[control >> 3][offset], size);
      if (control == 0 && offset <= 0x2E && offset + size > 0x2E && g_cable) ((uint8_t *)data)[0x2E - offset] |= g_phy;
    }
    return false;
  }
} w5500Driver;

// The driver: its state, its own view of the link (polled every 2 s) and the interface that lwIP holds.
static int      g_fsm = 0;                      // 0 not installed, 1 started, 2 stopped
static bool     g_drvLink = false, g_netif = false, g_netifUp = false, g_staticLost = false;
static int      g_stopFails = 0, g_startFails = 0;
static uint32_t g_pollAt = 0, g_leaseAt = 0, g_evHoldUntil = 0;
static size_t   g_evCap = 32;
struct QueuedEvent { esp_event_base_t base; int32_t id; };
// lwIP has one DNS table for all interfaces. The start of DHCP on an interface empties it (esp_netif_lwip.c:1619), its
// lease fills it: 7 = the server of the wire, 9 = the one of WiFi.
static uint32_t g_dns = 0, g_wifiDns = 9;
static std::deque<QueuedEvent> g_evq;
static struct { esp_event_base_t base; esp_event_handler_t fn; } g_evHandler = {nullptr, nullptr};
static esp_err_t esp_event_handler_register(esp_event_base_t base, int32_t, esp_event_handler_t fn, void *) {
  g_evHandler = {base, fn}; return ESP_OK;
}
static esp_err_t esp_event_post(esp_event_base_t base, int32_t id, const void *data, size_t size, uint32_t wait) {
  if (wait) bad("event post that waits");
  if (base == ETH_EVENT && (size != sizeof(void *) || *(void *const *)data != (void *)&g_fsm)) bad("event without the driver handle");
  if (g_evq.size() >= g_evCap) return ESP_FAIL;
  g_evq.push_back({base, id});
  return ESP_OK;
}
static esp_err_t drvPost(int32_t id) { void *h = &g_fsm; return esp_event_post(ETH_EVENT, id, &h, sizeof(h), 0); }
static void dumpRtc(const char *tag);
static void evRun() {
  while (!g_evq.empty() && g_ms >= g_evHoldUntil) {
    const QueuedEvent e = g_evq.front(); g_evq.pop_front();
    if (e.base != ETH_EVENT) { if (g_evHandler.fn && e.base == g_evHandler.base) g_evHandler.fn(nullptr, e.base, e.id, nullptr); continue; }
    if (e.id == ETHERNET_EVENT_START) {
      if (g_netif) { printf("PANIC|%u|netif already added\n", (unsigned)(g_ms / 1000)); dumpRtc("RTC"); fflush(stdout); exit(0); }
      g_netif = true;
    } else if (e.id == ETHERNET_EVENT_STOP) {   // an interface that is still up loses its fixed address here
      if (g_netifUp && settings.eth.bStaticIP) { g_staticLost = true; bad("STOP without DISCONNECTED"); }
      g_netif = g_netifUp = g_link = false; g_leaseAt = 0;
      if (!settings.eth.bStaticIP || g_staticLost) g_ethHasIp = false;
    } else if (e.id == ETHERNET_EVENT_CONNECTED) {
      g_link = true; g_netifUp = g_netif;
      if (settings.eth.bStaticIP) g_ethHasIp = !g_staticLost; else { g_leaseAt = g_ms + 2000; g_dns = 0; }
      fire(ARDUINO_EVENT_ETH_CONNECTED);
    } else {
      g_link = g_netifUp = false; g_leaseAt = 0;
      if (!settings.eth.bStaticIP) g_ethHasIp = false;
      fire(ARDUINO_EVENT_ETH_DISCONNECTED);
    }
  }
}
static bool wirePasses(bool out) { return g_fsm == 1 && g_link && g_ethTraffic && chipPasses(out); }
static bool wireEcho() { if (!wirePasses(true) || !g_gwPings) return false; rxPointer(60); return true; }
// the ARP reply of the gateway, addressed to us: it needs both directions, as an echo does (platformGatewayProbeEnd() bit 7)
static bool g_gwArp = false;
static bool wireArp() { if (!wirePasses(true) || !g_gwArp) return false; rxPointer(60); return true; }
static void worldTick() {   // every loop pass
  static uint32_t lastS = 0, dnsSeen = 99, begins = 0; static bool online = false;
  g_calls = 0;
  if ((uint32_t)g_begins != begins) { begins = g_begins; if (WiFi.status() != WL_CONNECTED) g_dns = 0; }
  const bool up = WiFi.status() == WL_CONNECTED;
  if (up && !online) g_dns = g_wifiDns;
  online = up;
  if (g_dns != dnsSeen) { dnsSeen = g_dns; printf("DNS|%u|%u|%d\n", (unsigned)(g_ms / 1000), (unsigned)g_dns, up ? 1 : 0); }
  if (g_fsm == 1 && g_ms >= g_pollAt) {
    g_pollAt = g_ms + 2000;
    const bool up = g_fault == CHIP_ONES || (g_fault != CHIP_ZEROS && g_cable);
    if (up != g_drvLink) {
      g_drvLink = up;
      if (up) chipOpen(); else chipClose();
      drvPost(up ? ETHERNET_EVENT_CONNECTED : ETHERNET_EVENT_DISCONNECTED);
    }
  }
  if (g_leaseAt && g_ms >= g_leaseAt && wirePasses(true)) { g_leaseAt = 0; g_ethHasIp = true; g_dns = 7; }
  if (!g_ethHasIp || g_leaseAt) { g_leaseGone = false; g_lostIpAt = 0; }
  if (g_lostIpAt && g_ms >= g_lostIpAt) g_ethHasIp = false;
  if (g_ms / 1000 != lastS) { lastS = g_ms / 1000; if (wirePasses(false) && !g_quietNet) rxPointer(70); }
}
static bool oneCall() { if (++g_calls > 1) bad("two driver calls in one loop pass"); return true; }
static esp_err_t esp_eth_stop(esp_eth_handle_t h) {
  oneCall(); drv("stop");
  if (g_probeOpen && g_probeBound) bad("driver stop with a probe open on the wire");   // the real one has its hook in the interface
  if (h != &g_fsm) { bad("handle"); return ESP_FAIL; }
  if (g_fsm != 1) return ESP_ERR_INVALID_STATE;
  g_fsm = 2;
  if (g_stopFails > 0) { g_stopFails--; return ESP_FAIL; }          // fails before any event is posted
  if (g_drvLink) {
    if (g_fault == CHIP_ONES) { g_ms += 100; return ESP_FAIL; }     // the CLOSE command never reads back as done
    g_drvLink = false; chipClose();
    if (drvPost(ETHERNET_EVENT_DISCONNECTED) != ESP_OK) return ESP_FAIL;
  }
  return drvPost(ETHERNET_EVENT_STOP);
}
static esp_err_t esp_eth_start(esp_eth_handle_t h) {
  oneCall(); drv("start");
  if (h != &g_fsm) { bad("handle"); return ESP_FAIL; }
  if (!g_initOk) bad("start after a failed init");
  if (g_fsm == 1) return ESP_ERR_INVALID_STATE;
  g_fsm = 1; g_drvLink = false; g_pollAt = g_ms + 2000;
  if (!chipAnswers()) return ESP_FAIL;
  g_chip[0][0x2E] |= 0x40;
  if (drvPost(ETHERNET_EVENT_START) != ESP_OK) return ESP_FAIL;
  if (g_startFails > 0) { g_startFails--; return ESP_FAIL; }        // fails after START was posted
  return ESP_OK;
}
struct esp_eth_mac_t { esp_err_t (*init)(esp_eth_mac_t *); esp_err_t (*set_addr)(esp_eth_mac_t *, uint8_t *); };
static esp_err_t macInit(esp_eth_mac_t *) {
  oneCall(); drv("init");
  g_initOk = chipAnswers();
  if (!g_initOk) { g_ms += 100; return ESP_FAIL; }
  chipInit(); return ESP_OK;
}
static esp_err_t macSetAddr(esp_eth_mac_t *, uint8_t *mac) { memcpy(&g_chip[0][9], mac, 6); return ESP_OK; }
static esp_eth_mac_t g_mac = {macInit, macSetAddr};
static esp_err_t esp_eth_get_mac_instance(esp_eth_handle_t, esp_eth_mac_t **out) { *out = &g_mac; return ESP_OK; }

// A static address stays without a cable; a lease needs a wire that passes traffic.
static void linkChange(bool up, bool withEvent) {
  g_link = g_cable = g_drvLink = g_netifUp = up;
  if (up) chipOpen(); else chipClose();
  if (up && withEvent) fire(ARDUINO_EVENT_ETH_CONNECTED);   // TASK-3485
  if (!up) { if (withEvent) fire(ARDUINO_EVENT_ETH_DISCONNECTED); if (!settings.eth.bStaticIP) g_ethHasIp = false; }
  else if (g_ethBegun && !settings.eth.bStaticIP) g_ethHasIp = g_ethTraffic;
}
#define PIN_SPI_SCK 1
#define PIN_SPI_MISO 2
#define PIN_SPI_MOSI 3
#define PIN_SPI_RST 14
enum { OUTPUT = 3, LOW = 0, HIGH = 1 };
static void pinMode(int p, int m) { printf("PIN|mode %d %d\n", p, m); }
static void digitalWrite(int p, int v) {
  printf("PIN|write %d %d\n", p, v);
  if (p != PIN_SPI_RST) return;
  if (v == LOW) { if (g_fsm == 1) bad("reset pulse under a running driver"); return; }
  g_pulses++; drv("pulse");
  if (!g_faultStays) g_fault = CHIP_OK;
  chipDefaults();
}
static void delayMicroseconds(uint32_t us) { printf("PIN|us %u\n", (unsigned)us); }
struct SPIStub { void begin(int, int, int) {} } ethSPI;
struct EthStub {
  void init(W5500DriverStub &) { printf("PIN|init\n"); }
  void boot(uint8_t *mac) {
    printf("PIN|begin\n"); g_ethBegun = true;
    g_fsm = 1; g_netif = true; g_drvLink = g_netifUp = g_link;
    memcpy(g_ownMac, mac, 6); chipInit(); memcpy(&g_chip[0][9], mac, 6); g_chip[0][0x2E] |= 0x40;
    if (g_link) chipOpen();
  }
  void begin(uint8_t *mac, unsigned long) { boot(mac); g_ethHasIp = g_link && g_ethTraffic; if (g_ethHasIp) g_dns = 7; }
  void begin(uint8_t *mac, IPAddress, IPAddress, IPAddress, IPAddress) { boot(mac); g_ethHasIp = true; g_dns = 7; }
  bool config(IPAddress, IPAddress, IPAddress, IPAddress) { g_ethHasIp = true; g_dns = 7; return true; }   // a fixed address (TASK-3339)
  esp_eth_handle_t getEthHandle() { return &g_fsm; }
  bool hasIP() { return g_ethHasIp; }
  int linkStatus() { return g_link ? LinkON : LinkOFF; }
  int hardwareStatus() { return EthernetHardwareFound; }
  IPAddress localIP() { return IPAddress(g_ethHasIp && !g_leaseGone ? 1 : 0); }
  IPAddress gatewayIP() { return IPAddress(g_ethHasIp && !g_leaseGone ? g_ethGateway : 0); }
  esp_netif_t *netif() { return (esp_netif_t *)&g_ethGateway; }
  IPAddress dnsServerIP() { return IPAddress(g_dns); }
  void setDnsServerIP(IPAddress a) { g_dns = (uint32_t)a; }
  int maintain() { return 0; }
} Ethernet;
static bool platformDhcpRenew(esp_netif_t *) { return false; }
static bool ethOffByGuard() { return false; }   // TASK-3339, tested in test_boot_guard_3339.py
static void bootGuardDrop() {}
static void startMDNS(const char *) {}
static struct { void end() {} } MDNS;
static void applyWifiStaticIp() {}               // tested in test_eth_to_wifi_static_ip_3713.py
// "Exit" on the portal page (no scenario does that), and after a lost cable without a stored network (TASK-3485)
static void onSwitchToWifi();
static void startWiFi(const char *, int) {
  ev("start_wifi");
  if (!wifiCredsStored) { s_wifiPortal = new FakePortal; onSwitchToWifi(); }   // the wire is left; with a stored network WiFi.begin() counts it
}
static void sendMQTTData(const char *topic, const char *value, bool) { printf("PUB|%u|%s|%s\n", (unsigned)(g_ms / 1000), topic, value); }
static uint8_t ethMac[6] = {2, 1, 2, 3, 4, 5};      // code before TASK-3740
static void deriveEthMAC() {}
static void deriveEthMAC(uint8_t *mac) { memcpy(mac, ethMac, 6); }
static bool ethInitialized = false;
static bool ethModePubPending = false;
bool linkLwipSlow();
"""

MAIN = r"""
static bool g_booted = false;
static unsigned nvsStep() { return g_nvsLen ? (unsigned)((LinkDeadRecord *)g_nvs)->latest.nextStep : 99; }
#ifdef ETH_DEAD_MAGIC
static unsigned long ethCount() { return g_rtcEthDead.count; }
static unsigned long ethGw() { return g_rtcEthDead.gateway; }
static int heldNow() { return ethWireIsHeld() ? 1 : 0; }
#else
static unsigned long ethCount() { return 0; }
static unsigned long ethGw() { return 0; }
static int heldNow() { return 0; }
#endif
static void onSwitchToWifi() {
  if (g_booted) printf("SWITCH|%u|writes=%d|step=%u|gw=%lu\n", (unsigned)(g_ms / 1000), g_nvsWrites, nvsStep(), ethGw());
}
static void dumpChip();
static void dumpRtc(const char *) {
  LinkDeadRecord r; linkDeadRecordSnapshot(&r);
  printf("RTC|%lu|%lu\n", (unsigned long)g_rtcWifiDeadRestarts.magic, (unsigned long)g_rtcWifiDeadRestarts.count);
  printf("STATE|wired=%d|held=%d|count=%lu|gw=%lu|skip=%lu|verdicts=%u|step=%u|online=%d|portal=%d\n",
         state.net.eMode == NET_ETHERNET ? 1 : 0, heldNow(), ethCount(), ethGw(),
         (unsigned long)(g_rtcWifiSkipPortal.magic == WIFI_SKIP_PORTAL_MAGIC ? g_rtcWifiSkipPortal.marked : 0),
         (unsigned)linkDeadVerdicts, nvsStep(), state.mqtt.bConnected ? 1 : 0, s_wifiPortal != nullptr ? 1 : 0);
}
// A lookup of the broker name holds the loop for 7 s per DNS server when nobody answers (platformResolveHost()), and
// handleMQTT() repeats it about 72 s later: 42 s of waiting and attempts of 3, 6, 9 and 12 s. 0 = the broker is an address.
static uint32_t g_lookupMs = 0, g_nextLookupMs = 0;
static uint32_t g_pollMs = 0, g_answerMs = 0;   // TASK-3838: a web request every so often, and something finished every so often (0: never)
static uint32_t g_refuseMs = 0; static bool g_broker = true;   // ADR-403: a refused web request every so often; the broker can be reached
static uint32_t g_bytesMs = 0;                  // TASK-3790: a byte on port 25238 every so often
static void runFor(uint32_t seconds) {
  const uint32_t end = g_ms + seconds * 1000UL;
  while (g_ms < end) {
    if (g_pollMs && g_ms % g_pollMs == 0) g_restAt = g_restLast = g_ms;
    if (g_refuseMs && g_ms % g_refuseMs == 0) otgw_asyncws_parse_refused++;
    if (g_bytesMs && g_ms % g_bytesMs == 0) g_streamLast = g_ms;
    if (g_answerMs && g_ms % g_answerMs == 0) g_progressAt = g_ms;
    evRun();
    worldTick();
    // the broker is reached whenever the active link passes traffic and the firmware may send
    state.mqtt.bConnected = !g_broker || !isUplinkUp() ? false : state.net.eMode == NET_ETHERNET ? (g_ethHasIp && wirePasses(true))
                                                            : (WiFi.status() == WL_CONNECTED && g_traffic);
    if (state.mqtt.bConnected && settings.mqtt.bEnable) state.mqtt.iLastConnectedMs = g_ms;   // handleMQTT()
    if (g_driverRuns) g_driverSeenMs = g_ms;
    loopWifi();
    loopEthernet();
#ifdef ETH_CHIP_BAD_MAC
    if (ethResetBusy() && state.net.eMode == NET_ETHERNET && isUplinkUp()) bad("the wire counts as up during a chip reset");
#endif
    if (g_lookupMs && !g_ethTraffic && state.net.eMode == NET_ETHERNET && g_ms >= g_nextLookupMs) {
      g_ms += g_lookupMs;
      g_nextLookupMs = g_ms + 72000UL;
    }
    g_ms += 100;
  }
}
// setup(): the RTC words, then startWiFi(), then initEthernet()
static void boot(bool stored) {
  captureWifiDeadRestarts();
  captureWifiSkipPortal();
  g_wifiStatus = WL_DISCONNECTED;
  if (stored) { wifiCredsStored = true; WiFi.begin(); wifiBootConnectPending = true; }
  else s_wifiPortal = new FakePortal;
  initEthernet();
  g_booted = true;
}
static void hang() { ev("wire_dead"); g_ethTraffic = false; }
#ifdef ETH_CHIP_BAD_MAC
static void dumpChip() {
  EthResetInfo i; ethResetInfo(&i);
  printf("CHIP|resets=%u|ok=%u|last=%u|bad=%u|busy=%d|pulses=%d|mqtt=%d|writes=%d\n", (unsigned)i.resets, (unsigned)i.succeeded,
         (unsigned)i.lastTrigger, (unsigned)i.badRegisters, ethResetBusy() ? 1 : 0, g_pulses, g_mqttStarts, g_nvsWrites);
#ifdef ETH_LOG_TEXT_SIZE
  if (g_nvsLen) { const LinkDeadRecord *k = (const LinkDeadRecord *)g_nvs;
    printf("REC|first=%u|first_probes=%u|latest=%u|latest_probes=%u\n", (unsigned)k->first.bootCount, (unsigned)k->first.deadProbes, (unsigned)k->latest.bootCount, (unsigned)k->latest.deadProbes); }
  EthLog l; char text[ETH_LOG_TEXT_SIZE];
  if (ethLogCopy(&l)) { ethLogLinkText(text, sizeof(text), l); printf("LOGLINK|%s\n", text); ethLogRegisterText(text, sizeof(text), l); printf("LOGCHIP|%s\n", text); }
#ifdef ETH_LOG_CHIP_ID_OFFSET
  if (ethLogCopy(&l)) { ethLogCableText(text, sizeof(text), l); printf("LOGCABLE|%s\n", text); }
#endif
#ifdef ETH_LOG_TRAFFIC_KINDS
  if (ethLogCopy(&l)) { ethLogTrafficText(text, sizeof(text), l); printf("LOGTRAFFIC|%s\n", text); }
#endif
#endif
}
#else
static void dumpChip() { printf("CHIP|resets=0|ok=0|last=0|bad=0|busy=0|pulses=%d|mqtt=%d|writes=%d\n", g_pulses, g_mqttStarts, g_nvsWrites); }
#endif
static int g_stored = 0;
// TASK-3740: "run=300,fault=1,run=600": what happens, in order. Every step is printed as an event.
static int script(char *s) {
  for (char *step = strtok(s, ","); step; step = strtok(nullptr, ",")) {
    char *eq = strchr(step, '=');
    if (!eq) return 4;
    const int v = atoi(eq + 1);
    ev(step);
    *eq = 0;
    if (!strcmp(step, "boot")) boot(g_stored);
    else if (!strcmp(step, "run")) runFor((uint32_t)v);
    else if (!strcmp(step, "fault")) setFault(v);
    else if (!strcmp(step, "stays")) g_faultStays = v;
    else if (!strcmp(step, "traffic")) g_ethTraffic = v;
    else if (!strcmp(step, "cable")) g_cable = v;                       // seen by the driver at its next poll
    else if (!strcmp(step, "link")) linkChange(v, true);
    else if (!strcmp(step, "phy")) g_phy = (uint8_t)v;
    else if (!strcmp(step, "lease")) { g_leaseGone = !v; g_lostIpAt = v ? 0 : g_ms + 120000; }
    else if (!strcmp(step, "quiet")) g_quietNet = v;
    else if (!strcmp(step, "gwpings")) g_gwPings = v;
    else if (!strcmp(step, "arp")) g_gwArp = v;                         // the gateway answers an ARP question
    else if (!strcmp(step, "othergw")) g_ethGateway = 0x0205A8C0;       // the cable goes into another network
    else if (!strcmp(step, "clients")) g_apClients = v;
    else if (!strcmp(step, "bootnr")) state.uptime.iRebootCount = (uint32_t)v;
    else if (!strcmp(step, "old")) {                                    // flash holds the record of boot 7, with v dead probes
      LinkDeadRecord r; memset(&r, 0, sizeof(r)); r.version = LINK_DEAD_RECORD_VERSION; r.entrySize = sizeof(LinkDeadEntry);
      r.first.verdictNr = 1; r.first.bootCount = 7; r.first.deadProbes = (uint8_t)v; r.latest = r.first;
      memcpy(g_nvs, &r, sizeof(r)); g_nvsLen = sizeof(r); g_nvsSlot = LINK_DEAD_RECORD_SLOT;
    }
    else if (!strcmp(step, "wifiup")) { g_dhcpWorks = v; if (v) g_connectAt = g_ms + 1000; }   // the stored network is in reach again
    else if (!strcmp(step, "wifidrop")) { g_wifiStatus = WL_DISCONNECTED; g_connectAt = 0; }   // with wifiup=0: it stays away
    else if (!strcmp(step, "wireword")) { WiFi.disconnect(); wifiBootConnectPending = 2; }   // a boot on the cable: wifiNotStartedAtBoot()
    else if (!strcmp(step, "powercut")) g_powerCut = v;
    else if (!strcmp(step, "nopcb")) g_pcbFail = v;
    else if (!strcmp(step, "wifitraffic")) g_traffic = v;
    else if (!strcmp(step, "wifidns")) { g_wifiDns = (uint32_t)v; g_wifiStatus = WL_DISCONNECTED; g_connectAt = g_ms + 5000; }   // a drop, then another server
    else if (!strcmp(step, "stopfails")) g_stopFails = v;
    else if (!strcmp(step, "startfails")) g_startFails = v;
    else if (!strcmp(step, "evhold")) g_evHoldUntil = g_ms + 1000UL * v;
    else if (!strcmp(step, "evcap")) g_evCap = (size_t)v;
    else if (!strcmp(step, "driver")) g_driverRuns = v;
    else if (!strcmp(step, "driverus")) g_driverUs = (uint32_t)v;
    else if (!strcmp(step, "lwipstuck")) { g_lwipStuck = v; if (!v) g_ackCount++; }
    else if (!strcmp(step, "heap")) { g_heap = (HeapHealthLevel)v; g_freeHeap = v ? 6000 : 56448; }
    else if (!strcmp(step, "maxblock")) g_maxBlock = (uint32_t)v;
    else if (!strcmp(step, "free")) g_freeHeap = (uint32_t)v;           // after heap=, which sets it too
    else if (!strcmp(step, "psram")) g_psram = v;
    else if (!strcmp(step, "refuse")) g_refuseMs = 1000UL * v;          // the web server refuses a request every v seconds
    else if (!strcmp(step, "broker")) g_broker = v;
    else if (!strcmp(step, "rest")) g_restWitness = v;
    else if (!strcmp(step, "mqtt")) settings.mqtt.bEnable = v;          // 0: no broker, so no other traffic proves that the wire works
    else if (!strcmp(step, "bytes")) g_bytesMs = 1000UL * v;            // a client on port 25238 sends something every v seconds
    else if (!strcmp(step, "poll")) g_pollMs = 1000UL * v;              // the browser asks every v seconds
    else if (!strcmp(step, "answer")) { g_answerMs = 1000UL * v; if (v) g_progressAt = g_ms; }   // and something is finished
    else if (!strcmp(step, "reg")) g_chip[v >> 16][(v >> 8) & 0xFF] = (uint8_t)v;
    else return 5;
  }
  return 0;
}

// argv: scenario stored wifiReachable static soft wifiCount ethCount ethGateway noportal lowheap
int main(int argc, char **argv) {
  if (argc < 11) return 2;
  const char *sc = argv[1];
  const bool stored = atoi(argv[2]) != 0;
  g_dhcpWorks = atoi(argv[3]) != 0;
  settings.eth.bStaticIP = atoi(argv[4]) != 0;
  g_softReset = atoi(argv[5]) != 0;
  g_rtcWifiDeadRestarts.magic = 0x4F544452; g_rtcWifiDeadRestarts.count = (uint32_t)strtoul(argv[6], nullptr, 10);
#ifdef ETH_DEAD_MAGIC
  g_rtcEthDead.magic = ETH_DEAD_MAGIC;
  g_rtcEthDead.count = (uint32_t)strtoul(argv[7], nullptr, 10);
  g_rtcEthDead.gateway = (uint32_t)strtoul(argv[8], nullptr, 10);
#endif
  settings.wifi.bNoPortal = atoi(argv[9]) != 0;
  if (atoi(argv[10])) g_freeHeap = 6000;
  g_ms = 20000;
  g_stored = stored;

  if (strchr(sc, '=')) {
    const int rc = script(argv[1]);
    if (rc) return rc;
  } else if (!strcmp(sc, "hang")) {                    // alive 5 min, then the wire passes nothing for 45 min
    boot(stored); runFor(5 * 60); hang(); runFor(45 * 60);
  } else if (!strcmp(sc, "hang_at")) {          // the hang starts at any second of the probe interval, with or without lookups
    boot(stored); runFor(5 * 60 + atoi(argv[11])); hang();
    g_lookupMs = 1000UL * atoi(argv[12]); g_nextLookupMs = g_ms + 162000UL;   // twice the keepalive, then 42 s
    runFor(45 * 60);
  } else if (!strcmp(sc, "hang_twice")) {       // the network comes back by itself and goes again
    boot(stored); runFor(5 * 60); hang(); runFor(25 * 60);
    g_ethTraffic = true; runFor(5 * 60); hang(); runFor(15 * 60);
  } else if (!strcmp(sc, "dead_boot")) {        // the wire is dead from the start of this boot
    g_ethTraffic = false; boot(stored); runFor(60 * 60);
  } else if (!strcmp(sc, "starved_boot")) {     // the same with a starved heap: no probe can be sent, each one counts as dead
    g_ethTraffic = false; g_heap = HEAP_LOW; g_maxBlock = 2048; boot(stored); runFor(60 * 60);
  } else if (!strcmp(sc, "wifi70")) {           // the cable is pulled, then 70 min of live WiFi
    boot(stored); runFor(5 * 60); linkChange(false, true); runFor(70 * 60);
  } else if (!strcmp(sc, "alive50") || !strcmp(sc, "alive65")) {
    boot(stored); runFor(atoi(sc + 5) * 60);
  } else if (!strcmp(sc, "replug_event")) {     // too quick for the 5 s poll: only the event tells
    boot(stored); runFor(5 * 60); hang(); runFor(25 * 60);
    ev("replug"); g_ethTraffic = true; linkChange(false, true); linkChange(true, true); runFor(10 * 60);
  } else if (!strcmp(sc, "replug_poll")) {      // the poll sees the link down, the event does not come
    boot(stored); runFor(5 * 60); hang(); runFor(25 * 60);
    linkChange(false, false); runFor(12); ev("replug"); g_ethTraffic = true; linkChange(true, false); runFor(10 * 60);
  } else if (!strcmp(sc, "replug_dead")) {      // replugged, and the wire still passes nothing
    boot(stored); runFor(5 * 60); hang(); runFor(25 * 60);
    ev("replug"); linkChange(false, true); linkChange(true, true); runFor(15 * 60);
  } else if (!strcmp(sc, "cable_out")) {        // no hang: the cable is pulled
    boot(stored); runFor(5 * 60); ev("cable_out"); linkChange(false, true); runFor(10 * 60);
  } else if (!strcmp(sc, "wifi_lost_later")) {  // the switch worked; the WiFi network disappears 15 min later
    boot(stored); runFor(5 * 60); hang(); runFor(25 * 60);
    ev("wifi_gone"); g_wifiStatus = WL_DISCONNECTED; g_dhcpWorks = false; runFor(10 * 60);
  } else if (!strcmp(sc, "late_cable")) {       // booted without a cable: portal or access point first, then the wire, then the hang
    g_link = g_cable = false; boot(stored); runFor(4 * 60);
    ev("cable_in"); linkChange(true, true); runFor(5 * 60); hang(); runFor(30 * 60);
  } else return 3;
  dumpRtc("RTC");
  dumpChip();
  printf("SUM|forced=%d|restarts=0|begun=%d|ap=%d|viol=%d|wired=%d|unbound=%d|binds=%d\n", g_forced, g_begun, g_apFallback, g_violations, g_echoesWired, g_unbound, g_binds);
  return 0;
}
"""


def uplink(hdr=HDR):
    body = braced(hdr, r"^inline bool isUplinkUp\(\) \{")
    if body is None:
        raise AssertionError("isUplinkUp() was not found")
    return body + "\n"


def program(eth, net, hdr=HDR):
    a, b = eth.find("static bool ethBegun"), eth.find("String getEthernetIPString() {")
    c, d = eth.find("uint32_t linkProbeWiredGateway() {"), eth.find("// TASK-3628: the part of the dead-link record")
    portal = braced(net, r"^static void loopWifiPortal\(\) \{")
    # the real helpers of the switch between the wire and WiFi (TASK-3723, TASK-3724, TASK-3725)
    helpers = [braced(net, p) for p in (r"^void wifiStartFreshAttempt\(\) \{", r"^bool wifiStartPortalInstead\(\) \{", r"^static void closeWifiPortal\(\) \{",
                                        r"^void wifiRadioOff\(\) \{", r"^bool wifiRadioOn\(\) \{")]
    if helpers[1] is None and "wifiStartPortalInstead" not in eth:
        helpers[1] = ""   # code from before TASK-3485
    if min(a, b, c, d) < 0 or portal is None or None in helpers:
        raise AssertionError("the wired code, loopWifiPortal() or a switch helper was not found")
    return (stubs() + ETH_STUBS + "static bool s_wifiRadioStopped = false;\nbool wifiRadioOn();\nstatic bool platformWifiStoredInDriver();\n" + "\n".join(helpers) + "\n" + eth[a:b] + eth[c:d] + "\n" + portal + "\n"
            + swap(dl.cut_state_machine(net), dl.RADIO_ON, "") + uplink(hdr) + MAIN)


def build(eth, net, workdir, name, hdr=HDR):
    cpp = Path(workdir) / (name + ".cpp")
    cpp.write_text(program(eth, net, hdr), encoding="utf-8")
    exe = dl.compile_cpp(cpp, Path(workdir) / (name + ".exe"))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    return exe


def run(exe, sc, stored=0, up=0, static=0, soft=0, wifi_count=0, count=0, gw=0, noportal=0, lowheap=0, offset=0, lookup=0):
    args = [sc, stored, up, static, soft, wifi_count, count, gw, noportal, lowheap, offset, lookup]
    out = subprocess.run([str(exe), *map(str, args)], capture_output=True, text=True, check=True).stdout
    r = dl.parse(out)
    r["SWITCH"], r["PUB"], r["PIN"], r["OUT"] = [], [], [], out
    r["DRV"], r["BAD"], r["PANIC"], r["CHIP"] = [], [], None, None
    for line in out.splitlines():
        p = line.split("|")
        if p[0] == "SWITCH":
            r["SWITCH"].append(dict({"t": int(p[1])}, **{k: int(v) for k, v in (x.split("=") for x in p[2:])}))
        elif p[0] == "PUB":
            r["PUB"].append((int(p[1]), p[3]))
        elif p[0] == "PIN":
            r["PIN"].append(p[1])
        elif p[0] == "DRV":
            r["DRV"].append((int(p[1]) / 1000.0, p[2]))
        elif p[0] == "BAD":
            r["BAD"].append((int(p[1]), p[2]))
        elif p[0] == "PANIC":
            r["PANIC"] = (int(p[1]), p[2])
        elif p[0] == "REC":
            r["REC"] = {k: int(v) for k, v in (x.split("=") for x in p[1:])}
        elif p[0] == "CHIP":
            r["CHIP"] = {k: int(v) for k, v in (x.split("=") for x in p[1:])}
        elif p[0] == "STATE":
            r["STATE"] = {k: int(v) for k, v in (x.split("=") for x in p[1:])}
    return r


def at(r, name):
    return [t for t, e in r["EV"] if e == name]


class Base(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = build(ETH, NET, cls.tmp.name, "r")

    def go(self, sc, **kw):
        r = run(self.exe, sc, **kw)
        self.assertEqual((r["SUM"]["viol"], r["SUM"]["unbound"], r["SUM"]["forced"]), (0, 0, 0), r["OUT"][-1500:])
        return r

    def state(self, r, **want):
        self.assertEqual({k: r["STATE"][k] for k in want}, want, r["OUT"][-1500:])

    def restarted(self, r):
        self.assertIsNotNone(r["RESTART"], "no restart\n" + r["OUT"][-1500:])
        self.assertEqual(r["RESTART"][1], REASON)
        return r["RESTART"][0]


class StepWithStoredWifi(Base):
    def test_switches_to_wifi_and_stays_there(self):
        r = self.go("hang", stored=1, up=1)
        self.assertIsNone(r["RESTART"])
        self.assertEqual(len(r["SWITCH"]), 1, "one switch, and no way back to the dead wire")
        waited = r["SWITCH"][0]["t"] - at(r, "wire_dead")[0]
        self.assertGreaterEqual(waited, 7 * MIN)
        self.assertLessEqual(waited, 9 * MIN + 30)
        self.state(r, wired=0, held=1, online=1, count=0, verdicts=SILENT + 1, step=1)
        self.assertEqual(r["SUM"]["ap"], 0)

    def test_record_and_armed_gateway_are_stored_before_the_switch(self):
        s = self.go("hang", stored=1, up=1)["SWITCH"][0]
        self.assertGreaterEqual(s["writes"], 1, "the record was not in flash at the switch")
        self.assertEqual((s["step"], s["gw"]), (1, GW))

    def test_the_mode_topic_says_wifi_once_the_broker_is_back(self):
        r = self.go("hang", stored=1, up=1)
        after = [v for t, v in r["PUB"] if t > at(r, "wire_dead")[0]]
        self.assertEqual(after, ["wifi"])

    def test_two_failed_attempts_restart_instead_of_the_access_point(self):
        for name, kw in (("normal", {}), ("no portal", dict(noportal=1)), ("starved heap", dict(lowheap=1))):
            with self.subTest(name):
                r = self.go("hang", stored=1, up=0, **kw)
                t = self.restarted(r) - r["SWITCH"][0]["t"]
                self.assertGreaterEqual(t, 55)
                self.assertLessEqual(t, 75)
                self.state(r, count=1, gw=GW, skip=1, step=1)
                self.assertEqual((r["SUM"]["ap"], r["RTC"][1]), (0, 0))

    def test_a_stale_access_point_state_does_not_hide_the_attempt(self):
        r = self.go("late_cable", stored=1, up=0)
        self.assertEqual(r["SUM"]["ap"], 1, "control: the boot without a cable opened the access point")
        self.assertLessEqual(self.restarted(r) - r["SWITCH"][-1]["t"], 75)

    def test_at_the_cap_the_switch_still_comes_and_wifi_goes_on_as_today(self):
        r = self.go("hang", stored=1, up=1, soft=1, count=3)
        self.state(r, wired=0, held=1, online=1, count=3, step=1)
        for noportal, ap in ((0, 1), (1, 0)):
            r = self.go("hang", stored=1, up=0, soft=1, count=3, noportal=noportal)
            self.assertIsNone(r["RESTART"])
            self.assertEqual(r["SUM"]["ap"], ap)

    def test_wifi_that_fails_later_is_not_ours(self):
        r = self.go("wifi_lost_later", stored=1, up=1)
        self.assertIsNone(r["RESTART"])
        self.assertEqual(r["SUM"]["ap"], 1, "the access point after two failed attempts, as today")

    def test_a_pulled_cable_behaves_as_today(self):
        r = self.go("cable_out", stored=1, up=0)
        self.assertIsNone(r["RESTART"])
        self.assertEqual(r["SUM"]["ap"], 1)
        self.state(r, wired=0, held=0, count=0, verdicts=0)


class TimeToTheVerdict(Base):
    """From the last answer of the wire to the first step, for a unit without stored WiFi."""

    def times(self, lookup):
        out = []
        for offset in range(0, 60, 3):
            r = self.go("hang_at", offset=offset, lookup=lookup)
            out.append(self.restarted(r) - at(r, "wire_dead")[0])
        print("lookup %2d s: verdict after %d to %d s" % (lookup, min(out), max(out)))
        return out

    def test_between_seven_and_a_bit_over_eight_minutes(self):
        t = self.times(0)
        self.assertGreaterEqual(min(t), 420)
        self.assertLessEqual(max(t), 490)

    def test_lookups_of_the_broker_name_delay_it_only_a_little(self):
        for lookup in (7, 14, 21):   # one, two and three DNS servers that do not answer
            with self.subTest(lookup):
                self.assertLessEqual(max(self.times(lookup)), 15 * MIN)


class EndOfTheHold(Base):
    def back(self, sc):
        r = self.go(sc, stored=1, up=1)
        self.state(r, wired=1, held=0, online=1, gw=0, verdicts=SILENT + 1)
        t = [t for t, v in r["PUB"] if v == "ethernet" and t > at(r, "replug")[0]]
        self.assertEqual(len(t), 1)
        # TASK-3485 (ADR-363 point 4): only after 30 s of steady link, then at the next poll. WiFi carries the unit until then.
        self.assertGreaterEqual(t[0] - at(r, "replug")[0], 30)
        self.assertLessEqual(t[0] - at(r, "replug")[0], 40)

    def test_quick_replug_that_the_poll_never_sees(self):
        self.back("replug_event")

    def test_replug_that_only_the_poll_sees(self):
        self.back("replug_poll")

    def test_fixed_address_back_on_a_wire_that_is_still_dead_is_judged_again(self):
        r = self.go("replug_dead", stored=1, up=1, static=1)
        self.assertEqual(len(r["SWITCH"]), 2, r["OUT"][-1500:])
        self.assertLessEqual(r["SWITCH"][1]["t"] - at(r, "replug")[0], 9 * MIN + 30)
        self.state(r, wired=0, held=1, verdicts=SILENT + 2)   # no second chip reset: the gateway never answered in between

    def test_dhcp_without_an_answer_stays_on_wifi_after_a_replug(self):
        r = self.go("replug_dead", stored=1, up=1)
        self.assertEqual(len(r["SWITCH"]), 1)
        self.state(r, wired=0, online=1)


class StepWithoutStoredWifi(Base):
    def test_restarts_at_the_verdict(self):
        r = self.go("hang")
        waited = self.restarted(r) - at(r, "wire_dead")[0]
        self.assertGreaterEqual(waited, 7 * MIN)
        self.assertLessEqual(waited, 9 * MIN + 30)
        self.assertEqual(r["SWITCH"], [])
        self.state(r, count=1, gw=GW, skip=0, verdicts=SILENT + 1, step=2)
        self.assertEqual(r["RTC"][1], 0, "the WiFi restart count moved")

    def test_a_portal_that_ran_before_the_cable_came_does_not_block_it(self):
        r = self.go("late_cable")
        self.assertEqual(len(at(r, "portal_stopped")), 1)
        self.restarted(r)

    def test_at_the_cap_nothing_and_one_verdict_per_streak(self):
        r = self.go("hang", soft=1, count=3)
        self.assertIsNone(r["RESTART"])
        self.state(r, wired=1, held=0, count=3, verdicts=SILENT + 1, step=0)
        r = self.go("hang_twice", soft=1, count=3)
        self.state(r, wired=1, online=0, verdicts=2 * (SILENT + 1), step=0)

    def test_a_dead_wire_with_a_fixed_address_restarts_three_times_and_stops(self):
        rtc, seen = dict(count=0, gw=0, soft=0), []
        sc = "hang"
        for _ in range(5):
            r = self.go(sc, static=1, **rtc)
            seen.append(r["RESTART"] is not None)
            rtc = dict(count=r["STATE"]["count"], gw=r["STATE"]["gw"], soft=1)
            sc = "dead_boot"
            if not seen[-1]:
                break
        self.assertEqual((seen, rtc["count"]), ([True, True, True, False], 3))


class WhatSurvivesAReset(Base):
    def test_fixed_address_and_a_dead_wire_after_a_software_restart(self):
        r = self.go("dead_boot", static=1, soft=1, count=1, gw=GW)
        t = self.restarted(r)
        self.assertLessEqual(t - BOOT, 9 * MIN + 30)
        self.state(r, count=2, gw=GW)

    def test_no_verdict_and_no_restart_after_any_other_reset(self):
        # The case of a watchdog reset out of a hanging lwIP thread (otgw-architect, 2026-12-22)
        r = self.go("dead_boot", static=1, soft=0, count=1, gw=GW)
        self.assertIsNone(r["RESTART"])
        self.state(r, wired=1, count=0, gw=0, verdicts=0)

    def test_another_gateway_is_not_judged(self):
        r = self.go("dead_boot", static=1, soft=1, count=1, gw=OTHER_GW)
        self.assertIsNone(r["RESTART"])
        self.state(r, gw=0, verdicts=0, count=1)

    def test_dhcp_without_an_address_gives_no_second_restart(self):
        r = self.go("dead_boot", soft=1, count=1, gw=GW)
        self.assertIsNone(r["RESTART"])
        # The one entry is a chip reset, not a verdict: link up, no address for 60 s, wire not in use (ADR-382, 1 and 8).
        self.state(r, wired=0, verdicts=1, step=3, portal=1, count=1)

    def test_a_live_wire_drops_the_gateway_and_after_an_hour_the_count(self):
        r = self.go("alive50", static=1, soft=1, count=2, gw=GW)
        self.state(r, wired=1, gw=0, count=2)
        r = self.go("alive65", static=1, soft=1, count=2, gw=GW, wifi_count=2)
        self.state(r, gw=0, count=0)
        self.assertEqual(r["RTC"][1], 2, "a live wire says nothing about WiFi restarts")

    def test_an_hour_of_live_wifi_leaves_the_wire_count(self):
        r = self.go("wifi70", stored=1, up=1, soft=1, count=2)
        self.state(r, wired=0, online=1, count=2)

    def test_the_armed_state_also_counts_on_a_starved_heap(self):
        r = self.go("starved_boot", static=1, soft=1, count=1, gw=GW)
        self.assertLessEqual(self.restarted(r) - BOOT, 9 * MIN + 30)
        self.state(r, count=2)


class ResetPulse(Base):
    def test_one_pulse_of_ours_before_the_driver_starts(self):
        pins = self.go("alive50")["PIN"]
        self.assertEqual(pins[:3], ["mode 14 3", "write 14 0", pins[2]], "no reset pulse")
        self.assertGreaterEqual(int(pins[2].split()[1]), 500, "RSTn low, us")
        self.assertEqual(pins[3], "write 14 1")
        self.assertGreaterEqual(int(pins[4].split()[1]), 1000, "rest after the pulse, us")
        self.assertEqual(pins[5:], ["init", "begin"])

    def test_the_driver_has_no_reset_pin(self):
        self.assertRegex(ETH, r"static W5500Driver w5500Driver\(PIN_SPI_CS, PIN_SPI_INT\);")

    def test_no_stop_or_second_begin_at_runtime(self):
        code = re.sub(r"//[^\n]*", "", ETH)
        self.assertNotIn("Ethernet.end(", code)
        self.assertEqual(len(re.findall(r"\bEthernet\.begin\(", code)), 1, "one begin for DHCP and for a fixed address (TASK-3339)")


class Mutants(Base):   # self.exe is the real code
    def mutant(self, src, old, new, sc, judge, **kw):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        good = judge(run(self.exe, sc, **kw))
        self.assertTrue(good, "the judge does not hold on the real code")
        eth, net = (swap(ETH, old, new), NET) if src == "eth" else (ETH, swap(NET, old, new))
        self.assertFalse(judge(run(build(eth, net, tmp.name, "m"), sc, **kw)), "the mutant was not seen")

    def test_no_hold(self):
        self.mutant("eth", "if (linkUp && !held && state", "if (linkUp && state", "hang",
                    lambda r: len(r["SWITCH"]) == 1 and not r["STATE"]["wired"], stored=1, up=1, static=1)

    def test_disconnect_event_ignored(self):
        self.mutant("eth", "  ethLinkDropped = true;\n  ethNoteLoss();", "  ethNoteLoss();",
                    "replug_event", lambda r: r["STATE"]["wired"] == 1, stored=1, up=1)

    def test_down_sample_ignored(self):
        self.mutant("eth", "  if (!linkUp) ethLinkDropped = true;\n", "", "replug_poll",
                    lambda r: r["STATE"]["wired"] == 1, stored=1, up=1)

    def test_attempt_not_marked(self):
        self.mutant("net", "  ethHeldAttempt = true;\n", "", "hang", lambda r: r["RESTART"] and not r["SUM"]["ap"], stored=1)

    def test_mark_not_cleared_at_the_connection(self):
        self.mutant("net", "      ethHeldAttempt = false;   // TASK-3628: from here", "      // TASK-3628: from here",
                    "wifi_lost_later", lambda r: r["RESTART"] is None, stored=1, up=1)

    def test_attempt_not_handed_to_the_state_machine(self):
        self.mutant("eth", "  wifiStartFreshAttempt();     // TASK-3724\n", "",
                    "late_cable", lambda r: r["RESTART"] and r["RESTART"][0] - r["SWITCH"][-1]["t"] <= 75, stored=1)

    def test_state_accepted_after_any_reset(self):
        self.mutant("net", "if (platformResetWasSoftware() && g_rtcEthDead.magic", "if (g_rtcEthDead.magic", "dead_boot",
                    lambda r: r["RESTART"] is None, static=1, soft=0, count=1, gw=GW)

    def test_armed_state_not_restored(self):
        self.mutant("net", "  if (linkProbeWired) ethDeadRestoreArmed(gateway, now);", "  //", "dead_boot",
                    lambda r: r["RESTART"] is not None, static=1, soft=1, count=1, gw=GW)

    def test_another_gateway_accepted(self):
        self.mutant("net", "  if (g_rtcEthDead.gateway != gateway) {", "  if (false) {", "dead_boot",
                    lambda r: r["RESTART"] is None, static=1, soft=1, count=1, gw=OTHER_GW)

    def test_no_cap_without_stored_wifi(self):
        self.mutant("net", "  return (restarts < WIFI_DEAD_RESTART_CAP) ? LINK_DEAD_STEP_RESTART", "  return (restarts < 99) ? LINK_DEAD_STEP_RESTART",
                    "hang", lambda r: r["RESTART"] is None, soft=1, count=3)

    def test_no_cap_after_a_failed_attempt(self):
        self.mutant("net", "  return ethWireIsHeld() && g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP;", "  return ethWireIsHeld();",
                    "hang", lambda r: r["RESTART"] is None, stored=1, soft=1, count=3)

    def test_count_cleared_too_early(self):
        self.mutant("net", "      if (g_rtcEthDead.count > 0 && (uint32_t)(now - wifiLinkAliveSinceMs) >= WIFI_DEAD_RESTART_CLEAR_MIN * 60000UL) {",
                    "      if (g_rtcEthDead.count > 0) {", "alive50", lambda r: r["STATE"]["count"] == 2, static=1, soft=1, count=2)

    def test_wire_count_cleared_by_live_wifi(self):
        self.mutant("net", "    if (linkProbeWired) {\n      g_rtcEthDead.gateway = 0;", "    if (true) {\n      g_rtcEthDead.gateway = 0;",
                    "wifi70", lambda r: r["STATE"]["count"] == 2, stored=1, up=1, soft=1, count=2)

    def test_restored_after_the_heap_check(self):
        a = NET.index("  if (linkProbeWired) ethDeadRestoreArmed(gateway, now);")
        b = NET.index("  if (getHeapHealth() != HEAP_HEALTHY", a)
        c = NET.index("\n  }\n", b) + 5
        self.mutant("net", NET[a:c], NET[b:c] + NET[a:b], "starved_boot",
                    lambda r: r["RESTART"] is not None, static=1, soft=1, count=1, gw=GW)

    def test_step_before_the_record(self):
        rec = "  linkDeadRecordVerdict(deadProbes, step, follow, store || step == LINK_DEAD_STEP_RESTART);\n"
        last = "  else if (step == LINK_DEAD_STEP_RESTART) ethDeadRestart();\n"
        self.assertEqual(NET.count(rec), 1)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        exe = build(ETH, swap(NET.replace(rec, ""), last, last + rec), tmp.name, "m")
        self.assertEqual(run(self.exe, "hang", stored=1, up=1)["SWITCH"][0]["step"], 1)
        self.assertNotEqual(run(exe, "hang", stored=1, up=1)["SWITCH"][0]["step"], 1)   # flash still holds the chip reset (TASK-3740)

    def test_skip_mark_not_set(self):
        self.mutant("net", "  wifiMarkSkipPortal();   // TASK-1455; does nothing while the wire", "  // does nothing while the wire",
                    "hang", lambda r: r["STATE"]["skip"] == 1, stored=1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
