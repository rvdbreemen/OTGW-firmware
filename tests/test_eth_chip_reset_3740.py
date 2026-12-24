#!/usr/bin/env python3
"""TASK-3740 (ADR-372): the W5500 is reset and set up again in place, before WiFi or a gateway restart.

The program of test_eth_dead_recovery_3628.py: the REAL Ethernet.ino, networkStuff.ino and EthChipReset.h run against a
model of the chip, the ESP-IDF driver, its event queue and the interface that lwIP holds. A second START without a handled
STOP ends the model with "netif already added", the panic of the bench. A scenario is a script ("boot=0,run=300,fault=1").

Red on the code before this task: no reset is ever given, so the first step after a loss is WiFi or a restart.

Class Rules compiles EthChipReset.h alone, for the rules that a scenario cannot show on its own (sample gap, limits, the
steps of the state machine, what follows a failure). Every rule has a mutant that must turn a check red.

Not covered: the real chip, SPI bus, driver task and lwIP. Bench without a cable: a stop that fails, and the time one
loop pass takes. With a cable (tester): 20 resets in a row, a healthy wire for 60 minutes, DHCP, .local, a router reboot.

Run: python tests/test_eth_chip_reset_3740.py
"""
import itertools
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eth_dead_recovery_3628 as er  # noqa: E402

LOST, ZEROS, ONES, RX_STUCK, TX_STUCK = 1, 2, 3, 4, 5
REGISTERS, SILENT, VERDICT = 1, 2, 3                       # last trigger in device/info
STEP_WIFI, STEP_RESTART, STEP_CHIP = 1, 2, 3
MIN = 60
ALIVE = "boot=0,run=300,"


class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.exe = er.build(er.ETH, er.NET, cls.tmp.name, "r")

    def go(self, script, bad=(), **kw):
        r = er.run(self.exe, script, **kw)
        self.assertEqual((r["SUM"]["viol"], r["SUM"]["unbound"], r["SUM"]["forced"]), (0, 0, 0), r["OUT"][-2500:])
        self.assertIsNone(r["PANIC"], r["OUT"][-2500:])
        self.assertEqual([w for _, w in r["BAD"] if w not in bad], [], r["OUT"][-2500:])
        return r

    def t(self, r, step, nth=0):
        """Seconds on the model clock at which a script step ran."""
        return [t for t, e in r["EV"] if e == step][nth]

    def pulses(self, r):
        """Times of the reset pulses after the one of the boot."""
        return [t for t, w in r["DRV"] if w == "pulse"][1:]

    def recovered(self, r, script_step, within, trigger):
        p = self.pulses(r)
        self.assertGreaterEqual(len(p), 1, "no chip reset\n" + r["OUT"][-2500:])
        self.assertLessEqual(p[0] - self.t(r, script_step), within, r["OUT"][-2500:])
        self.assertEqual((r["SWITCH"], r["RESTART"]), ([], None), r["OUT"][-2500:])
        self.assertEqual({k: r["CHIP"][k] for k in ("resets", "ok", "last", "busy")},
                         dict(resets=1, ok=1, last=trigger, busy=0), r["OUT"][-2500:])
        self.assertEqual((r["STATE"]["wired"], r["STATE"]["online"]), (1, 1), r["OUT"][-2500:])


BACK_SILENT = ALIVE + "stays=1,fault=%d,run=470,cable=0,run=300,fault=0,stays=0,traffic=0,cable=1,run=900" % TX_STUCK
BAD_CHIP = ALIVE + "stays=1,fault=%d,run=300" % ONES


class LostSetup(Base):
    """AC1, AC2: the chip fell back to its reset values."""

    def test_found_within_15_s_and_repaired_without_a_restart(self):
        for static in (0, 1):
            for stored in (0, 1):
                for offset in range(0, 6):
                    with self.subTest(static=static, stored=stored, offset=offset):
                        r = self.go("boot=0,run=%d,fault=%d,run=120" % (300 + offset, LOST), static=static, stored=stored, up=stored)
                        self.recovered(r, "fault=%d" % LOST, 16, REGISTERS)

    def test_also_when_the_gateway_never_answered_ping(self):
        r = self.go("gwpings=0,boot=0,run=300,fault=%d,run=120" % LOST)
        self.recovered(r, "fault=%d" % LOST, 16, REGISTERS)

    def test_the_driver_steps_run_in_order(self):
        r = self.go(ALIVE + "fault=%d,run=120" % LOST)
        self.assertEqual([w for _, w in r["DRV"]][1:], ["stop", "pulse", "init", "start"])

    def test_the_record_is_written_before_the_reset(self):
        r = self.go(ALIVE + "fault=%d,run=120" % LOST)
        self.assertEqual((r["STATE"]["step"], r["STATE"]["verdicts"]), (STEP_CHIP, 1))
        self.assertGreaterEqual(r["CHIP"]["writes"], 1)

    def test_the_order_of_the_first_reset(self):
        """The record, then the chip as it was, then the first driver step."""
        out = self.go(ALIVE + "fault=%d,run=120" % LOST)["OUT"]
        at = [out.find(s) for s in ("chip reset 1 of this boot stored", "Eth: chip state=2", "resetting the network chip", "|stop\n")]
        self.assertEqual((min(at) > 0, at), (True, sorted(at)), out[-2500:])

    def test_a_chip_that_answers_nothing(self):
        for fault in (ZEROS, ONES):
            with self.subTest(fault):
                r = self.go(ALIVE + "fault=%d,run=120" % fault)
                self.recovered(r, "fault=%d" % fault, 16, REGISTERS)

    def test_mqtt_is_started_again(self):
        before = self.go(ALIVE + "run=120")["CHIP"]["mqtt"]
        self.assertEqual(self.go(ALIVE + "fault=%d,run=120" % LOST)["CHIP"]["mqtt"], before + 1)

    def test_twenty_losses_in_a_row_are_all_repaired(self):
        r = self.go(ALIVE + ",".join(["fault=%d,run=100" % LOST] * 20))
        self.assertIsNotNone(r["CHIP"], "the unit restarted\n" + r["OUT"][-2500:])
        self.assertEqual((r["CHIP"]["resets"], r["CHIP"]["ok"], r["SWITCH"], r["RESTART"]), (20, 20, [], None))
        self.assertLessEqual(r["CHIP"]["writes"], 2, "one record and one chip state for all early resets of a boot")


