#!/usr/bin/env python3
"""TASK-3339 (ADR-369, ADR-335 Decision 5): at boot an OTGW32 waits for the cable before it starts WiFi, the OpenTherm engine
runs during the wait, and a closed boot-loop guard keeps Ethernet off.

Runs the real text of setup() from the [boot-net-order] block up to and including initEthernet(), with the real
bootStartWiFi(), startEthernet(), initEthernet() and switchToEthernet(), on a simulated clock. New boot code is taken from the
[boot-wire:start]/[boot-wire:end] markers in Ethernet.ino. One process is one boot; the RTC record goes from boot to boot.

NOT proven here: the real time to link and address, the length of the PIC probe, the reset codes of a real crash, the format of
the stored WiFi name in NVS, and what the OpenTherm engine does when it runs before the end of setup().
Run: python tests/test_boot_wire_first_3339.py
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
from test_net_switch_model import func, one  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402
from test_wire_lost_opens_portal_3485 import with_port_80  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
INO = (FW / "OTGW-firmware.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
NET = (FW / "networkStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
ETH = (FW / "Ethernet.ino").read_text(encoding="utf-8").replace("\r\n", "\n")

HEAD = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#define F(s) (s)
#define PSTR(s) (s)
#define CSTR(s) (s)
#define PGM_P const char *
#define RTC_NOINIT_ATTR
#define HAS_RUNTIME_HW_DETECT 1
#define HAS_DIRECT_OT 1
#define HAS_ETH_CAPABLE 1
#include "@@HEADER@@"
static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
static void delay(uint32_t ms) { g_ms += ms; }
static void yield() {}
template <class... A> static void logLine(const char *s, A...) { printf("LOG|%u|%s\n", (unsigned)g_ms, s); }
#define DebugTf logLine
#define DebugTln logLine
#define DebugT logLine
#define Debugln logLine
#define SetupDebugf logLine
#define SetupDebugln logLine
// ---- the case ----
static bool g_possible = true, g_otgw32 = true, g_chip = true, g_saved = false, g_force = false, g_power = false;
static int g_exc = 0, g_link = -1, g_drop = -1, g_back = -1, g_ip = 2000, g_up = 0;
enum { NET_WIFI = 0, NET_ETHERNET = 1 };
struct { struct { int eMode = NET_WIFI; bool bAPFallback = false, bEthernetLink = false; char sAPSSID[32] = ""; } net;
         struct { bool bEthernetPresent = false; } hw; struct { uint32_t iBootBlkPreWifi = 0; } heapdiag;
         struct { uint32_t iRebootCount = 0; } uptime; } state;
static void setupPICQueues() {}   // in the same block of setup() since TASK-3691; its place: tests/test_pic_tasks_not_in_otdirect.py
struct { int iBoardMode = 0; char sHostname[41] = "otgw"; struct { bool bStaticIP = false; char sIPaddress[16] = "192.0.2.5", sGateway[16] = "192.0.2.1",
         sSubnet[16] = "192.0.2.240", sDNS[16] = "0.0.0.0"; } eth; } settings;
// ---- what happened ----
static int nWifi = 0, nMdns = 0, nMqtt = 0, nWs = 0, nWeb = 0, nChip = 0, nEngine = 0, nDrain = 0, nFeed = 0, nNtpRule = 0;
static int tWifi = -1, tWire = -1, gap = 0, lastEngine = -1; static bool portalLate = false, flagAtDetect = false, detected = false;
static bool wifiCredsStored = false;
enum : uint8_t { WIFI_PENDING_NONE, WIFI_PENDING_ATTEMPT, WIFI_PENDING_START }; static uint8_t wifiBootConnectPending = 0; static bool s_wifiRadioStopped = false;
static void wifiCheckStoredRead() {}
static void waited() { if (lastEngine >= 0) { const int g = (int)g_ms - lastEngine; if (g > gap) gap = g; } }
static void decided() { waited(); lastEngine = -1; }
static void runOTDirectEngine() { nEngine++; waited(); if (lastEngine >= 0) lastEngine = g_ms; g_ms += 1; }
static void drainOTFrameQueue() { nDrain++; }
static void feedWatchDog() { nFeed++; }
static void startWiFi(const char *, int, bool) {
  if (!nWifi++) tWifi = g_ms;
  decided(); wifiCredsStored = g_saved && !g_force; if (!wifiCredsStored && nWeb) portalLate = true; }
static void startMDNS(const char *) { nMdns++; }
static void startMQTT() { nMqtt++; }
static void startWebSocket() { nWs++; }
static void startWebserver() { nWeb++; }
static void startNTP() {} static void startTelnet() {} static void startLLMNR(const char *) {} static void setupFSexplorer() {}
static void blinkLED(int, int, int) {} static void setLed(int, int) {} enum { LED1, LED2, ON, OFF };
static void bootHeapPhase(const char *) {} static uint32_t platformMaxFreeBlock() { return 60000; }
static const char *hardwareModeName() { return "x"; }
static char lastReset[64], lastResetRaw[64]; static bool g_extWdResetAtBoot = false;
static void platformResetReason(char *, size_t) {} static void platformResetRawCodes(char *, size_t) {}
static uint32_t updateRebootCount() { return 1; } static void updateRebootLog(const char *) {} static void crashLogCacheRefresh() {}
static bool platformIsResetButtonOrPowerOn() { return g_power; }
static uint32_t platformExccause() { return g_exc; }
static bool platformWifiStored() { return g_saved; }
static void platformIgnoreDhcpNtp() { nNtpRule++; }
static bool isOtgw32HardwarePossible() { return g_possible; }
static bool isConfirmedOtgw32() { return detected && g_otgw32; }
// ---- the network chip ----
struct IPAddress { uint32_t v = 0; IPAddress() {} IPAddress(int a, int b, int c, int d) : v(((uint32_t)a << 24) | (b << 16) | (c << 8) | d) {}
  bool fromString(const char *s) { int a, b, c, d; if (sscanf(s, "%d.%d.%d.%d", &a, &b, &c, &d) != 4) return false; *this = IPAddress(a, b, c, d); return true; }
  bool operator==(const IPAddress &o) const { return v == o.v; } int operator[](int i) const { return (v >> (24 - 8 * i)) & 0xFF; } operator uint32_t() const { return v; } std::string toString() const { return "ip"; } };
enum EthernetLinkStatus { Unknown, LinkON, LinkOFF }; enum { EthernetNoHardware, EthernetHardwareFound };
static int g_cfgFail = 0;   // the framework refuses the fixed address
struct { int at = -1; bool fixed = false;
  int since() { return (int)g_ms - at; }
  bool linkUp() { if (!g_chip || at < 0 || g_link < 0 || since() < g_link) return false; return g_drop < 0 || since() < g_drop || (g_back >= 0 && since() >= g_back); }
  EthernetLinkStatus linkStatus() { return linkUp() ? LinkON : LinkOFF; }
  bool hasIP() { if (!linkUp()) return false; const int up = (g_back >= 0 && since() >= g_back) ? g_back : g_link; return fixed || (g_ip >= 0 && since() >= up + g_ip); }
  int hardwareStatus() { return at >= 0 && g_chip ? EthernetHardwareFound : EthernetNoHardware; }
  template <class T> void init(T &) {}
  void go() { if (at < 0) { at = g_ms; if (tWifi < 0) lastEngine = g_ms; } nChip++; }
  int begin(uint8_t *, unsigned long w) { go(); const uint32_t t = g_ms; while (w && !hasIP() && g_ms - t < w) delay(10); return hasIP(); }
  void begin(uint8_t *, IPAddress, IPAddress, IPAddress, IPAddress) { go(); fixed = true; const uint32_t t = g_ms; while (!linkUp() && g_ms - t < 3000) delay(10); }   // Ethernet.cpp:86-89
  bool config(IPAddress ip, IPAddress gw, IPAddress sn, IPAddress dns) { if (g_cfgFail) return false; fixed = true; printf("FIXED|%08x|%08x|%08x|%08x\n", ip.v, gw.v, sn.v, dns.v); return true; }
  uint32_t dnsServerIP() { return 1; } IPAddress localIP() { return IPAddress(192, 0, 2, 5); } } Ethernet;
struct { template <class T> void onEvent(T, int) {} bool begin() { return true; } } Network;
enum { ARDUINO_EVENT_ETH_GOT_IP, ARDUINO_EVENT_ETH_DISCONNECTED, ARDUINO_EVENT_ETH_CONNECTED };
static void ethOnGotIp() {} static void ethOnDisconnected() {} static void ethOnConnected() {} static void ethLossesClear() {} static void ethResetPulse() {} static void ethResetInit(const uint8_t *) {}
struct { template <class T> void setSPI(T &) {} void setSpiFreq(int) {} void setPhyAddress(int) {} } w5500Driver;
struct { void begin(int, int, int) {} } ethSPI; enum { PIN_SPI_SCK, PIN_SPI_MISO, PIN_SPI_MOSI };
static void deriveEthMAC(uint8_t *m) { memset(m, 2, 6); }
static bool ethBegun = false, ethInitialized = false, ethModePubPending = false;
static uint16_t ethBeginCalls = 0, ethDnsLostAtSwitch = 0, ethDnsFromGotIp = 0; static void ethCountUp(uint16_t &) {}
static bool ethDnsRemember() { return false; } static bool ethDnsRestoreIfLost() { return false; }
static void ethDnsRenewReset() {} static void ethDnsRenewIfEmpty() {}
struct { void setAutoReconnect(bool) {} } WiFi; enum { WIFI_SELF_ETHERNET }; static void wifiLinkMarkSelf(int) {} static void wifiRadioOff() {}
"""

