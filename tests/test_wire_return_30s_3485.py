#!/usr/bin/env python3
"""TASK-3485, ADR-363 points 3 and 4: back to the cable only after 30 s of stable link, and off it after three losses in 30 s.

Since beta.816 a unit without stored WiFi opens the setup portal when the cable is lost. One check with a good cable closed that
portal again, also under somebody who was typing the password; with a bad plug every round opened and closed it.

Runs the real loopEthernet(), switchToEthernet(), switchToWiFi(), the link event handlers and the WiFi side on the model of
test_wire_lost_opens_portal_3485.py. Added here: the link events. The driver looks at the link every 2 s (esp_eth_driver.h:194) and
posts an event when it changed, so a break between two looks is seen by nobody, here as on a unit.
NOT proven here: that the events of a real W5500 come in this order. No bench unit has the chip.
Run: python tests/test_wire_return_30s_3485.py    Old code: OTGW_ETH_INO=<Ethernet.ino of 1c031b214>
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_net_switch_model as M  # noqa: E402
import test_wire_lost_opens_portal_3485 as W  # noqa: E402

if os.environ.get("OTGW_ETH_INO"):
    M.ETH = Path(os.environ["OTGW_ETH_INO"]).read_text(encoding="utf-8").replace("\r\n", "\n")

EVENTS = """
static void ethLinkEvents() {   // the 2 s look of the driver; the model of the cable starts without a link
  static bool seen = false; static uint32_t at = 0;
  if (g_ms < at) return;
  at = g_ms + 2000;
  if (g_ethLink == seen) return;
  seen = g_ethLink;
  arduino_event_t ev = { seen ? ARDUINO_EVENT_ETH_CONNECTED : ARDUINO_EVENT_ETH_DISCONNECTED };
  @UP@if (!seen) ethOnDisconnected(&ev);
}
"""


def program(mutate=None):
    eth = M.ETH
    if mutate:
        assert eth.count(mutate[0]) == 1, "mutation anchor moved: %r" % mutate[0]
        M.ETH = eth.replace(*mutate)
    try:
        p = W.with_port_80()
        new = "static void ethOnConnected(" in M.ETH
        handlers = "" if "static void ethOnDisconnected(" in p else M.func(M.ETH, "static void ethOnDisconnected(arduino_event_t *ev) {")
        if new and "static void ethOnConnected(" not in p:
            handlers += M.func(M.ETH, "static void ethOnConnected(arduino_event_t *ev) {")
    finally:
        M.ETH = eth
    if "arduino_event_t;" not in p:
        p = W.one(p, "// ---- the cable side ----\n", "// ---- the cable side ----\nenum { ARDUINO_EVENT_ETH_CONNECTED = 1, ARDUINO_EVENT_ETH_DISCONNECTED = 2 };\n"
                                                    "typedef struct { int event_id; } arduino_event_t;\n")
    p = W.one(p, "static void dumpRtc(const char *) {}\n", "static void dumpRtc(const char *) {}\n" + handlers
              + EVENTS.replace("@UP@", "if (seen) ethOnConnected(&ev); else " if new else ""))
    # the step "addr": ms until a cable has its address; 0 is a fixed address, which is there together with the link
    p = W.one(p, "g_ms >= g_upAt + 2000", "g_ms >= g_upAt + g_addrMs")
    p = W.one(p, "static uint32_t g_upAt = 0,", "static uint32_t g_addrMs = 2000, g_upAt = 0,")
    p = W.one(p, '    if (!strcmp(k, "stored")) g_saved = n;\n', '    if (!strcmp(k, "stored")) g_saved = n;\n    else if (!strcmp(k, "addr")) g_addrMs = n;\n')
    return W.one(p, "  loopWifi(); loopEthernet();\n", "  ethLinkEvents(); loopWifi(); loopEthernet();\n")


# The block with the clock alone, for times to the millisecond. Steps: t (set the clock), loss, link, down (a check that sees no
# link), clear, show.
CLOCK = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
enum { ARDUINO_EVENT_ETH_CONNECTED = 1, ARDUINO_EVENT_ETH_DISCONNECTED = 2 };
typedef struct { int event_id; } arduino_event_t;
static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
@BLOCK@
int main(int argc, char **argv) {
  arduino_event_t up = { ARDUINO_EVENT_ETH_CONNECTED };
  for (int i = 1; i < argc; i++) {
    if (!strncmp(argv[i], "t=", 2)) g_ms = (uint32_t)strtoul(argv[i] + 2, nullptr, 10);
    else if (!strcmp(argv[i], "loss")) ethNoteLoss();
    else if (!strcmp(argv[i], "link")) ethOnConnected(&up);
    else if (!strcmp(argv[i], "down")) ethLinkSeenDown();
    else if (!strcmp(argv[i], "clear")) ethLossesClear();
    else if (!strcmp(argv[i], "show")) printf("%d%d ", ethLinkIsStable(), ethLinkIsUnstable());
    else return 2;
  }
  return 0;
}
"""


