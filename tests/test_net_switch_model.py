#!/usr/bin/env python3
"""Cable and WiFi take over from each other (TASK-3723, 3724, 3725, 3711): the real functions on a model.

REAL code, cut out of the sources in the order of the build (Ethernet.ino before networkStuff.ino): switchToEthernet(),
switchToWiFi(), loopEthernet(), startWiFi(), loopWifiPortal(), the AP fallback, loopWifi() with its state machine,
closeWifiPortal(), wifiRadioOff() and startMDNS().
MODEL, written from the library sources: arduino-esp32 3.3.5 WiFi.mode() and softAP() (WiFiGeneric.cpp, AP.cpp),
WiFiManager 2.0.17 (WiFiManager.cpp:697-1012), espressif/mdns 1.9.1 interface slots (mdns.c:179-190, 4362-4390,
5666-5815). A host run cannot crash the way the unit does. The model reports DEAD when mDNS uses a network object that
WiFi.mode(WIFI_OFF) destroyed; on a unit that is a use of freed memory. What it does not prove: the real event order and
timing, or that no other library keeps such a pointer. The bench covers those.

Old-vs-fix: OTGW_ETH_INO and OTGW_NET_INO point at other copies of the two sources.
Run: python tests/test_net_switch_model.py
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
from rtc_records_host import include_for  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402
from test_wifi_deadlink import STATE_STUBS  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"


def source(env, name):
    return Path(os.environ.get(env, FW / name)).read_text(encoding="utf-8").replace("\r\n", "\n")


ETH, NET = source("OTGW_ETH_INO", "Ethernet.ino"), source("OTGW_NET_INO", "networkStuff.ino")


def one(text, old, new):
    if text.count(old) != 1:
        raise AssertionError("expected once, found %d times: %r" % (text.count(old), old))
    return text.replace(old, new)


def func(text, head, optional=False):
    i = text.find("\n" + head)
    if i < 0:
        if optional:
            return ""
        raise AssertionError("not found: " + head)
    return text[i:re.compile(r"\n\}[^\n]*\n").search(text, i).end()]


def line(text, pattern, optional=False):
    m = re.search(r"(?m)^" + pattern + r".*$", text)
    if not m and not optional:
        raise AssertionError("not found: " + pattern)
    return m.group(0) + "\n" if m else ""


MODEL = r"""
#include <vector>
typedef std::string String;
#define snprintf_P snprintf
static size_t t_strlcpy(char *d, const char *s, size_t n) { snprintf(d, n, "%s", s); return strlen(s); }
static size_t t_strlcat(char *d, const char *s, size_t n) { size_t l = strlen(d); if (l < n) snprintf(d + l, n - l, "%s", s); return l + strlen(s); }
#define strlcpy t_strlcpy
#define strlcat t_strlcat
template <class... A> static void DebugT(A...) {}
template <class... A> static void Debugln(A...) {}
static double sec() { return g_ms / 1000.0; }
// ---- network objects: made with the radio, destroyed by WIFI_OFF ----
struct Obj { const char *kind; int nr; bool alive; };
static Obj g_pool[256]; static int g_poolN = 0, g_dead = 0;
static Obj *mk(const char *k) { int n = 1; for (int i = 0; i < g_poolN; i++) if (!strcmp(g_pool[i].kind, k)) n++; g_pool[g_poolN] = {k, n, true}; return &g_pool[g_poolN++]; }
static Obj *regSta = nullptr, *regAp = nullptr, *regEth = nullptr;   // esp_netif_get_handle_from_ifkey()
static void dead(Obj *o, const char *where) { g_dead++; printf("DEAD|%.1f|%s%d|%s\n", sec(), o->kind, o->nr, where); }
enum { M_STA, M_AP, M_ETH };
struct Mdns {
  bool running = false, ready[3] = {0, 0, 0}; Obj *slot[3] = {0, 0, 0};
  Obj *get(int i) { if (!slot[i]) slot[i] = i == M_STA ? regSta : i == M_AP ? regAp : regEth; return slot[i]; }   // mdns.c:179-190
  void enable(int i, const char *why) {                            // mdns.c:4362-4371: joins the group on the object
    if (!running || ready[i]) return;
    Obj *o = get(i); if (!o) return;
    if (!o->alive) { dead(o, why); return; }
    ready[i] = true;
  }
  void disable(int i) { if (running) { slot[i] = nullptr; ready[i] = false; } }   // mdns.c:4376-4390, for IPv4 and then IPv6
  void packet() { if (running && ready[M_ETH]) for (int i = 0; i < 3; i++) get(i); }   // _udp_recv() looks up every interface
  bool init() {                                                    // mdns.c:5666: returns at once when it runs already
    if (running) return true;
    running = true; for (int i = 0; i < 3; i++) { slot[i] = nullptr; ready[i] = false; get(i); }
    return true;
  }
  void deinit() {                                                  // mdns.c:5764-5815: leaves the group on EVERY cached object
    if (!running) return;
    for (int i = 0; i < 3; i++) { Obj *o = get(i); if (o && !o->alive) dead(o, "MDNS.end()"); }
    running = false;
  }
};
static Mdns mdns;
static int g_mode = 0, g_mdnsStarts = 0, g_mdnsFails = 0;
// TASK-3718: received packets that a task still holds point to the station object; the radio can be stopped without
// destroying it (esp_wifi_stop(): the mode stays, WiFi.begin() does nothing until esp_wifi_start()).
static bool g_stopped = false; static int g_stopFails = 0, g_startFails = 0, g_held = 0; static Obj *g_heldOn = nullptr;
static bool g_ethIp = false, g_ethLink = false, g_packets = true, g_late = false, g_saved = false;
struct { bool begin(const char *) {
           g_mdnsStarts++; if (g_mdnsFails > 0) { g_mdnsFails--; return false; }
           const bool was = mdns.running; mdns.init();
           if (!was) { if (g_mode & 2) mdns.enable(M_AP, "mDNS start"); if (g_ethIp) mdns.enable(M_ETH, "mDNS start"); if (g_wifiStatus == WL_CONNECTED) mdns.enable(M_STA, "mDNS start"); }
           return true; }
         void end() { mdns.deinit(); }
         void addService(const char *, const char *, int) {} } MDNS;