MAIN = r"""
int main(int argc, char **argv) {
  unsigned long long rtc = 0x5A5A5A5A5A5A5A5AULL;   // what a power-on leaves
  for (int i = 1; i < argc; i++) {
    char *v = strchr(argv[i], '='); if (!v) return 2; *v++ = 0; const char *k = argv[i]; const int n = atoi(v);
    if (!strcmp(k, "rtc")) rtc = strtoull(v, nullptr, 16);
    else if (!strcmp(k, "possible")) g_possible = n; else if (!strcmp(k, "otgw32")) g_otgw32 = n; else if (!strcmp(k, "chip")) g_chip = n;
    else if (!strcmp(k, "saved")) g_saved = n; else if (!strcmp(k, "force")) g_force = n; else if (!strcmp(k, "fixed")) settings.eth.bStaticIP = n; else if (!strcmp(k, "cfgfail")) g_cfgFail = n; else if (!strcmp(k, "bare")) settings.eth.sGateway[0] = settings.eth.sSubnet[0] = settings.eth.sDNS[0] = 0;
    else if (!strcmp(k, "power")) g_power = n; else if (!strcmp(k, "exc")) g_exc = n; else if (!strcmp(k, "link")) g_link = n;
    else if (!strcmp(k, "drop")) g_drop = n; else if (!strcmp(k, "back")) g_back = n; else if (!strcmp(k, "ip")) g_ip = n;
    else if (!strcmp(k, "up")) g_up = n; else return 2;
  }
  memcpy(&g_rtcBootGuard, &rtc, 8);
  bootPart(true, g_force);
  if (state.net.eMode == NET_ETHERNET && tWire < 0) { tWire = g_ms; decided(); }
  if (g_up) { g_ms = (uint32_t)g_up * 1000; bootGuardTick(); }
  memcpy(&rtc, &g_rtcBootGuard, 8);
  printf("END|net=%s|wifi=%d|wifi_ms=%d|portal_late=%d|chip=%d|engine=%d|drain=%d|feed=%d|gap=%d|mdns=%d|mqtt=%d|ws=%d|web=%d|creds=%d|ntprule=%d|flag=%d|pending=%d|rtc=%016llx\n",
         state.net.eMode == NET_ETHERNET ? "wire" : "wifi", nWifi, tWifi, portalLate, nChip, nEngine, nDrain, nFeed, gap, nMdns, nMqtt, nWs, nWeb, wifiCredsStored, nNtpRule, flagAtDetect, wifiBootConnectPending, rtc);
  return 0;
}
"""


