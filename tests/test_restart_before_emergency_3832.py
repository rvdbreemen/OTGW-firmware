#!/usr/bin/env python3
"""TASK-3832 (ADR-400): a cable that is back without an address gets one restart before the emergency network opens.

The program of test_eth_dead_recovery_3628.py: the REAL Ethernet.ino, networkStuff.ino and EthChipReset.h run against a
model of the chip, the driver, lwIP and WiFi. "Emergency network" is the setup portal (no WiFi stored) or the access point.

Class Order holds AC1 to AC4; it is red on 3ede088df (OTGW_ETH_INO, OTGW_NETWORK_INO and OTGW_FW_DIR point at old code).
Class PutBack (TASK-3851, ADR-404) holds a cable that was judged dead and is put back; it is red on b0f54be87.
Class AddressFlag is about the "has an address" flag that ESP-IDF clears 120 s late when the link stays up.
Class Variants breaks the code in one place at a time; each variant must turn its check red.

Not covered: a real W5500, a real router, and how long a real start takes. Our bench has no gateway with a cable.

Run: python tests/test_restart_before_emergency_3832.py
"""
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_eth_dead_recovery_3628 as er  # noqa: E402
from test_eth_chip_reset_3740 import ALIVE, BACK_REASON as REASON, MIN, TX_STUCK, Base  # noqa: E402

HOUR = 3600
RULES = er.dl.FW_DIR / "EthChipReset.h"
SILENT = ALIVE + "stays=1,fault=%d," % TX_STUCK            # good registers, frames come in, nothing goes out: no address
OUT_40 = SILENT + "cable=0,run=40,cable=1,"
OUT_20 = SILENT + "cable=0,run=20,cable=1,"
UNSTABLE = SILENT + "cable=0,run=4,cable=1,run=4," * 3     # three losses inside 30 s, and the link stays up after it
STARVED = ALIVE + "stays=1,fault=%d,cable=0,run=40,heap=1,cable=1," % TX_STUCK
FLAPS = "cable=0,run=3,cable=1,run=7,"                     # down for a moment, back, and an address 2 s later
WIRE_START = "boot=0,wireword=1,run=300,"                    # a start on the cable: WiFi has not run yet (TASK-3339)
DEAD = ALIVE + "traffic=0,"                                 # the link stays up and nothing answers: judged dead, then the stored WiFi
BLINK = "link=0,link=1"                                     # out and in between two checks of the driver and of the loop
LEASE_GONE = ALIVE + "traffic=0,lease=0,"                  # the router hands out nothing any more, the link stays up


def for_the_cable(r):
    """Did the unit restart for the cable? With starved memory WiFi has its own restart, after ten failed attempts."""
    return bool(r["RESTART"]) and r["RESTART"][1] == REASON


def opened(r):
    """The emergency network opened: the access point or the portal after a lost cable."""
    return r["SUM"]["ap"] + sum(e == "start_wifi" for _, e in r["EV"])


def judged_dead(exe):
    """A run in which nobody touches the dead cable, and the seconds from "traffic=0" to just after the switch to WiFi."""
    r = er.run(exe, DEAD + "run=1800", stored=1)
    assert r["SWITCH"], "no dead verdict\n" + r["OUT"][-2500:]
    return r, int(r["SWITCH"][0]["t"] - er.at(r, "traffic=0")[0]) + 1


class Cases(Base):
    def back(self, r, nth=-1):
        return self.t(r, "cable=1", nth)

    def restart_at(self, r, low, high, count=1):
        self.assertIsNotNone(r["RESTART"], "no restart\n" + r["OUT"][-3000:])
        self.assertEqual((r["RESTART"][1], r["STATE"]["count"]), (REASON, count), r["OUT"][-3000:])
        after = r["RESTART"][0] - self.back(r)
        self.assertTrue(low <= after <= high, "restart %d s after the cable came back\n%s" % (after, r["OUT"][-3000:]))