// ---- WiFi: WiFiGeneric.cpp:494-611, 252-323, 357-370. The stop event can arrive before or after the destroy (late=1). ----
enum { WIFI_OFF = 0, WIFI_STA = 1, WIFI_AP = 2, WIFI_AP_STA = 3 };
static bool wifiMode(int m) {
  const int cm = g_mode; if (cm == m) return true;
  if (!cm && m && g_startFails > 0) { g_startFails--; printf("DRIVER|%.1f|no memory\n", sec()); return false; }   // WiFiGeneric.cpp:494-503
  if (!cm) { if (!regAp) regAp = mk("AP"); if (!regSta) regSta = mk("STA"); }
  g_mode = m;
  if (!m) {
    if ((cm & 2) && !g_late) mdns.disable(M_AP);
    regSta->alive = regAp->alive = false; regSta = regAp = nullptr; g_stopped = false;
    if ((cm & 2) && g_late) mdns.disable(M_AP);
    printf("RADIO|%.1f|off\n", sec()); return true;
  }
  if (!cm) printf("RADIO|%.1f|on\n", sec());
  if ((m & 2) && !(cm & 2)) { mdns.enable(M_AP, "access point on"); printf("AP|%.1f|on\n", sec()); }
  if (!(m & 2) && (cm & 2)) { mdns.disable(M_AP); printf("AP|%.1f|off\n", sec()); }
  return true;
}
struct IPAddress { std::string s = "-"; bool fromString(const char *p) { s = p; return *p != 0; } };
struct ModelWiFi : FakeWiFi {
  int status() { if (g_stopped) return g_wifiStatus = WL_DISCONNECTED; const int was = g_wifiStatus, now = FakeWiFi::status(); if (was != WL_CONNECTED && now == WL_CONNECTED) { mdns.enable(M_STA, "WiFi address"); printf("STA|%.1f|up\n", sec()); } return now; }
  bool disconnect(bool off = false, bool erase = false, unsigned long = 100) {   // the event comes only when the station was connected
    if (g_wifiStatus == WL_CONNECTED) mdns.disable(M_STA);
    if (g_stopped) return false;                                    // STA.cpp:528: fails on a stopped radio, before the erase
    FakeWiFi::disconnect(); if (erase) { g_saved = false; printf("ERASED|%.1f\n", sec()); } if (off) wifiMode(g_mode & ~1); return true; }
  bool mode(int m) { return wifiMode(m); }
  int getMode() { return g_mode; }
  void begin() { const bool on = wifiMode(g_mode | 1); FakeWiFi::begin(); if (!on || !g_saved || g_stopped) g_connectAt = 0; }
  void softAP(const char *, const char *) { wifiMode(g_mode | 2); }                            // AP.cpp:188-198
  void softAPdisconnect(bool off) { wifiMode(g_mode | 2); if (off) wifiMode(g_mode & ~2); }    // WiFiAP.cpp:80-88: switches the AP on first
  void setAutoReconnect(bool) {}
  bool enableSTA(bool on) { wifiMode(on ? g_mode | 1 : g_mode & ~1); return true; }   // WiFiGeneric.cpp:634-646
  void persistent(bool) {}
  void scanDelete() {}
  void config(IPAddress, IPAddress, IPAddress, IPAddress, IPAddress) {}
  FakeIp gatewayIP() { return FakeIp(); }
  std::string SSID() { return "lab"; }
};
static ModelWiFi WiFi;
static bool platformWifiRadioStop() {                              // esp_wifi_stop(): objects and mode stay
  if (g_stopFails > 0) { g_stopFails--; return false; }
  g_stopped = true; g_wifiStatus = WL_DISCONNECTED; g_connectAt = 0; printf("RADIO|%.1f|stopped\n", sec()); return true; }
