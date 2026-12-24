#!/usr/bin/env python3
"""GET /api/v2/sat/status goes out in pieces and is written again for each piece, so a value that changes by itself must be read
once per answer (the snapshot). Source check of satSendStatusJSON(); test_rest_chunked_determinism.py runs the mechanism itself.

Two kinds of live reads:
1. every name outside the snapshot, settings.* and the pure functions (names_read() of the determinism test);
2. the settings that the firmware changes by itself. The list is not typed here by hand only: the direct writes and the
   updateSetting("SAT...") calls in the SAT files are read from the source, and each one that the answer shows must be frozen.
A setting that only a user or MQTT changes may be read live here; that case belongs to the check in restSendChunked().
"""
import re
import unittest

import test_rest_chunked_determinism as det

SAT = "src/OTGW-firmware/SATcontrol.ino"
BLE = "src/OTGW-firmware/SATble.ino"
# updateSetting() names that the SAT code itself passes, with the field each one writes (settingStuff.ino)
BY_NAME = {"SATtargettemp": "fTargetTemp", "SATenabled": "bEnabled", "SATheatingmode": "iHeatingMode",
           "SATcoefficient": "fHeatingCurveCoeff", "SATthermalcoeff": "fThermalCoeff",
           "SATblerostercount": "iBleRosterCount"}    # satBLELoop(), when a sensor is seen for the first time
BY_USER = {"SATblemac"}    # satBLERosterSelect() and satBLERosterForget(): only when the user picks or removes a sensor


def code(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", " ", text, flags=re.S)


def closure():
    return next(b for _, b in det.chunked_closures(det.read(SAT)) if 'F("pid_curve_only")' in b)


def ble_part():
    """satBLESendStatusJSON() writes its ble_* fields into the same answer, so it runs again for each piece too."""
    src = det.read(BLE)
    a = src.index("void satBLESendStatusJSON(JsonEmit& je")
    return src[a:src.index("\n}", a)]


def changed_by_firmware():
    src = code(det.read(SAT)) + code(det.read(BLE))
    direct = set(re.findall(r"settings\.sat\.(\w+)\s*(?:[-+*/|&]?=(?!=)|\+\+|--)", src))
    named = set(re.findall(r'updateSetting\("(SAT\w+)"', src))
    return direct, named


class SatStatusReadsEachValueOnce(unittest.TestCase):
    def test_nothing_live_outside_the_settings(self):
        self.assertEqual(sorted(det.names_read(closure()) - {"settings"}), [])

    def test_the_list_of_names_is_complete(self):
        direct, named = changed_by_firmware()
        self.assertIn("fBoilerCapacity", direct)          # the MsgID 15 sync: proves that the search finds a direct write
        self.assertEqual(sorted(named), sorted(set(BY_NAME) | BY_USER))

    def test_no_setting_that_the_firmware_changes_is_read_live(self):
        direct, named = changed_by_firmware()
        own = direct | {BY_NAME[n] for n in named if n in BY_NAME}
        live = set(re.findall(r"settings\.sat\.(\w+)", code(closure()) + code(ble_part())))
        self.assertIn("bBleFailover", live)                # proves that the Bluetooth part is read
        self.assertEqual(sorted(live & own), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