class Order(Cases):
    def test_ac1_stored_wifi_out_of_reach(self):
        r = self.go(OUT_40 + "run=600", stored=1)
        self.restart_at(r, 100, 150)
        self.assertNotIn("entering AP fallback", r["OUT"])
        p = [t - self.back(r) for t in self.pulses(r)]
        self.assertEqual(len(p), 1, p)
        self.assertTrue(58 <= p[0] <= 75, p)
        self.assertEqual(r["STATE"]["step"], 2, "no record of the restart")
        self.assertEqual(r["STATE"]["skip"], 0, "marked: the next start would keep the emergency network closed")
        after = self.go("traffic=0,boot=0,run=600", stored=1, soft=1, count=1)     # the start that follows
        self.assertEqual((after["RESTART"], after["SUM"]["ap"]), (None, 1), after["OUT"][-2500:])

    def test_ac2_nothing_stored(self):
        r = self.go(OUT_20 + "run=600")
        self.restart_at(r, 100, 150)
        portal = [t for t, e in r["EV"] if e == "start_wifi"]
        self.assertEqual(len(portal), 1, r["OUT"][-2500:])
        self.assertLess(portal[0], self.back(r), "the portal opens while the cable is out")

    def test_ac3_an_unstable_cable(self):
        for stored in (0, 1):
            with self.subTest(stored=stored):
                r = self.go(UNSTABLE + "run=600", stored=stored)
                self.restart_at(r, 60, 150)
                self.assertNotIn("start_wifi", [e for _, e in r["EV"]], r["OUT"][-2500:])
                self.assertNotIn("entering AP fallback", r["OUT"])

    def test_ac4_low_memory(self):
        for name, script in (("all the time", "run=600"), ("memory back at 2.5 minutes", "run=150,heap=0,run=600")):
            for stored in (0, 1):
                with self.subTest(name, stored=stored):
                    r = self.go(STARVED + script, stored=stored)
                    self.restart_at(r, 178, 192)
                    self.assertEqual(self.pulses(r), [], "a reset that came too late")