class HealthyWire(Base):
    """AC1: no reset on a wire that works."""

    def test_no_reset_in_an_hour(self):
        for name, first in (("busy", ""), ("quiet network", "quiet=1,"), ("a gateway that never answers", "gwpings=0,"),
                            ("quiet, and no answer ever", "quiet=1,gwpings=0,")):
            for static in (0, 1):
                with self.subTest(name, static=static):
                    r = self.go(first + "boot=0,run=3900", static=static)
                    self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None))

    def test_a_gateway_that_stops_answering_ping_while_frames_come_in(self):
        # AC9, the second half: no early reset; the 8 minutes of ADR-364 decide, and other traffic holds them
        r = self.go(ALIVE + "rest=1,gwpings=0,run=2400")
        self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None))

    def test_a_pulled_cable_goes_to_wifi_at_once(self):
        for stored in (0, 1):
            r = self.go(ALIVE + "cable=0,run=600", stored=stored, up=stored)
            self.assertEqual((self.pulses(r), r["RESTART"], len(r["SWITCH"])), ([], None, 1))
            self.assertLessEqual(r["SWITCH"][0]["t"] - self.t(r, "cable=0"), 13)

    def test_a_short_link_loss_changes_nothing(self):
        r = self.go(ALIVE + "cable=0,run=3,cable=1,run=600")
        self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None))


class SilentWire(Base):
    """AC9: good registers, link up, and nothing comes in."""

    def test_reset_within_60_s_and_the_wire_works_again(self):
        for offset in range(0, 60, 7):
            with self.subTest(offset):
                r = self.go("boot=0,run=%d,fault=%d,run=200" % (300 + offset, RX_STUCK))
                self.recovered(r, "fault=%d" % RX_STUCK, 60, SILENT)

    def test_not_before_the_gateway_has_answered_once(self):
        r = self.go("gwpings=0,boot=0,run=300,fault=%d,run=1200" % RX_STUCK)
        self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None))

    def test_not_on_a_low_heap(self):
        r = self.go(ALIVE + "heap=1,fault=%d,run=240" % RX_STUCK)
        self.assertEqual(self.pulses(r), [])

    def test_at_most_four_in_an_hour(self):
        r = self.go(ALIVE + ",".join(["fault=%d,run=200" % RX_STUCK] * 6) + ",run=300")
        first_hour = [p for p in self.pulses(r) if p < self.t(r, "fault=%d" % RX_STUCK) + 3600]
        self.assertEqual(len(first_hour), 5, "four silent ones and one after 8 minutes\n" + r["OUT"][-2500:])

    def test_the_network_is_gone_and_the_chip_is_fine(self):
        """One silent reset that does not help; then the 8 minutes, counted from the loss, and the step of ADR-364."""
        for stored, step in ((1, STEP_WIFI), (0, STEP_RESTART)):
            r = self.go(ALIVE + "traffic=0,run=900", stored=stored, up=stored)
            lost = self.t(r, "traffic=0")
            self.assertEqual(len(self.pulses(r)), 1)
            self.assertEqual(r["STATE"]["step"], step)
            end = r["SWITCH"][0]["t"] if stored else r["RESTART"][0]
            self.assertGreaterEqual(end - lost, 7 * MIN)
            self.assertLessEqual(end - lost, 9 * MIN + 30)

    def test_a_router_that_reboots_costs_no_switch(self):
        r = self.go(ALIVE + "traffic=0,run=240,traffic=1,run=300", stored=1, up=1)
        self.assertEqual((r["SWITCH"], r["RESTART"]), ([], None))
        self.assertEqual((r["STATE"]["wired"], r["STATE"]["online"], r["CHIP"]["busy"]), (1, 1, 0))


class DeadVerdict(Base):
    """AC2: frames come in, nothing goes out: only the 8 minute check sees it."""

    def test_the_chip_reset_is_the_first_step(self):
        for stored in (0, 1):
            r = self.go(ALIVE + "fault=%d,run=900" % TX_STUCK, stored=stored, up=stored)
            self.recovered(r, "fault=%d" % TX_STUCK, 9 * MIN + 30, VERDICT)
            self.assertGreaterEqual(self.pulses(r)[0] - self.t(r, "fault=%d" % TX_STUCK), 7 * MIN)

    def test_the_step_of_adr_364_when_the_reset_does_not_help(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=900" % TX_STUCK, stored=1, up=1)
        self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["STATE"]["held"], r["STATE"]["step"]), (1, 1, 1, STEP_WIFI))
        r = self.go(ALIVE + "stays=1,fault=%d,run=900" % TX_STUCK)
        self.assertEqual((len(self.pulses(r)), r["RESTART"][1], r["STATE"]["step"]), (1, er.REASON, STEP_RESTART))


