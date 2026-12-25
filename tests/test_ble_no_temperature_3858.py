#!/usr/bin/env python3
"""TASK-3858: a BLE sensor that has not sent a temperature yet gives no temperature, not 0.0 C.

A sensor may send humidity or battery in an advert of its own, before its first temperature. The slot was zeroed and became
"fresh", so SAT, the area temperature, MQTT and REST got 0.0 C. And an advert without a temperature made an old temperature
fresh again: a sensor that goes on with humidity only, or comes back with it after a silence. The test cuts the real code out of the firmware and compiles it:
the part of onResult() that merges an advert into the slot, satBLEUpdateState(), satBLERosterSendJSON() (SATble.ino) and
satBLEPublishStateTopics() (MQTTstuff.ino). OTGW_BLE_INO and OTGW_MQTT_INO select other sources, for the red run.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import test_sat_ble_pin_only as pin  # noqa: E402

BLE_INO = Path(os.environ.get("OTGW_BLE_INO", pin.FW / "SATble.ino"))
MQTT_INO = Path(os.environ.get("OTGW_MQTT_INO", pin.FW / "MQTTstuff.ino"))
PIN = "AA:AA:AA:AA:AA:01"

STUBS = r"""
#include <string>
#include <cstdlib>
#define HAS_REMOTE_TELEMETRY 1
#define snprintf_P snprintf
#define strlcpy(d, s, n) snprintf((d), (n), "%s", (s))
#define BLE_MAC_COMPACT_SIZE 13
#define SAT_EPS_TEMP 0.05f
#define SAT_EPS_TEMP_COARSE 0.1f
#define REST_SIZE_BLE_ROSTER 1
static float g_area[4] = {NAN, NAN, NAN, NAN}, g_rec = -99.0f;
static void satSetAreaTemp(uint8_t a, float t) { g_area[a] = t; }
static void remoteTelemetryEvBle(uint8_t, float t, float, uint8_t, int8_t) { g_rec = t; }
"""

READERS = r"""
struct SATShadowF { int x = 0; }; struct SATShadowI { int x = 0; };
static std::string g_mqtt, g_json;
static bool publishIfChangedF(const char* t, float v, SATShadowF&, float, uint8_t, bool) { char b[96]; snprintf(b, sizeof b, "%s=%.2f;", strrchr(t, '/') + 1, v); g_mqtt += b; return true; }
static bool publishIfChangedI(const char*, int32_t, SATShadowI&, bool) { return true; }
struct AsyncResponseStream {}; static AsyncResponseStream g_strm;
static AsyncResponseStream* restBeginStreamSized(const char*, int) { return &g_strm; }
static void restFinalize() {}
static bool psramFound() { return true; } static bool bleActive() { return true; }
static const char* bleScanState() { return ""; }
static bool _bleInitialized = true; static uint32_t _bleRosterFullCount = 0;
struct JsonEmit {
  JsonEmit(AsyncResponseStream&) {}
  void beginObject() {} void endObject() {} void beginArray(const char*) {} void endArray() {}
  void field(const char* k, float v) { char b[64]; snprintf(b, sizeof b, "%s=%.2f;", k, v); g_json += b; }
  void field(const char*, const char*) {} void field(const char*, bool) {} void field(const char*, int32_t) {} void field(const char*, uint32_t) {}
};
"""

MAIN = r"""
struct Dev { int getRSSI() { return -60; } };
static void advert(int slot, const char* macBuf, float temp, float hum, uint8_t batt) {
  Dev d; Dev* dev = &d; char nameBuf[32] = "";
  const bool isNewSlot = (settings.sat.sBleMac[slot][0] == '\0');
@MERGE@
}
static void show(const char* what) {
  satBLEUpdateState(); g_mqtt.clear(); g_json.clear();
  const BLERuntime& snap = _bleRuntime[0];
  satBLEPublishStateTopics("aaaaaaaaaa01", @TEMPARG@, @HUMARG@, @BATTARG@, snap.iRssi);
  satBLERosterSendJSON();
  printf("%s valid=%d sat=%.2f area=%.2f rec=%.2f count=%d mqtt=%s json=%s\n", what, (int)state.sat.bBleTempValid,
         state.sat.bBleTempValid ? state.sat.fBleTemp : NAN, g_area[0], g_rec, (int)state.sat.iBleSensorCount, g_mqtt.c_str(), g_json.c_str());
}
int main(int, char** argv) {
  const char* mac = "AA:AA:AA:AA:AA:01";
  settings.mqtt.bEnable = true; state.mqtt.bConnected = true;
  strcpy(settings.sat.sBleMAC, mac); strcpy(settings.sat.sSensorArea[0], mac);
  if (!strcmp(argv[1], "known")) strcpy(settings.sat.sBleMac[0], mac);          // the roster came from the settings at the start
  if (!strcmp(argv[1], "fallback")) {
    settings.sat.bBleFailover = true; strcpy(settings.sat.sSensorArea[1], "CC:CC:CC:CC:CC:03");
    advert(2, "CC:CC:CC:CC:CC:03", 20.5f, NAN, 0xFF);
  }
  if (!strcmp(argv[1], "stops")) {                       // the temperature stops, the humidity goes on every minute
    const uint32_t t0 = g_ms; advert(0, mac, 21.5f, NAN, 0xFF); show("start");
    for (int m = 1; m <= 10; m++) { g_ms = t0 + m * 60000u; g_area[0] = NAN; advert(0, mac, NAN, 55.0f, 0xFF); char n[8]; snprintf(n, sizeof n, "m%d", m); show(n); }
    g_ms = t0 + 1000u; advert(0, mac, NAN, 55.0f, 0xFF); g_area[0] = NAN; show("wrap");   // millis() is back at it, 49.7 days later
    advert(0, mac, 19.0f, NAN, 0xFF); show("again"); return 0;
  }
  if (!strcmp(argv[1], "silence")) {                     // silent for 10 minutes, then humidity first; the loop looks once a minute, or not at all
    for (int look = 0; look < 2; look++) {
      advert(0, mac, 21.5f, NAN, 0xFF); show("start");
      for (int m = 0; m < 10; m++) { g_ms += 60000u; if (look) satBLEUpdateState(); }
      g_area[0] = NAN; advert(0, mac, NAN, 55.0f, 0xFF); show(look ? "back_looked" : "back");
    }
    return 0;
  }
  advert(0, mac, NAN, 55.0f, 0xFF); show("humidity");
  g_ms += 5000; advert(0, mac, NAN, NAN, 80); show("battery");
  g_ms += 5000; advert(0, mac, 0.0f, NAN, 0xFF); show("zero");
  g_ms += 5000; advert(0, mac, 21.5f, NAN, 0xFF); show("temp");
  g_ms += 5000; advert(0, mac, NAN, 56.0f, 0xFF); show("later");
  return 0;
}
"""


def one(s, a, b):
    if s.count(a) != 1:
        raise AssertionError(f"{s.count(a)} times in the harness: {a[:60]}")
    return s.replace(a, b)


def build(main=MAIN, readers=READERS, more=lambda ble: ""):
    ble, mqtt = pin.read(BLE_INO), pin.read(MQTT_INO)
    a = ble.index("    portENTER_CRITICAL(&_bleSensorsMux);\n    if (isNewSlot) {")
    end = "    portEXIT_CRITICAL(&_bleSensorsMux);\n"
    merge = ble[a:ble.index(end, a) + len(end)]
    # the arguments that satBLEPublishMQTT() itself passes for the temperature, the humidity and the battery
    call = ble[ble.index("  satBLEPublishStateTopics(macCompact,"):]
    arg, humarg, battarg = (a.strip() for a in call.split(",\n")[1:4])
    src = pin.build_ble(ble)
    src = src[:src.index("static void seen(")]
    src = one(src, "static void satSetAreaTemp(uint8_t, float) {}\n", STUBS)
    src = one(src, "bool bBleFailover; bool bBlePinNotice; } sat; }", "bool bBleFailover; bool bBlePinNotice; bool bBleEnable, bBleRiskAck, bBleNameFilterIngest; char sBleNamePrefix[32], "
              "sBleLabel[SAT_BLE_MAX_ROSTER][24], sBleBindkey[SAT_BLE_MAX_ROSTER][33]; } sat; struct { bool bEnable; } mqtt; }")
    src = one(src, "uint32_t iBleTempLastMs; } sat; }", "uint32_t iBleTempLastMs; } sat; struct { bool bConnected; } mqtt; }")
    src += readers + pin.func(mqtt, "void satBLEPublishStateTopics(const char* macCompact") + pin.func(ble, "void satBLERosterSendJSON()\n{")
    return src + more(ble) + main.replace("@MERGE@", merge).replace("@TEMPARG@", arg).replace("@HUMARG@", humarg).replace("@BATTARG@", battarg)


class NoTemperature(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = Path(tempfile.mkdtemp(prefix="ble3858_"))
        cls.addClassCleanup(shutil.rmtree, cls.d, ignore_errors=True)
        cpp = cls.d / "t.cpp"
        cpp.write_text(build(), encoding="utf-8")
        cls.exe = pin.compile_cpp(cpp, cls.d / "t.exe")

    def run_case(self, name):
        if self.exe is None:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), name], capture_output=True, text=True, check=True).stdout
        print(name, out, sep="\n")
        rows = {}
        for line in out.splitlines():
            what, rest = line.split(" ", 1)
            rows[what] = dict(kv.split("=", 1) for kv in rest.split(" "))
        return rows

    def test_a_new_sensor_gives_no_temperature_to_control(self):
        r = self.run_case("new")
        for what in ("humidity", "battery"):
            self.assertEqual((r[what]["valid"], r[what]["area"]), ("0", "nan"), what)
            self.assertEqual(r[what]["count"], "1", "the sensor is still counted as seen")

    def test_a_known_sensor_after_a_restart_gives_none_either(self):
        r = self.run_case("known")
        for what in ("humidity", "battery"):
            self.assertEqual((r[what]["valid"], r[what]["area"]), ("0", "nan"), what)

    def test_mqtt_rest_and_the_recorder_show_no_temperature(self):
        r = self.run_case("new")["humidity"]
        self.assertNotIn("temp=", r["mqtt"])
        self.assertIn("rh=55.00", r["mqtt"])
        self.assertNotIn("temp=", r["json"])
        self.assertIn("hum=55.00", r["json"])
        self.assertEqual(r["rec"], "nan")

    def test_a_chosen_area_sensor_takes_over_until_the_first_temperature(self):
        r = self.run_case("fallback")
        self.assertEqual((r["humidity"]["valid"], r["humidity"]["sat"]), ("1", "20.50"))
        self.assertEqual((r["temp"]["valid"], r["temp"]["sat"]), ("1", "21.50"))

    def none(self, row, what):
        self.assertEqual((row["valid"], row["area"], row["rec"]), ("0", "nan", "nan"), what)
        self.assertNotIn("temp=", row["mqtt"], what)
        self.assertNotIn("temp=", row["json"], what)
        self.assertIn("hum=55.00", row["json"], what)

    def test_a_temperature_that_stops_ends_after_five_minutes(self):
        r = self.run_case("stops")
        for m in range(1, 6):
            self.assertEqual((r[f"m{m}"]["valid"], r[f"m{m}"]["sat"]), ("1", "21.50"), f"minute {m}")
        for what in [f"m{m}" for m in range(6, 11)] + ["wrap"]:
            self.none(r[what], what)
        self.assertEqual((r["again"]["valid"], r["again"]["sat"]), ("1", "19.00"))

    def test_after_a_silence_the_old_temperature_does_not_come_back(self):
        r = self.run_case("silence")
        self.none(r["back"], "back")
        self.none(r["back_looked"], "back_looked")

    def test_a_reported_temperature_counts_also_when_it_is_zero(self):
        r = self.run_case("new")
        for what, t in (("zero", "0.00"), ("temp", "21.50"), ("later", "21.50")):
            self.assertEqual((r[what]["valid"], r[what]["sat"], r[what]["area"], r[what]["rec"]), ("1", t, t, t), what)
            self.assertIn("temp=" + t, r[what]["mqtt"])
            self.assertIn("temp=" + t, r[what]["json"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
