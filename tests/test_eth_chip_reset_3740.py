#!/usr/bin/env python3
"""TASK-3740 (ADR-372): the W5500 is reset and set up again in place, before WiFi or a gateway restart.

The program of test_eth_dead_recovery_3628.py: the REAL Ethernet.ino, networkStuff.ino and EthChipReset.h run against a
model of the chip, the ESP-IDF driver, its event queue and the interface that lwIP holds. A second START without a handled
STOP ends the model with "netif already added", the panic of the bench. A scenario is a script ("boot=0,run=300,fault=1").

Red on the code before this task: no reset is ever given, so the first step after a loss is WiFi or a restart.

Not covered: the real chip, SPI bus, driver task and lwIP. Bench without a cable: a stop that fails, and the time one
loop pass takes. With a cable (tester): 20 resets in a row, a healthy wire for 60 minutes, DHCP, .local, a router reboot.

Run: python tests/test_eth_chip_reset_3740.py
"""
import sys
import tempfile
import unittest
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
        r = self.go(ALIVE + ",".join(["fault=%d,run=200" % RX_STUCK] * 6))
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


if __name__ == "__main__":
    unittest.main(verbosity=2)