class Ends(Cases):
    """How the wait ends without a restart, and when there is none at all."""

    def test_ac5_no_second_restart(self):
        for stored in (0, 1):
            for fault in (0, TX_STUCK):
                r = self.go("stays=1,fault=%d,traffic=0,boot=0,run=%d" % (fault, 24 * HOUR), stored=stored, soft=1, count=1)
                self.assertEqual((r["RESTART"], r["STATE"]["count"]), (None, 1), r["OUT"][-2500:])
                self.assertEqual(r["SUM"]["ap"] + r["STATE"]["portal"], 1, "no emergency network")

    def test_ac6_the_attempts_run_out_during_the_reset_or_with_a_stopped_driver(self):
        for name, script in (("reset runs", OUT_40), ("driver stopped", ALIVE + "stays=1,fault=%d,cable=0,run=40,startfails=9,cable=1," % TX_STUCK)):
            with self.subTest(name):
                r = self.go(script + "run=600", stored=1)
                self.restart_at(r, 60, 150)
                self.assertNotIn("entering AP fallback", r["OUT"])

    def test_ac6_a_stopped_driver_and_a_device(self):
        """The link reads down for ever then. The portal was open, and the restart follows when the device has left."""
        r = self.go(ALIVE + "stays=1,fault=%d,cable=0,run=20,startfails=9,clients=1,cable=1,run=300,clients=0,run=90" % TX_STUCK)
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(54 <= r["RESTART"][0] - self.t(r, "clients=0") <= 66)

    def test_ac7_the_address_comes_back_while_the_network_waits(self):
        for wait in (20, 50, 80):
            r = self.go(OUT_40 + "run=%d,stays=0,fault=0,cable=0,run=3,cable=1,run=600" % wait, stored=1)
            self.assertEqual((r["RESTART"], r["STATE"]["wired"], r["SUM"]["ap"]), (None, 1, 0), r["OUT"][-2500:])

    def test_ac7_a_link_that_keeps_dropping(self):
        """Never 30 s steady, always an address again: open at 3 minutes, and no restart."""
        r = self.go(ALIVE + "cable=0,run=40,cable=1,run=7," + FLAPS * 60, stored=1)
        self.assertEqual((r["RESTART"], r["SUM"]["ap"]), (None, 1), r["OUT"][-2500:])
        at = [t for t, m in r["LOG"] if "entering AP fallback" in m][0] - self.t(r, "cable=1")
        self.assertTrue(175 <= at <= 200, at)

    def test_the_address_goes_for_good_after_a_link_that_kept_dropping(self):
        """The network is open by then; the restart still comes, 60 s after the last address, and not under a device."""
        script = ALIVE + "cable=0,run=40,cable=1,run=7," + FLAPS * 20 + "traffic=0,lease=0,run=1,clients=%d,run=300"
        r = self.go(script % 0, stored=1)
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(55 <= r["RESTART"][0] - self.t(r, "lease=0") <= 75, r["OUT"][-2500:])
        self.assertIsNone(self.go(script % 1, stored=1)["RESTART"])

    def test_a_cable_that_keeps_dropping_for_hours_restarts_at_most_three_times(self):
        """An address after each start, then drops, then none: only the count of ADR-364 ends it."""
        script = ALIVE + "cable=0,run=40,cable=1,run=7," + FLAPS * 20 + "traffic=0,lease=0,run=%d"
        for count in (0, 1, 2):
            r = self.go(script % 600, stored=1, soft=1, count=count)
            self.assertEqual((r["RESTART"] is not None, r["STATE"]["count"]), (True, count + 1), r["OUT"][-2500:])
        r = self.go(script % (6 * HOUR), stored=1, soft=1, count=3)
        self.assertEqual((r["RESTART"], r["STATE"]["count"], r["SUM"]["ap"]), (None, 3, 1), r["OUT"][-2500:])

    def test_a_cable_that_keeps_dropping_for_two_simulated_hours(self):
        """ADR-400, Verification. First with an address after each drop, 720 drops: no restart, the network opens once and stays.
        Then two hours in which the address also stays away for minutes: one restart per start, none once the count is 3."""
        r = self.go(ALIVE + "cable=0,run=40,cable=1,run=7," + FLAPS * 720, stored=1)
        self.assertEqual((r["RESTART"], r["STATE"]["count"], r["SUM"]["ap"]), (None, 0, 1), r["OUT"][-2500:])
        hours = ALIVE + "cable=0,run=40,cable=1,run=7," + (FLAPS * 3 + "traffic=0,lease=0,run=270,traffic=1,lease=1,") * 24
        for count in (0, 1, 2):
            r = self.go(hours, stored=1, soft=1, count=count)
            self.assertEqual((r["RESTART"] is not None, r["STATE"]["count"]), (True, count + 1), r["OUT"][-2500:])
        r = self.go(hours, stored=1, soft=1, count=3)
        self.assertEqual((r["RESTART"], r["STATE"]["count"], r["SUM"]["ap"]), (None, 3, 1), r["OUT"][-2500:])

    def test_ac8_the_cable_stays_out(self):
        r = self.go(ALIVE + "cable=0,run=%d" % (2 * HOUR))
        self.assertEqual((r["RESTART"], r["STATE"]["portal"]), (None, 1), r["OUT"][-2500:])
        self.assertLessEqual([t for t, e in r["EV"] if e == "start_wifi"][0] - self.t(r, "cable=0"), 14)
        r = self.go(ALIVE + "cable=0,run=%d" % (2 * HOUR), stored=1)
        self.assertEqual((r["RESTART"], r["SUM"]["ap"]), (None, 1), r["OUT"][-2500:])
        self.assertLessEqual([t for t, m in r["LOG"] if "entering AP fallback" in m][0] - self.t(r, "cable=0"), 80)

    def test_the_cable_goes_out_again_while_the_network_waits(self):
        r = self.go(OUT_40 + "run=50,cable=0,run=600", stored=1)
        self.assertEqual((r["RESTART"], r["SUM"]["ap"]), (None, 1), r["OUT"][-2500:])
        self.assertIn("the emergency network opens now: the cable is out", r["OUT"])

    def test_ac9_address_or_wifi_back_just_before_the_restart(self):
        due = self.go(STARVED + "run=600", stored=1)
        left = due["RESTART"][0] - self.back(due)
        for before in (12, 7, 3):
            r = self.go(STARVED + "run=%d,wifiup=1,run=600" % (left - before), stored=1)
            self.assertEqual(r["RESTART"], None, "WiFi was back %d s before\n%s" % (before, r["OUT"][-2500:]))
            r = self.go(STARVED + "run=%d,stays=0,fault=0,run=600" % (left - before), stored=1)
            self.assertEqual((r["RESTART"], r["STATE"]["wired"]), (None, 1), "the address was back %d s before\n%s" % (before, r["OUT"][-2500:]))

    def test_ac10_no_restart_possible(self):
        for name, first, count in (("count 3", "", 3), ("power cut board", "powercut=1,", 0)):
            for stored in (0, 1):
                with self.subTest(name, stored=stored):
                    r = self.go(first + UNSTABLE + "run=%d" % HOUR, stored=stored, soft=1, count=count)
                    self.assertIsNone(r["RESTART"], r["OUT"][-2500:])
                    self.assertEqual(opened(r), 1, r["OUT"][-2500:])
                    self.assertNotIn("the emergency network waits", r["OUT"])
                    self.assertGreaterEqual(len(self.pulses(r)), 3, "the tries every 15 minutes of ADR-382 are gone")

    def test_ac11_a_device_on_the_portal(self):
        r = self.go(OUT_20 + "clients=1,run=900,clients=0,run=90")
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(54 <= r["RESTART"][0] - self.t(r, "clients=0") <= 66, r["OUT"][-2500:])

    def test_no_portal_setting(self):
        r = self.go(OUT_40 + "run=600", stored=1, noportal=1)
        self.restart_at(r, 100, 150)
        self.assertEqual(r["SUM"]["ap"], 0)

    def test_a_cable_judged_dead_keeps_its_own_steps(self):
        r = self.go(ALIVE + "traffic=0,run=1800", stored=1, up=1)
        self.assertEqual((r["RESTART"], r["STATE"]["held"]), (None, 1), r["OUT"][-2500:])
        r = self.go(DEAD + "run=1500,wifiup=0,wifidrop=1,run=900", stored=1, up=1)
        self.assertNotIn("before the emergency network opens", r["OUT"])