def program(eth=ETH):
    a = INO.index("// [boot-net-order:start]")
    call = "  if (isConfirmedOtgw32()) initEthernet();\n#endif\n"
    if INO.count(call) != 1:
        raise AssertionError("the one initEthernet() call of setup() was not found")
    part = INO[a:INO.index(call) + len(call)]
    m = re.search(r"// \[boot-wire:start\]\n(.*?)// \[boot-wire:end\]", eth, re.S)
    waits = bool(m) and "bool bootTakesWire(" in m.group(1)
    p = HEAD.replace("@@HEADER@@", (FW / "BootEarlyPath.h").as_posix())
    p += "bool ethOffByGuard();\nvoid bootGuardDrop();\nstatic void resolveHardwareMode(bool);\n"
    if "\nbool ethHasAddress() {" in eth:   # TASK-3832
        p += re.search(r"(?m)^bool ethHasAddress\(\) \{.*\}\n", eth).group(0)
    p += func(eth, "static bool ethLinkAndAddress() {") + "static void switchToEthernet();\n"
    if waits:
        p += "bool bootTakesWire(bool);\n" + func(NET, "void wifiNotStartedAtBoot() {")
    if m:
        p += func(eth, "static void ethBeginOnce(uint8_t *mac) {") + func(eth, "static bool ethStartChip() {") + include_for(m.group(1)) + m.group(1)
    else:   # the old code: declared here, so that it fails on what it does and not on a name
        p += "static BootEarlyGuard g_rtcBootGuard;\nstatic void bootGuardTick() {}\nbool ethOffByGuard() { return false; }\n"
        p += func(eth, "static bool startEthernet(uint16_t waitMs, uint8_t *mac) {")
    p += ("static void resolveHardwareMode(bool) { detected = true; "
          "flagAtDetect = g_rtcBootGuard.magic == BOOT_GUARD_MAGIC && g_rtcBootGuard.pending == 1; }\n")
    p += func(eth, "static void switchToEthernet() {") + func(eth, "void initEthernet() {")
    p += func(INO, "static void bootStartWiFi(bool forcePortal) {")
    return p + "static void bootPart(bool earlyI2c, bool forceWifiPortal) {\n  (void)earlyI2c;\n" + part + "}\n" + MAIN