class FailedReset(Base):
    """Section 3 of ADR-372, row by row, and a driver that fails on the way."""

    def test_the_chip_stays_dead_with_a_stored_wifi(self):
        for armed in (0, 1):
            r = self.go("gwpings=%d," % armed + ALIVE + "stays=1,fault=%d,run=900" % ONES, stored=1, up=1)
            self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["STATE"]["held"]), (1, 1, None, 1), r["OUT"][-2500:])
            self.assertLessEqual(r["SWITCH"][0]["t"] - self.t(r, "fault=%d" % ONES), 20)

    def test_the_chip_stays_dead_without_wifi(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=900" % ONES)
        self.assertEqual((len(self.pulses(r)), r["SWITCH"], r["RESTART"][1]), (1, [], er.REASON), r["OUT"][-2500:])
        self.assertEqual((r["STATE"]["count"], r["STATE"]["step"]), (1, STEP_RESTART))

    def test_no_way_out_left_so_a_new_try_every_15_minutes(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=2100,stays=0,fault=0,run=1200" % ONES, soft=1, count=3)
        p = self.pulses(r)
        self.assertEqual((len(p), r["SWITCH"], r["RESTART"], r["SUM"]["ap"], r["STATE"]["portal"]), (4, [], None, 0, 0), r["OUT"][-2500:])
        self.assertTrue(all(900 <= b - a <= 905 for a, b in zip(p, p[1:])), p)
        self.assertEqual((r["CHIP"]["resets"], r["CHIP"]["ok"], r["CHIP"]["busy"], r["STATE"]["online"]), (4, 1, 0, 1))
        self.assertLessEqual(r["CHIP"]["writes"], 2, "a retry writes nothing to flash")

    def test_the_registers_are_bad_again_when_the_time_is_up(self):
        r = self.go(ALIVE + "traffic=0,run=65,fault=%d,run=120" % LOST, stored=1, up=1)
        self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["STATE"]["held"]), (1, 1, 1), r["OUT"][-2500:])

    def test_the_cable_goes_during_the_reset(self):
        """A good chip and a link that is down now: the fall back of a pulled cable, the wire is not held."""
        for stored in (0, 1):
            r = self.go(ALIVE + "traffic=0,run=65,cable=0,run=300", stored=stored, up=stored)
            self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["STATE"]["held"]), (1, 1, None, 0), r["OUT"][-2500:])

    def test_the_cable_goes_during_the_reset_of_the_8_minute_check(self):
        """Must Not of ADR-372: no restart for a lost link while the registers are good."""
        for stored in (0, 1):
            r = self.go(ALIVE + "stays=1,fault=%d,run=470,cable=0,run=300" % TX_STUCK, stored=stored, up=stored)
            self.assertEqual(r["CHIP"] and r["CHIP"]["last"], VERDICT, r["OUT"][-2500:])
            self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["STATE"]["held"]), (1, 1, None, 0), r["OUT"][-2500:])

    def test_the_wire_that_comes_back_silent_is_judged_again(self):
        """ADR-364 point 5.2 on a fixed address: the gateway is kept before the reset, also when no dead step follows."""
        r = self.go(BACK_SILENT, stored=1, up=1, static=1)
        self.assertEqual((len(r["SWITCH"]), r["RESTART"]), (2, None), r["OUT"][-2500:])
        # The driver is stopped here: the wire comes back only after a restart, and then the kept gateway counts.
        r = self.go(BAD_CHIP, stored=1, up=1, static=1)
        self.assertEqual((len(r["SWITCH"]), r["STATE"]["held"], r["STATE"]["gw"]), (1, 1, er.GW), r["OUT"][-2500:])

    def test_a_new_try_waits_for_the_driver_task(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=600,driver=0,run=900,driver=1,run=60" % ONES, soft=1, count=3)
        p = self.pulses(r)
        self.assertEqual((len(p), r["BAD"]), (2, []), r["OUT"][-2500:])
        self.assertGreaterEqual(p[1], self.t(r, "driver=1"))

    def test_link_down_and_a_dead_chip(self):
        z = ALIVE + "stays=1,fault=%d,run=600" % ZEROS
        r = self.go(z, stored=1, up=1)
        self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["STATE"]["held"]), (1, 1, None, 0), r["OUT"][-2500:])
        r = self.go(z)
        self.assertEqual((len(self.pulses(r)), r["SWITCH"], r["RESTART"][1]), (1, [], er.REASON), r["OUT"][-2500:])
        r = self.go(z, soft=1, count=3)
        self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["SUM"]["ap"]), (1, 1, None, 1), r["OUT"][-2500:])

    def test_the_cable_is_out_and_the_chip_lost_its_setup_after_the_first_check(self):
        """One bad sample is enough when WiFi would take over now; the chip is good after the reset and the cable is out."""
        for stored in (0, 1):
            r = self.go(ALIVE + "cable=0,run=8,fault=%d,run=200" % LOST, stored=stored, up=stored)
            self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["STATE"]["held"]), (1, 1, None, 0), r["OUT"][-2500:])

    def test_a_driver_that_stops_half_way(self):
        for static in (0, 1):
            for step in ("stopfails=1", "evhold=3", "evhold=9", "stopfails=1,evhold=3"):
                with self.subTest(step, static=static):
                    r = self.go(ALIVE + step + ",fault=%d,run=120" % LOST, static=static, stored=1, up=1)
                    self.recovered(r, "fault=%d" % LOST, 22, REGISTERS)

    def test_the_stop_event_never_comes(self):
        for step in ("evcap=0", "evhold=60", "stopfails=1,evcap=0"):
            with self.subTest(step):
                r = self.go(ALIVE + step + ",fault=%d,run=120" % LOST, stored=1, up=1)
                self.assertNotIn("start", [w for _, w in r["DRV"]])
                self.assertEqual((len(r["SWITCH"]), r["RESTART"]), (1, None), r["OUT"][-2500:])

    def test_a_start_that_fails_is_cleaned_up(self):
        r = self.go(ALIVE + "startfails=1,fault=%d,run=120" % LOST, stored=1, up=1)
        self.assertEqual([w for _, w in r["DRV"]][1:], ["stop", "pulse", "init", "start", "stop"])
        self.assertEqual((len(r["SWITCH"]), r["STATE"]["held"]), (1, 1))


