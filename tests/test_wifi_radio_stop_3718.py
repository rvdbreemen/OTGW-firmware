#!/usr/bin/env python3
"""TASK-3718: switching to the cable stops the WiFi radio but keeps the station object that received data points to.

REAL code: switchToEthernet(), switchToWiFi(), loopEthernet(), loopWifi(), startWiFi(), wifiRadioOff(), wifiRadioOn(),
cut out of Ethernet.ino and networkStuff.ino by test_net_switch_model.py. MODEL (same file): WiFi.mode(WIFI_OFF)
destroys the station object (arduino-esp32 3.3.5 WiFiGeneric.cpp wifiLowLevelDeinit()); esp_wifi_stop() keeps it, leaves
the mode at station, and WiFi.begin() does nothing until esp_wifi_start(). "hold=N" lets a task keep N received packets
on the WiFi connection, "release=1" lets it read or close them later. Releasing a packet of a destroyed object prints
DEAD; on a unit that is the use of freed memory seen once on the bench (crash log in the task notes).

LIMIT, stated plainly: the test proves that the firmware no longer destroys the object while data is held and that the
radio starts again when the cable goes. It does not prove that the closed WiFi driver allows a release after
esp_wifi_stop(), nor what the kept driver costs in memory. The bench answers both (AC4).

Old-vs-fix: OTGW_ETH_INO and OTGW_NET_INO point at other copies of the two sources.
Run: python tests/test_wifi_radio_stop_3718.py
"""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_net_switch_model import NetSwitch  # noqa: E402

WIFI_UP = "stored=1 router=1 boot=1 run=10 "


class HeldDataOutlivesNoObject(NetSwitch):
    def dead(self, rows):
        return [r for r in rows if r[0] == "DEAD"]

    def test_data_held_on_wifi_is_released_after_the_switch_to_the_cable(self):
        rows = self.go(WIFI_UP + "show=wifi hold=3 cable=1 run=10 show=cable release=1 show=end")
        self.assertEqual(self.shown(rows, "wifi")["sta"], "1", self.out)       # the run did hold data on a live connection
        self.assertEqual(self.shown(rows, "cable")["net"], "cable", self.out)  # and the switch did happen before the release
        self.assertEqual([r[2] for r in rows if r[0] == "RELEASE"], ["3"], self.out)
        self.assertEqual(self.dead(rows), [], self.out)

    def test_wifi_comes_back_when_the_cable_goes(self):
        rows = self.go(WIFI_UP + "cable=1 run=60 show=cable cable=0 run=30 show=back")
        self.assertEqual(self.shown(rows, "cable")["sta"], "0", self.out)
        back = self.shown(rows, "back")
        self.assertEqual((back["net"], back["sta"], back["stopped"]), ("wifi", "1", "0"), self.out)

    def test_twice_to_the_cable_and_back_with_data_held_each_time(self):
        rows = self.go(WIFI_UP + "hold=2 cable=1 run=60 release=1 cable=0 run=30 show=back1 hold=2 cable=1 run=60 release=1 "
                                 "cable=0 run=30 show=back2")
        self.assertEqual(self.dead(rows), [], self.out)
        self.assertEqual((self.shown(rows, "back1")["sta"], self.shown(rows, "back2")["sta"]), ("1", "1"), self.out)

    def test_an_open_access_point_is_closed_on_the_cable(self):
        rows = self.go("stored=1 router=0 boot=1 run=900 show=ap cable=1 run=60 show=cable")
        self.assertEqual(self.shown(rows, "ap")["ap"], "1", self.out)          # the fallback access point did open
        cable = self.shown(rows, "cable")
        self.assertEqual((cable["net"], cable["ap"], cable["mdns"]), ("cable", "0", "1"), self.out)
        self.assertEqual(self.dead(rows), [], self.out)

    def test_a_stop_that_fails_does_not_fall_back_to_wifi_off(self):
        rows = self.go(WIFI_UP + "hold=1 stopfails=1 cable=1 run=10 show=cable release=1 cable=0 run=30 show=back")
        cable = self.shown(rows, "cable")
        self.assertEqual((cable["net"], cable["radio"], cable["sta"]), ("cable", "1", "0"), self.out)
        self.assertEqual(self.dead(rows), [], self.out)
        self.assertEqual(self.shown(rows, "back")["sta"], "1", self.out)

    def test_reset_wifi_on_the_cable_erases_the_stored_network(self):
        rows = self.go(WIFI_UP + "cable=1 run=10 show=cable resetwifi=1 show=end")
        self.assertEqual(self.shown(rows, "cable")["saved"], "1", self.out)
        end = self.shown(rows, "end")
        self.assertEqual((end["saved"], end["radio"]), ("0", "1"), self.out)   # erased, and WiFi is not switched fully off

    def test_reset_wifi_on_wifi_erases_as_before(self):
        rows = self.go(WIFI_UP + "resetwifi=1 show=end")
        self.assertEqual(self.shown(rows, "end")["saved"], "0", self.out)

    def test_a_start_that_fails_is_tried_again(self):
        rows = self.go(WIFI_UP + "cable=1 run=60 startfails=1 cable=0 run=30 show=first")
        self.assertEqual(self.shown(rows, "first")["sta"], "1", self.out)   # no second cable cycle needed


if __name__ == "__main__":
    unittest.main(verbosity=2)