class Boot(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        if Boot.exe is None:
            Boot.tmp = tempfile.TemporaryDirectory()
            Boot.exe = cls.build(program(), "boot")
        if Boot.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @staticmethod
    def build(text, name):
        d = Path(Boot.tmp.name) / name
        d.mkdir()
        (d / "boot.cpp").write_text(text, encoding="utf-8")
        return compile_cpp(d / "boot.cpp", d / ("boot.exe" if os.name == "nt" else "boot"))

    def boot(self, steps, rtc=None, exe=None):
        args = steps.split() + (["rtc=" + rtc] if rtc else [])
        r = subprocess.run([str(exe or Boot.exe), *args], capture_output=True, text=True, timeout=30)
        self.out = steps + "\n" + r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, self.out)
        end = dict(kv.split("=") for kv in r.stdout.splitlines()[-1].split("|")[1:])
        return {k: v if k in ("net", "rtc") else int(v) for k, v in end.items()}

    def assertWire(self, e):
        self.assertEqual((e["net"], e["wifi"]), ("wire", 0), "expected the cable and no WiFi: " + self.out)
        self.assertEqual((e["mdns"], e["mqtt"], e["ws"], e["web"]), (1, 1, 1, 1), "each service once: " + self.out)

    def assertWifiAt(self, e, ms, slack=300):
        self.assertEqual((e["net"], e["wifi"]), ("wifi", 1), self.out)
        self.assertTrue(ms <= e["wifi_ms"] <= ms + slack, "WiFi started at %d ms, expected %d: %s" % (e["wifi_ms"], ms, self.out))
        self.assertEqual(e["portal_late"], 0, "the portal came after our web server: " + self.out)


