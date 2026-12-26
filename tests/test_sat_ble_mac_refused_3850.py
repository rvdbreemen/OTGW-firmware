#!/usr/bin/env python3
"""TASK-3850: a wrong address for the chosen Bluetooth sensor (SATblemac) or for a sensor of a SAT area (SATsensorarea0 to 3) is refused
with a message; empty still clears the choice. An area also takes the 16 digits of a DS18B20 (ADR-178).

HOST evidence on the REAL code, with the harness of TASK-3782: postSettings(), refuseSettingValue(), POST /api/v2/sat/settings/ble_mac
and the start of updateSetting(), which MQTT calls directly. Behind the check stands a stub that counts the stored values.
NOT run here: the web server, MQTT itself, and what SAT does with the address (not changed).

Red on the old code: OTGW_SETTING_INO, OTGW_RESTAPI_INO and OTGW_MQTT_INO point at older copies.
Run: python tests/test_sat_ble_mac_refused_3850.py
"""
import unittest

import test_settings_whole_number_3782 as whole
from test_settings_decimal_comma_3733 import MQTT, RESTAPI, SETTING, text

KEY = "satblemac"
GOOD = ["", "AA:BB:CC:DD:EE:FF", "aa:bb:cc:dd:ee:0f"]
# the one with a tail was cut to a valid address of another sensor before this
BAD = ["abc", "AABBCCDDEEFF", "AA-BB-CC-DD-EE-FF", "AA:BB:CC:DD:EE", "AA:BB:CC:DD:EE:FG", "AA:BB:CC:DD:EE:FF:00", "AA:BB:CC:DD:EE:FF ", " AA:BB:CC:DD:EE:FF", "0", "null"]
AREAS = ["satsensorarea%d" % i for i in range(4)]
ROM = "28FF641E8216034A"
AREA_BAD = BAD + [ROM[:15], ROM + "0", ROM + "00", ROM[:15] + "G", ROM[:15] + " "]
AREA_MESSAGE = "value must be empty, a Bluetooth address such as AA:BB:CC:DD:EE:FF, or the 16 digits (0-9, A-F) of a DS18B20"
MESSAGE = "value must be empty or a Bluetooth address, such as AA:BB:CC:DD:EE:FF"


class BleMac(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.h = whole.Harness(text(SETTING), text(RESTAPI), text(MQTT))
        if cls.h.exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the code does not compile")

    def rows(self, route, values, quote=False):
        return list(zip(values, self.h.run([(route, KEY, 42, '"%s"' % v if quote else v) for v in values])))

    def test_the_settings_page_gets_a_message_and_nothing_is_stored(self):
        self.assertEqual([v for v, g in self.rows("post", BAD, True) if (g[0], g[2], g[4]) != (400, 0, MESSAGE)], [])

    def test_the_sat_settings_route_gets_the_same_message(self):
        self.assertEqual([v for v, g in self.rows("sat:ble_mac", BAD) if (g[0], g[2], g[4]) != (400, 0, MESSAGE)], [])

    def test_mqtt_keeps_the_current_address(self):
        got = self.rows("set", BAD)
        self.assertEqual([v for v, g in got if g[2] != 0], [])
        self.assertTrue(all("not a sensor address" in g[5] for _, g in got))

    def test_an_address_and_empty_are_stored(self):
        self.assertEqual([v for v, g in self.rows("post", GOOD, True) if (g[0], g[2]) != (200, 1)], [])
        self.assertEqual([v for v, g in self.rows("set", GOOD) if g[2] != 1], [])
        self.assertEqual([v for v, g in self.rows("sat:ble_mac", GOOD[1:]) if g[0] == 400 or g[2] != 1], [])

    def test_a_stored_line_is_taken_as_it_is(self):
        self.assertEqual([v for v, g in self.rows("ini", GOOD + ["abc"], True) if g[2] != 1], [])

    def test_a_wrong_address_of_an_area_is_refused(self):
        rows = [("post", k, 42, '"%s"' % v) for k in AREAS for v in AREA_BAD]
        self.assertEqual([r[1:] for r, g in zip(rows, self.h.run(rows)) if (g[0], g[2], g[4]) != (400, 0, AREA_MESSAGE)], [])
        rows = [("set", k, 42, v) for k in AREAS for v in AREA_BAD]
        self.assertEqual([r[1:] for r, g in zip(rows, self.h.run(rows)) if g[2] != 0], [])

    def test_an_area_takes_both_kinds_of_sensor_and_empty(self):
        rows = [("post", k, 42, '"%s"' % v) for k in AREAS for v in GOOD + [ROM, ROM.lower()]]
        self.assertEqual([r[1:] for r, g in zip(rows, self.h.run(rows)) if (g[0], g[2]) != (200, 1)], [])
        self.assertEqual([k for k, g in zip(AREAS, self.h.run([("ini", k, 42, '"abc"') for k in AREAS])) if g[2] != 1], [])

    def test_a_ds18b20_is_not_a_bluetooth_sensor(self):
        self.assertEqual(self.h.run([("post", KEY, 42, '"%s"' % ROM)])[0][:3], (400, 42.0, 0))

    def test_other_text_settings_are_not_checked(self):
        for key in ("hostname", "satblenameprefix"):
            self.assertEqual(self.h.run([("set", key, 42, "abc")])[0][2], 1, key)

    def test_the_answer_does_not_repeat_the_text(self):
        g = self.h.run([("post", KEY, 42, '"secret-text"')])[0]
        self.assertNotIn("secret-text", g[4] + g[5])


if __name__ == "__main__":
    unittest.main(verbosity=2)