class LimitsAndGates(Base):
    def test_three_failed_resets_and_free_again_after_an_hour(self):
        r = self.go(ALIVE + ",".join(["traffic=0,run=150,traffic=1,run=120"] * 4))
        self.assertEqual((len(self.pulses(r)), r["CHIP"]["ok"], r["SWITCH"], r["RESTART"]), (3, 0, [], None), r["OUT"][-2500:])
        r = self.go(ALIVE + ",".join(["traffic=0,run=150,traffic=1,run=120"] * 4) + ",run=3700,traffic=0,run=150")
        self.assertEqual(len(self.pulses(r)), 4)

    def test_nothing_while_the_driver_task_or_the_network_thread_is_in_trouble(self):
        for step in ("driver=0,run=10", "driverus=900000,run=10", "lwipstuck=1"):
            with self.subTest(step):
                r = self.go(ALIVE + step + ",fault=%d,run=60" % LOST, stored=1, up=1)
                self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None))

    def test_a_verdict_that_may_not_reset_takes_the_old_step(self):
        r = self.go(ALIVE + "lwipstuck=1,traffic=0,run=900", stored=1, up=1)
        self.assertEqual((self.pulses(r), len(r["SWITCH"]), r["STATE"]["held"]), ([], 1, 1), r["OUT"][-2500:])

    def test_a_dead_chip_that_may_not_be_reset_falls_back_as_before(self):
        r = self.go(ALIVE + "driver=0,run=10,fault=%d,run=60" % ZEROS, stored=1, up=1)
        self.assertEqual((self.pulses(r), len(r["SWITCH"]), r["RESTART"], r["STATE"]["held"]), ([], 1, None, 0), r["OUT"][-2500:])

    def test_a_chip_that_stays_bad_is_not_logged_every_5_seconds(self):
        r = self.go(ALIVE + ",".join(["traffic=0,run=150,traffic=1,run=120"] * 3) + ",gwpings=1,fault=%d,run=300" % LOST)
        self.assertEqual(len(self.pulses(r)), 3, r["OUT"][-2500:])
        self.assertLessEqual(r["OUT"].count("network chip registers differ"), 3)

    def test_an_extra_probe_that_was_open_does_not_eat_the_first_wifi_probe(self):
        """The cable goes while an extra probe runs; then WiFi goes silent. Same time to the WiFi verdict as without it."""
        t = []
        for quiet in ("quiet=0,run=24", "gwpings=0,quiet=1,run=24"):
            r = self.go(ALIVE + quiet + ",link=0,run=900", stored=1, up=1)
            self.assertEqual((self.pulses(r), len(r["SWITCH"])), ([], 1), r["OUT"][-2500:])

    def test_no_address_counts_as_no_answer(self):
        """DHCP and a network that is gone: after the reset there is no lease, and the 8 minutes still run."""
        r = self.go(ALIVE + "traffic=0,run=900", stored=1, up=1, static=0)
        self.assertEqual(len(r["SWITCH"]), 1, r["OUT"][-2500:])

    def test_the_restart_count_of_a_gateway_that_never_answers(self):
        for seconds, count in ((3000, 2), (3900, 0)):
            r = self.go("gwpings=0,boot=0,run=%d" % seconds, soft=1, count=2)
            self.assertEqual(r["STATE"]["count"], count, "seconds: %d" % seconds)

    def test_the_restart_count_stays_while_a_kept_check_hears_no_answer(self):
        """The check was armed before the restart, the gateway stays silent and other traffic flows: no working wire."""
        r = self.go("gwpings=0,boot=0,run=4500", static=1, soft=1, count=2, gw=er.GW)
        self.assertEqual((r["STATE"]["count"], r["RESTART"], self.pulses(r)), (2, None, []), r["OUT"][-2500:])