class WaitForTheCable(Boot):
    """The table of ADR-369, with and without stored WiFi."""

    def test_no_link_goes_to_wifi_at_5_seconds(self):
        for saved in (0, 1):
            self.assertWifiAt(self.boot("power=1 saved=%d" % saved), 5000)

    def test_a_link_at_2_or_4_seconds_takes_the_cable(self):
        for saved in (0, 1):
            for link in (2000, 4000):
                e = self.boot("power=1 saved=%d link=%d" % (saved, link))
                self.assertWire(e)
                self.assertEqual(e["creds"], saved, "ADR-364 needs to know whether WiFi is stored: " + self.out)
                self.assertEqual((e["ntprule"], e["pending"]), (1, 2), "a lost cable has to start WiFi: " + self.out)

    def test_a_link_without_an_address_goes_to_wifi_10_seconds_after_the_link(self):
        self.assertWifiAt(self.boot("power=1 link=3000 ip=-1"), 13000)

    def test_a_link_that_goes_before_5_seconds_and_comes_back(self):
        self.assertWire(self.boot("power=1 link=1000 drop=2000 back=4000 ip=1500"))

    def test_a_link_that_goes_after_5_seconds(self):
        self.assertWifiAt(self.boot("power=1 link=4000 drop=6000 ip=-1"), 6000)

    def test_the_engine_never_stands_still_in_the_wait(self):
        for steps in ("", "link=4000", "link=3000 ip=-1", "fixed=1", "fixed=1 link=2000"):
            e = self.boot("power=1 " + steps)
            self.assertGreater(e["engine"], 0, "the engine did not run: " + self.out)
            self.assertGreaterEqual(min(e["drain"], e["feed"]), e["engine"], "queue and watchdog on every pass: " + self.out)
            self.assertLessEqual(e["gap"], 100, "the engine stood still for %d ms: %s" % (e["gap"], self.out))

    def test_a_fixed_address_takes_the_cable_too(self):
        self.assertWire(self.boot("power=1 fixed=1 link=2000"))
        self.assertIn("FIXED|c0000205|c0000201|c00002f0|c0000201", self.out)   # no DNS server set: the gateway
        self.assertIn("static IP=", self.out)
        self.assertNotIn("NOT set", self.out)

    def test_empty_fields_of_a_fixed_address(self):
        self.boot("power=1 fixed=1 bare=1 link=200")
        self.assertIn("FIXED|c0000205|c0000201|ffffff00|c0000201", self.out)   # what begin() with an address filled in

    def test_a_fixed_address_that_is_refused_is_logged_and_wifi_starts(self):
        self.assertWifiAt(self.boot("power=1 fixed=1 cfgfail=1 link=2000 ip=-1"), 12000, 12100)
        self.assertIn("the fixed address was NOT set", self.out)
        self.assertNotIn("static IP=", self.out)


class NoWait(Boot):
    def test_a_board_without_the_chip(self):
        for fixed in (0, 1):
            self.assertWifiAt(self.boot("power=1 chip=0 fixed=%d" % fixed), 0, 100)

    def test_a_classic(self):
        e = self.boot("power=1 possible=0 otgw32=0")
        self.assertWifiAt(e, 0, 0)
        self.assertEqual(e["chip"], 0, self.out)

    def test_a_possible_otgw32_that_turns_out_to_be_a_classic(self):
        e = self.boot("power=1 possible=1 otgw32=0")
        self.assertWifiAt(e, 0, 0)
        self.assertEqual(e["chip"], 0, self.out)

    def test_a_forced_portal(self):
        e = self.boot("power=1 force=1 saved=1 link=100")
        self.assertEqual((e["wifi"], e["wifi_ms"], e["portal_late"], e["chip"]), (1, 0, 0, 1), self.out)


