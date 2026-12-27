#!/usr/bin/env python3
"""TASK-3881: the gateway takes a WiFi connection that comes back while its own access point is open.

The real state machine (from "enum WifiState_t {" to the end of loopWifi(), networkStuff.ino) runs on the host with the
real safeTimers.h and the stand-ins of test_wifi_deadlink.py. Only the station is another one: joining the network and
getting an address are two moments, and the WiFi core keeps trying by itself until WiFi.disconnect(), as in
arduino-esp32 3.3.5 (STA.cpp: connect() returns at once when the station has joined, and a drop with reason ASSOC_LEAVE,
our own disconnect(), is not followed by a new attempt).

  A. an attempt that has joined at the end of its 30 s but has no address yet waits 30 s more, once.
  B. a connection the core makes between two attempts is seen in the next pass, not at the next attempt.
What stays: an attempt without a join ends after 30 s with a disconnect, our access point stays open, and the next attempt
comes 5 minutes later.

Old-vs-fix: OTGW_NETWORK_INO points at the networkStuff.ino before TASK-3881.
Not covered: the real driver and router (bench, criterion 3).

Run: python tests/test_wifi_late_return_3881.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402
import test_wifi_deadlink as dl  # noqa: E402

STATION = r"""
static bool     g_netUp = true;        // the home network lets us join
static bool     g_dhcp = true;         // and hands out an address, g_dhcpMs after the join
static uint32_t g_dhcpMs = 1000;
static bool     g_joined = true, g_address = true, g_trying = false;
static bool     g_failWaits = false;   // a failed attempt whose event the core has still to handle
static uint32_t g_attemptEnds = 0, g_addressAt = 0;
static int      g_begins = 0, g_cuts = 0;
static int      g_apFallback = 0, g_forced = 0, g_apClients = 0;
static uint32_t g_forcedAt[16];
static uint32_t g_gateway = 0x0158A8C0;
static bool     g_gwIcmp = true, g_traffic = true;
struct FakeIp { std::string toString() const { return "192.0.2.63"; } };
struct FakeSta { bool connected() const { return g_joined; } };
struct FakeWiFi {
  FakeSta STA;
  int status() { return g_joined ? (g_address ? WL_CONNECTED : WL_IDLE_STATUS) : WL_DISCONNECTED; }
  void begin() {
    g_begins++; ev("begin");
    if (g_joined || g_trying) return;       // STAClass::connect() returns at once; a running attempt goes on
    g_trying = true; g_attemptEnds = g_ms + 2000;
  }
  bool disconnect(bool = false, bool = false, unsigned long = 100) {
    g_cuts++; ev(g_joined ? "cut_joined" : "cut");
    g_joined = g_address = g_trying = g_failWaits = false; return true;
  }
  FakeIp localIP() { return FakeIp(); }
  int softAPgetStationNum() { return g_apClients; }
};
static FakeWiFi WiFi;
static void station() {                     // the driver and the core, once per pass
  if (g_failWaits) { g_failWaits = false; if (!g_joined) { g_trying = true; g_attemptEnds = g_ms + 2000; } }   // the core tries again by itself
  if (g_trying && (int32_t)(g_ms - g_attemptEnds) >= 0) {
    g_trying = false;
    if (g_netUp) { g_joined = true; g_addressAt = g_ms + g_dhcpMs; ev("joined"); }
    else g_failWaits = true;
  }
  if (g_joined && !g_address && g_dhcp && (int32_t)(g_ms - g_addressAt) >= 0) { g_address = true; ev("address"); }
}
static void netGoes() { g_netUp = false; g_joined = g_address = false; g_trying = true; g_attemptEnds = g_ms + 2000; ev("net_gone"); }
"""

MAIN = r"""
static void dumpRtc(const char *) {}
static void pass() { station(); loopWifi(); g_ms += 100; }
static void runMs(uint32_t ms) { const uint32_t end = g_ms + ms; while (g_ms < end) pass(); }
static uint32_t untilState(int s, uint32_t maxS) {
  const uint32_t end = g_ms + maxS * 1000UL;
  while ((int)wifiState != s && g_ms < end) pass();
  if ((int)wifiState != s) { printf("NEVER|%d\n", s); exit(0); }
  return g_ms;
}
static void untilApOpen() { runMs(5000); netGoes(); untilState(WIFI_AP_FALLBACK, 90); ev("ap_open"); }
// The moment from which the 30 s of the first attempt count: the pass that did begin().
static uint32_t firstAttempt() {
  untilApOpen();
  const uint32_t t = untilState(WIFI_AP_RETRY, 320) - 100;
  g_begins = g_cuts = 0; ev("attempt");
  return t;
}
static void joinAt(uint32_t t) { while (g_ms + 100 < t) pass(); g_netUp = true; g_failWaits = false; g_trying = true; g_attemptEnds = t; }