class PutBack(Cases):
    """TASK-3851 (ADR-404): judged dead, the stored WiFi out of reach, and somebody pulls the cable and puts it back."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.untouched, cls.verdict = judged_dead(cls.exe)

    def put_back(self, after, out, tail="run=900", **kw):
        """after: seconds between the verdict and the pull. out: script of the pull and the return."""
        return self.go(DEAD + "run=%d,stays=1,fault=%d,%s,%s" % (self.verdict + after, TX_STUCK, out, tail), **dict(dict(stored=1), **kw))

    def one_restart(self, r, low, high, step="cable=1"):
        self.assertIsNotNone(r["RESTART"], "no restart\n" + r["OUT"][-3000:])
        self.assertEqual((r["RESTART"][1], r["STATE"]["count"]), (REASON, 1), r["OUT"][-3000:])
        after = r["RESTART"][0] - self.t(r, step, -1)
        self.assertTrue(low <= after <= high, "restart %d s after the cable was put back\n%s" % (after, r["OUT"][-3000:]))
        self.assertNotIn("entering AP fallback", r["OUT"])
        self.assertNotIn("start_wifi", [e for _, e in r["EV"]])

    def test_ac1_out_and_in_within_a_minute(self):
        for after, out in ((2, 10), (5, 25), (20, 20), (35, 10)):
            with self.subTest(after=after, out=out):
                self.one_restart(self.put_back(after, "cable=0,run=%d,cable=1" % out), 100, 192)

    def test_ac2_so_short_that_no_check_saw_it(self):
        """Only the event tells. The clock starts at the return, not at the verdict: with little memory there is no chip reset, so
        the restart comes at 3 minutes. At five places between two checks."""
        for after in (31, 32, 33, 34, 35):
            with self.subTest(after=after):
                self.one_restart(self.put_back(after, "heap=1," + BLINK), 175, 192, "link=1")

    def test_ac2_with_a_chip_reset_first(self):
        r = self.put_back(33, BLINK)
        self.one_restart(r, 58, 192, "link=1")
        self.assertEqual(len([p for p in self.pulses(r) if p > self.t(r, "link=1")]), 1, "the chip was not reset first")

    def test_ac3_a_cable_that_nobody_touches(self):
        r = self.untouched
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertEqual((r["RESTART"][1], r["STATE"]["count"], r["STATE"]["held"]), ("Ethernet: link up but no traffic", 1, 1), r["OUT"][-2500:])
        self.assertTrue(40 <= r["RESTART"][0] - r["SWITCH"][0]["t"] <= 100, r["OUT"][-2500:])

    def test_ac4_wifi_is_connected(self):
        r = self.go(DEAD + "run=1500,stays=1,fault=%d,cable=0,run=20,cable=1,run=%d" % (TX_STUCK, HOUR), stored=1, up=1)
        self.assertEqual((r["RESTART"], r["STATE"]["online"], r["STATE"]["held"]), (None, 1, 0), r["OUT"][-2500:])

    def test_ac4_the_cable_gets_an_address(self):
        r = self.go(DEAD + "run=%d,cable=0,run=20,traffic=1,cable=1,run=900" % (self.verdict + 10), stored=1)
        self.assertEqual((r["RESTART"], r["STATE"]["wired"], r["SUM"]["ap"]), (None, 1, 0), r["OUT"][-2500:])

    def test_ac4_the_limit(self):
        for count, restarts in ((2, True), (3, False)):
            r = self.put_back(10, "cable=0,run=20,cable=1", "run=%d" % HOUR, soft=1, count=count)
            self.assertEqual((r["RESTART"] is not None, r["STATE"]["count"]), (restarts, 3), r["OUT"][-2500:])
        self.assertEqual(r["SUM"]["ap"], 1, "no emergency network")

    def test_ac4_not_a_second_time(self):
        """The start after it: the cable never worked in this start."""
        r = self.go("stays=1,fault=%d,traffic=0,boot=0,run=%d" % (TX_STUCK, 2 * HOUR), stored=1, soft=1, count=1)
        self.assertEqual((r["RESTART"], r["STATE"]["count"], r["SUM"]["ap"]), (None, 1, 1), r["OUT"][-2500:])

    def test_ac4_the_cable_stays_out(self):
        r = self.go(DEAD + "run=%d,cable=0,run=%d" % (self.verdict + 10, HOUR), stored=1)
        self.assertFalse(for_the_cable(r), r["OUT"][-2500:])

    def test_wifi_that_goes_later(self):
        """Judged dead, put back without an address while WiFi works. An hour later WiFi goes: the same as for any other cable."""
        r = self.go(DEAD + "run=1500,stays=1,fault=%d,cable=0,run=20,cable=1,run=%d,wifiup=0,wifidrop=1,run=900" % (TX_STUCK, HOUR), stored=1, up=1)
        self.assertTrue(for_the_cable(r), r["OUT"][-2500:])
        self.assertTrue(40 <= r["RESTART"][0] - self.t(r, "wifiup=0") <= 200, r["OUT"][-2500:])


class WifiInUse(Cases):
    """The clocks stand at zero while WiFi is connected."""
    LONG = SILENT + "cable=0,run=300,cable=1,run=%d," % (2 * HOUR)

    def test_a_short_drop_of_wifi_gives_no_restart(self):
        for at in (0, 200, 420, 640, 860):          # also around the reset that comes every 15 minutes
            r = self.go(self.LONG + "run=%d,wifidns=9,run=900" % at, stored=1, up=1)
            self.assertEqual((r["RESTART"], r["STATE"]["online"], r["SUM"]["ap"]), (None, 1, 0), r["OUT"][-2500:])

    def test_a_chip_reset_that_ends_during_a_short_drop_gives_no_restart(self):
        """ADR-400, Verification. The same run without a drop says when a reset ends; then WiFi is away from 2 s before that."""
        def ends(r):
            return [t for t, m in r["LOG"] if "chip reset without a wired address" in m]
        r = self.go(self.LONG + "run=1100", stored=1, up=1)
        start = self.t(r, "cable=1") + 2 * HOUR
        end = [t for t in ends(r) if t > start + 5]
        self.assertTrue(end, "no reset ended in the last 1100 s\n" + r["OUT"][-2500:])
        r = self.go(self.LONG + "run=%d,wifidns=9,run=900" % (int(end[0] - start) - 2), stored=1, up=1)
        drop = self.t(r, "wifidns=9")
        self.assertTrue(any(drop <= t <= drop + 5 for t in ends(r)), "the reset did not end during the drop\n" + r["OUT"][-2500:])
        self.assertEqual((r["RESTART"], r["STATE"]["online"], r["SUM"]["ap"]), (None, 1, 0), r["OUT"][-2500:])

    def test_a_wifi_that_stays_away_gives_the_restart(self):
        r = self.go(self.LONG + "wifiup=0,wifidrop=1,run=900", stored=1, up=1)
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(40 <= r["RESTART"][0] - self.t(r, "wifiup=0") <= 200, r["OUT"][-2500:])

    def test_a_wifi_that_comes_for_10_s_changes_nothing(self):
        """Connected 9 s after "wifiup=1" and gone 10 s later, every 2 minutes. At 3 minutes it is there for a moment, or not."""
        for first in (110, 160, 172):
            r = self.go(STARVED + "run=%d,wifiup=1,run=11,wifiup=0,wifidrop=1,run=109," % first
                        + "wifiup=1,run=11,wifiup=0,wifidrop=1,run=109", stored=1)
            self.restart_at(r, 178, 205)

    def test_a_wifi_that_held_for_a_minute_starts_the_clocks_again(self):
        r = self.go(STARVED + "run=60,wifiup=1,run=90,wifiup=0,wifidrop=1,run=400", stored=1)
        self.assertIsNotNone(r["RESTART"], r["OUT"][-2500:])
        self.assertTrue(170 <= r["RESTART"][0] - self.t(r, "wifiup=0") <= 192, r["OUT"][-2500:])

    def test_a_cable_that_goes_out_just_before_the_restart(self):
        """The link is looked at at the restart itself, so also before the second check in a row without a link (5 s apart)."""
        low = self.go(STARVED + "run=600", stored=1)
        self.assertTrue(for_the_cable(low), low["OUT"][-2500:])
        due = low["RESTART"][0] - er.at(low, "cable=1")[0]
        for before in (2, 4, 6, 9, 12):
            r = self.go(STARVED + "run=%d,cable=0,run=600" % (due - before), stored=1)
            self.assertFalse(for_the_cable(r), "%d s before\n%s" % (before, r["OUT"][-2500:]))


class StartOnTheCable(Cases):
    """TASK-3339 and this task together: after a start on the cable WiFi starts for the first time when the cable is left."""
    def started(self, r):
        return [t for t, e in r["EV"] if e == "start_wifi"]

    def test_a_lost_cable_starts_wifi(self):
        for stored in (0, 1):
            r = self.go(WIRE_START + "cable=0,run=60", stored=stored)
            self.assertEqual(len(self.started(r)), 1, r["OUT"][-2500:])
            self.assertLessEqual(self.started(r)[0] - self.t(r, "cable=0"), 20)

    def test_a_cable_with_a_link_and_no_address(self):
        """Left as unstable with the link up: a stored network is tried at once, the portal waits for the restart."""
        lost = WIRE_START + "stays=1,fault=%d," % TX_STUCK + "cable=0,run=4,cable=1,run=4," * 3
        r = self.go(lost + "run=30", stored=1)
        self.assertEqual(len(self.started(r)), 1, r["OUT"][-2500:])
        r = self.go(lost + "run=600", stored=0)
        self.restart_at(r, 60, 150)
        self.assertEqual(self.started(r), [], r["OUT"][-2500:])

    def test_the_order_to_start_wifi_outlives_a_return_to_the_cable(self):
        """The portal waits, the address comes back, the cable is in use again, and then it goes for good."""
        r = self.go(WIRE_START + "stays=1,fault=%d," % TX_STUCK + "cable=0,run=4,cable=1,run=4," * 3
                    + "run=10,stays=0,fault=0,cable=0,run=3,cable=1,run=120,run=1", stored=0)
        self.assertEqual((r["STATE"]["wired"], self.started(r)), (1, []), "not back on the cable\n" + r["OUT"][-2500:])
        r = self.go(WIRE_START + "stays=1,fault=%d," % TX_STUCK + "cable=0,run=4,cable=1,run=4," * 3
                    + "run=10,stays=0,fault=0,cable=0,run=3,cable=1,run=120,cable=0,run=30", stored=0)
        self.assertEqual(len(self.started(r)), 1, r["OUT"][-2500:])
        self.assertLessEqual(self.started(r)[0] - self.t(r, "cable=0", -1), 20)


class AddressFlag(Cases):
    def test_the_minute_check_counts_from_the_first_minute(self):
        r = self.go(LEASE_GONE + "run=700", stored=1, up=1)
        first = [t for t, w in r["DRV"] if w == "pulse"][1:]
        self.assertTrue(first and first[0] - self.t(r, "lease=0") <= 8 * MIN + 10, (first, r["OUT"][-2500:]))

    def test_an_address_that_comes_and_goes_with_the_link_up(self):
        """It is gone at once for us, though the flag stays on for 120 s: not back on the cable, and the clock goes on."""
        r = self.go(STARVED + "run=15,stays=0,fault=0,run=8,traffic=0,lease=0,run=400", stored=1)
        self.restart_at(r, 178, 192)
        self.assertEqual(r["STATE"]["wired"], 0)

    def test_an_address_that_is_away_at_one_check(self):
        r = self.go(ALIVE + "lease=0,run=61,lease=1,run=1800", stored=1, up=1)
        self.assertEqual((self.pulses(r), r["RESTART"], len(r["SWITCH"]), r["STATE"]["wired"]), ([], None, 0, 1), r["OUT"][-2500:])

    def test_a_fixed_address_works_as_before(self):
        for stored in (0, 1):
            r = self.go(ALIVE + "cable=0,run=40,cable=1,run=600", stored=stored, static=1)
            self.assertEqual((r["RESTART"], r["STATE"]["wired"]), (None, 1), r["OUT"][-2500:])


# name: (file, old, new, script, arguments, what the good code does). A script that is a function gets the number of seconds
# from the return of the cable to the restart at low memory, so that it can act at the check right before it. VERDICT stands for the
# seconds until a cable without traffic is judged dead.
VARIANTS = {
    "a stored network waits too after a start on the cable": (
        "net", "    if (!wifiCredsStored && ethEmergencyWaits()) return;", "    if (ethEmergencyWaits()) return;",
        WIRE_START + "stays=1,fault=%d," % TX_STUCK + "cable=0,run=4,cable=1,run=4," * 3 + "run=30", dict(stored=1), lambda r: "start_wifi" in [e for _, e in r["EV"]]),
    "a wire in use forgets that WiFi never started": (
        "net", "    linkProbeWired = wired;\n", "    linkProbeWired = wired;\n    if (wired) wifiBootConnectPending = 0;\n",
        WIRE_START + "cable=0,run=60", dict(stored=1), lambda r: "start_wifi" in [e for _, e in r["EV"]]),
    "nothing noted when the wire is left": (
        "net", "      w.left = !wired && !ethWireIsHeld();\n", "      w.left = false;\n",
        OUT_40 + "run=600", dict(stored=1), lambda r: for_the_cable(r)),
    "a held wire counts as left": (
        "net", "w.left = !wired && !ethWireIsHeld();", "w.left = !wired;",
        DEAD + "run=1500,wifiup=0,wifidrop=1,run=900", dict(stored=1, up=1), lambda r: not r["RESTART"]),
    "a dead cable that is put back stays dead": (
        "eth", "  if (ethReset) ethAwayPutBack(ethReset->away);", "",
        DEAD + "run=VERDICT,run=10,cable=0,run=10,cable=1,run=900", dict(stored=1), lambda r: for_the_cable(r)),
    "the clock goes on from the verdict": (
        "rules", "  w.left = true;\n  w.back = w.resetCounts = w.failed = w.addressSeen = false;\n", "  w.left = true;\n",
        DEAD + "run=VERDICT,run=33,heap=1," + BLINK + ",run=900", dict(stored=1), lambda r: for_the_cable(r) and r["RESTART"][0] - er.at(r, "link=1")[0] >= 175),
    "the restart of a dead cable also comes after the return": (
        "net", "  return ethWireIsHeld() && g_rtcEthDead.count", "  return g_rtcEthDead.count",
        DEAD + "run=VERDICT,run=10,cable=0,run=10,cable=1,run=900", dict(stored=1), lambda r: for_the_cable(r)),
    "the portal does not wait": (
        "net", "    if (!wifiCredsStored && ethEmergencyWaits()) return;", "    if (false) return;",
        UNSTABLE + "run=600", {}, lambda r: opened(r) == 0),
    "the access point does not wait": (
        "net", "        if (wifiState == WIFI_AP_FALLBACK && ethEmergencyWaits()) wifiState = WIFI_DISCONNECTED;   // ADR-400: go on trying\n", "",
        OUT_40 + "run=600", dict(stored=1), lambda r: "entering AP fallback" not in r["OUT"]),
    "the link is taken as it reads": (
        "net", "  return ethResetBusy() || ethReset->away.stopped || ethReset->away.restart || !ethLinkIsOut();", "  return ethLinkIsUp();",
        OUT_40 + "run=600", dict(stored=1), lambda r: for_the_cable(r) and "opens now" not in r["OUT"]),
    "the restart waits for a chip that may be read": (
        "net", "  if (restartFirst && !deviceNear && ", "  if (restartFirst && mayRead && !deviceNear && ",
        ALIVE + "stays=1,fault=%d,cable=0,run=40,driver=0,cable=1,run=600" % TX_STUCK, dict(stored=1), lambda r: for_the_cable(r)),
    "a late reset": (
        "net", "  if (restartFirst && (uint32_t)(now - r.away.backMs) >= ETH_AWAY_LAST_RESET_MS) return;", "  if (false) return;",
        STARVED + "run=150,heap=0,run=600", dict(stored=1), lambda r: sum(w == "pulse" for _, w in r["DRV"]) == 1),
    "a device does not hold the restart": (
        "net", "  if (restartFirst && !deviceNear && ", "  if (restartFirst && ",
        OUT_20 + "clients=1,run=900", {}, lambda r: not r["RESTART"]),
    "the restart does not look at the address": (
        "rules", "  if (hasAddress) { w.addressSeen", "  if (false) { w.addressSeen",
        lambda due: STARVED + "run=%d,cable=0,run=3,stays=0,fault=0,cable=1,run=600" % (due - 13), dict(stored=1), lambda r: not r["RESTART"]),
    "the restart does not look at the link": (
        "rules", "  if (!w.back || !linkReads) return false;", "  if (!w.back) return false;",
        lambda due: STARVED + "run=%d,cable=0,run=600" % (due - 4), dict(stored=1), lambda r: not for_the_cable(r)),
    "WiFi does not stop the clocks": (
        "rules", "  if (!linkThere || inReach) {", "  if (!linkThere) {",
        WifiInUse.LONG + "wifidns=9,run=67," * 6 + "run=60", dict(stored=1, up=1), lambda r: not r["RESTART"]),
    "any WiFi connection stops the clocks": (
        "rules", " >= ETH_AWAY_WIFI_HELD_MS;", " >= 0;",
        STARVED + "run=160,wifiup=1,run=11,wifiup=0,wifidrop=1,run=60", dict(stored=1), lambda r: for_the_cable(r)),
    "the next start keeps the network closed": (
        "net", "  doRestart(\"Ethernet: cable back without an address\");", "  wifiMarkSkipPortal(); doRestart(\"Ethernet: cable back without an address\");",
        OUT_40 + "run=600", dict(stored=1), lambda r: for_the_cable(r) and r["STATE"]["skip"] == 0),
    "a drop of the link with an address in between is a silent cable": (
        "rules", "  return w.addressSeen && ", "  return false && ",
        ALIVE + "cable=0,run=40,cable=1,run=7," + FLAPS * 60, dict(stored=1), lambda r: not r["RESTART"]),
    "a cable that has an address keeps the network closed": (
        "rules", "  if (age < ETH_AWAY_RESTART_MS) return true;\n", "  return true;\n",
        ALIVE + "cable=0,run=40,cable=1,run=7," + FLAPS * 60, dict(stored=1), lambda r: r["SUM"]["ap"] == 1),
    "a good chip gives no restart": (
        "rules", "  return w.failed || ", "  return ",
        OUT_40 + "run=160", dict(stored=1), lambda r: for_the_cable(r)),
    "no record before the restart": (
        "net", "  linkDeadRecordVerdict(0, LINK_DEAD_STEP_RESTART,", "  if (false) linkDeadRecordVerdict(0, LINK_DEAD_STEP_RESTART,",
        OUT_40 + "run=600", dict(stored=1), lambda r: r["STATE"]["step"] == 2),
    "the flag alone says there is an address": (
        "eth", "Ethernet.hasIP() && (uint32_t)Ethernet.localIP() != 0; }", "Ethernet.hasIP(); }",
        STARVED + "run=15,stays=0,fault=0,run=8,traffic=0,lease=0,run=200", dict(stored=1), lambda r: for_the_cable(r) and r["STATE"]["wired"] == 0),
}


class Variants(unittest.TestCase):
    def test_each_wrong_variant_is_red_and_the_code_is_green(self):
        src = dict(net=er.NET, eth=er.ETH, rules=RULES.read_text(encoding="utf-8").replace("\r\n", "\n"))
        with tempfile.TemporaryDirectory() as tmp:
            good = er.build(er.ETH, er.NET, tmp, "good")

            low = er.run(good, STARVED + "run=600", stored=1)
            due = low["RESTART"][0] - er.at(low, "cable=1")[0]
            verdict = str(judged_dead(good)[1])

            def one(item):
                i, (name, (which, old, new, script, kw, check)) = item
                if callable(script):
                    script = script(due)
                script = script.replace("VERDICT", verdict)
                right = er.run(good, script, **kw)
                if not check(right):
                    return name + ": the real code fails this check"
                s = dict(src)
                s[which] = er.swap(s[which], old, new)
                # the rules header is included by its path: the variant includes its own copy
                rules = Path(tmp) / ("rules%d.h" % i)
                rules.write_text(s["rules"], encoding="utf-8")
                cpp = Path(tmp) / ("v%d.cpp" % i)
                text = er.program(s["eth"], s["net"])
                self.assertIn(RULES.as_posix(), text)   # included in more than one place; all of them get this copy
                cpp.write_text(text.replace(RULES.as_posix(), rules.as_posix()), encoding="utf-8")
                bad = er.dl.compile_cpp(cpp, Path(tmp) / ("v%d.exe" % i))
                self.assertIsNotNone(bad, name)
                wrong = er.run(bad, script, **kw)
                if check(wrong):
                    return name + ": not noticed"
                if wrong["RESTART"] and not right["RESTART"] and not for_the_cable(wrong):   # WiFi has a restart of its own
                    return "%s: red for another reason: %s" % (name, wrong["RESTART"])
                print("VARIANT %-62s right %s | wrong %s" % (name, right["RESTART"], wrong["RESTART"]))
                return None

            with ThreadPoolExecutor(2) as pool:
                self.assertEqual([w for w in pool.map(one, enumerate(VARIANTS.items())) if w], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
