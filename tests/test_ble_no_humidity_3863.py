#!/usr/bin/env python3
"""TASK-3863: a BLE sensor that has not sent a humidity yet, or not for more than 5 minutes, gives no humidity: not 0 % and not an old one.

The twin of test_ble_no_temperature_3858.py, on the same real code: the merge of an advert, satBLEUpdateState(),
satBLERosterSendJSON(), satBLESendStatusJSON() and the topics of the chosen sensor (SATble.ino), and satBLEPublishStateTopics()
(MQTTstuff.ino). OTGW_BLE_INO and OTGW_MQTT_INO select other sources, for the red run.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_ble_no_temperature_3858 as t  # noqa: E402

READERS = t.one(t.READERS, "struct JsonEmit {", """
typedef decltype(state.sat) SATRuntimeSection;
struct JsonEmit {""")

MAIN = r"""
struct Dev { int getRSSI() { return -60; } };
static float g_recHum = -99.0f;
static void remoteTelemetryEvBleHum(float h) { g_recHum = h; }
static void advert(int slot, const char* macBuf, float temp, float hum, uint8_t batt) {
  Dev d; Dev* dev = &d; char nameBuf[32] = "";
  const bool isNewSlot = (settings.sat.sBleMac[slot][0] == '\0');
@MERGE@
}
static void show(const char* what) {
  satBLEUpdateState();
  const BLERuntime& snap = _bleRuntime[0];
  g_mqtt.clear(); satBLEPublishStateTopics("aaaaaaaaaa01", @TEMPARG@, @HUMARG@, snap.iBattery, snap.iRssi); std::string mac = g_mqtt;
  g_mqtt.clear(); chosenTopics();
  g_json.clear(); satBLERosterSendJSON(); std::string roster = g_json;
  g_json.clear(); JsonEmit je(g_strm); satBLESendStatusJSON(je, state.sat, false);
  printf("%s valid=%d sat=%.2f rec=%.2f rechum=%.2f bat=%d mac=%s chosen=%s roster=%s status=%s\n", what, (int)state.sat.bBleTempValid, state.sat.fBleTemp,
         g_rec, g_recHum, (int)state.sat.iBleBattery, mac.c_str(), g_mqtt.c_str(), roster.c_str(), g_json.c_str());
}
int main(int, char** argv) {
  const char* m = "AA:AA:AA:AA:AA:01";
  settings.mqtt.bEnable = true; state.mqtt.bConnected = true; strcpy(settings.sat.sBleMAC, m);
  const uint32_t t0 = g_ms;
  if (!strcmp(argv[1], "known")) strcpy(settings.sat.sBleMac[0], m);   // the roster came from the settings at the start
  if (!strcmp(argv[1], "stops")) {                       // the humidity stops, temperature and battery go on every minute
    advert(0, m, 21.5f, 55.0f, 80); show("start");
    for (int k = 1; k <= 10; k++) { g_ms = t0 + k * 60000u; advert(0, m, 21.5f, NAN, 80); char n[8]; snprintf(n, sizeof n, "m%d", k); show(n); }
    g_ms = t0 + 1000u; advert(0, m, 21.5f, NAN, 80); show("wrap");     // millis() is back at it, 49.7 days later
    advert(0, m, NAN, 41.0f, 0xFF); show("again"); return 0;
  }
  if (!strcmp(argv[1], "silence")) {                     // silent for 10 minutes, then temperature first; the loop looks once a minute, or not at all
    for (int look = 0; look < 2; look++) {
      advert(0, m, 21.5f, 55.0f, 80); show("start");
      for (int k = 0; k < 10; k++) { g_ms += 60000u; if (look) satBLEUpdateState(); }
      advert(0, m, 21.5f, NAN, 80); show(look ? "back_looked" : "back");
    }
    return 0;
  }
  advert(0, m, 21.5f, NAN, 80); show("temp");
  g_ms += 5000; advert(0, m, NAN, 0.0f, 0xFF); show("zero");
  g_ms += 5000; advert(0, m, NAN, 55.0f, 0xFF); show("hum");
  g_ms += 5000; advert(0, m, 22.0f, NAN, 0xFF); show("later");
  return 0;
}
"""


def more(ble):
    a = ble.index("  if (state.sat.bBleTempValid) {\n    publishIfChangedF(F(\"sat/ble_temp\")")
    end = "\n  }\n"
    chosen = ble[a:ble.index(end, a) + len(end)]
    return ("static void chosenTopics() {\n  static SATShadowF s_ble_temp, s_ble_humidity; static SATShadowI s_ble_rssi, s_ble_battery;\n" + chosen + "}\n"
            + t.pin.func(ble, "void satBLESendStatusJSON(JsonEmit& je, const SATRuntimeSection& sat, bool bleFailoverActive)\n{"))


def build():
    src = t.build(MAIN, READERS, more)
    src = t.one(src, "static void remoteTelemetryEvBle(uint8_t, float t, float, uint8_t, int8_t) { g_rec = t; }",
                "static void remoteTelemetryEvBleHum(float);\nstatic void remoteTelemetryEvBle(uint8_t, float t, float h, uint8_t, int8_t) { g_rec = t; remoteTelemetryEvBleHum(h); }")
    return src


class NoHumidity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="ble3863_"))
        cls.addClassCleanup(shutil.rmtree, cls.d, ignore_errors=True)
        cpp = cls.d / "t.cpp"
        cpp.write_text(build(), encoding="utf-8")
        cls.exe = t.pin.compile_cpp(cpp, cls.d / "t.exe")

    run_case = t.NoTemperature.run_case

    def none(self, row, what):
        self.assertEqual(row["rechum"], "nan", what)
        for where, name in (("mac", "rh="), ("chosen", "ble_humidity="), ("roster", "hum="), ("status", "ble_humidity=")):
            self.assertNotIn(name, row[where], f"{what}: {where}")
        self.rest_goes_on(row, what)

    def rest_goes_on(self, row, what, temp="21.50"):
        """Criterion 5: the temperature and the battery are shown and used as before."""
        self.assertEqual((row["valid"], row["sat"], row["rec"], row["bat"]), ("1", temp, temp, "80"), what)
        for where, name in (("mac", "temp="), ("chosen", "ble_temp="), ("roster", "temp="), ("status", "ble_temp=")):
            self.assertIn(name + temp, row[where], f"{what}: {where}")

    def some(self, row, hum, what):
        self.assertEqual(row["rechum"], hum, what)
        for where, name in (("mac", "rh="), ("chosen", "ble_humidity="), ("roster", "hum="), ("status", "ble_humidity=")):
            self.assertIn(name + hum, row[where], f"{what}: {where}")

    def test_a_new_sensor_gives_no_humidity_before_its_first(self):
        self.none(self.run_case("new")["temp"], "temp")

    def test_a_known_sensor_after_a_restart_gives_none_either(self):
        self.none(self.run_case("known")["temp"], "temp")

    def test_a_reported_humidity_counts_also_when_it_is_zero(self):
        r = self.run_case("new")
        for what, hum in (("zero", "0.00"), ("hum", "55.00"), ("later", "55.00")):
            self.some(r[what], hum, what)
        self.rest_goes_on(r["later"], "later", "22.00")

    def test_a_humidity_that_stops_ends_after_five_minutes(self):
        r = self.run_case("stops")
        for k in range(1, 6):
            self.some(r[f"m{k}"], "55.00", f"minute {k}")
        for what in [f"m{k}" for k in range(6, 11)] + ["wrap"]:
            self.none(r[what], what)
        self.some(r["again"], "41.00", "again")

    def test_after_a_silence_the_old_humidity_does_not_come_back(self):
        r = self.run_case("silence")
        self.none(r["back"], "back")
        self.none(r["back_looked"], "back_looked")


if __name__ == "__main__":
    unittest.main(verbosity=2)