class CableLostAfterACableBoot(unittest.TestCase):
    """WiFi never ran in this boot. The real loops and startWiFi() on the model of test_net_switch_model.py."""

    def go(self, steps):
        p = with_port_80()
        p = one(p, "void end() { up = false; }", 'void end() { up = false; puts("WEB|closed"); }')
        p = one(p, "int main(int argc", "static bool g_misread = false; static bool platformWifiStored() { return g_saved && !g_misread; }\n" + func(NET, "void wifiNotStartedAtBoot() {") + "int main(int argc")
        p = one(p, 'else if (!strcmp(k, "stopfails"))', 'else if (!strcmp(k, "misread")) g_misread = true;\n    else if (!strcmp(k, "wireboot")) { regEth = mk("ETH"); state.hw.bEthernetPresent = ethInitialized = true; '
                'state.net.eMode = NET_ETHERNET; g_ethLink = g_ethIp = true; wifiNotStartedAtBoot(); startMDNS("otgw"); server.begin(); }\n    else if (!strcmp(k, "stopfails"))')
        with tempfile.TemporaryDirectory() as tmp:
            cpp = Path(tmp) / "lost.cpp"
            cpp.write_text(p, encoding="utf-8")
            exe = compile_cpp(cpp, Path(tmp) / ("lost.exe" if os.name == "nt" else "lost"))
            if exe is None:
                raise unittest.SkipTest("no host C++ compiler")
            r = subprocess.run([str(exe), *steps.split()], capture_output=True, text=True, timeout=60)
        self.out = steps + "\n" + r.stdout + r.stderr
        self.assertEqual(r.returncode, 0, self.out)
        self.assertNotIn("DEAD|", r.stdout, self.out)
        rows = [ln.split("|") for ln in r.stdout.splitlines()]
        return {r[1]: dict(kv.split("=") for kv in r[2:]) for r in rows if r[0] == "SHOW"}

    def test_a_stored_network_connects_and_our_web_server_stays(self):
        s = self.go("stored=1 router=1 wireboot=1 run=60 show=wired cable=0 run=30 show=out cable=1 run=60 show=back cable=0 run=30 show=again")
        self.assertEqual((s["wired"]["net"], s["wired"]["radio"]), ("cable", "0"), self.out)
        for tag in ("out", "again"):
            self.assertEqual((s[tag]["net"], s[tag]["sta"], s[tag]["web"], s[tag]["portal"]), ("wifi", "1", "1", "0"), self.out)
        self.assertEqual(s["back"]["net"], "cable", self.out)

    def test_a_wifi_driver_that_does_not_start_is_tried_again(self):
        # The first start of the driver in this boot happens when the cable goes, and it can lack the memory for it.
        for stored in (1, 0):
            s = self.go("stored=%d router=1 wireboot=1 run=60 startfails=2 cable=0 run=9 show=waits run=40 show=out" % stored)
            self.assertEqual(self.out.count("DRIVER|"), 2, self.out)
            self.assertEqual((s["waits"]["portal"], s["waits"]["web"]), ("0", "1"), "the page opened without a radio: " + self.out)
            got = (s["out"]["sta"], s["out"]["web"], s["out"]["portal"]) if stored else (s["out"]["portal_open"], s["out"]["page"])
            self.assertEqual(got, ("1", "1", "0") if stored else ("1", "1"), self.out)

    def test_a_wrong_first_guess_about_the_stored_network_is_corrected(self):
        s = self.go("stored=1 router=1 misread=1 wireboot=1 run=60 cable=0 run=30 show=out")["out"]
        self.assertEqual((s["sta"], s["web"], s["portal"]), ("1", "1", "0"), self.out)
        # Without the question to the driver the page closes for a portal that never opens, and is back within seconds.
        self.assertNotIn("WEB|closed", self.out)

    def test_without_a_stored_network_the_portal_opens(self):
        s = self.go("stored=0 wireboot=1 run=60 cable=0 run=12 show=out")["out"]
        self.assertEqual((s["net"], s["portal_open"], s["page"]), ("wifi", "1", "1"), self.out)
        self.assertEqual(self.out.count("WEB|closed"), 1, self.out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