static void delay(uint32_t ms) { g_ms += ms; }
static bool platformWifiStoredInDriver() { return g_mode && g_saved; }
static bool platformWifiRadioStart() { if (g_startFails > 0) { g_startFails--; return false; } if (g_stopped) { g_stopped = false; printf("RADIO|%.1f|started\n", sec()); } return true; }
// ---- WiFiManager 2.0.17, the parts we call ----
static bool g_userExit = false, g_userSave = false;
struct WiFiManager {
  bool active = false, server = false;
  ~WiFiManager() {}                                                // :225-262 leaves the radio and the access point alone
  bool startConfigPortal(const char *) {                           // :697-775
    if (g_wifiStatus != WL_CONNECTED) { wifiMode(3); WiFi.disconnect(); wifiMode(2); }   // :720-726, never through WIFI_OFF
    active = true; wifiMode(g_mode | 2); server = true; printf("PORTAL|%.1f|open\n", sec()); return false; }
  bool shutdown() {                                                // :957-1012
    if (!server) { printf("CRASH|%.1f|portal closed twice\n", sec()); fflush(stdout); exit(3); }   // :970 uses the freed server
    server = false; WiFi.softAPdisconnect(false); g_ms += 1000; wifiMode(1); active = false; printf("PORTAL|%.1f|closed\n", sec()); return true; }
  bool stopConfigPortal() { return shutdown(); }
  bool process() {                                                 // :829-856
    if (!active) return false;
    if (g_userExit) { g_userExit = false; shutdown(); return false; }
    if (g_userSave) { g_userSave = false; g_saved = true; wifiMode(g_mode | 1); g_wifiStatus = WL_CONNECTED; mdns.enable(M_STA, "WiFi address"); shutdown(); return true; }
    return false; }
  bool getConfigPortalActive() { return active; }
  bool getWiFiIsSaved() { return g_mode && g_saved; }   // no driver: WiFiManager.cpp:3767 reads a struct that nobody filled; the bad case is "no"
  void resetSettings() { wifiMode(g_mode | 1); WiFi.disconnect(true, true); }   // enables the station, then disconnect(true, true) (read by otgw-architect, 2026-12-23)
  void setConfigPortalBlocking(bool) {}
  void setConfigPortalTimeout(int) {}
  void setDebugOutput(bool) {}
  void setAPCallback(void (*)(WiFiManager *)) {}
  void setShowInfoUpdate(bool) {}
  void setShowInfoErase(bool) {}
  template <class T> void setMenu(T &) {}
  void setHostname(const char *) {}
};
static void configModeCallback(WiFiManager *) {}
static void wifiLinkEventsBegin() {}
static void platformIgnoreDhcpNtp() {}
static void platformGetMacAddress(uint8_t *m) { memset(m, 0xAB, 6); }
static std::string platformGetHostname() { return "otgw"; }
static struct { void updateCredentials(const char *, const char *) {} } httpUpdater;
// ---- the cable side ----
enum { ARDUINO_EVENT_ETH_CONNECTED = 1, ARDUINO_EVENT_ETH_DISCONNECTED = 2 };
typedef struct { int event_id; } arduino_event_t;
static bool ethInitialized = false, ethModePubPending = false; static uint32_t ethDnsKnown = 0;
static uint16_t ethDnsLostAtSwitch = 0, ethDnsFromGotIp = 0, ethLinkBlips = 0;
static void ethCountUp(uint16_t &) {}
static bool ethDnsRemember() { return false; }
static bool ethDnsRestoreIfLost() { return false; }
static void ethDnsRenewIfEmpty() {}
static void ethDnsRenewReset() {}
// ADR-382, recorded: the log sample at every check, the DNS server of WiFi only while the wire is not in use
static unsigned g_logSamples = 0, g_keptDns = 0;
static void ethLogSample() { g_logSamples++; }
static void ethKeepWifiDns() { g_keptDns++; if (state.net.eMode == NET_ETHERNET) printf("BAD|WiFi DNS server put back on the wire\n"); }
static bool uplink() { return state.net.eMode == NET_ETHERNET ? g_ethIp : g_wifiStatus == WL_CONNECTED; }
static void sendMQTTData(const char *, const char *v, bool) { printf("MQTT|%.1f|%s|%s\n", sec(), v, uplink() ? "delivered" : "lost"); }
enum EthernetLinkStatus { Unknown, LinkON, LinkOFF };
static struct { uint32_t dnsServerIP() { return 1; } EthernetLinkStatus linkStatus() { return g_ethLink ? LinkON : LinkOFF; } bool hasIP() { return g_ethIp; } void maintain() {} } Ethernet;
bool ethHasAddress() { return Ethernet.hasIP(); }   // TASK-3832
// networkStuff.h
void startWiFi(const char *hostname, int timeOut, bool forcePortal = false);
void startMDNS(const char *hostname);
void wifiRadioOff();
void wifiStartFreshAttempt();
bool wifiStartPortalInstead();
bool wifiRadioOn();
bool linkLwipSlow();
void applyWifiStaticIp();
"""

MAIN = r"""
static void dumpRtc(const char *) {}
static uint32_t g_upAt = 0, g_packetAt = 0, g_brokerAt = 0;
static void tick() {
  if (g_ethLink && !g_ethIp && g_ms >= g_upAt + 2000) { g_ethIp = true; mdns.enable(M_ETH, "cable address"); if (g_packets) mdns.packet(); }
  if (g_packets && g_ms >= g_packetAt) { mdns.packet(); g_packetAt = g_ms + 7000; }
  if (!uplink()) { g_brokerAt = g_ms + 2000; state.mqtt.bConnected = false; } else if (g_ms >= g_brokerAt) state.mqtt.bConnected = true;
  const int was = state.net.eMode; const uint32_t t0 = g_ms;
  loopWifi(); loopEthernet();
  if (g_ms != t0) printf("WAIT|%.1f|%u\n", sec(), (unsigned)(g_ms - t0));
  if (state.net.eMode != was) printf("NET|%.1f|%s\n", sec(), state.net.eMode == NET_ETHERNET ? "cable" : "wifi");
  g_ms += 100;
}
// The steps of a run, in order: name=value.
int main(int argc, char **argv) {
  g_quiet = true; g_wifiStatus = WL_DISCONNECTED; g_dhcpWorks = false;
  for (int i = 1; i < argc; i++) {
    char *v = strchr(argv[i], '='); if (!v) return 2; *v++ = 0; const char *k = argv[i]; const int n = atoi(v);
    if (!strcmp(k, "stored")) g_saved = n;
    else if (!strcmp(k, "noportal")) settings.wifi.bNoPortal = n;
    else if (!strcmp(k, "powercut")) g_powerCut = n;
    else if (!strcmp(k, "packets")) g_packets = n;
    else if (!strcmp(k, "late")) g_late = n;
    else if (!strcmp(k, "mdnsfails")) g_mdnsFails = n;
    else if (!strcmp(k, "router")) { g_dhcpWorks = n; if (!n && g_wifiStatus == WL_CONNECTED) WiFi.disconnect(); if (n && g_saved && (g_mode & 1) && g_wifiStatus != WL_CONNECTED) g_connectAt = g_ms + 3000; }
    else if (!strcmp(k, "boot")) { startWiFi("otgw", 240, false); startMDNS("otgw"); regEth = mk("ETH"); state.hw.bEthernetPresent = true; }
    else if (!strcmp(k, "cable")) { printf("CABLE|%.1f|%s\n", sec(), n ? "in" : "out"); g_ethLink = n; if (n) g_upAt = g_ms; else { g_ethIp = false; mdns.disable(M_ETH); } }
    else if (!strcmp(k, "stopfails")) g_stopFails = n;
    else if (!strcmp(k, "startfails")) g_startFails = n;
    else if (!strcmp(k, "resetwifi")) resetWiFiSettings();
    else if (!strcmp(k, "hold")) { if (g_wifiStatus != WL_CONNECTED || !regSta) { printf("INVALID|no WiFi connection to hold data on\n"); return 2; } g_held = n; g_heldOn = regSta; }
    else if (!strcmp(k, "release")) { if (g_held && !g_heldOn->alive) dead(g_heldOn, "received data released"); printf("RELEASE|%.1f|%d\n", sec(), g_held); g_held = 0; }
    else if (!strcmp(k, "exit")) g_userExit = true;
    else if (!strcmp(k, "save")) g_userSave = true;
    else if (!strcmp(k, "telnet_r")) { if (WiFi.status() != WL_CONNECTED) startWiFi("otgw", 240); }
    else if (!strcmp(k, "run")) { const uint32_t end = g_ms + (uint32_t)n * 1000; while (g_ms < end) tick(); }
    else if (!strcmp(k, "show")) printf("SHOW|%s|net=%s|radio=%d|ap=%d|sta=%d|portal=%d|portal_open=%d|mdns=%d|dead=%d|stopped=%d|saved=%d|logs=%u|keptdns=%u\n", v, state.net.eMode == NET_ETHERNET ? "cable" : "wifi",
        g_mode != 0, (g_mode & 2) != 0, g_wifiStatus == WL_CONNECTED, s_wifiPortal != nullptr, s_wifiPortal != nullptr && s_wifiPortal->active, mdns.running, g_dead, g_stopped, g_saved, g_logSamples, g_keptDns);
    else return 2;
  }
  return 0;
}
"""


def program():
    st = STATE_STUBS.replace("@TIMERS@", (FW / "safeTimers.h").as_posix())
    st = one(st, "bool bAPFallback = false; };", "bool bAPFallback = false; bool bEthernetLink = false; char sAPSSID[32] = {0}; };\n"
                                                 "struct HwState { bool bEthernetPresent = false; };")
    st = one(st, "struct State { NetState net;", "struct State { HwState hw; NetState net;")
    st = one(st, "struct WifiSettings { bool bNoPortal = false; };", "struct WifiSettings { bool bNoPortal = false; char sStaticIp[16] = \"\", "
             "sSubnet[16] = \"\", sGateway[16] = \"\", sDns1[16] = \"\", sDns2[16] = \"\"; };")
    st = one(st, "const char *sHostname = \"otgw\"; };", "const char *sHostname = \"otgw\"; char sHTTPpasswd[16] = \"\"; };")
    st = one(st, "static FakeWiFi WiFi;\n", MODEL)
    st = one(st, "void ethLeaveLostWire() {}\n", "")   # TASK-3740: the real one below; the chip reset stays off here
    st = one(st, "bool ethHasAddress() { return false; }\n", "")   # TASK-3832: the one of MODEL knows the cable
    for head in ("static void startAPFallback()", "static void stopAPFallback()", "struct FakePortal { int unused; };",
                 "static FakePortal *s_wifiPortal", "static void loopWifiPortal()", "static uint8_t wifiBootConnectPending", "enum : uint8_t { WIFI_PENDING_NONE"):
        st, n = re.subn(r"(?m)^" + re.escape(head) + r".*\n", "", st)
        if n != 1:
            raise AssertionError(head)
    eth = line(ETH, r"[^\n]*\bETH_LINK_DOWN_SAMPLES\b\s*(?:=|\d)") + line(ETH, r"static\s+uint8_t\s+ethLinkDownSamples")
    eth += line(ETH, r"static bool\s+ethWireHeld", optional=True) + line(ETH, r"static volatile bool ethLinkDropped", optional=True)
    if "// [eth-link-watch:start]" in ETH:   # TASK-3485; the events are fired in test_wire_return_30s_3485.py
        eth += ETH[ETH.index("// [eth-link-watch:start]"):ETH.index("// [eth-link-watch:end]")]
    eth += func(ETH, "static bool ethHoldUpdate(bool linkUp) {", optional=True)   # TASK-3628, tested in test_eth_dead_recovery_3628.py
    eth += func(ETH, "static void switchToEthernet() {") + func(ETH, "static void switchToWiFi() {")
    eth += func(ETH, "void ethLeaveLostWire() {", optional=True) + func(ETH, "void loopEthernet() {")
    net = "static bool wifiSkipPortalDecide(bool wifiConnected, bool wifiSaved, bool forcePortal);\n"
    net += line(NET, r"enum : uint8_t \{ WIFI_PENDING_NONE", optional=True) + line(NET, r"static (?:bool|uint8_t) wifiBootConnectPending") + line(NET, r"static WiFiManager\* s_wifiPortal")
    net += line(NET, r"static bool s_wifiRadioStopped", optional=True)   # TASK-3718
    net += line(NET, r"bool wifiNetworkStored\(\)", optional=True)   # TASK-3791
    for head in ("static void closeWifiPortal() {", "void wifiRadioOff() {", "void wifiStartFreshAttempt() {", "bool wifiStartPortalInstead() {"):   # not in the old code
        net += func(NET, head, optional=True)
    net += func(NET, "bool wifiRadioOn() {", optional=True) or "bool wifiRadioOn() { return false; }\n"   # TASK-3718
    net += func(NET, "bool resetWiFiSettings(void)\n", optional=True) or func(NET, "void resetWiFiSettings(void)\n")   # TASK-3759
    for head in ("void applyWifiStaticIp()\n", "static void loopWifiPortal() {",
                 "void startWiFi(const char* hostname, int timeOut, bool forcePortal)\n", "static void startAPFallback() {",
                 "static void stopAPFallback() {"):
        net += func(NET, head)
    net += NET[NET.index("enum WifiState_t {"):NET.index("void loopWifi() {")] + func(NET, "void loopWifi() {")
    net += func(NET, "void startMDNS(const char *hostname)\n")
    return '#define _VERSION_PRERELEASE "beta.1"\n#define TASK1450 1\n#define OWN_START_WIFI 1\n' + st + include_for(eth + net) + eth + net + MAIN


class NetSwitch(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        if NetSwitch.exe is None:
            NetSwitch.tmp = tempfile.TemporaryDirectory()
            d = Path(NetSwitch.tmp.name)
            cpp = d / "net.cpp"
            cpp.write_text(program(), encoding="utf-8")
            NetSwitch.exe = compile_cpp(cpp, d / ("net.exe" if os.name == "nt" else "net"))
        if NetSwitch.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, steps):
        r = subprocess.run([str(NetSwitch.exe), *steps.split()], capture_output=True, text=True, timeout=60)
        self.assertIn(r.returncode, (0, 3), r.stdout + r.stderr)
        self.out = steps + "\n" + r.stdout
        self.assertNotIn("BAD|", r.stdout)
        return [ln.split("|") for ln in r.stdout.splitlines()]

    def shown(self, rows, tag):
        row = next((r for r in rows if r[0] == "SHOW" and r[1] == tag), None)
        self.assertIsNotNone(row, "the run did not reach '%s':\n%s" % (tag, self.out))
        return dict(kv.split("=") for kv in row[2:])

    def times(self, rows, kind, value):
        return [float(r[1]) for r in rows if r[0] == kind and r[2] == value]


class MdnsKeepsNoDestroyedObject(NetSwitch):
    """TASK-3723: mDNS ends before WiFi goes fully off and starts again after it."""

    def no_dead(self, steps):
        rows = self.go(steps + " show=end")
        self.assertEqual([r for r in rows if r[0] == "DEAD"], [], self.out)
        return self.shown(rows, "end")

    def test_short_break_then_long_outage_without_stored_wifi(self):
        end = self.no_dead("stored=0 boot=1 cable=1 run=60 cable=0 run=30 cable=1 run=600 cable=0 run=90")
        self.assertEqual((end["net"], end["ap"]), ("wifi", "1"), self.out)   # the access point did open

    def test_one_outage_while_the_stored_network_is_away(self):
        self.assertEqual(self.no_dead("stored=1 router=0 boot=1 cable=1 run=600 cable=0 run=90")["ap"], "1", self.out)

    def test_wifi_was_connected_at_the_start_and_the_router_is_gone_later(self):
        self.assertEqual(self.no_dead("stored=1 router=1 boot=1 run=10 cable=1 run=600 router=0 cable=0 run=90")["ap"], "1", self.out)

    def test_cable_took_over_while_wifi_was_connecting(self):
        self.assertEqual(self.no_dead("stored=1 router=0 boot=1 cable=1 run=3 router=1 run=600 cable=0 run=30")["sta"], "1", self.out)

    def test_stop_event_after_the_destroy(self):
        self.no_dead("late=1 stored=0 boot=1 cable=1 run=60 cable=0 run=30 cable=1 run=600 cable=0 run=90 cable=1 run=60")

    def test_mdns_runs_again_on_the_cable(self):
        rows = self.go("stored=1 router=1 boot=1 run=10 cable=1 run=60 show=cable")
        self.assertEqual(self.shown(rows, "cable")["mdns"], "1", self.out)

    def test_a_failed_start_is_tried_again_at_the_next_switch(self):
        rows = self.go("stored=1 router=1 boot=1 run=10 mdnsfails=1 cable=1 run=60 show=failed cable=0 run=30 cable=1 run=60 show=next")
        self.assertEqual(self.shown(rows, "next")["mdns"], "1", self.out)


class WifiStartsFreshAfterTheCable(NetSwitch):
    """TASK-3724: every switch from the cable to WiFi starts with a fresh attempt timer and retry counter."""

    def ap_after(self, steps):
        """Seconds from each switch to WiFi until the access point opens, None when it does not open in that outage."""
        rows, out, start = self.go(steps), [], None
        for r in rows:
            if r[0] == "NET" and r[2] == "wifi":
                start = float(r[1])
                out.append(None)
            elif r[0] == "NET":
                start = None
            elif r[0] == "AP" and r[2] == "on" and start is not None and out[-1] is None:
                out[-1] = round(float(r[1]) - start)
        return out

    def test_access_point_opens_in_every_long_outage(self):
        got = self.ap_after("stored=0 boot=1 cable=1 run=60" + " cable=0 run=90 cable=1 run=120" * 3)
        self.assertEqual(len(got), 3, self.out)
        for seconds in got:   # TASK-3485: the setup portal, right after the switch, not our own access point after 60 s
            self.assertIsNotNone(seconds, self.out)
            self.assertLessEqual(seconds, 1, self.out)

    def test_access_point_never_opens_early_after_short_outages(self):
        got = self.ap_after("stored=1 router=0 boot=1 cable=1 run=60" + " cable=0 run=25 cable=1 run=120" * 4 + " cable=0 run=90")
        self.assertEqual(got, [None, None, None, None, 60], self.out)

    def test_same_with_a_stored_network_that_is_away(self):
        got = self.ap_after("stored=1 router=0 boot=1 cable=1 run=60 cable=0 run=90 cable=1 run=3600 cable=0 run=90")
        self.assertEqual(got, [60, 60], self.out)

    def test_stored_network_is_joined_in_every_order(self):
        for gap in (15, 40, 120, 700):
            rows = self.go("stored=1 router=1 boot=1 run=20 cable=1 run=60 cable=0 run=30 show=first cable=1 run=%d router=0 cable=0 "
                           "run=100 show=away router=1 run=400 show=second cable=1 run=30 cable=0 run=30 show=third" % gap)
            for tag in ("first", "second", "third"):
                end = self.shown(rows, tag)
                self.assertEqual((end["net"], end["sta"], end["ap"]), ("wifi", "1", "0"), "%s, gap %d: %s" % (tag, gap, self.out))
            self.assertEqual(self.shown(rows, "away")["ap"], "1", self.out)

    def test_mqtt_names_the_network_that_is_in_use(self):
        rows = self.go("stored=1 router=1 boot=1 run=20 cable=1 run=60 show=a cable=0 run=60 show=b cable=1 run=60 show=c")
        last, seen = None, {}
        for r in rows:
            if r[0] == "MQTT" and r[3] == "delivered":
                last = r[2]
            elif r[0] == "SHOW":
                seen[r[1]] = last
        self.assertEqual(seen, {"a": "ethernet", "b": "wifi", "c": "ethernet"}, self.out)


class SetupPortalAndTheCable(NetSwitch):
    """TASK-3725: on the cable WiFi is off, also when the setup portal was open. TASK-3711: Exit leaves a way in."""

    @staticmethod
    def radio(end):
        """Off: switched fully off, or stopped with the station object kept (TASK-3718)."""
        return "off" if end["radio"] == "0" or end.get("stopped") == "1" else "on"

    def test_wifi_is_off_after_the_cable_ends_the_portal(self):
        rows = self.go("stored=0 boot=1 run=3 cable=1 run=60 show=end")
        end = self.shown(rows, "end")
        self.assertEqual((end["net"], self.radio(end), end["portal"]), ("cable", "off", "0"), self.out)
        self.assertEqual([r for r in rows if r[0] == "WAIT"], [], "the loop waited: " + self.out)

    def test_wifi_is_off_in_every_later_outage_too(self):
        rows = self.go("stored=0 boot=1 cable=1 run=60 cable=0 run=90 cable=1 run=60 show=a cable=0 run=20 cable=1 run=60 show=b")
        for tag in "ab":
            end = self.shown(rows, tag)
            self.assertEqual((end["net"], self.radio(end), end["dead"]), ("cable", "off", "0"), self.out)

    def test_exit_opens_the_portal_again(self):
        for noportal in (0, 1):
            rows = self.go("noportal=%d stored=0 boot=1 run=20 exit=1 run=5 show=one exit=1 run=5 show=two" % noportal)
            for tag in ("one", "two"):
                end = self.shown(rows, tag)
                self.assertEqual((end["portal_open"], end["ap"]), ("1", "1"), self.out)

    def test_exit_after_a_network_was_saved_that_does_not_answer(self):
        end = self.shown(self.go("stored=0 router=0 boot=1 run=20 stored=1 exit=1 run=70 show=end"), "end")
        self.assertEqual((end["portal"], end["ap"]), ("0", "1"), self.out)   # as a boot: two attempts, then the access point

    def test_cable_after_exit(self):
        rows = self.go("stored=0 boot=1 run=20 exit=1 run=5 cable=1 run=60 show=end cable=0 run=90 show=out")
        self.assertEqual([r for r in rows if r[0] == "CRASH"], [], self.out)
        end = self.shown(rows, "end")
        self.assertEqual((end["net"], self.radio(end), end["portal"]), ("cable", "off", "0"), self.out)
        self.assertEqual(self.shown(rows, "out")["ap"], "1", self.out)

    def test_same_as_before_a_saved_network_ends_the_portal(self):
        rows = self.go("stored=0 router=1 boot=1 run=20 save=1 run=20 show=end")
        self.assertEqual([r[2] for r in rows if r[0] == "RESTART"], ["WiFi: configured through the config portal"], self.out)

    def test_same_as_before_a_board_without_restart_goes_on(self):
        end = self.shown(self.go("powercut=1 stored=0 router=1 boot=1 run=20 save=1 run=20 show=end"), "end")
        self.assertEqual((end["portal"], end["sta"], end["ap"]), ("0", "1", "0"), self.out)

    def test_same_as_before_the_cable_ends_the_portal(self):
        end = self.shown(self.go("stored=0 boot=1 run=3 cable=1 run=60 show=end"), "end")
        self.assertEqual((end["net"], end["portal"], end["mdns"]), ("cable", "0", "1"), self.out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