RULES = r"""
#include <cstdio>
#include <string>
@HEADER@
static const uint8_t MAC[6] = {2, 1, 2, 3, 4, 5};
static uint8_t g_common[64], g_sock[64]; static bool g_err = false;
static bool rd(uint32_t o, uint32_t c, void *d, uint32_t n) { memcpy(d, (c ? g_sock : g_common) + o, n); return g_err; }
static void good() {
  memset(g_common, 0, 64); memset(g_sock, 0, 64); g_err = false;
  g_common[0x39] = 4; g_common[0x2E] = 0xF8; memcpy(g_common + 9, MAC, 6); g_common[0x18] = 1;
  g_sock[0] = 0xB4; g_sock[0x1E] = 16; g_sock[3] = 0x42;
}
static uint8_t bad(bool link) { return ethChipSample(rd, MAC, link).bad; }
static EthChipSample smp(uint8_t b, bool link) { EthChipSample s = {}; s.bad = b; s.linkUp = link; return s; }
static void check(const char *name, bool ok) { printf("%s|%d\n", name, ok ? 1 : 0); }

struct Fake {
  bool stopOk = true, downOk = true, postOk = true, handledOk = true, setUpOk = true, startOk = true, up = true, regs = true;
  int lateMarker = 0, inTick = 0, most = 0; uint32_t now = 0, handledAt = 0, setUpAt = 0; std::string log;
  void call(const char *s) { log += s; log += ' '; if (++inTick > most) most = inTick; }
  bool stop() { call("stop"); return stopOk; }
  bool postDown() { log += "down "; return downOk; }
  bool postStop() { log += "poststop "; return postOk; }
  bool postMarker(uint32_t) { log += "marker "; return true; }
  bool markerHandled(uint32_t nr) { if (!handledOk || (lateMarker && nr != (uint32_t)lateMarker)) return false; handledAt = now; return true; }
  bool setUp() { call("setup"); setUpAt = now; return setUpOk; }
  bool start() { call("start"); return startOk; }
  bool ready() { return up; }
  bool registersGood() { return regs; }
};
// Ticks of 100 ms (or step) until the reset ends or the time is up. took: ms it needed.
static uint8_t ride(EthResetMachine &m, Fake &f, uint32_t from, uint32_t ms, uint32_t *took = nullptr, uint32_t step = 100) {
  for (uint32_t t = 0; t <= ms; t += step) {
    f.now = from + t; f.inTick = 0;
    const uint8_t r = ethResetTick(m, f, f.now);
    if (took) *took = t;
    if (r != ETH_RESET_GOES_ON) return r;
  }
  return ETH_RESET_GOES_ON;
}
static EthResetMachine fresh(uint32_t now, bool armed = false) {
  EthResetMachine m; memset(&m, 0, sizeof(m)); ethResetStart(m, ETH_RESET_BY_REGISTERS, 0, true, armed, now); return m;
}

int main() {
  // the register sample
  good(); check("a good chip", bad(true) == 0 && bad(false) == 0);
  good(); g_common[0x39] = 5; check("VERSIONR", bad(true) == ETH_CHIP_BAD_VERSIONR);
  good(); g_common[0x2E] = 0xB8; check("PHYCFGR", bad(true) == ETH_CHIP_BAD_PHYCFGR);
  good(); g_common[0x0E]++; check("MAC", bad(true) == ETH_CHIP_BAD_MAC);
  good(); g_sock[0] = 0xB0; check("Sn_MR", bad(true) == ETH_CHIP_BAD_SN_MR);
  good(); g_sock[0x1E] = 2; check("Sn_RXBUF", bad(true) == ETH_CHIP_BAD_SN_RXBUF);
  good(); g_common[0x18] = 0; check("SIMR", bad(true) == ETH_CHIP_BAD_SIMR && bad(false) == 0);
  good(); g_sock[3] = 0; check("Sn_SR", bad(true) == ETH_CHIP_BAD_SN_SR && bad(false) == 0);
  good(); g_err = true; check("read error", bad(true) == ETH_CHIP_BAD_READ);
  memset(g_common, 0, 64); memset(g_sock, 0, 64); g_err = false; check("all zero, link down", bad(false) == 0x1F);
  memset(g_common, 0xFF, 64); memset(g_sock, 0xFF, 64); check("all ones", bad(true) == 0x7D && bad(false) == 0x1D);

  // two bad samples in a row
  { EthChipWatch w = {}; const bool a = ethChipWatchAdd(w, 0, smp(4, true)), b = ethChipWatchAdd(w, 5000, smp(4, true));
    check("one bad sample does nothing", !a); check("two bad samples", b); }
  { EthChipWatch w = {}; ethChipWatchAdd(w, 0, smp(4, true)); ethChipWatchAdd(w, 5000, smp(0, true));
    check("a good sample between them", !ethChipWatchAdd(w, 10000, smp(4, true))); }
  { EthChipWatch w = {}; ethChipWatchAdd(w, 0, smp(4, true)); const bool a = ethChipWatchAdd(w, 3999, smp(4, true));
    check("samples under 4 s apart", !a && ethChipWatchAdd(w, 4000, smp(4, true))); }
  { EthChipWatch w = {}; ethChipWatchAdd(w, 0, smp(0x60, true)); const bool a = ethChipWatchAdd(w, 5000, smp(0x60, false));
    EthChipWatch v = {}; ethChipWatchAdd(v, 0, smp(0x60, true));
    check("the socket counts only with the link up twice", !a && ethChipWatchAdd(v, 5000, smp(0x60, true))); }

  // the silent wire
  { EthSilentWatch w = {}; ethSilentPointer(w, 0, 7);
    check("20 s still before a probe", !ethSilentWantsProbe(w, 19999) && ethSilentWantsProbe(w, 20000)); }
  { EthSilentWatch w = {}; ethSilentPointer(w, 0, 7); bool f = ethSilentProbeEnded(w, 26000, 20000, false) || ethSilentProbeEnded(w, 32000, 26000, false);
    check("two missed probes are not enough", !f); check("three missed probes", ethSilentProbeEnded(w, 38000, 32000, false)); }
  { EthSilentWatch w = {}; ethSilentPointer(w, 0, 7); ethSilentProbeEnded(w, 26000, 20000, false); ethSilentProbeEnded(w, 32000, 26000, false);
    ethSilentPointer(w, 33000, 8); check("the pointer moved", !ethSilentProbeEnded(w, 38000, 32000, false) && !ethSilentWantsProbe(w, 50000)
                                                      && !ethSilentProbeEnded(w, 60000, 54000, false)); }   // the first miss of a new count
  { EthSilentWatch w = {}; ethSilentPointer(w, 0, 7); ethSilentProbeEnded(w, 26000, 20000, false); ethSilentProbeEnded(w, 32000, 26000, false);
    ethSilentProbeEnded(w, 34000, 32000, true); check("one reply ends the attempt", !ethSilentWantsProbe(w, 50000) && !ethSilentProbeEnded(w, 60000, 54000, false)); }
  { EthSilentWatch w = {}; ethSilentPointer(w, 0, 7); for (int i = 0; i < 9; i++) ethSilentProbeEnded(w, 19000, 13000, false);
    check("a probe that began too early", w.missed == 0); }

  // the limits
  { EthResetLimits l = {}; l.failed = 3; check("three failed: no reset at all", !ethResetAllowed(l, 1, 9) && !ethResetAllowed(l, 2, 9) && !ethResetAllowed(l, 3, 9)); }
  { EthResetLimits l = {}; ethResetCounted(l, ETH_RESET_BY_SILENCE, 5); check("one in a dead streak", !ethResetAllowed(l, 2, 9) && !ethResetAllowed(l, 3, 9) && ethResetAllowed(l, 1, 9)); }
  { EthResetLimits l = {}; ethResetCounted(l, ETH_RESET_BY_REGISTERS, 5); check("a registers reset does not use the streak", ethResetAllowed(l, 2, 9) && ethResetAllowed(l, 3, 9)); }
  { EthResetLimits l = {}; for (uint32_t i = 0; i < 4; i++) { ethResetCounted(l, ETH_RESET_BY_SILENCE, 1000 + i * 60000); l.streakUsed = false; }
    check("four silent resets in an hour", !ethResetAllowed(l, 2, 3600999) && ethResetAllowed(l, 2, 3601000) && ethResetAllowed(l, 3, 200000));
    ethResetCounted(l, ETH_RESET_BY_SILENCE, 3601000); l.streakUsed = false;
    check("the oldest one makes room", !ethResetAllowed(l, 2, 3660999) && ethResetAllowed(l, 2, 3661000)); }

  // the state machine
  for (uint32_t from : {1000u, 0xFFFFFF00u}) {
    Fake f; EthResetMachine m = fresh(from); const uint8_t r = ride(m, f, from, 9000);
    check(from == 1000u ? "the order" : "the order over the end of millis", r == ETH_RESET_DONE && f.log == "stop marker setup start ");
    check("one driver call in a pass", f.most == 1);
  }
  { Fake f; EthResetMachine m = fresh(0); ride(m, f, 0, 3000, nullptr, 10); const uint32_t rest = f.setUpAt - f.handledAt;
    check("200 ms of rest", rest >= 200 && rest <= 230); }
  { Fake f; f.regs = false; uint32_t ms; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 90000, &ms);
    check("a bad chip is no success", r == ETH_RESET_FAILED_RUNNING && ms >= 60000 && ms < 62000); }
  { Fake f; EthResetMachine m = fresh(0, true); const uint8_t r = ride(m, f, 0, 90000);
    check("an armed check needs the answer of the gateway", r == ETH_RESET_FAILED_RUNNING);
    check("a time-out does not stop the driver", f.log == "stop marker setup start "); }
  { Fake f; EthResetMachine m = fresh(0, true); ride(m, f, 0, 2000); const bool a = ethResetWantsProbe(m, 2000), b = ethResetWantsProbe(m, 11900), c = ethResetWantsProbe(m, 12000);
    m.answered = true; check("probes at once and every 10 s", a && !b && c); check("the answer is success", ethResetTick(m, f, 12100) == ETH_RESET_DONE); }
  { Fake f; f.stopOk = false; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 9000);
    check("a failed stop: DISCONNECTED, then STOP", r == ETH_RESET_DONE && f.log == "stop down poststop marker setup start "); }
  { Fake f; f.stopOk = f.postOk = false; uint32_t ms; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 9000, &ms);
    check("the queue stays full", r == ETH_RESET_FAILED_STOPPED && ms >= 2000 && ms <= 2600 && f.log.find("start") == std::string::npos); }
  { Fake f; f.handledOk = false; uint32_t ms; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 9000, &ms);
    check("no start without a handled STOP", r == ETH_RESET_FAILED_STOPPED && ms >= 5000 && ms <= 5300 && f.log.find("start") == std::string::npos); }
  { Fake f; f.setUpOk = false; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 9000);
    check("no start after a failed setup", r == ETH_RESET_FAILED_STOPPED && f.log == "stop marker setup "); }
  { Fake f; f.startOk = false; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 9000);
    check("one cleanup after a failed start", r == ETH_RESET_FAILED_STOPPED && f.log == "stop marker setup start stop ");
    f.startOk = true; f.stopOk = false; f.log.clear(); f.lateMarker = 2; ethResetStart(m, 1, 0, true, false, 20000);
    check("the next try waits for that STOP", ride(m, f, 20000, 9000) == ETH_RESET_DONE && f.log == "stop marker setup start "); }
  { Fake f; f.startOk = f.stopOk = false; EthResetMachine m = fresh(0); const uint8_t r = ride(m, f, 0, 9000);
    check("the cleanup posts for the driver", r == ETH_RESET_FAILED_STOPPED && f.log == "stop down poststop marker setup start stop down poststop "); }
  { Fake f; f.lateMarker = 1; EthResetMachine m = fresh(0); m.marker = 1; const uint8_t r = ride(m, f, 0, 9000);
    check("an event of an earlier try", r == ETH_RESET_FAILED_STOPPED); }
  { Fake f; EthResetMachine m = fresh(0); ethResetPark(m, 0); uint32_t ms; f.up = false; ride(m, f, 0, 899900, &ms); const bool quiet = f.log.empty();
    f.up = true; const uint8_t r = ride(m, f, 900000, 9000); check("a new try after 15 minutes", quiet && r == ETH_RESET_DONE && m.retry); }

  // after a failure
  for (int i = 0; i < 192; i++) {
    EthResetMachine m; memset(&m, 0, sizeof(m)); m.trigger = (uint8_t)(1 + i / 64); m.linkWasDown = i & 32;
    printf("NEXT|%d|%d\n", i, ethResetNext(m, i & 16, i & 8, i & 4, i & 2, i & 1));
  }
  return 0;
}
"""
NEXT = {"watch": 0, "step": 1, "park": 2, "link lost": 3}


