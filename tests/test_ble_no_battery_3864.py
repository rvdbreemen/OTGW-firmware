#!/usr/bin/env python3
"""TASK-3864: a BLE sensor that has not sent its battery level yet gives no battery level, not 0 %.

A battery is reported rarely, so a level has no age limit: it stays until the sensor sends another one. The code under test is the
same real code as in test_ble_no_humidity_3863.py, plus the Bluetooth lines of the dump of all state values (restAPI.ino).
OTGW_BLE_INO, OTGW_MQTT_INO and OTGW_REST_INO select other sources, for the red run.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_ble_no_humidity_3863 as h  # noqa: E402
from test_ble_no_humidity_3863 import t  # noqa: E402

INT = '{ char b[64]; snprintf(b, sizeof b, "%s=%d;", k, (int)v); g_json += b; }'
READERS = h.READERS
for a, b in (("static bool publishIfChangedI(const char*, int32_t, SATShadowI&, bool) { return true; }",
              "static bool publishIfChangedI(const char* t, int32_t v, SATShadowI&, bool) { char b[96]; snprintf(b, sizeof b, \"%s=%d;\", strrchr(t, '/') + 1, (int)v); g_mqtt += b; return true; }"),
             ("void field(const char*, int32_t) {}", "void field(const char* k, int32_t v) " + INT),
             ("void field(const char*, uint32_t) {}", "void field(const char* k, uint32_t v) " + INT)):
    READERS = t.one(READERS, a, b)

MAIN = h.MAIN[:h.MAIN.index("int main(")]
MAIN = t.one(MAIN, "static float g_recHum = -99.0f;", "static float g_recHum = -99.0f; static int g_recBat = -1;")
MAIN = t.one(MAIN, "rechum=%.2f bat=%d", "rechum=%.2f recbat=%d")
MAIN = t.one(MAIN, "roster=%s status=%s\\n", "roster=%s status=%s dump=%s\\n")
MAIN = t.one(MAIN, "  printf(", "  std::string status = g_json; g_json.clear(); dumpPart(je);\n  printf(")
MAIN = t.one(MAIN, "roster.c_str(), g_json.c_str()", "roster.c_str(), status.c_str(), g_json.c_str()")
MAIN = t.one(MAIN, "(int)state.sat.iBleBattery", "g_recBat") + r"""
static void bat(uint8_t b) { g_recBat = b; }
int main(int, char** argv) {
  const char* m = "AA:AA:AA:AA:AA:01"; g_bat = bat;
  settings.mqtt.bEnable = true; state.mqtt.bConnected = true; strcpy(settings.sat.sBleMAC, m);
  if (!strcmp(argv[1], "known")) strcpy(settings.sat.sBleMac[0], m);   // the roster came from the settings at the start
  if (!strcmp(argv[1], "battery_first")) {             // TASK-3858: the battery and the humidity come before the first temperature
    advert(0, m, NAN, NAN, 85); show("battery");
    g_ms += 5000; advert(0, m, NAN, 55.0f, 0xFF); show("humidity"); return 0;
  }
  advert(0, m, 21.5f, 55.0f, 0xFF); show("none");
  g_ms += 5000; advert(0, m, NAN, NAN, 0); show("zero");
  g_ms += 5000; advert(0, m, NAN, NAN, 85); show("level");
  for (int k = 0; k < 120; k++) { g_ms += 60000u; advert(0, m, 21.5f, 55.0f, 0xFF); }
  show("hours");                                                       // two hours without a battery message
  g_ms += 600000u; satBLEUpdateState(); advert(0, m, 21.5f, 55.0f, 0xFF); show("silence");
  settings.sat.sBleMac[0][0] = '\0'; advert(0, m, 21.5f, 55.0f, 0xFF); show("forgotten");   // the slot is given out again
  return 0;
}
"""


def more(ble):
    rest = Path(os.environ.get("OTGW_REST_INO") or Path(__file__).resolve().parents[1] / "src/OTGW-firmware/restAPI.ino").read_text(encoding="utf-8").replace("\r\n", "\n")
    a = rest.index('    je.field(F("state.sat.ble_temp")')
    dump = rest[a:rest.index("#endif", a)]
    return h.more(ble) + "static void dumpPart(JsonEmit& je) {\n  struct Snap { decltype(state)& st; } s{state}; const Snap* snap = &s;\n" + dump + "}\n"


def build():
    src = t.build(MAIN, READERS, more)
    return t.one(src, "static void remoteTelemetryEvBle(uint8_t, float t, float, uint8_t, int8_t) { g_rec = t; }",
                 "static void (*g_bat)(uint8_t);\nstatic void remoteTelemetryEvBle(uint8_t, float t, float, uint8_t b, int8_t) { g_rec = t; g_bat(b); }")


PLACES = (("mac", "bat="), ("chosen", "ble_battery="), ("roster", "battery="), ("status", "ble_battery="), ("dump", "state.sat.ble_battery="))


class NoBattery(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="ble3864_"))
        cls.addClassCleanup(shutil.rmtree, cls.d, ignore_errors=True)
        cpp = cls.d / "t.cpp"
        cpp.write_text(build(), encoding="utf-8")
        cls.exe = t.pin.compile_cpp(cpp, cls.d / "t.exe")

    run_case = t.NoTemperature.run_case

    def none(self, row, what):
        self.assertEqual(row["recbat"], "255", what)
        for where, name in PLACES:
            self.assertNotIn(name, row[where], f"{what}: {where}")
        self.assertEqual((row["valid"], row["sat"], row["rec"]), ("1", "21.50", "21.50"), what)
        for where, name in (("mac", "temp=21.50"), ("mac", "rh=55.00"), ("chosen", "ble_humidity=55.00"), ("roster", "hum=55.00"), ("status", "ble_temp=21.50")):
            self.assertIn(name, row[where], f"{what}: {where}")

    def some(self, row, level, what):
        self.assertEqual(row["recbat"], level, what)
        for where, name in PLACES:
            self.assertIn(f"{name}{level};", row[where], f"{what}: {where}")

    def test_a_new_sensor_gives_no_battery_level_before_its_first(self):
        self.none(self.run_case("new")["none"], "none")

    def test_a_known_sensor_after_a_restart_gives_none_either(self):
        self.none(self.run_case("known")["none"], "none")

    def test_a_reported_level_counts_also_when_it_is_zero(self):
        r = self.run_case("new")
        self.some(r["zero"], "0", "zero")
        self.some(r["level"], "85", "level")

    def test_a_level_stays_until_the_next_one(self):
        r = self.run_case("new")
        self.some(r["hours"], "85", "hours")
        self.some(r["silence"], "85", "silence")

    def test_a_place_that_is_given_out_again_starts_without_a_level(self):
        self.none(self.run_case("new")["forgotten"], "forgotten")

    def test_a_level_is_shown_before_the_first_temperature(self):
        """TASK-3858: the list of sensors and the topics of the sensor itself show a level and a humidity without a temperature.

        The topics sat/ble_battery and sat/ble_humidity and those fields in the SAT status follow the reading that SAT uses,
        so they wait for a temperature. This test does not judge them."""
        r = self.run_case("battery_first")
        for what in ("battery", "humidity"):
            row = r[what]
            self.assertEqual((row["valid"], row["rec"], row["recbat"]), ("0", "nan", "85"), what)
            self.assertIn("bat=85;", row["mac"], what)
            self.assertIn("battery=85;", row["roster"], what)
            self.assertNotIn("temp=", row["mac"], what)
            self.assertNotIn("temp=", row["roster"], what)
        self.assertNotIn("rh=", r["battery"]["mac"])
        self.assertNotIn("hum=", r["battery"]["roster"])
        self.assertIn("rh=55.00;", r["humidity"]["mac"])
        self.assertIn("hum=55.00;", r["humidity"]["roster"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
