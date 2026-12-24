#!/usr/bin/env python3
"""TASK-3339 (ADR-369, ADR-335 Decision 5): two crashes in a row in a start with Ethernet keep Ethernet off until the power was
off, and the start of the W5500 is apart from the wait: a fixed address no longer holds the start for 3 s.

Runs the real text of setup() from the [boot-net-order] block up to and including initEthernet(), with the real
bootStartWiFi(), initEthernet() and switchToEthernet(), on a simulated clock. The guard is taken from the
[boot-wire:start]/[boot-wire:end] markers in Ethernet.ino. One process is one boot; the RTC record goes from boot to boot.

NOT proven here: the reset codes of a real crash, that the RTC record survives a real crash, and the real time to link and
address.
Run: python tests/test_boot_guard_3339.py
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
from test_net_switch_model import func  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
INO = (FW / "OTGW-firmware.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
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
static int nWifi = 0, nMdns = 0, nMqtt = 0, nWs = 0, nWeb = 0, nChip = 0;
static int tWifi = -1; static bool portalLate = false, flagAtDetect = false, detected = false;
static bool wifiCredsStored = false;
static void startWiFi(const char *, int, bool) {
  if (!nWifi++) tWifi = g_ms;
  wifiCredsStored = g_saved && !g_force; if (!wifiCredsStored && nWeb) portalLate = true; }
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
  void go() { if (at < 0) at = g_ms; nChip++; }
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
bool ethOffByGuard();
void bootGuardDrop();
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
  const int ready = (int)g_ms;
  if (g_up) { g_ms = (uint32_t)g_up * 1000; bootGuardTick(); }
  memcpy(&rtc, &g_rtcBootGuard, 8);
  printf("END|net=%s|wifi=%d|wifi_ms=%d|portal_late=%d|chip=%d|ready_ms=%d|mdns=%d|mqtt=%d|ws=%d|web=%d|flag=%d|rtc=%016llx\n",
         state.net.eMode == NET_ETHERNET ? "wire" : "wifi", nWifi, tWifi, portalLate, nChip, ready, nMdns, nMqtt, nWs, nWeb, flagAtDetect, rtc);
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
    detect = ("static void resolveHardwareMode(bool) { detected = true; "
              "flagAtDetect = g_rtcBootGuard.magic == BOOT_GUARD_MAGIC && g_rtcBootGuard.pending == 1; }\n")
    p = HEAD.replace("@@HEADER@@", (FW / "BootEarlyPath.h").as_posix())
    p += func(eth, "static bool ethLinkAndAddress() {") + "static void switchToEthernet();\n"
    if m:
        p += func(eth, "static void ethBeginOnce(uint8_t *mac) {") + func(eth, "static bool ethStartChip() {") + m.group(1)
    else:   # the old code: declared here, so that it fails on what it does and not on a name
        p += "static BootEarlyGuard g_rtcBootGuard;\nstatic void bootGuardTick() {}\nbool ethOffByGuard() { return false; }\n"
        p += func(eth, "static bool startEthernet(uint16_t waitMs, uint8_t *mac) {")
    p += detect + func(eth, "static void switchToEthernet() {") + func(eth, "void initEthernet() {")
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


class ChipStart(Boot):
    """WiFi first, as before; then the W5500 and at most 1 s for link and address."""

    def test_wifi_starts_first_on_every_board(self):
        for steps in ("possible=0 otgw32=0", "possible=1 otgw32=0", "chip=0", "chip=0 fixed=1", "link=100 ip=300", "force=1 saved=1 link=5000"):
            e = self.boot("power=1 " + steps)
            self.assertEqual((e["wifi"], e["wifi_ms"], e["portal_late"]), (1, 0, 0), self.out)
            self.assertEqual(e["chip"], 0 if "otgw32=0" in steps else 1, self.out)

    def test_a_link_with_an_address_inside_the_second_takes_the_cable(self):
        self.assertEqual(self.boot("power=1 link=100 ip=300")["net"], "wire", self.out)
        self.assertEqual(self.boot("power=1 link=100 ip=2000")["net"], "wifi", self.out)

    def test_a_fixed_address_does_not_hold_the_start(self):
        for steps in ("link=-1", "link=2500", "chip=0"):
            e = self.boot("power=1 fixed=1 " + steps)
            self.assertLessEqual(e["ready_ms"], 1100, "the start waited for the link: " + self.out)

    def test_a_fixed_address_takes_the_cable(self):
        self.assertEqual(self.boot("power=1 fixed=1 link=200")["net"], "wire", self.out)
        self.assertIn("FIXED|c0000205|c0000201|c00002f0|c0000201", self.out)   # no DNS server set: the gateway
        self.assertIn("static IP=", self.out)

    def test_empty_fields_of_a_fixed_address(self):
        self.boot("power=1 fixed=1 bare=1 link=200")
        self.assertIn("FIXED|c0000205|c0000201|ffffff00|c0000201", self.out)   # what begin() with an address filled in

    def test_a_fixed_address_that_is_refused_is_logged(self):
        self.assertEqual(self.boot("power=1 fixed=1 cfgfail=1 link=200 ip=-1")["net"], "wifi", self.out)
        self.assertIn("the fixed address was NOT set", self.out)
        self.assertNotIn("static IP=", self.out)


class Guard(Boot):
    CRASH = "exc=1"

    def boots(self, *steps):
        e = None
        for s in steps:
            e = self.boot(s, e["rtc"] if e else None)
        return e

    def assertOff(self, e):
        self.assertEqual(e["chip"], 0, "the chip was started with a closed guard: " + self.out)
        self.assertEqual((e["net"], e["wifi"], e["wifi_ms"]), ("wifi", 1, 0), self.out)
        self.assertRegex(self.out, r"LOG\|\d+\|.*Ethernet.* off.*power", "no log line that says so")

    def test_the_flag_is_set_before_the_hardware_starts(self):
        for force in (0, 1):
            self.assertEqual(self.boot("power=1 link=2000 force=%d" % force)["flag"], 1, self.out)

    def test_two_crashes_keep_ethernet_off_until_the_power_was_off(self):
        two = ("power=1 link=2000", self.CRASH + " link=2000", self.CRASH + " link=2000")
        self.assertOff(self.boots(*two))
        self.assertOff(self.boots(*two, "link=2000"))                      # a software restart does not open it
        self.assertOff(self.boots(*two, "force=1 link=2000 saved=0"))      # by any route
        self.assertEqual(self.boots(*two, "power=1 link=2000")["chip"], 1, self.out)

    def test_a_software_restart_between_two_crashes_does_not_clear_the_count(self):
        self.assertOff(self.boots("power=1 link=2000", self.CRASH + " link=2000", "link=2000", self.CRASH + " link=2000"))

    def test_a_crash_in_a_forced_portal_boot_counts(self):
        self.assertOff(self.boots("power=1 force=1 link=2000", self.CRASH + " force=1 link=2000", self.CRASH + " link=2000"))

    def test_120_seconds_of_uptime_clear_it(self):
        e = self.boots("power=1 link=2000 up=121", self.CRASH + " link=2000 up=121", self.CRASH + " link=2000 up=121", self.CRASH + " link=2000")
        self.assertEqual(e["chip"], 1, self.out)

    def test_uptime_does_not_open_a_closed_guard(self):
        two = ("power=1 link=2000", self.CRASH + " link=2000", self.CRASH + " link=2000 up=121")
        self.assertOff(self.boots(*two, "link=2000 up=500", "link=2000"))

    def test_a_crash_without_the_chip_does_not_count(self):
        e = self.boots("power=1 chip=0", self.CRASH + " chip=0", self.CRASH + " chip=0", self.CRASH + " chip=0")
        self.assertEqual(e["chip"], 1, self.out)   # it still looks for the chip


    def test_a_crash_on_a_classic_does_not_count(self):
        c = self.CRASH + " otgw32=0"
        self.assertEqual(self.boots("power=1 otgw32=0", c, c, c, self.CRASH + " link=2000")["chip"], 1, self.out)

    def test_a_board_that_cannot_be_an_otgw32_leaves_the_record_alone(self):
        e = self.boot("possible=0 otgw32=0 exc=1", "0123456789abcdef")
        self.assertEqual(e["rtc"], "0123456789abcdef", self.out)


class Wiring(unittest.TestCase):
    """Read from the source: the banner and loop() are too wide to run here."""

    def test_the_telnet_banner_says_that_ethernet_is_off(self):
        net = (FW / "networkStuff.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
        self.assertRegex(func(net, "static void sendTelnetBanner(const char* ip)\n{"),
                         r"if \(ethOffByGuard\(\)\) debugTelnet\.println\(F\(\"\s+Ethernet is off: [^\"]*power")

    def test_loop_keeps_the_time(self):
        self.assertEqual(INO.count("  bootGuardTick();"), 1)
        self.assertGreater(INO.index("  bootGuardTick();"), INO.index("\nvoid loop()"))


class Mutants(Boot):
    """Every line of the guard has a wrong variant that changes what a list of starts does."""

    LISTS = (("power=1", "exc=1", "exc=1"),
             ("power=1 chip=0", "exc=1 chip=0", "exc=1 chip=0", "exc=1"),
             ("power=1 otgw32=0", "exc=1 otgw32=0", "exc=1 otgw32=0", "exc=1"),
             ("power=1", "exc=1", "exc=1 up=121", "up=121", ""),
             ("power=1 up=121", "exc=1 up=121", "exc=1 up=121", "exc=1"),
             ("power=1", "exc=1", "exc=1", "power=1"))
    WRONG = {
        "the flag is never set": ("  if (!ethOffByGuard()) bootGuardEnterEarly(g_rtcBootGuard);\n", ""),
        "a closed guard sets the flag": ("  if (!ethOffByGuard()) bootGuardEnterEarly", "  bootGuardEnterEarly"),
        "a missing chip counts": ("  else bootGuardDrop();\n", ""),
        "a Classic counts": ("  if (!isConfirmedOtgw32()) bootGuardDrop();\n  else if (", "  if ("),
        "the start does not ask the guard": ("  if (ethOffByGuard()) return;\n", ""),
        "the uptime clears nothing": ("  if (bootGuardStableDue(millis())) bootGuardStable(g_rtcBootGuard);\n", ""),
        "a power-on is not looked at": ("bootResetKind(platformIsResetButtonOrPowerOn(),", "bootResetKind(false,"),
    }

    def chips(self, exe=None):
        out = []
        for steps in self.LISTS:
            rtc = None
            for s in steps:
                e = self.boot(s, rtc, exe)
                rtc = e["rtc"]
                out.append(e["chip"])
        return out

    def test_each_wrong_variant_is_seen(self):
        right = self.chips()
        missed = []
        for i, (name, (a, b)) in enumerate(self.WRONG.items()):
            self.assertEqual(ETH.count(a), 1, name)
            exe = self.build(program(ETH.replace(a, b)), "wrong%d" % i)
            if self.chips(exe) == right:
                missed.append(name)
        self.assertEqual(missed, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