def next_wanted(trigger, link_down, down_now, stopped, bad, stored, may_restart):
    """The two tables of ADR-372 section 3."""
    if link_down:
        return "step" if not stored and bad and may_restart else "link lost"
    if stopped or bad:
        return "step" if stored or may_restart else "park"
    if trigger != VERDICT:
        return "watch"
    return "link lost" if down_now else "step"   # Must Not: no restart for a lost link while the registers are good


HEADER = er.dl.FW_DIR / "EthChipReset.h"


def rules(text, folder, name):
    cpp = Path(folder) / (name + ".cpp")
    cpp.write_text(RULES.replace("@HEADER@", text.replace("#pragma once", "")), encoding="utf-8")
    exe = er.dl.compile_cpp(cpp, cpp.with_suffix(".exe"))
    if exe is None:
        raise unittest.SkipTest("no host C++ compiler")
    out = subprocess.run([str(exe)], capture_output=True, text=True, check=True, timeout=60).stdout
    rows = [ln.split("|") for ln in out.splitlines()]
    red = {r[0] for r in rows if r[0] != "NEXT" and r[1] == "0"}
    keys = list(itertools.product((1, 2, 3), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1), (0, 1)))
    red |= {"after a failure"} if any(int(r[2]) != NEXT[next_wanted(*keys[int(r[1])])] for r in rows if r[0] == "NEXT") else set()
    return red, len(rows)