int main(int argc, char **argv) {
  const std::string sc = argv[1];
  const int device = argc > 2 ? atoi(argv[2]) : 0;   // a phone on our access point: it changes nothing here
  g_ms = 20000;
  if (sc == "address_late") {                 // joined at 29.5 s of the attempt, address at 30.5 s
    const uint32_t t = firstAttempt(); g_apClients = device; joinAt(t + 29500); runMs(400000);
  } else if (sc == "never_address") {         // joined at 10 s, no address ever
    const uint32_t t = firstAttempt(); g_apClients = device; g_dhcp = false; joinAt(t + 10000); runMs(200000);
  } else if (sc == "nothing") {               // no sign of the network, two attempts long
    (void)firstAttempt(); g_apClients = device; runMs(400000);
  } else if (sc == "back_later") {            // the network is back 60 s after the end of the first attempt
    (void)firstAttempt(); g_apClients = device; runMs(90000); g_netUp = true; ev("net_back"); runMs(300000);
  } else if (sc == "early") {                 // back 100 s after our access point opened, before the first attempt
    untilApOpen(); g_apClients = device; runMs(100000); g_netUp = true; ev("net_back"); runMs(150000);
  } else if (sc == "early_no_address") {      // the same, but no address comes
    untilApOpen(); g_apClients = device; runMs(100000); g_dhcp = false; g_netUp = true; ev("net_back"); runMs(500000);
  } else return 3;
  printf("END|state=%d|ap=%d|begins=%d|cuts=%d\n", (int)wifiState, state.net.bAPFallback ? 1 : 0, g_begins, g_cuts);
  return 0;
}
"""

EV = 'static void ev(const char *what) { printf("EV|%u|%s\\n", (unsigned)(g_ms / 1000), what); }'
IDLE = 0


def stubs():
    s = dl.STATE_STUBS.replace("@TIMERS@", dl.TIMERS)
    a, b = s.index("static int      g_wifiStatus = WL_CONNECTED;"), s.index("static int g_gwReads = 0;")
    s = s[:a] + STATION + s[b:]
    for old, new in ((EV, EV.replace("g_ms / 1000", "g_ms")),
                     ("g_wifiStatus = WL_DISCONNECTED; g_connectAt = 0;", "g_joined = g_address = g_trying = false;"),
                     ("static void stopAPFallback() { state.net.bAPFallback = false; }",
                      'static void stopAPFallback() { if (state.net.bAPFallback) ev("ap_closed"); state.net.bAPFallback = false; }')):
        if s.count(old) != 1:
            raise AssertionError("test_wifi_deadlink.py changed: %d times %r" % (s.count(old), old))
        s = s.replace(old, new)
    return "#define TASK1450 1\n" + s


def build(folder, name, cut):
    cpp = Path(folder) / (name + ".cpp")
    cpp.write_text(stubs() + cut + MAIN, encoding="utf-8")
    return compile_cpp(cpp, Path(folder) / (name + ".exe"))


class Run:
    """One scene: events with their time in ms."""
    def __init__(self, exe, scene, device=0):
        self.out = subprocess.run([str(exe), scene, str(device)], capture_output=True, text=True, check=True, timeout=120).stdout
        self.ev, self.end = [], {}
        for line in self.out.splitlines():
            p = line.split("|")
            if p[0] == "EV":
                self.ev.append((int(p[1]), p[2]))
            elif p[0] == "END":
                self.end = {k: int(v) for k, v in (x.split("=") for x in p[1:])}
        if not self.end:
            raise AssertionError("the scene did not end: " + self.out[-800:])

    def at(self, name, after=0):
        return [t for t, e in self.ev if e == name and t >= after]


# ---- the checks. Each takes a compiled state machine and raises AssertionError, so that a wrong variant can run them too
def need(ok, text, r):
    if not ok:
        raise AssertionError(text + "\n" + "\n".join("%s %s" % x for x in r.ev[-30:]))


def check_address_late(exe):
    for device in (0, 1):
        r = Run(exe, "address_late", device)
        t = r.at("attempt")[0]
        need(r.at("joined", t) and 29000 <= r.at("joined", t)[0] - t <= 30000, "the scene did not join just before the end", r)
        need(not r.at("cut_joined", t), "A: the join was broken while its address was on the way", r)
        need(r.at("ap_closed", t) and r.at("ap_closed", t)[0] - t <= 32000, "A: not back when the address came", r)
        need(r.end["state"] == IDLE and r.end["ap"] == 0, "A: not in the connected state", r)


def check_never_address(exe):
    r = Run(exe, "never_address")
    t = r.at("attempt")[0]
    cut = r.at("cut_joined", t)
    need(len(cut) == 1, "a join without an address was broken %d times" % len(cut), r)
    need(59000 <= cut[0] - t <= 61500, "broken after %d ms, not after 60 s" % (cut[0] - t), r)
    need(r.end["ap"] == 1, "our access point went down", r)


def check_no_sign(exe):
    r = Run(exe, "nothing")
    t = r.at("attempt")[0]
    cut = r.at("cut", t)
    need(cut and 29000 <= cut[0] - t <= 31000, "an attempt without a join has to end at 30 s", r)
    begins = r.at("begin", t + 1)
    need(begins and 299000 <= begins[0] - cut[0] <= 301500, "the next attempt comes 5 minutes later", r)
    need(r.end["ap"] == 1 and not r.at("ap_closed"), "our access point went down", r)


def check_back_later(exe):
    r = Run(exe, "back_later")
    t, back = r.at("attempt")[0], r.at("net_back")[0]
    closed = r.at("ap_closed", back)
    need(closed and closed[0] - t <= 334500, "the next attempt did not bring the gateway back", r)
    need(r.end["state"] == IDLE and r.end["ap"] == 0, "not in the connected state", r)


def check_early(exe):
    for device in (0, 1):
        r = Run(exe, "early", device)
        address = r.at("address", r.at("net_back")[0])
        need(address, "the scene got no address", r)
        closed = r.at("ap_closed", address[0])
        need(closed and closed[0] - address[0] <= 200, "B: our access point stayed open with WiFi connected", r)
        need(r.end["state"] == IDLE and r.end["ap"] == 0, "B: not in the connected state", r)


def check_early_no_address(exe):
    r = Run(exe, "early_no_address")
    opened, joined = r.at("ap_open")[0], r.at("joined", r.at("net_back")[0])[0]
    cut = r.at("cut_joined", joined)
    need(len(cut) == 1, "a join the core made, without an address, was broken %d times" % len(cut), r)
    need(359000 <= cut[0] - opened <= 362000, "it ended %d ms after our access point opened, not at the end of the first attempt" % (cut[0] - opened), r)
    need(r.end["ap"] == 1, "our access point went down", r)


A = "if (wifiState == WIFI_AP_RETRY && WiFi.STA.connected()) {"
# name: (text in the source, its replacement, the check that has to refuse it, words of its reason)
VARIANTS = {
    "A removed": (A, "if (false) {", check_address_late, "A: the join was broken"),
    "A also without a join": (A, "if (wifiState == WIFI_AP_RETRY) {", check_no_sign, "has to end at 30 s"),
    "A without a limit": (A, "if (WiFi.STA.connected()) {", check_never_address, "was broken 0 times"),
    "A nobody looks in the extra 30 s": ("    case WIFI_AP_JOINED:\n", "", check_address_late, "A: not back when the address came"),
    "B removed": ("if (WiFi.status() == WL_CONNECTED) {   // TASK-3881", "if (false) {   // TASK-3881", check_early, "B: our access point stayed open"),
}


def source():
    return dl.NET_INO.read_text(encoding="utf-8").replace("\r\n", "\n")


class LateReturn(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cut = dl.cut_state_machine(source())
        cls.new = "WIFI_AP_JOINED" in cls.cut
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = build(cls.tmp.name, "real", cls.cut)
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    # --- red on the old code
    def test_a_an_address_just_after_the_30_s(self):
        check_address_late(self.exe)

    def test_b_back_before_the_first_attempt(self):
        check_early(self.exe)

    # --- the extra 30 s have an end
    def test_a_join_without_an_address_ends_after_60_s(self):
        if not self.new:
            self.skipTest("old code: broken after 30 s")
        check_never_address(self.exe)

    def test_a_join_of_the_core_without_an_address_ends_with_the_first_attempt(self):
        if not self.new:
            self.skipTest("old code: broken after 30 s")
        check_early_no_address(self.exe)

    # --- what stays as it was
    def test_an_attempt_without_a_join_ends_after_30_s_and_the_next_one_comes(self):
        check_no_sign(self.exe)

    def test_the_next_attempt_brings_the_gateway_back(self):
        check_back_later(self.exe)

    def test_wrong_variants_are_refused(self):
        if not self.new:
            self.skipTest("old code")
        for i, (name, (old, new, check, why)) in enumerate(VARIANTS.items()):
            with self.subTest(variant=name):
                self.assertEqual(self.cut.count(old), 1, "%s: the text is %d times in the source" % (name, self.cut.count(old)))
                exe = build(self.tmp.name, "v%d" % i, self.cut.replace(old, new))
                self.assertIsNotNone(exe, name + " does not compile")
                with self.assertRaises(AssertionError) as cm:
                    check(exe)
                self.assertIn(why, str(cm.exception).split("\n")[0], name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
