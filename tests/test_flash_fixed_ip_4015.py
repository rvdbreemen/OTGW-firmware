#!/usr/bin/env python3
"""TASK-4015: update and keep the settings on a unit with a fixed IP address in its own settings.

The write replaces the settings, so the unit comes back on an address from the router (DHCP). When the settings are back it goes to its
fixed address again. flash_otgw waited at the old address both times and stopped with "The unit did not come back".

The real flash_otgw.sh and flash_otgw.bat run against the fake unit of test_flash_unfinished_update_3789.py. Here that unit answers at one
address at a time: FIXED while the settings with the fixed address are in use, LEASE while it runs on defaults. An address where the unit
is not closes the connection without an answer. All addresses are on the loopback interface, with the same port.

OTGW_FLASH_SH=<old flash_otgw.sh> and OTGW_FLASH_BAT=<old flash_otgw.bat> run the same cases against another copy (old-vs-fix).
Run: python tests/test_flash_fixed_ip_4015.py
"""
import os
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_flash_unfinished_update_3789 as base  # noqa: E402

FIXED, LEASE, NOBODY = "127.0.0.1", "127.0.0.2", "127.0.0.3"     # NOBODY: the unit is never there
NAME = "localhost"      # a name of two gateways: every request looks it up again


def saved(wifi="", eth="", eth_on=False):
    return ('{\n  "hostname": "unit-a",\n  "MQTTbroker": "broker-of-the-user",\n  "ETHstaticip": %s,\n  "ETHipaddress": "%s",\n'
            '  "WifiStaticIP": "%s",\n  "sat_onboarded": true\n}\n' % ("true" if eth_on else "false", eth, wifi))


DEFAULTS = ('{\n  "hostname": "OTGW2",\n  "MQTTbroker": "",\n  "ETHstaticip": false,\n  "ETHipaddress": "",\n  "WifiStaticIP": "",\n'
            '  "sat_onboarded": false\n}\n')
WIFI = saved(wifi=FIXED)


def make_handler(unit, here):
    parent = base.make_handler(unit)

    class H(parent):
        def by_name(self):
            return unit.shared_name and self.headers.get("Host", "").startswith(NAME)

        def gone(self):
            """The unit is not at this address. It moves at a restart, not when settings.ini is uploaded."""
            if self.by_name():
                return False
            if self.path == "/__esptool" or unit.at == here or here in unit.strangers:
                return False
            self.close_connection = True
            return True

        def do_GET(self):
            if self.gone():
                return None
            if self.by_name() and self.path == "/ReBoot":
                unit.stranger_reboots += 1
                return self.send(200)
            if here in unit.strangers and unit.at != here:
                unit.stranger_hits += 1
                unit.stranger_reboots += self.path == "/ReBoot"
                return self.send(200, b'{"bootcount": 3, "macaddress": "%s", "ipaddress": "%s"}' % (base.OTHER_MAC.encode(), here.encode()))
            super().do_GET()
            if self.path == "/ReBoot":
                unit.place()
            return None

        def do_POST(self):
            if self.gone():
                return None
            if (self.by_name() or here in unit.strangers and unit.at != here) and self.path != "/__esptool":
                unit.stranger_uploads += 1
                return self.send(200)
            return super().do_POST()

        def send(self, code, body=b""):
            ip = (unit.lease if unit.shared_name == "with address" else "") if self.by_name() else here
            super().send(code, body.replace(b'"ipaddress": "127.0.0.1"', b'"ipaddress": "%s"' % ip.encode()))
    return H


class Unit(base.Unit):
    at = FIXED
    strangers = ()
    stranger_uploads = stranger_hits = stranger_reboots = 0
    lease = LEASE
    shared_name = ""        # set: NAME leads to this unit for a read, and to another gateway for a write
    no_mac_after_restore = False    # device/info without a MAC address, once the settings are back
    lost_after_restore = False      # back on its fixed address the unit cannot be reached

    def place(self):
        self.at = FIXED if '"%s"' % FIXED in self.settings else self.lease
        if self.uploads and self.no_mac_after_restore:
            self.mac_misses = 99
        if self.at == FIXED and self.lost_after_restore:
            self.at = "nowhere"

    def run_esptool(self, args):
        answer = super().run_esptool(args)
        if "write_flash" in args:
            if self.settings == base.DEFAULTS:
                self.settings = DEFAULTS
            self.place()
        return answer


