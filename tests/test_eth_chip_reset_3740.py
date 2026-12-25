#!/usr/bin/env python3
"""TASK-3740 (ADR-372, ADR-382): the W5500 is reset and set up again in place, before WiFi or a gateway restart.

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
REGISTERS, SILENT, VERDICT, NO_LEASE = 1, 2, 3, 4          # last trigger in device/info
BY_VERDICT = "resetting the network chip (trigger 3,"      # also there when the unit restarted afterwards
STEP_WIFI, STEP_RESTART, STEP_CHIP = 1, 2, 3
MIN = 60
ALIVE = "boot=0,run=300,"
BACK_REASON = "Ethernet: cable back without an address"   # ADR-400: the cable had worked since the start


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
        self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["SUM"]["ap"], r["STATE"]["portal"]), (1, 1, None, 0, 1),
                         r["OUT"][-2500:])   # TASK-3485: without stored WiFi a lost link opens the setup portal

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


# The chip stops sending at the moment the cable goes: its registers read good, so the wire is left for WiFi. The cable
# comes back, the link is up, and no DHCP answer ever arrives.
NO_ADDRESS = ALIVE + "stays=%d,fault=%d,cable=0,run=300,cable=1,run=%d"
# The same for a cable that never worked since the start. ADR-400 (TASK-3832): without WiFi a cable that did work gets a
# restart after the failed reset, so what ADR-382 says about a good chip is shown here with one that did not.
NEVER = "link=0,boot=0,run=60,"
NEVER_ADDRESS = NEVER + "stays=%d,fault=%d,cable=1,run=%d"


class OffTheWire(Base):
    """The wire was left and its link is back, but it gets no address: nobody else looks at it any more."""

    def test_one_reset_after_60_s_brings_the_wire_back(self):
        for stored in (0, 1):
            with self.subTest(stored=stored):
                r = self.go(NO_ADDRESS % (0, TX_STUCK, 600), stored=stored, up=stored)
                p = [t - self.t(r, "cable=1") for t in self.pulses(r)]
                self.assertEqual(len(p), 1, "resets after the cable came back: %s\n%s" % (p, r["OUT"][-2500:]))
                self.assertTrue(60 <= p[0] <= 75, p)
                self.assertIsNone(r["RESTART"])
                self.assertEqual((r["STATE"]["wired"], r["STATE"]["online"]), (1, 1), r["OUT"][-2500:])

    def test_a_network_without_dhcp_gets_a_reset_every_15_minutes_and_no_restart(self):
        for stored in (0, 1):
            with self.subTest(stored=stored):
                r = self.go((NO_ADDRESS if stored else NEVER_ADDRESS) % (1, TX_STUCK, 6 * 3600), stored=stored, up=stored)
                p = self.pulses(r)
                self.assertGreaterEqual(len(p), 20, "it gave up\n" + r["OUT"][-1500:])
                self.assertGreaterEqual(min(b - a for a, b in zip(p, p[1:])), 15 * MIN)
                self.assertEqual((r["RESTART"], len(r["SWITCH"]), r["STATE"]["wired"]), (None, stored, 0), r["OUT"][-1500:])

    def test_a_cable_that_is_back_and_works_gets_no_reset(self):
        for stored in (0, 1):
            r = self.go(ALIVE + "cable=0,run=300,cable=1,run=900", stored=stored, up=stored)
            self.assertEqual((self.pulses(r), r["RESTART"], r["STATE"]["wired"]), ([], None, 1), r["OUT"][-1500:])

    def test_no_reset_while_the_cable_is_out(self):
        for stored in (0, 1):
            r = self.go(ALIVE + "cable=0,run=3600", stored=stored, up=stored)
            self.assertEqual((self.pulses(r), r["RESTART"]), ([], None), r["OUT"][-1500:])

    def test_wifi_mqtt_and_the_access_point_go_on(self):
        """Resets every 15 minutes for 2 hours cost no connect attempt, no MQTT start and no second access point."""
        for stored in (0, 1):
            with_resets = self.go((NO_ADDRESS if stored else NEVER_ADDRESS) % (1, TX_STUCK, 7200), stored=stored, up=stored)
            without = self.go((ALIVE + "cable=0," if stored else NEVER) + "run=7500", stored=stored, up=stored)
            self.assertGreaterEqual(len(self.pulses(with_resets)), 7)
            self.assertEqual(with_resets["CHIP"]["last"], NO_LEASE)
            for r in (with_resets, without):
                r["seen"] = (r["CHIP"]["mqtt"], r["SUM"]["ap"], r["STATE"]["online"], r["SUM"]["forced"],
                             sum("reconnect attempt" in m for _, m in r["LOG"]))
            self.assertEqual(with_resets["seen"], without["seen"])

    def test_the_60_s_start_again(self):
        for name, script in (("the link goes down at 50 s", "run=50,cable=0,run=10,cable=1,run=55"),
                             ("an address at 50 s", "run=50,stays=0,fault=0,cable=0,run=8,cable=1,run=600")):
            for stored in (0, 1):
                with self.subTest(name, stored=stored):
                    r = self.go(ALIVE + "stays=1,fault=%d,cable=0,run=300,cable=1," % TX_STUCK + script, stored=stored, up=stored)
                    self.assertEqual((self.pulses(r), r["RESTART"]), ([], None), r["OUT"][-1500:])

    def test_a_held_wire_gets_no_reset(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=7200" % TX_STUCK, stored=1, up=1)
        self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["STATE"]["held"], r["RESTART"]), (1, 1, 1, None), r["OUT"][-2500:])

    def test_not_while_a_gate_is_closed(self):
        for close, open_ in (("heap=1", "heap=0"), ("driver=0", "driver=1"), ("lwipstuck=1", "lwipstuck=0")):
            with self.subTest(close):
                r = self.go(ALIVE + "fault=%d,cable=0,run=300,cable=1,run=20,%s,run=600,%s,run=60" % (TX_STUCK, close, open_), stored=1, up=1)
                p = self.pulses(r)
                self.assertEqual(len(p), 1, r["OUT"][-2500:])
                self.assertTrue(0 <= p[0] - self.t(r, open_) <= 10, (p, self.t(r, open_)))

    def dns_gaps(self, r, start):
        """Seconds without a DNS server while WiFi is connected, from the time start on."""
        rows = [[int(x) for x in ln.split("|")[1:]] for ln in r["OUT"].splitlines() if ln.startswith("DNS|")]
        end = max(t for t, _ in r["LOG"])
        return [t2 - t for (t, v, up), (t2, _, _) in zip(rows, rows[1:] + [[end, 0, 0]]) if t >= start and up and v == 0], rows

    def test_the_dns_server_of_wifi_is_put_back(self):
        for name, script in (("a plain replug onto a network without DHCP", NO_ADDRESS % (1, TX_STUCK, 50)),
                             ("after each reset", NO_ADDRESS % (1, TX_STUCK, 3600))):
            with self.subTest(name):
                r = self.go(script + ",clients=0", stored=1, up=1)
                gaps, rows = self.dns_gaps(r, self.t(r, "cable=1"))
                self.assertGreaterEqual(len(gaps), 1, "the model never emptied the table")
                self.assertLessEqual(max(gaps), 6, rows)
                self.assertEqual(rows[-1][1], 9, rows)

    def test_a_new_wifi_connection_brings_its_own_dns_server(self):
        r = self.go(ALIVE + "stays=1,fault=%d,cable=0,run=300,wifidns=11,run=60,cable=1,run=50" % TX_STUCK, stored=1, up=1)
        _, rows = self.dns_gaps(r, 0)
        self.assertEqual(rows[-1][1], 11, rows)


DEAD_BACK = ALIVE + "cable=0,run=300,stays=1,fault=%d,cable=1," % ONES       # the driver cannot be started again
BAD_BACK = ALIVE + "stays=1,fault=%d,cable=0,run=300,cable=1,run=72,reg=%d," % (TX_STUCK, 0x2E << 8)   # it runs, PHYCFGR is wrong
DEAD_NEVER = NEVER + "stays=1,fault=%d,cable=1," % ONES                      # the same two for a cable that never worked (ADR-382 alone)
BAD_NEVER = NEVER + "stays=1,fault=%d,cable=1,run=72,reg=%d," % (TX_STUCK, 0x2E << 8)

# on the wire, at the cap and without WiFi: the driver does not start, 15 minutes later it does, then the cable goes
PARKED_AND_BACK = ALIVE + "startfails=1,traffic=0,run=800,startfails=0,traffic=1,run=1800,cable=0,"


class OffTheWireFailed(Base):
    """Section 1 point 7 of ADR-382: the reset did not help and the chip is bad, or the driver does not start again."""

    def test_without_wifi_a_counted_restart_at_most_three_times(self):
        for back in (DEAD_BACK, BAD_BACK):
            for count in (0, 1, 2):
                r = self.go(back + "run=900", soft=1, count=count)
                self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
                self.assertEqual((r["RESTART"][1], r["STATE"]["count"]), (BACK_REASON, count + 1))
                self.assertLessEqual(r["RESTART"][0] - self.t(r, "cable=1"), 150)
            r = self.go(back + "run=1800", soft=1, count=3)
            self.assertEqual((r["RESTART"], len(r["SWITCH"])), (None, 1), r["OUT"][-2500:])
            self.assertGreaterEqual(len(self.pulses(r)), 2, "no new try after 15 minutes")

    def test_with_a_stored_wifi_no_restart_but_a_new_try(self):
        """Also when the driver is stopped: the link then reads down for ever."""
        r = self.go(DEAD_BACK + "run=3600,stays=0,fault=0,run=1200", stored=1, up=1)
        p = self.pulses(r)
        self.assertGreaterEqual(len(p), 4, r["OUT"][-2500:])
        self.assertGreaterEqual(min(b - a for a, b in zip(p, p[1:])), 15 * MIN)
        self.assertEqual((r["RESTART"], r["STATE"]["wired"], r["STATE"]["online"]), (None, 1, 1), r["OUT"][-2500:])

    def test_a_driver_that_stopped_before_the_wire_was_left(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=600,stays=0,fault=0,run=900" % ZEROS, stored=1, up=1)
        p = self.pulses(r)
        self.assertEqual((len(p), r["RESTART"], r["STATE"]["wired"]), (2, None, 1), r["OUT"][-2500:])
        self.assertGreaterEqual(p[1] - p[0], 15 * MIN)

    def test_a_driver_that_runs_again_counts_as_running(self):
        """The driver stopped once on the wire, a later reset brought it back: no resets without a cable after that."""
        r = self.go(PARKED_AND_BACK + "run=1800", soft=1, count=3)
        self.assertEqual((len(r["SWITCH"]), r["STATE"]["wired"]), (1, 0), r["OUT"][-4500:])
        self.assertGreaterEqual(len(self.pulses(r)), 2, "the driver never came back in this test")
        self.assertEqual([t for t in self.pulses(r) if t > self.t(r, "cable=0")], [], r["OUT"][-2500:])

    def test_a_board_that_needs_a_power_cut_never_restarts(self):
        r = self.go("powercut=1," + DEAD_BACK + "run=1800")
        self.assertEqual(r["RESTART"], None, r["OUT"][-2500:])
        self.assertGreaterEqual(len(self.pulses(r)), 2)

    def test_the_restart_waits_for_a_device_on_the_access_point(self):
        r = self.go(DEAD_BACK + "clients=1,run=600,clients=0,run=90")
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(54 <= r["RESTART"][0] - self.t(r, "clients=0") <= 66, r["OUT"][-2500:])   # ADR-386: 60 s, looked at every 5 s

    def test_the_registers_are_read_again_before_the_restart(self):
        r = self.go(BAD_NEVER + "clients=1,run=100,reg=%d,clients=0,run=300" % (0x2E << 8 | 0xF8))
        self.assertEqual((len(self.pulses(r)), r["RESTART"]), (1, None), r["OUT"][-2500:])

    def test_only_a_device_on_the_portal_holds_the_restart(self):
        """Robert, interactive, read back 2026-12-24 00:43: "Alleen bij verbonden apparaat (Recommended)"."""
        r = self.go("link=0,boot=0,run=60,stays=1,fault=%d,clients=1,run=1800" % ONES)
        self.assertEqual((r["RESTART"], r["STATE"]["portal"]), (None, 1), r["OUT"][-2500:])
        self.assertGreaterEqual(len(self.pulses(r)), 2, "the reset does not run while the portal is open")
        for count in (0, 1, 2):
            r = self.go("link=0,boot=0,run=60,stays=1,fault=%d,run=1800" % ONES, soft=1, count=count)
            self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
            self.assertEqual((r["RESTART"][1], r["STATE"]["count"], r["STATE"]["portal"]), (er.REASON, count + 1, 1), r["OUT"][-2500:])
        r = self.go("link=0,boot=0,run=60,stays=1,fault=%d,run=3600" % ONES, soft=1, count=3)
        self.assertEqual((r["RESTART"], r["STATE"]["portal"]), (None, 1), r["OUT"][-2500:])

    def test_a_device_that_leaves_for_a_moment_still_holds_the_restart(self):
        """ADR-386: away for less than 60 s, five times in a row, on the portal and on the access point."""
        for start in ("link=0,boot=0,run=60,stays=1,fault=%d," % ONES, DEAD_BACK):
            r = self.go(start + "clients=1,run=600" + ",clients=0,run=45,clients=1,run=30" * 5 + ",clients=0,run=90")
            left = self.t(r, "clients=0", -1)
            self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
            self.assertTrue(54 <= r["RESTART"][0] - left <= 66, r["OUT"][-2500:])


class StoredWifiOutOfReach(Base):
    """A WiFi network is stored but cannot be reached (up=0), and the chip reset does not help."""

    def test_a_dead_wire_ends_in_a_counted_restart(self):
        for name, fault, within in (("registers", ONES, 5 * MIN), ("verdict", TX_STUCK, 13 * MIN)):
            for count in (0, 1, 2):
                with self.subTest(name, count=count):
                    r = self.go(ALIVE + "stays=1,fault=%d,run=1800" % fault, stored=1, up=0, soft=1, count=count)
                    self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
                    self.assertEqual((r["RESTART"][1], r["STATE"]["count"], len(r["SWITCH"])), (er.REASON, count + 1, 1))
                    self.assertGreaterEqual(len(self.pulses(r)), 1)
                    self.assertLessEqual(r["RESTART"][0] - self.t(r, "fault=%d" % fault), within)

    def test_at_the_cap_there_is_no_restart(self):
        r = self.go(ALIVE + "stays=1,fault=%d,run=3600" % ONES, stored=1, up=0, soft=1, count=3)
        self.assertEqual((r["RESTART"], r["STATE"]["count"]), (None, 3), r["OUT"][-2500:])

    def test_off_the_wire_too(self):
        """Robert, 2026-12-23: "Ja, ook dan herstarten (Recommended)". Connected: see OffTheWireFailed."""
        for back in (DEAD_BACK, BAD_BACK):
            for count in (0, 1, 2):
                r = self.go(back + "run=900", stored=1, up=0, soft=1, count=count)
                self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
                self.assertEqual((r["RESTART"][1], r["STATE"]["count"]), (BACK_REASON, count + 1))
            r = self.go(back + "run=1800", stored=1, up=0, soft=1, count=3)
            self.assertEqual(r["RESTART"], None, r["OUT"][-2500:])
            self.assertGreaterEqual(len(self.pulses(r)), 2, "no new try after 15 minutes")

    def test_off_the_wire_wifi_that_came_back_stops_the_restart(self):
        r = self.go(DEAD_BACK + "clients=1,run=300,wifiup=1,run=60,clients=0,run=300", stored=1, up=0)
        self.assertEqual((r["RESTART"], r["STATE"]["online"]), (None, 1), r["OUT"][-2500:])

    def test_off_the_wire_it_waits_for_a_device_on_the_access_point(self):
        r = self.go(DEAD_BACK + "clients=1,run=600,clients=0,run=90", stored=1, up=0)
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(54 <= r["RESTART"][0] - self.t(r, "clients=0") <= 66, r["OUT"][-2500:])   # ADR-386: 60 s, looked at every 5 s


class FieldLog(Base):
    """eth_link_log and eth_chip_log in device/info: a report from the field shows what went silent first."""

    def logs(self, r):
        out = {}
        for ln in r["OUT"].splitlines():
            if ln.startswith("LOG") and "|" in ln and ln.split("|")[0] in ("LOGLINK", "LOGCHIP"):
                out.update(x.split("=") for x in ln.split("|", 1)[1].split())
        self.assertTrue(out, "no log\n" + r["OUT"][-1500:])
        return {k: tuple(int(x) for x in v.split("@")) for k, v in out.items()}

    def test_the_last_answer_and_the_change_to_wifi(self):
        r = self.go(ALIVE + "run=300,cable=0,run=300", stored=1, up=1)
        log, out = self.logs(r), self.t(r, "cable=0")
        self.assertTrue(out - 65 <= log["answered"][0] <= out, (log, out))
        self.assertTrue(out <= log["to_wifi"][0] <= out + 15, (log, out))
        self.assertEqual(log["low_heap"], (0,))

    def test_a_chip_that_receives_nothing_keeps_its_pointer(self):
        r = self.go(ALIVE + "fault=%d,run=15" % RX_STUCK)
        log, at = self.logs(r), self.t(r, "fault=%d" % RX_STUCK)
        self.assertLessEqual(log["rx_rd"][1], at + 5)
        self.assertGreater(log["rx_rd"][1], at - 40)

    def test_low_memory(self):
        r = self.go(LowMemoryOnTheWire.LOW + "run=60")
        log = self.logs(r)
        self.assertTrue(0 < log["low_heap"][0] <= self.t(r, "heap=1") + 6, log)
        self.assertEqual(log["min_heap"], (6000,))


class CableLog(Base):
    """TASK-3831: eth_cable_log in device/info. Has the cable an address, when was it lost, and what does the chip say of the link."""

    def cable(self, r):
        lines = [ln.split("|", 1)[1] for ln in r["OUT"].splitlines() if ln.startswith("LOGCABLE|")]
        self.assertEqual(len(lines), 1, "no eth_cable_log\n" + r["OUT"][-1500:])
        d = dict(x.split("=") for x in lines[0].split())
        self.assertEqual(list(d), ["address", "lost", "link", "speed", "duplex", "read"])
        return {k: int(v) if v.isdigit() else v for k, v in d.items()}

    def phy(self, d):
        return d["link"], d["speed"], d["duplex"]

    def lost_at(self, d, at):
        self.assertTrue(at <= d["lost"] <= at + 8, (d, at))

    UP = ("up", 100, "full")
    DOWN = ("down", "none", "none")
    UNKNOWN = ("unknown", "unknown", "unknown")

    def test_a_cable_that_works(self):
        d = self.cable(self.go(ALIVE + "run=60"))
        self.assertEqual((d["address"], d["lost"], self.phy(d)), ("yes", 0, self.UP))
        self.assertGreaterEqual(d["read"], 350)

    def test_the_address_is_lost_and_the_link_stays(self):
        """The flag of the library still says yes for 120 s."""
        for wait in (15, 60, 200):
            r = self.go(ALIVE + "lease=0,run=%d" % wait)
            d = self.cable(r)
            self.assertEqual((d["address"], self.phy(d)), ("no", self.UP), wait)
            self.lost_at(d, self.t(r, "lease=0"))

    def test_the_address_comes_back(self):
        r = self.go(ALIVE + "lease=0,run=30,lease=1,run=300")
        d = self.cable(r)
        self.assertEqual(d["address"], "yes")
        self.lost_at(d, self.t(r, "lease=0"))

    def test_on_wifi(self):
        r = self.go(ALIVE + "cable=0,run=300", stored=1, up=1)
        d = self.cable(r)
        self.assertEqual((r["STATE"]["wired"], d["address"], self.phy(d)), (0, "no", self.DOWN))
        self.lost_at(d, self.t(r, "cable=0"))
        self.assertGreaterEqual(d["read"], 590)

    def test_on_the_own_network_with_a_cable_without_an_address(self):
        """The case of the field: the cable is seen and gets no address."""
        r = self.go(ALIVE + "cable=0,run=300,traffic=0,cable=1,run=45", stored=1, up=0)
        d = self.cable(r)
        self.assertEqual((r["STATE"]["wired"], d["address"], self.phy(d)), (0, "no", self.UP))
        self.lost_at(d, self.t(r, "cable=0"))

    def test_never_an_address(self):
        d = self.cable(self.go("cable=0,link=0,boot=0,run=300", stored=1, up=1))
        self.assertEqual((d["address"], d["lost"], self.phy(d)), ("no", 0, self.DOWN))

    def test_a_fixed_address_stays_without_a_cable(self):
        d = self.cable(self.go(ALIVE + "cable=0,run=120", static=1, stored=1, up=1))
        self.assertEqual((d["address"], d["lost"], self.phy(d)), ("yes", 0, self.DOWN))

    def test_the_speed_of_the_chip(self):
        for value, want in ((1, ("up", 10, "half")), (3, ("up", 100, "half")), (5, ("up", 10, "full"))):
            self.assertEqual(self.phy(self.cable(self.go(ALIVE + "phy=%d,run=15" % value))), want)

    def test_no_guess_when_the_chip_does_not_answer(self):
        for fault in (ZEROS, ONES):
            r = self.go(ALIVE + "stays=1,fault=%d,run=20" % fault, stored=1, up=1)
            d = self.cable(r)
            self.assertEqual(self.phy(d), self.UNKNOWN, fault)
            self.assertTrue(self.t(r, "fault=%d" % fault) - 6 <= d["read"] <= self.t(r, "fault=%d" % fault), d)

    def test_no_guess_when_the_chip_may_not_be_read(self):
        r = self.go(ALIVE + "driver=0,run=60")
        d = self.cable(r)
        self.assertEqual(self.phy(d), self.UNKNOWN)
        self.assertLessEqual(d["read"], self.t(r, "driver=0") + 6)

    def test_the_wrong_variants_are_seen(self):
        for name, old, new, script, kw, judge in (
                ("only the flag", "Ethernet.hasIP() && (uint32_t)Ethernet.localIP() != 0", "Ethernet.hasIP()",
                 ALIVE + "lease=0,run=60", {}, lambda d, r: d["address"] == "no"),
                ("only on the wire", "  ethLogAddress(log,", "  if (state.net.eMode == NET_ETHERNET) ethLogAddress(log,",
                 ALIVE + "cable=0,run=300,cable=1,run=15", dict(stored=1, up=1),   # an address again, and still on WiFi
                 lambda d, r: (r["STATE"]["wired"], d["address"]) == (0, "yes")),
                ("read also when it may not", "mayRead && !w5500Driver.read(0x2E", "!w5500Driver.read(0x2E",
                 ALIVE + "driver=0,run=60", {}, lambda d, r: d["link"] == "unknown")):
            with self.subTest(name):
                self.assertEqual(er.ETH.count(old), 1, old)
                good = self.go(script, **kw)
                self.assertTrue(judge(self.cable(good), good), "the real code")
                with tempfile.TemporaryDirectory() as tmp:
                    r = er.run(er.build(er.ETH.replace(old, new), er.NET, tmp, "v"), script, **kw)
                self.assertFalse(judge(self.cable(r), r), "the wrong variant was not seen")


class FixedAddressReplug(Base):
    """A fixed address goes back to the wire at link up. The gateway that answered before the pull still counts."""

    def test_a_chip_that_receives_nothing_after_the_replug_is_reset(self):
        for stored in (0, 1):
            with self.subTest(stored=stored):
                r = self.go(ALIVE + "fault=%d,cable=0,run=300,cable=1,run=900" % RX_STUCK, stored=stored, up=stored, static=1)
                p = [t - self.t(r, "cable=1") for t in self.pulses(r)]
                self.assertEqual(len(p), 1, "resets after the cable came back: %s\n%s" % (p, r["OUT"][-2500:]))
                self.assertLessEqual(p[0], 90)
                self.assertEqual((r["CHIP"]["last"], r["RESTART"], r["STATE"]["online"]), (SILENT, None, 1), r["OUT"][-2500:])

    def test_a_replug_on_a_wire_that_works_gets_no_reset(self):
        r = self.go(ALIVE + "cable=0,run=300,cable=1,run=1800", static=1)
        self.assertEqual((self.pulses(r), r["RESTART"], r["STATE"]["online"]), ([], None, 1), r["OUT"][-1500:])

    def test_another_gateway_starts_unarmed(self):
        r = self.go(ALIVE + "fault=%d,cable=0,run=300,othergw=1,cable=1,run=900" % RX_STUCK, stored=1, up=1, static=1)
        self.assertEqual((self.pulses(r), r["RESTART"]), ([], None), r["OUT"][-1500:])


class ArpNextToPing(Base):
    """Section 4 of ADR-382: on the wire an ARP reply of the gateway to us counts as an answer."""
    ARP = "gwpings=0,arp=1,"

    def test_a_router_that_blocks_ping_arms_the_check(self):
        for fault, trigger, within in ((RX_STUCK, SILENT, 60), (TX_STUCK, VERDICT, 9 * MIN + 30)):
            r = self.go(self.ARP + ALIVE + "fault=%d,run=900" % fault)
            self.recovered(r, "fault=%d" % fault, within, trigger)

    def test_that_router_is_an_answer(self):
        for script in (self.ARP + ALIVE, ALIVE + self.ARP):     # from the start, or ping stops after the check was armed
            with self.subTest(script):
                r = self.go(script + "run=3600")
                self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None), r["OUT"][-1500:])


class ProbeOpenAtTheReset(Base):
    """ADR-382: the normal input function is back before the interface stops, also when the reset starts during a probe."""
    WARNING = "driver stop with a probe open on the wire"

    def stops_during_a_probe(self, exe):
        def one(offset):
            r = er.run(exe, ALIVE + "run=%d,fault=%d,run=30" % (offset, LOST))
            self.assertGreaterEqual(len(self.pulses(r)), 1, r["OUT"][-1500:])
            return any(w == self.WARNING for _, w in r["BAD"])
        with ThreadPoolExecutor(4) as pool:
            return sum(pool.map(one, range(0, 900, 5)))

    def test_the_probe_is_closed_first(self):
        self.assertEqual(self.stops_during_a_probe(self.exe), 0)

    def test_without_that_step_a_reset_does_meet_an_open_probe(self):
        old = "  wifiLinkProbeAbort();\n  r.extraProbe = false;\n"
        self.assertEqual(er.NET.count(old), 1)
        exe = er.build(er.ETH, er.NET.replace(old, "  r.extraProbe = false;\n"), self.tmp.name, "noabort")
        self.assertGreater(self.stops_during_a_probe(exe), 0)


class LowMemoryOnTheWire(Base):
    """Free heap under 8192 B with a largest block of 4096 B or more: the gateway is asked all the same."""
    LOW = ALIVE + "heap=1,maxblock=4500,"

    def test_a_dead_wire_gets_its_verdict_after_8_minutes(self):
        r = self.go(self.LOW + "traffic=0,run=600")
        p = [t - self.t(r, "traffic=0") for t in self.pulses(r)]
        self.assertGreaterEqual(len(p), 1, "no verdict\n" + r["OUT"][-2500:])
        self.assertTrue(7 * MIN <= p[0] <= 9 * MIN + 10, p)     # not earlier: the silent trigger stays off at low memory
        self.assertIn(BY_VERDICT, r["OUT"])

    def test_a_gateway_that_answers_or_other_traffic_gives_none(self):
        for name, script in (("answers", "run=2400"), ("other traffic", "rest=1,gwpings=0,run=2400")):
            with self.subTest(name):
                r = self.go(self.LOW + script)
                self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"]), ([], [], None), r["OUT"][-1500:])

    def test_a_ping_that_cannot_be_made_counts_as_unanswered(self):
        r = self.go(ALIVE + "nopcb=1,traffic=0,run=600")
        p = [t - self.t(r, "traffic=0") for t in self.pulses(r)]
        self.assertGreaterEqual(len(p), 1, "no verdict\n" + r["OUT"][-2500:])
        self.assertIn(BY_VERDICT, r["OUT"])

    def test_wifi_stays_as_it_was(self):
        for step in ("heap=1,maxblock=4500", "nopcb=1"):
            r = self.go(ALIVE + "cable=0,run=300,%s,wifitraffic=0,run=1800" % step, stored=1, up=1)
            self.assertEqual((r["RESTART"], len(r["SWITCH"])), (None, 1), r["OUT"][-1500:])   # go() checks that no reconnect was forced


# The cable is out for 3 s: the driver sees it and the lease is gone, the poll of 5 s sees one sample at most, so the wire
# stays in use. The chip went silent at that moment, so no new lease arrives. Without an address there is no gateway to ping.
SHORT_DROP = ALIVE + "run=%d,stays=%d,fault=%d,cable=0,run=3,cable=1,run=1800"


class ShortDropWithoutALease(Base):
    """A field report on 2.0.0-beta.767 fits this sequence (a candidate, not a proven cause): silent for 30 minutes, no
    restart, no access point, no record. That code left the probe tick without counting when the gateway address was 0."""

    REACH = ((0, 0), (1, 1), (1, 0))      # stored, up: no network, one in reach, one that is gone

    def drop(self, exe, stays, fault, offset=0, **kw):
        r = er.run(exe, SHORT_DROP % (offset, stays, fault), **kw)
        self.assertEqual((r["PANIC"], r["BAD"]), (None, []), r["OUT"][-2500:])
        return r, self.t(r, "cable=1")

    def test_the_chip_is_reset_and_the_wire_comes_back(self):
        for fault, (stored, up), offset in itertools.product((RX_STUCK, TX_STUCK), self.REACH, range(0, 60, 7)):
            with self.subTest(fault=fault, stored=stored, up=up, offset=offset):
                r, _ = self.drop(self.exe, 0, fault, offset, stored=stored, up=up)
                self.recovered(r, "cable=1", 9 * MIN + 30, VERDICT)

    def test_when_the_reset_does_not_help(self):
        """No WiFi, or a stored network that is gone: a counted restart. WiFi in reach: the switch."""
        for fault, stored, count in itertools.product((RX_STUCK, TX_STUCK), (0, 1), (0, 1, 2)):
            with self.subTest(fault=fault, stored=stored, count=count):
                r, back = self.drop(self.exe, 1, fault, stored=stored, up=0, soft=1, count=count)
                self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
                self.assertEqual((r["RESTART"][1], r["STATE"]["count"], len(self.pulses(r)), len(r["SWITCH"])),
                                 (er.REASON, count + 1, 1, stored), r["OUT"][-2500:])
                self.assertLessEqual(r["RESTART"][0] - back, 13 * MIN)
        for fault in (RX_STUCK, TX_STUCK):
            with self.subTest("WiFi in reach", fault=fault):
                r, _ = self.drop(self.exe, 1, fault, stored=1, up=1)
                self.assertEqual((len(self.pulses(r)), len(r["SWITCH"]), r["RESTART"], r["STATE"]["online"]), (1, 1, None, 1), r["OUT"][-2500:])

    def test_a_short_drop_with_a_good_chip_gets_no_reset(self):
        r = self.go(ALIVE + "cable=0,run=3,cable=1,run=1800", stored=1, up=0)
        self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"], r["STATE"]["online"]), ([], [], None, 1), r["OUT"][-2500:])

    def test_without_the_count_nothing_happens(self):
        """The rule of beta.767, as a mutant: no reset, no switch, no restart and no access point in 30 minutes."""
        old = "    if (linkProbeWired && wifiArmedGateway != 0 && !ethHasAddress()) handleWifiProbeVerdict(false);\n"
        self.assertEqual(er.NET.count(old), 1)
        exe = er.build(er.ETH, er.NET.replace(old, ""), self.tmp.name, "nocount")
        for stored, up in self.REACH:
            with self.subTest(stored=stored, up=up):
                r, _ = self.drop(exe, 0, RX_STUCK, stored=stored, up=up)
                self.assertEqual((self.pulses(r), r["SWITCH"], r["RESTART"], r["SUM"]["ap"], r["STATE"]["verdicts"], r["STATE"]["wired"], r["STATE"]["online"]),
                                 ([], [], None, 0, 0, 1, 0), r["OUT"][-2500:])


class RecordOfAnEarlierBoot(Base):
    """The off-wire chip reset of ADR-382 may not erase a dead verdict in flash; a new dead verdict always goes in.
    Flash holds a record of boot 7, this is boot 9."""
    NO_ADDRESS = "bootnr=9,%straffic=0,boot=0,run=%d"

    def rec(self, script, **kw):
        r = er.run(self.exe, script, **kw)
        self.assertEqual((r["PANIC"], r["BAD"]), (None, []), r["OUT"][-2500:])
        return r, r.get("REC")

    def test_the_dead_verdict_of_an_earlier_boot_stays(self):
        for stored, up in ((0, 0), (1, 1), (1, 0)):
            with self.subTest(stored=stored, up=up):
                r, rec = self.rec(self.NO_ADDRESS % ("old=8,", 1200), stored=stored, up=up, soft=1, count=1)
                self.assertGreaterEqual(r["CHIP"]["resets"], 1, "the reset itself still runs")
                self.assertEqual(rec, {"first": 7, "first_probes": 8, "latest": 7, "latest_probes": 8})
                self.assertEqual(r["CHIP"]["writes"], 0)

    def test_without_an_older_verdict_the_reset_is_stored_once(self):
        for old in ("", "old=0,", "old=3,"):   # nothing, or a chip reset without a verdict
            with self.subTest(old=old):
                r, rec = self.rec(self.NO_ADDRESS % (old, 2400), stored=0, up=0)
                self.assertGreaterEqual(r["CHIP"]["resets"], 2)
                self.assertEqual(rec, {"first": 9, "first_probes": 0, "latest": 9, "latest_probes": 0})
                self.assertEqual(r["CHIP"]["writes"], 2, "the record and the chip state")

    def test_a_new_dead_verdict_replaces_an_old_one(self):
        for stored, up in ((0, 0), (1, 1)):
            with self.subTest(stored=stored, up=up):
                _, rec = self.rec("bootnr=9,old=8," + ALIVE + "traffic=0,run=900", stored=stored, up=up)
                self.assertEqual((rec["first"], rec["latest"], rec["latest_probes"]), (9, 9, 8), rec)

    def test_a_new_dead_verdict_after_the_reset_that_gave_way(self):
        # The same boot: no address at first, the reset leaves the old record alone; then the wire works and dies.
        _, rec = self.rec("bootnr=9,old=8,traffic=0,boot=0,run=120,traffic=1,run=600,traffic=0,run=900", stored=1, up=1)
        self.assertEqual((rec["first"], rec["latest"], rec["latest_probes"]), (9, 9, 8), rec)

    def test_the_verdict_of_this_boot_stays_the_latest(self):
        r, rec = self.rec("bootnr=9," + ALIVE + "traffic=0,run=900,cable=0,run=60,cable=1,run=300", stored=1, up=1)
        self.assertEqual(r["CHIP"]["last"], 4, "no off-wire reset in this run")
        self.assertEqual((rec["first"], rec["latest"], rec["latest_probes"]), (9, 9, 8), rec)

    def test_no_entry_without_a_cable_or_with_an_address_in_time(self):
        for script in ("bootnr=9,cable=0,boot=0,run=900", "bootnr=9,cable=0,boot=0,run=20,traffic=0,cable=1,run=50,traffic=1,run=900"):
            with self.subTest(script=script):
                r, rec = self.rec(script, stored=0, up=0)
                self.assertEqual((rec, r["CHIP"]["resets"], r["CHIP"]["writes"]), (None, 0, 0), r["OUT"][-2500:])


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

  // the wire is not in use: link, address, held, may read, lwIP slow, heap healthy
  { auto go = [](EthAwayWatch &w, uint32_t from, uint32_t to, bool link, bool addr, bool held, bool read, bool slow, bool heap) {
      for (uint32_t t = from; (int32_t)(t - to) <= 0; t += 5000) if (ethAwayWantsReset(w, t, link, addr, held, read, slow, heap)) return (int64_t)(uint32_t)(t - from);
      return (int64_t)-1; };
    { EthAwayWatch w = {}; check("60 s without an address", go(w, 1000, 200000, true, false, false, true, false, true) == 60000); }
    { EthAwayWatch w = {}; check("60 s over the end of millis", go(w, 0xFFFFF000u, 0x20000u, true, false, false, true, false, true) == 60000); }
    { EthAwayWatch w = {}; go(w, 0, 50000, true, false, false, true, false, true); go(w, 55000, 55000, false, false, false, true, false, true);
      check("a link down starts the 60 s again", go(w, 60000, 115000, true, false, false, true, false, true) == -1); }
    { EthAwayWatch w = {}; go(w, 0, 50000, true, false, false, true, false, true); go(w, 55000, 55000, true, true, false, true, false, true);
      check("an address starts the 60 s again", go(w, 60000, 115000, true, false, false, true, false, true) == -1); }
    { EthAwayWatch w = {}; w.ended = true; w.endedMs = 0; check("15 minutes after the last one", go(w, 0, 2000000, true, false, false, true, false, true) == 900000); }
    { EthAwayWatch w = {}; check("no device seen", !ethAwayDeviceNear(w, 0, false) && !ethAwayDeviceNear(w, 30000, false)); }
    { EthAwayWatch w = {}; const uint32_t t = 0xFFFFF000u; check("a device counts for 60 s, over the end of millis", ethAwayDeviceNear(w, t, true)
        && ethAwayDeviceNear(w, t + 59999u, false) && !ethAwayDeviceNear(w, t + 60000u, false) && !ethAwayDeviceNear(w, t + 0xFFFFFFF0u, false)); }
    { EthAwayWatch w = {}; check("a device that comes back starts the 60 s again", ethAwayDeviceNear(w, 0, true) && ethAwayDeviceNear(w, 50000, true)
        && ethAwayDeviceNear(w, 105000, false) && !ethAwayDeviceNear(w, 110000, false)); }
    { EthAwayWatch w = {}; check("a held wire", go(w, 0, 2000000, true, false, true, true, false, true) == -1); }
    { EthAwayWatch w = {}; w.stopped = true; check("a stopped driver has no link", go(w, 0, 200000, false, false, false, true, false, true) == 60000); }
    { EthAwayWatch a = {}, b = {}, c = {}; check("each gate", go(a, 0, 200000, true, false, false, false, false, true) == -1
        && go(b, 0, 200000, true, false, false, true, true, true) == -1 && go(c, 0, 200000, true, false, false, true, false, false) == -1); }
  }

  // TASK-3831: the address of the wire and what the chip says of the link
  { EthLog l = {}; ethLogAddress(l, 5, false); const bool never = l.addressLostS == 0; ethLogAddress(l, 10, true); ethLogAddress(l, 15, false);
    ethLogAddress(l, 20, false); check("the time of the loss, not of every look", never && l.addressLostS == 15 && !l.hasAddress);
    ethLogAddress(l, 25, true); check("the time stays when the address is back", l.addressLostS == 15 && l.hasAddress); }
  { EthLog l = {}; uint8_t b[ETH_LOG_PHY_BYTES] = {0}; char t[ETH_LOG_TEXT_SIZE];
    auto says = [&](const char *want) { ethLogCableText(t, sizeof(t), l); return std::string(t) == want; };
    b[0] = 0xFF; b[ETH_LOG_CHIP_ID_OFFSET] = 4; ethLogPhy(l, 30, b, true);
    check("the link of the chip", says("address=no lost=0 link=up speed=100 duplex=full read=30"));
    ethLogPhy(l, 35, b, false); check("no old value when it was not read", says("address=no lost=0 link=unknown speed=unknown duplex=unknown read=30"));
    ethLogPhy(l, 40, b, true); b[ETH_LOG_CHIP_ID_OFFSET] = 0xFF; ethLogPhy(l, 45, b, true);
    check("a chip that does not answer", says("address=no lost=0 link=unknown speed=unknown duplex=unknown read=40"));
    b[ETH_LOG_CHIP_ID_OFFSET] = 4; b[0] = 0xFB; ethLogPhy(l, 50, b, true); const bool half = says("address=no lost=0 link=up speed=100 duplex=half read=50");
    b[0] = 0xFD; ethLogPhy(l, 50, b, true); check("speed and duplex", half && says("address=no lost=0 link=up speed=10 duplex=full read=50"));
    b[0] = 0xFE; ethLogPhy(l, 55, b, true); check("speed and duplex only with a link", says("address=no lost=0 link=down speed=none duplex=none read=55"));
    l.addressLostS = l.phyReadS = 0xFFFFFFFFu; l.phyKnown = false; ethLogCableText(t, sizeof(t), l); check("the text fits", strlen(t) + 1 < sizeof(t)); }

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
    ("#define ETH_AWAY_NO_ADDRESS_MS    60000UL", "#define ETH_AWAY_NO_ADDRESS_MS    30000UL", "60 s without an address"),
    ("if (held || hasAddress || (!linkUp && !w.stopped))", "if (held || hasAddress || (!linkUp && false))", "a link down starts the 60 s again"),
    ("if (held || hasAddress || (!linkUp && !w.stopped))", "if (held || (!linkUp && !w.stopped))", "an address starts the 60 s again"),
    ("if (held || hasAddress || (!linkUp && !w.stopped))", "if (hasAddress || (!linkUp && !w.stopped))", "a held wire"),
    ("if (held || hasAddress || (!linkUp && !w.stopped))", "if (held || hasAddress || !linkUp)", "a stopped driver has no link"),
    ("  if (w.ended && (uint32_t)(nowMs - w.endedMs) < ETH_RESET_RETRY_MS) return false;\n", "", "15 minutes after the last one"),
    ("  return chipMayBeRead && !lwipSlow && heapHealthy;", "  return !lwipSlow && heapHealthy;", "each gate"),
    ("  return chipMayBeRead && !lwipSlow && heapHealthy;", "  return chipMayBeRead && heapHealthy;", "each gate"),
    ("  return chipMayBeRead && !lwipSlow && heapHealthy;", "  return chipMayBeRead && !lwipSlow;", "each gate"),
    ("  if (l.hasAddress && !has) l.addressLostS = nowS;", "  if (!has) l.addressLostS = nowS;", "the time of the loss, not of every look"),
    ("  l.phyKnown = false;\n", "", "no old value when it was not read"),
    ("answered && b[ETH_LOG_CHIP_ID_OFFSET] == 0x04", "answered", "a chip that does not answer"),
    ("(l.phycfgr & 0x02)", "(l.phycfgr & 0x04)", "speed and duplex"),
    ("speed  = !up ? \"none\" : ", "speed  = ", "speed and duplex only with a link"),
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
        # only this line keeps it over a restart: a wire that is left at a pulled cable takes no dead step
        ALIVE + "stays=1,fault=%d,run=470,cable=0,run=30" % TX_STUCK, dict(stored=1, up=1, static=1),
        lambda r: len(r["SWITCH"]) == 1 and r["STATE"]["gw"] == er.GW),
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
        "eth", ("  if (wired && ethResetBusy()) return;   //", "  if (ethResetBusy()) return;            //"), ("  //", "  //"),
        ALIVE + "stays=1,fault=3,run=600", dict(soft=1, count=3), lambda r: not r["SWITCH"]),   # the driver stands still for 15 minutes
    "MQTT is not started again": (
        "net", "    startMQTT();\n    return;\n", "    return;\n",
        ALIVE + "fault=1,run=60", {}, lambda r: r["CHIP"]["mqtt"] == 2),
    # ADR-382
    "the clocks behind the gates stand still off the wire": (
        "net", "    linkStampTick();\n    linkDriverStampTick();\n    (void)ethResetRun();\n", "    (void)ethResetRun();\n",
        NO_ADDRESS % (0, TX_STUCK, 200), dict(stored=1, up=1), lambda r: r["CHIP"]["resets"] == 1),
    "the DNS server of WiFi is not put back": (
        "eth", "    Ethernet.setDnsServerIP(IPAddress(ethReset->wifiDns));\n", "",
        NO_ADDRESS % (1, TX_STUCK, 50), dict(stored=1, up=1), lambda r: last_dns(r) == 9),
    "the DNS server of an earlier WiFi connection": (
        "net", "      ethForgetWifiDns();       // TASK-3740\n", "",
        ALIVE + "stays=1,fault=5,cable=0,run=300,wifidns=11,run=60,cable=1,run=50", dict(stored=1, up=1), lambda r: last_dns(r) == 11),
    "a driver that runs again still counts as stopped": (
        "net", "  r.away.stopped = stopped;   //", "  if (stopped) r.away.stopped = true;   //",
        PARKED_AND_BACK + "run=900", dict(soft=1, count=3),
        lambda r: not [t for t, w in r["DRV"] if w == "pulse" and t > er.at(r, "cable=0")[0]]),
    "a restart with good registers": (
        "net", "r.away.restart = (r.away.stopped || chipBad) && ", "r.away.restart = ",
        NEVER_ADDRESS % (1, TX_STUCK, 300) + ",clients=1,run=1", {}, lambda r: "restart is due" not in r["OUT"]),
    "a driver that does not start counts as good": (
        "net", "    r.away.restart = ethAwayMayRestart() && (r.away.stopped || ethChipTake(linkUp).bad != 0);", "    r.away.restart = false;",
        DEAD_NEVER + "run=300", {}, lambda r: r["RESTART"] is not None),
    "the registers are not read again": (
        "net", "    r.away.restart = ethAwayMayRestart() && (r.away.stopped || ethChipTake(linkUp).bad != 0);\n", "",
        BAD_NEVER + "clients=1,run=100,reg=%d,clients=0,run=300" % (0x2E << 8 | 0xF8), {}, lambda r: r["RESTART"] is None),
    "a restart under a connected device": (
        "net", "if (r.away.restart && mayRead && !deviceNear) {", "if (r.away.restart && mayRead) {",
        DEAD_BACK + "clients=1,run=300", {}, lambda r: r["RESTART"] is None),
    "a restart the moment the device leaves": (
        "net", "  const bool deviceNear = ethAwayDeviceNear(r.away, now, WiFi.softAPgetStationNum() != 0);", "  const bool deviceNear = WiFi.softAPgetStationNum() != 0;",
        DEAD_BACK + "clients=1,run=600,clients=0,run=45", {}, lambda r: r["RESTART"] is None),
    "an open portal without a device holds the restart": (
        "net", "r.away.restart && mayRead && ", "r.away.restart && mayRead && s_wifiPortal == nullptr && ",
        "link=0,boot=0,run=60,stays=1,fault=3,run=1800", {}, lambda r: r["RESTART"] is not None),
    "a stored network that is not connected gives no restart": (
        "net", "  return WiFi.status() != WL_CONNECTED && !restartNeedsPowerCut()", "  return !wifiCredsStored && !restartNeedsPowerCut()",
        DEAD_BACK + "run=300", dict(stored=1, up=0), lambda r: r["RESTART"] is not None),
    "WiFi is not looked at again before the restart": (
        "net", "    r.away.restart = ethAwayMayRestart() && (", "    r.away.restart = (",
        DEAD_BACK + "clients=1,run=300,wifiup=1,run=60,clients=0,run=300", dict(stored=1, up=0), lambda r: r["RESTART"] is None),
    "a restart while WiFi is connected": (
        # at the end of the reset and right before the restart; without the check in ethAwayMayRestart() itself the reset does not start
        "net", ("  r.away.restart = (r.away.stopped || chipBad) && ethAwayMayRestart();", "    r.away.restart = ethAwayMayRestart() && ("),
        ("  r.away.restart = (r.away.stopped || chipBad);", "    r.away.restart = ("),
        DEAD_BACK + "run=300", dict(stored=1, up=1), lambda r: r["RESTART"] is None),
    "a restart while WiFi is connected, for a cable that never worked": (
        "net", "  return WiFi.status() != WL_CONNECTED && !restartNeedsPowerCut() && g_rtcEthDead", "  return !restartNeedsPowerCut() && g_rtcEthDead",
        DEAD_NEVER + "run=300", dict(stored=1, up=1), lambda r: r["RESTART"] is None),
    "a restart over the cap": (
        "net", "  return WiFi.status() != WL_CONNECTED && !restartNeedsPowerCut() && g_rtcEthDead.count < WIFI_DEAD_RESTART_CAP;", "  return WiFi.status() != WL_CONNECTED && !restartNeedsPowerCut();",
        DEAD_BACK + "run=300", dict(soft=1, count=3), lambda r: r["RESTART"] is None),
    "a restart on a board that hangs": (
        "net", "  return WiFi.status() != WL_CONNECTED && !restartNeedsPowerCut() && g_rtcEthDead", "  return WiFi.status() != WL_CONNECTED && g_rtcEthDead",
        "powercut=1," + DEAD_BACK + "run=300", {}, lambda r: r["RESTART"] is None),
    "a reset off the wire ends like one on the wire": (
        "net", "  if (!linkProbeWired) { ethAwayEnded(result); return; }\n", "",
        NO_ADDRESS % (1, TX_STUCK, 700), dict(stored=1, up=1), lambda r: r["CHIP"]["resets"] == 1),
    "the gateway is not kept over a pulled cable": (
        "net", "  wifiArmedGateway     = kept;\n", "",
        ALIVE + "fault=4,cable=0,run=300,cable=1,run=200", dict(static=1), lambda r: r["CHIP"]["resets"] == 1),
    "another gateway is armed": (
        "net", " || linkProbeWiredGateway() != kept) return;", ") return;",
        ALIVE + "fault=4,cable=0,run=300,othergw=1,cable=1,run=50", dict(static=1), lambda r: "same gateway as before" not in r["OUT"]),
    "no ping on the wire at low memory": (
        "net", "!(linkProbeWired && platformMaxFreeBlock() >= WIFI_STARVED_MAXBLOCK)", "true",
        LowMemoryOnTheWire.LOW + "traffic=0,run=600", {}, lambda r: BY_VERDICT in r["OUT"]),
    "WiFi pings at low memory too": (
        "net", "!(linkProbeWired && platformMaxFreeBlock() >= WIFI_STARVED_MAXBLOCK)", "!(platformMaxFreeBlock() >= WIFI_STARVED_MAXBLOCK)",
        ALIVE + "cable=0,run=300,heap=1,maxblock=4500,wifitraffic=0,run=900", dict(stored=1, up=1), lambda r: r["SUM"]["forced"] == 0),
    "a ping without memory is skipped on the wire": (
        "net", "  if (linkProbeWired) handleWifiProbeVerdict(false);\n  else if (", "  if (",
        ALIVE + "nopcb=1,traffic=0,run=600", {}, lambda r: BY_VERDICT in r["OUT"]),
    "the wire counts as up during the reset": (
        "hdr", "return !ethResetBusy();", "return true;",
        ALIVE + "fault=1,run=60", {}, lambda r: not r["BAD"]),
}


def last_dns(r):
    return [int(ln.split("|")[2]) for ln in r["OUT"].splitlines() if ln.startswith("DNS|")][-1]


class GlueMutants(Base):
    def test_every_mutant_is_seen(self):
        def one(item):
            i, (name, (where, old, new, script, kw, holds)) = item
            src = {"eth": er.ETH, "net": er.NET, "hdr": er.HDR}
            if not holds(er.run(self.exe, script, **kw)):
                return name + ": the real code does not hold"
            for a, b in zip(old, new) if isinstance(old, tuple) else [(old, new)]:
                if src[where].count(a) != 1:
                    return "%s: text found %d times" % (name, src[where].count(a))
                src[where] = src[where].replace(a, b)
            folder = Path(self.tmp.name) / ("g%d" % i)
            folder.mkdir()
            exe = er.build(src["eth"], src["net"], str(folder), "m", src["hdr"])
            return name + ": not seen" if holds(er.run(exe, script, **kw)) else None
        with ThreadPoolExecutor(4) as pool:
            self.assertEqual([w for w in pool.map(one, enumerate(GLUE_MUTANTS.items())) if w], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