# (text in EthChipReset.h, replacement, the check that must see it)
RULE_MUTANTS = [
    ("const bool twice = w.have && (w.lastBad & counts) && (s.bad & counts);", "const bool twice = (s.bad & counts);", "one bad sample does nothing"),
    ("  if (w.have && (uint32_t)(nowMs - w.lastMs) < ETH_CHIP_SAMPLE_GAP_MS) return false;\n", "", "samples under 4 s apart"),
    ("(w.lastLinkUp && s.linkUp) ? 0xFF", "true ? 0xFF", "the socket counts only with the link up twice"),
    ("s.snSr = one(0x03, 0x08);", "s.snSr = one(0x04, 0x08);", "a good chip"),
    ("  if (linkUp) {\n    s.simr", "  if (true) {\n    s.simr", "SIMR"),
    ("  if (err) s.bad |= ETH_CHIP_BAD_READ;\n", "", "read error"),
    ("  w.missed  = 0;\n  w.pointer = pointer;", "  w.pointer = pointer;", "the pointer moved"),
    ("  if (answered) { w.missed = 0; w.stillMs = nowMs; return false; }\n", "  if (answered) return false;\n", "one reply ends the attempt"),
    ("#define ETH_SILENT_PROBES       3", "#define ETH_SILENT_PROBES       2", "two missed probes are not enough"),
    (" || (int32_t)(startMs - w.stillMs) < (int32_t)ETH_SILENT_STILL_MS) return false;", ") return false;", "a probe that began too early"),
    ("  if (l.failed >= ETH_RESET_MAX_FAILED) return false;\n", "", "three failed: no reset at all"),
    ("  l.streakUsed = true;\n", "", "one in a dead streak"),
    ("  if (trigger == ETH_RESET_BY_REGISTERS) return;\n", "", "a registers reset does not use the streak"),
    ("l.silentCount < ETH_RESET_MAX_SILENT) return true;", "true) return true;", "four silent resets in an hour"),
    ("nowMs - l.silentMs[l.silentNext]", "nowMs - l.silentMs[0]", "the oldest one makes room"),
    ("#define ETH_RESET_SETTLE_MS       200UL", "#define ETH_RESET_SETTLE_MS       0UL", "200 ms of rest"),
    ("      if (m.stopEvent != ETH_STOP_HANDLED) return ethResetFail(m, nowMs);\n      m.stopEvent = ETH_STOP_OWED;             // before the call: it can fail after it posted START\n",
     "", "one cleanup after a failed start"),
    ("      if (!op.setUp()) return ethResetFail(m, nowMs);\n", "      (void)op.setUp();\n", "no start after a failed setup"),
    ("return (age >= ETH_RESET_WAIT_STOP_MS) ? ethResetFail(m, nowMs) : (uint8_t)ETH_RESET_GOES_ON;",
     "if (age >= ETH_RESET_WAIT_STOP_MS) { m.stopEvent = ETH_STOP_HANDLED; ethResetGo(m, ETH_RESET_SETTLE, nowMs); } return ETH_RESET_GOES_ON;",
     "no start without a handled STOP"),
    ("      if (!m.downPosted) m.downPosted = op.postDown();\n      else if (op.postStop()) {", "      if (op.postStop()) {", "a failed stop: DISCONNECTED, then STOP"),
    ("  if (next == ETH_RESET_WAIT_STOP) m.marker++;\n", "", "an event of an earlier try"),
    ("      bool ok = m.answered;\n      if (!m.armed && ", "      bool ok = m.answered;\n      if (", "an armed check needs the answer of the gateway"),
    ("        ok = op.registersGood();", "        ok = true;", "a bad chip is no success"),
    ("#define ETH_RESET_RETRY_MS        (15UL * 60000UL)", "#define ETH_RESET_RETRY_MS        (5UL * 60000UL)", "a new try after 15 minutes"),
    ("  if (m.linkWasDown) return (!wifiStored && chipBad && mayRestart)", "  if (m.linkWasDown) return (!wifiStored && mayRestart)", "after a failure"),
    ("  if (dead && !wifiStored && !mayRestart) return ETH_NEXT_PARK;\n", "", "after a failure"),
    ("  if (!dead && linkDown) return ETH_NEXT_LINK_LOST;", "", "after a failure"),
    ("(s.versionr != 0x04)", "(false)", "VERSIONR"),
    ("(!(s.phycfgr & 0x40))", "(false)", "PHYCFGR"),
    ("(memcmp(chipMac, mac, sizeof(chipMac)) != 0)", "(false)", "MAC"),
    ("((s.snMr & 0x0F) != 4)", "(false)", "Sn_MR"),
    ("(s.snRxBuf != 16)", "(false)", "Sn_RXBUF"),
    ("#define ETH_RESET_REPAIR_MS       1000UL", "#define ETH_RESET_REPAIR_MS       4000UL", "the queue stays full"),
    ("#define ETH_RESET_WAIT_STOP_MS    5000UL", "#define ETH_RESET_WAIT_STOP_MS    8000UL", "no start without a handled STOP"),
    ("#define ETH_RESET_WAIT_UP_MS      60000UL", "#define ETH_RESET_WAIT_UP_MS      30000UL", "a bad chip is no success"),
    ("#define ETH_RESET_PROBE_GAP_MS    10000UL", "#define ETH_RESET_PROBE_GAP_MS    5000UL", "probes at once and every 10 s"),
    ("  if (!dead && m.trigger != ETH_RESET_BY_VERDICT) return ETH_NEXT_WATCH;", "  if (false) return ETH_NEXT_WATCH;", "after a failure"),
]