class Clock(unittest.TestCase):
    """show prints two digits: steady (may go back to the cable), unstable (must leave it)."""
    MUTATE = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        if "// [eth-link-watch:start]" not in M.ETH:
            raise AssertionError("this Ethernet.ino has no count of losses and no 30 s")
        block = M.ETH[M.ETH.index("// [eth-link-watch:start]"):M.ETH.index("// [eth-link-watch:end]")]
        if cls.MUTATE:
            block = W.one(block, *cls.MUTATE)
        cpp = Path(cls.tmp.name) / "clock.cpp"
        cpp.write_text(CLOCK.replace("@BLOCK@", block), encoding="utf-8")
        cls.exe = W.compile_cpp(cpp, Path(cls.tmp.name) / "clock.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def shows(self, steps, want):
        r = subprocess.run([str(type(self).exe), *steps.split()], capture_output=True, text=True, timeout=20)
        self.assertEqual((r.returncode, r.stdout.split()), (0, want.split()), steps)

    def test_back_after_30_s_and_not_a_millisecond_earlier(self):
        self.shows("show t=1000 loss show t=5000 link show t=34999 show t=35000 show", "10 00 00 00 10")

    def test_a_check_without_a_link_starts_the_30_s_again(self):
        self.shows("t=1000 loss t=60000 down t=61000 show t=89999 show t=90000 show", "00 00 10")

    def test_the_third_loss_counts_until_30_s_after_the_first(self):
        self.shows("t=1000 loss t=9000 loss show t=31000 loss show", "00 01")
        self.shows("t=1000 loss t=9000 loss t=31001 loss show", "00")

    def test_the_window_is_fixed_and_not_sliding(self):
        """Losses at 0, 20, 31 and 40 s: the count starts again at 31, although the last three fall in 20 s. AC1 case d asks for it."""
        self.shows("t=1000 loss t=21000 loss t=32000 loss t=41000 loss show t=42000 loss show", "00 01")

    def test_the_clear_ends_the_count_and_the_next_loss_is_the_first(self):
        self.shows("t=1000 loss t=2000 loss t=3000 loss show clear show t=4000 loss t=5000 loss show t=6000 loss show", "01 00 00 01")

    def test_across_the_end_of_the_uptime_counter(self):
        self.shows("t=4294957296 loss t=4294962296 link t=19999 show t=25000 show", "00 10")


class WireReturn(W.WireLost):
    """The cases of the parent run again, now with the link events."""
    MUTATE = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cpp = Path(cls.tmp.name) / "wire.cpp"
        cpp.write_text(program(cls.MUTATE), encoding="utf-8")
        cls.exe = W.compile_cpp(cpp, Path(cls.tmp.name) / "wire.exe")
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    def go(self, steps):   # as the parent, with the program of this class
        saved, W.WireLost.exe = W.WireLost.exe, type(self).exe
        try:
            return super().go(steps)
        finally:
            W.WireLost.exe = saved

    def nets(self, rows, kind):
        return [float(r[1]) for r in rows if r[0] == "NET" and r[2] == kind]

    def portals(self, rows, after=0.0):
        return [float(r[1]) for r in rows if r[0] == "PORTAL" and r[2] == "open" and float(r[1]) >= after]

    def cable(self, rows, what):
        return [float(r[1]) for r in rows if r[0] == "CABLE" and r[2] == what]


class Return(WireReturn):
    def test_a_cable_that_is_back_for_one_check_leaves_the_open_portal_alone(self):
        rows = self.go(W.ON_CABLE + " cable=0 run=20 show=open cable=1 run=8 show=typing cable=0 run=30 show=after")
        for tag in ("open", "typing", "after"):
            self.assertPortalWithPage(rows, tag)
        self.assertEqual(len(self.portals(rows, self.cable(rows, "out")[-2])), 1, "the portal was opened again: " + self.out)

    def test_many_short_returns_never_close_the_portal(self):
        rows = self.go(W.ON_CABLE + " cable=0 run=20" + " cable=1 run=12 cable=0 run=8" * 30 + " show=end")
        self.assertPortalWithPage(rows, "end")
        first_out = [t for t in self.cable(rows, "out")][-31]
        self.assertEqual((len(self.nets(rows, "wifi")), len(self.portals(rows, first_out))), (1, 1), self.out)

    def test_back_on_the_cable_30_to_40_seconds_after_it_is_in(self):
        rows = self.go(W.ON_CABLE + " cable=0 run=60 cable=1 run=60 show=back")
        self.assertEqual(self.shown(rows, "back")["net"], "cable", self.out)
        waited = self.nets(rows, "cable")[-1] - self.cable(rows, "in")[-1]
        self.assertTrue(30 <= waited <= 40, "%.1f s: %s" % (waited, self.out))

    def test_a_break_between_two_checks_starts_the_30_seconds_again(self):
        rows = self.go(W.ON_CABLE + " cable=0 run=60 cable=1 run=20 cable=0 run=3 cable=1 run=25 show=early run=20 show=back")
        self.assertEqual((self.shown(rows, "early")["net"], self.shown(rows, "back")["net"]), ("wifi", "cable"), self.out)

    def test_the_first_cable_after_a_start_does_not_wait(self):
        rows = self.go("stored=0 boot=1 run=100 cable=1 run=12 show=end")
        self.assertEqual(self.shown(rows, "end")["net"], "cable", self.out)

    def test_a_cable_that_is_in_at_the_start_does_not_wait(self):
        rows = self.go("stored=0 cable=1 boot=1 run=12 show=end")
        self.assertEqual(self.shown(rows, "end")["net"], "cable", self.out)

    def test_a_fixed_address_waits_too_when_the_check_comes_before_the_event(self):
        """The library shows the link before its event arrives. Ten lengths of the break, so that a check falls in between."""
        for gap in range(60, 70):
            rows = self.go("addr=0 " + W.ON_CABLE + " cable=0 run=%d cable=1 run=60 show=back" % gap)
            self.assertEqual(self.shown(rows, "back")["net"], "cable", self.out)
            waited = self.nets(rows, "cable")[-1] - self.cable(rows, "in")[-1]
            self.assertGreaterEqual(waited, 30, "%d s: %s" % (gap, self.out))

    def test_a_cable_pulled_right_after_the_return_is_left_at_once(self):
        rows = self.go(W.ON_CABLE + " cable=0 run=20 cable=1 run=45 show=back cable=0 run=12 show=out")
        self.assertEqual(self.shown(rows, "back")["net"], "cable", self.out)
        self.assertPortalWithPage(rows, "out")


class Unstable(WireReturn):
    def test_three_losses_in_30_seconds_leave_the_cable(self):
        for stored in (0, 1):
            rows = self.go("stored=%d router=1 boot=1 run=3 cable=1 run=60" % stored + " cable=0 run=3 cable=1 run=5" * 3 + " run=5 show=end")
            self.assertEqual(self.shown(rows, "end")["net"], "wifi", self.out)

    def test_two_losses_or_three_in_a_longer_time_stay_on_the_cable(self):
        for steps in (" cable=0 run=3 cable=1 run=5" * 2, " cable=0 run=3 cable=1 run=17" * 6):
            rows = self.go(W.ON_CABLE + steps + " run=10 show=end")
            self.assertEqual((self.shown(rows, "end")["net"], len(self.nets(rows, "wifi"))), ("cable", 0), self.out)

    def test_back_on_a_good_cable_the_old_losses_no_longer_count(self):
        rows = self.go(W.ON_CABLE + " cable=0 run=3 cable=1 run=5" * 3 + " run=120 show=end")
        self.assertEqual((self.shown(rows, "end")["net"], len(self.nets(rows, "wifi"))), ("cable", 1), self.out)

    def test_an_unstable_cable_costs_at_most_one_round_in_30_seconds(self):
        rows = self.go(W.ON_CABLE + (" cable=0 run=3 cable=1 run=5" * 3 + " run=40") * 10 + " show=end")
        back = self.nets(rows, "cable")[1:]
        self.assertGreater(len(back), 3, self.out)
        self.assertTrue(all(b - a >= 30 for a, b in zip(back, back[1:])), self.out)


class Mutants(unittest.TestCase):
    def broken(self, mutate, case):
        cls = type("M", (case[0],), {"MUTATE": mutate})
        r = unittest.TestResult()
        unittest.TestSuite([cls(case[1])]).run(r)
        self.assertEqual((len(r.failures), len(r.errors)), (1, 0), "the wrong variant was not caught: %s %s" % (r.failures, r.errors))

    def test_no_wait_before_the_return(self):
        self.broken(("ethLinkIsStable() && Ethernet.hasIP()", "Ethernet.hasIP()"), (Return, "test_a_cable_that_is_back_for_one_check_leaves_the_open_portal_alone"))

    def test_one_millisecond_too_late(self):
        self.broken((">= ETH_STEADY_MS;", "> ETH_STEADY_MS;"), (Clock, "test_back_after_30_s_and_not_a_millisecond_earlier"))

    def test_the_poll_does_not_move_the_time_along(self):
        self.broken(("    ethLinkSeenDown();   // TASK-3485\n", ""), (Return, "test_a_fixed_address_waits_too_when_the_check_comes_before_the_event"))

    def test_the_losses_stay_after_the_switch_to_the_cable(self):
        self.broken(("  ethLossesClear();                       // TASK-3485: only losses on the wire in use count\n", ""),
                    (Unstable, "test_back_on_a_good_cable_the_old_losses_no_longer_count"))

    def test_losses_are_not_counted(self):
        self.broken(("if (ethLosses < ETH_UNSTABLE_LOSSES) ethLosses = ethLosses + 1;", ""), (Unstable, "test_three_losses_in_30_seconds_leave_the_cable"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