class Cases(base.Cases):
    """Only the cases below: the ones of the parent class run in their own file."""

    def setUp(self):
        super().setUp()
        self.srv.shutdown()
        self.srv.server_close()
        self.unit = Unit(self.tmp)
        self.unit.settings = WIFI
        port = self.srv.server_address[1]
        self.servers = []
        for ip in (FIXED, LEASE, NOBODY):     # a closed port costs curl seconds on Windows, so NOBODY is served too
            srv = ThreadingHTTPServer((ip, port), make_handler(self.unit, ip))
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            self.servers.append(srv)
        self.srv = self.servers[0]
        self.lease = "%s:%d" % (LEASE, port)
        self.name(NOBODY)
        os.environ["OTGW_RESTORE_WAIT"] = "20"     # seconds until the question; enough for one restart of the unit here on a busy computer

    def tearDown(self):
        for srv in self.servers[1:]:
            srv.shutdown()
            srv.server_close()
        os.environ.pop("OTGW_DEFAULT_NAME", None)
        os.environ.pop("OTGW_RESTORE_WAIT", None)
        super().tearDown()

    def name(self, host):
        """Where the default name of the gateway (otgw2.local) leads."""
        os.environ["OTGW_DEFAULT_NAME"] = host

    def assertBack(self, rc, out, settings=WIFI):
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, settings, out)
        self.assertEqual(self.unit.at, FIXED, out)
        self.assertIn("Settings restored and verified", out)
        self.assertEqual(self.marked(), [], "the update is done")
        self.assertNoValues(out)

    def test_found_by_the_default_name_and_followed_back(self):
        self.name(LEASE)
        rc, out = self.keep()
        self.assertBack(rc, out)
        self.assertText(["fixed IP address", "The unit is now at http://" + self.lease, "The unit is now at http://" + self.host], out)
        self.assertNotIn("Address of the unit now", out)

    def test_asks_for_the_address_when_the_name_leads_nowhere(self):
        for typed in (self.lease, "http://%s/" % self.lease):
            with self.subTest(typed=typed):
                self.unit.settings = WIFI
                self.unit.place()
                rc, out = self.keep(typed)
                self.assertBack(rc, out)
                self.assertText(["Address of the unit now", "The unit is now at http://" + self.host], out)

    def test_a_wrong_address_is_asked_again(self):
        rc, out = self.keep("%s:%s" % (NOBODY, self.lease.split(":")[1]), self.lease)
        self.assertBack(rc, out)
        self.assertEqual(out.count("Address of the unit now"), 2, out)

    def test_no_address_stops_and_keeps_the_copy(self):
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertText(["gives it another address", "Address of the unit now", "did not come back", "with the address the unit has now"], out)
        self.assertEqual(len(self.marked()), 1)
        self.assertEqual(self.unit.uploads, 0)

    def test_without_a_terminal_it_stops_and_does_not_hang(self):
        rc, out = self.run_tool(None, "--update", "--host", self.host)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("did not come back", out)
        self.assertEqual(len(self.marked()), 1)

    def test_another_unit_with_the_default_name_gets_nothing(self):
        self.unit.lease, self.unit.strangers = "nowhere", (LEASE,)
        self.name(LEASE)
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertGreater(self.unit.stranger_hits, 0, "the other unit was not looked at, so this case shows nothing")
        self.assertEqual(self.unit.stranger_uploads, 0, out)
        self.assertNotIn("The unit is now at", out)

    def test_another_unit_at_a_typed_address_gets_nothing(self):
        self.unit.lease, self.unit.strangers = "nowhere", (LEASE,)
        rc, out = self.keep(self.lease)
        self.assertNotEqual(rc, 0, out)
        self.assertIn("is a different one. Your settings were not put back.", out)
        self.assertEqual(self.unit.stranger_uploads, 0, out)

    def test_another_unit_at_an_address_typed_after_the_restore_gets_nothing(self):
        """The settings are on the unit, but it is not found again. The address of a second gateway must not get them."""
        self.name(LEASE)
        self.unit.lost_after_restore, self.unit.strangers = True, (NOBODY,)
        stranger = "%s:%s" % (NOBODY, self.lease.split(":")[1])
        rc, out = self.keep(stranger, stranger, stranger)
        self.assertNotEqual(rc, 0, out)
        self.assertGreater(self.unit.uploads, 0, "the first restore did not happen, so this case shows nothing")
        self.assertGreater(self.unit.stranger_hits, 0, "the other unit was not looked at, so this case shows nothing")
        self.assertEqual(self.unit.stranger_uploads, 0, out)
        self.assertEqual(self.unit.stranger_reboots, 0, out)
        self.assertText(["it should be at its fixed address: " + FIXED, "Address of the unit now", "is a different one. Nothing was written to it."], out)

    def test_a_typed_name_of_two_gateways_sends_nothing_to_the_other_one(self):
        """The MAC address is read from one gateway and the upload would reach the other: only an IP address stays the same."""
        self.unit.shared_name = "with address"
        rc, out = self.keep("%s:%s" % (NAME, self.lease.split(":")[1]))
        self.assertEqual((self.unit.stranger_uploads, self.unit.stranger_reboots), (0, 0), out)
        self.assertBack(rc, out)
        self.assertIn("Using %s instead of %s:" % (self.lease, NAME), out)

    def test_a_typed_name_that_gives_no_ip_address_gets_nothing(self):
        self.unit.shared_name = "without address"
        rc, out = self.keep("%s:%s" % (NAME, self.lease.split(":")[1]))
        self.assertNotEqual(rc, 0, out)
        self.assertEqual((self.unit.stranger_uploads, self.unit.stranger_reboots, self.unit.uploads), (0, 0, 0), out)
        self.assertIn("Could not check which unit is at " + NAME, out)

    def test_a_unit_without_a_mac_address_after_the_restore_is_not_called_unrestored(self):
        """No fixed address here: the unit answers where it was, but it cannot be checked. Its settings are on it already."""
        self.unit.settings = off = saved(eth=FIXED, eth_on=False)
        self.unit.lease, self.unit.no_mac_after_restore = FIXED, True
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, off)
        self.assertIn("Your settings can already be back on your unit: open it in your browser to check.", out)
        self.assertNotIn("were not put back", out)

    def test_an_address_that_is_no_address_is_asked_again(self):
        rc, out = self.keep("http://a b", "x&echo INJECTED", "http://%s/" % self.lease)
        self.assertBack(rc, out)
        self.assertEqual(out.count("Address of the unit now"), 3, out)
        self.assertNotIn("\nINJECTED", out)

    def test_a_fixed_address_on_the_network_cable(self):
        self.unit.settings = eth = saved(eth=FIXED, eth_on=True)
        self.unit.net_mac = self.unit.net_mac_after = base.ETH_MAC
        self.name(LEASE)
        rc, out = self.keep()
        self.assertBack(rc, out, eth)

    def test_a_cable_address_that_is_switched_off_is_no_fixed_address(self):
        self.unit.settings = off = saved(eth=FIXED, eth_on=False)
        self.unit.lease = FIXED       # DHCP gives the same address again
        rc, out = self.keep()
        self.assertEqual(rc, 0, out)
        self.assertEqual(self.unit.settings, off)
        self.assertNotIn("fixed IP address", out)

    def test_a_second_run_at_the_new_address_ends_at_the_fixed_one(self):
        rc, out = self.keep()
        self.assertNotEqual(rc, 0, out)
        rc, out = self.run_tool(["1", self.lease, "1"])     # the address of now, and the settings from before
        self.assertBack(rc, out)
        self.assertIn("The unit is now at http://" + self.host, out)


for _name in dir(base.Cases):
    if _name.startswith("test_") and _name not in vars(Cases):
        setattr(Cases, _name, None)      # None: unittest does not load it


@unittest.skipUnless(base.BASH, "bash not found")
class FixedIpSh(Cases, unittest.TestCase):
    port_example = "/dev/ttyACM0"
    install = base.FlashSh.install
    run_tool = base.FlashSh.run_tool


@unittest.skipUnless(os.name == "nt", "cmd.exe only")
class FixedIpBat(Cases, unittest.TestCase):
    port_example = "COMx"
    setUpClass = classmethod(base.FlashBat.setUpClass.__func__)
    tearDownClass = classmethod(base.FlashBat.tearDownClass.__func__)
    install = base.FlashBat.install
    run_tool = base.FlashBat.run_tool


if __name__ == "__main__":
    unittest.main(verbosity=2)