class Rules(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HEADER.read_text(encoding="utf-8").replace("\r\n", "\n") if HEADER.is_file() else None

    def setUp(self):
        self.assertIsNotNone(self.text, "there is no EthChipReset.h")
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = tmp.name

    def test_every_rule(self):
        red, rows = rules(self.text, self.dir, "rules")
        self.assertEqual(red, set())
        self.assertGreater(rows, 192 + 40)

    def test_every_rule_has_a_mutant_that_turns_it_red(self):
        def one(i):
            old, new, check = RULE_MUTANTS[i]
            if self.text.count(old) != 1:
                return "text found %d times: %s" % (self.text.count(old), old[:70])
            red, _ = rules(self.text.replace(old, new), self.dir, "m%d" % i)
            return None if check in red else "not seen by '%s' (red: %s): %s" % (check, sorted(red), old[:70])
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual([w for w in pool.map(one, range(len(RULE_MUTANTS))) if w], [])


CABLE_IN_RESET = ALIVE + "traffic=0,run=65,cable=0,run=300"
DEAD_AT_320 = "boot=0,run=320,traffic=0,run=900"   # the early reset fails while the probe of a minute is due
# name: (file, text, replacement, script, options, what must hold on the real code and not on the mutant)
GLUE_MUTANTS = {
    "the 8 minute clock stands still during a reset": (
        "net", "    wifiProbeNextMs += WIFI_PROBE_INTERVAL_SEC * 1000UL;\n    handleWifiProbeVerdict(false);\n", "",
        DEAD_AT_320, dict(stored=1, up=1), lambda r: r["SWITCH"] and r["SWITCH"][0]["t"] - 320 <= 490),
    "the gateway is not kept before the reset": (
        "net", "    if (wifiArmedGateway != 0) g_rtcEthDead.gateway = wifiArmedGateway;   // before the reset: it may end without a dead step\n", "",
        BACK_SILENT, dict(stored=1, up=1, static=1), lambda r: len(r["SWITCH"]) == 2),
    "the gateway is not kept at a dead step": (
        "net", "  if (wifiArmedGateway != 0) g_rtcEthDead.gateway = wifiArmedGateway;\n", "",
        BAD_CHIP, dict(stored=1, up=1, static=1), lambda r: r["STATE"]["gw"] == er.GW),
    "an extra probe counts for the 8 minutes": (
        "net", "    if (answered || !extra) handleWifiProbeVerdict(answered);\n", "    handleWifiProbeVerdict(answered);\n",
        DEAD_AT_320, dict(stored=1, up=1), lambda r: r["SWITCH"] and r["SWITCH"][0]["t"] - 320 >= 7 * MIN),
    "no record before the reset": (
        "net", "  linkDeadRecordVerdict(deadProbes, LINK_DEAD_STEP_CHIP, false, !early || !r.earlyStored);\n", "",
        ALIVE + "fault=1,run=60", {}, lambda r: r["STATE"]["step"] == STEP_CHIP),
    "every early reset writes to flash": (
        "net", "false, !early || !r.earlyStored);", "false, true);",
        ALIVE + ",".join(["fault=1,run=60"] * 5), {}, lambda r: r["CHIP"]["writes"] <= 2),
    "a reset while the network thread owes an answer": (
        "net", "  if (linkLwipSlow() || !ethChipMayRead() || !ethResetAllowed(", "  if (!ethChipMayRead() || !ethResetAllowed(",
        ALIVE + "lwipstuck=1,fault=1,run=60", {}, lambda r: r["CHIP"]["resets"] == 0),
    "the read gate is gone": (
        "net", "linkDriverMovedMs), linkDriverBusyPct) == LINK_CHIP_DONE;", "linkDriverMovedMs), linkDriverBusyPct) != 99;",
        ALIVE + "driver=0,run=10,fault=1,run=60", {}, lambda r: not r["BAD"] and r["CHIP"]["resets"] == 0),
    "the chip is not asked before the wire is left": (
        "net", " || (leaving && s.bad)) {", ") {",
        ALIVE + "cable=0,run=8,fault=1,run=200", dict(stored=1, up=1), lambda r: r["CHIP"]["resets"] == 1),
    "the link of before the reset": (
        "net", "  const bool linkUp  = !stopped && ethLinkIsUp();", "  const bool linkUp  = state.net.bEthernetLink;",
        CABLE_IN_RESET, dict(stored=1, up=1), lambda r: r["STATE"]["held"] == 0),
    "the verdict skips the chip reset": (
        "net", "    if (!ethResetBegin(ETH_RESET_BY_VERDICT, deadProbes)) ethDeadStep(deadProbes, false, true);\n", "    ethDeadStep(deadProbes, false, true);\n",
        ALIVE + "fault=5,run=900", dict(stored=1, up=1), lambda r: not r["SWITCH"]),
    "no address does not count": (
        "net", "    if (linkProbeWired && wifiArmedGateway != 0 && !ethHasAddress()) handleWifiProbeVerdict(false);\n", "",
        ALIVE + "traffic=0,run=900", dict(stored=1, up=1), lambda r: len(r["SWITCH"]) == 1),
    "the streak is never closed": (
        "net", "      if (ethReset) ethReset->limits.streakUsed = false;   // TASK-3740\n", "",
        ALIVE + "fault=4,run=200,fault=4,run=200", {}, lambda r: r["CHIP"]["resets"] == 2),
    "the failed resets are never forgotten": (
        "net", "    r.limits.failed = 0;\n", "",
        ALIVE + ",".join(["traffic=0,run=150,traffic=1,run=120"] * 3) + ",run=3700,traffic=0,run=150", {}, lambda r: r["CHIP"]["resets"] == 4),
    "a failed reset is not counted": (
        "net", "r.limits.failed < 0xFF) r.limits.failed++;", "r.limits.failed < 0) r.limits.failed++;",
        ALIVE + ",".join(["traffic=0,run=150,traffic=1,run=120"] * 4), {}, lambda r: r["CHIP"]["resets"] == 3),
    "the restart count of a silent gateway stays": (
        "net", "    if (wifiArmedGateway == 0) g_rtcEthDead.count = 0;\n", "",
        "gwpings=0,boot=0,run=3900", dict(soft=1, count=2), lambda r: r["STATE"]["count"] == 0),
    "a pulled cable with good registers is reset": (
        "net", " || (leaving && s.bad)) {", " || leaving) {",
        ALIVE + "cable=0,run=60", dict(stored=1, up=1), lambda r: r["CHIP"]["resets"] == 0),
    "the silent wire ignores a starved heap": (
        "net", "wifiArmedGateway != 0 && getHeapHealth() == HEAP_HEALTHY && ethChipRxPointer", "wifiArmedGateway != 0 && ethChipRxPointer",
        ALIVE + "traffic=0,run=20,heap=1,run=5,heap=0,run=22", {}, lambda r: r["CHIP"]["resets"] == 0),
    "a new try passes no gate": (
        "net", "  if (parked && (linkLwipSlow() || !ethChipMayRead())) return true;", "",
        ALIVE + "stays=1,fault=3,run=600,driver=0,run=900", dict(soft=1, count=3), lambda r: r["CHIP"]["pulses"] == 2),
    "the link is judged during the reset": (
        "eth", "  if (ethResetBusy()) return;   // TASK-3740", "  // TASK-3740",
        ALIVE + "stays=1,fault=3,run=600", dict(soft=1, count=3), lambda r: not r["SWITCH"]),   # the driver stands still for 15 minutes
    "MQTT is not started again": (
        "net", "    startMQTT();\n    return;\n", "    return;\n",
        ALIVE + "fault=1,run=60", {}, lambda r: r["CHIP"]["mqtt"] == 2),
    "the wire counts as up during the reset": (
        "hdr", "return !ethResetBusy();", "return true;",
        ALIVE + "fault=1,run=60", {}, lambda r: not r["BAD"]),
}


class GlueMutants(Base):
    def test_every_mutant_is_seen(self):
        def one(item):
            i, (name, (where, old, new, script, kw, holds)) = item
            src = {"eth": er.ETH, "net": er.NET, "hdr": er.HDR}
            if not holds(er.run(self.exe, script, **kw)):
                return name + ": the real code does not hold"
            if src[where].count(old) != 1:
                return "%s: text found %d times" % (name, src[where].count(old))
            src[where] = src[where].replace(old, new)
            folder = Path(self.tmp.name) / ("g%d" % i)
            folder.mkdir()
            exe = er.build(src["eth"], src["net"], str(folder), "m", src["hdr"])
            return name + ": not seen" if holds(er.run(exe, script, **kw)) else None
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual([w for w in pool.map(one, enumerate(GLUE_MUTANTS.items())) if w], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
