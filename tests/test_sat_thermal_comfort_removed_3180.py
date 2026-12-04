#!/usr/bin/env python3
"""TASK-3180 (register entries 515, 597, 598, 600): the Thermal comfort model is gone; SAT regulates on the measured room
temperature in every path and humidity changes no control value.

Nothing is re-implemented: the real satGetRoomTemp() is cut out of SATcontrol.ino and compiled with a host C++ compiler (with
satHumidityFresh() and satCalcSimmerIndex() in front of it on code that still has them, so the OLD code compiles and runs).
The stub settings struct still carries bThermalComfort = true and the stub state a fresh 70 % humidity: that is "a stored
SATthermalcomfort true and a humidity push", the situation of an upgraded unit. The code under test must not look at either.

  room22  thermostat room 22.0 C, stored thermal comfort true, fresh humidity 70 %
          old code: Summer Simmer Index 26.9 (TASK-204)      fix: 22.0
  nohum   the same without a humidity reading                  both: 22.0 (control, proves the harness reads the room)

The source checks pin the removal: no bThermalComfort, no humidity input handler, no humidity timeout, no Simmer index
helper in the SAT sources, REST, MQTT, settings, web UI and the debug dump; the summer cutoff (bSummerSimmer,
satUpdateSummerSimmer, sat/summer_simmer_enable) stays; sat/ble_humidity stays.

OTGW_SAT_INO points at another copy of SATcontrol.ino (old-vs-fix). Run: python tests/test_sat_thermal_comfort_removed_3180.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = REPO / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", SRC / "SATcontrol.ino"))
PID_INO = SRC / "SATpid.ino"

STUBS = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using std::isnan; using std::isfinite; using std::isinf;
#define F(x) x
#define PSTR(x) x
#define SATTraceTf(...) ((void)0)
#define SATTraceTln(x) ((void)0)
#define SATDebugTf(...) ((void)0)
#define SATDebugTln(x) ((void)0)
struct SatSettings { bool bSimulation=false, bBleEnable=false, bMultiArea=false, bUseExternalTemp=false, bThermalComfort=true;
                     int iMultiAreaCount=0; uint16_t iHumidityTimeoutS=1800; uint32_t iSensorMaxAgeS=21600;
                     uint8_t iRoomSource=0; };
struct Settings { SatSettings sat; };
struct Weather { bool bValid=false; float fHumidity=0; uint32_t iLastUpdateMs=0; };
struct SatState { bool bBleTempValid=false, bExternalTempValid=false, bFallbackActive=false, bHumidityValid=false;
                  float fSimRoomTemp=0, fBleTemp=0, fExternalTemp=0, fHumidity=0; uint32_t iSimDropoutExpiryMs=0,
                  iBleTempLastMs=0, iExternalTempLastMs=0, iLastKnownRoomMs=0, iHumidityLastMs=0; Weather weather; };
struct OtBusState { uint32_t iTrThermostatMs = 0; };
struct State { SatState sat; OtBusState otBus; };
struct OTSys { float Tr = 22.0f; }; static OTSys OTcurrentSystemState;
static Settings settings; static State state;
static const uint32_t SAT_STALE_TEMP_BLE_MS = 300000UL, SAT_STALE_TEMP_MS = 300000UL;
static bool satRoomTempValid(float v) { return !std::isnan(v) && v >= -10.0f && v <= 50.0f; }
static const uint8_t SAT_ROOMSRC_AUTO = 0, SAT_ROOMSRC_THERMOSTAT = 1, SAT_ROOMSRC_EXTERNAL = 2, SAT_ROOMSRC_BLE = 3, SAT_ROOMSRC_AREAS = 4, SAT_ROOMSRC_MAX = 4;
static uint32_t g_ms = 1000;
static uint32_t millis() { return g_ms; }
static float satGetWeightedRoomTemp() { return NAN; }
static float satGetOutsideTemp() { return 10.0f; }
static float satEstimateRoomTemp(float) { return 20.0f; }
@ROOM@
int main(int argc, char** argv) {
  const char* sc = argv[1];
  g_ms = 10000000UL;
  state.sat.iLastKnownRoomMs = g_ms;
  OTcurrentSystemState.Tr = 22.0f;
  state.otBus.iTrThermostatMs = g_ms;
  if (!strcmp(sc, "room22")) {
    state.sat.fHumidity = 70.0f; state.sat.bHumidityValid = true; state.sat.iHumidityLastMs = g_ms;
  }
  printf("room=%.2f\n", satGetRoomTemp());
  return 0;
}
"""


def build_cpp(src: str) -> str:
    # satGetRoomTemp() from the helper in front of it (old code: satHumidityFresh) to its closing "return otRoom;"
    start = "static bool satHumidityFresh" if "static bool satHumidityFresh" in src else "// TASK-3015: which source the last satGetRoomTemp() used"
    a = src.index(start)
    b = src.index("\n  return otRoom;\n}\n", a) + len("\n  return otRoom;\n}\n")
    room = src[a:b]
    if "static float satCalcSimmerIndex" in src:   # old code: the index helpers that satGetRoomTemp() calls
        pid = PID_INO.read_text(encoding="utf-8").replace("\r\n", "\n")
        rounding = pid[pid.index("//=== PID rounding"):pid.index("//=== Restore PID internal state")]
        sa = src.index("static float satCalcSimmerIndex")
        sb = src.index("Circulatory Collapse Imminent", sa)
        sb = src.index("\n}\n", sb) + 3
        room = rounding + src[sa:sb] + room
    return STUBS.replace("@ROOM@", room)


class RoomTempIgnoresHumidity(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        cpp = d / "t.cpp"
        cpp.write_text(build_cpp(SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n")), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def room(self, sc):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), sc], capture_output=True, text=True, check=True).stdout
        return float(re.match(r"room=([-\d.]+)", out).group(1))

    def test_stored_thermal_comfort_and_fresh_humidity_leave_the_room_temperature_alone(self):
        self.assertEqual(self.room("room22"), 22.0, "22.0 C at 70 % must stay 22.0 (old code: Summer Simmer Index 26.9)")

    def test_control_without_humidity(self):
        self.assertEqual(self.room("nohum"), 22.0)


def read(rel):
    return (SRC / rel).read_text(encoding="utf-8").replace("\r\n", "\n")


class RemovalIsComplete(unittest.TestCase):
    """Source checks: what the removal takes out, and what must stay."""

    REMOVED = {
        "SATtypes.h": ["bThermalComfort", "iHumidityTimeoutS", "bHumidityValid", "iHumidityLastMs"],
        "SATcontrol.ino": ["bThermalComfort", "iHumidityTimeoutS", "satHandleHumidity", "satNoteBleHumidity", "satHumidityFresh",
                           "satCalcSimmerIndex", "satSimmerPerception", "bHumidityValid", "iHumidityLastMs", "sat/thermal_comfort",
                           "sat/humidity_timeout_s", "sat/humidity\"", "sat/humidity_valid", "sat/summer_simmer_index",
                           "sat/summer_simmer_perception"],
        "settingStuff.ino": ["SATthermalcomfort", "SAThumiditytimeout"],
        "restAPI.ino": ["thermal_comfort", "humidity_timeout", "satthermalcomfort", "sathumiditytimeout", "satHandleHumidity",
                        "state.sat.humidity\"", "state.sat.humidity_valid"],
        "MQTTstuff.ino": ["thermal_comfort", "humidity_timeout_s", "satHandleHumidity", "_satHumidityCmd"],
        "handleDebug.ino": ["thermal_comfort", "humidity_timeout_s", "humidity_valid"],
        "settingsHelp.h": ["satthermalcomfort", "sathumiditytimeout"],
        "OTGW-firmware.h": ["satNoteBleHumidity"],
        "SATble.ino": ["satNoteBleHumidity"],
        "data/v2.js": ["satthermalcomfort", "sathumiditytimeout"],
    }

    def test_removed_names_are_gone(self):
        bad = []
        for f, names in self.REMOVED.items():
            text = read(f)
            for n in names:
                if n in text:
                    bad.append("%s still has %r" % (f, n))
        self.assertEqual(bad, [])

    def test_the_summer_cutoff_and_the_ble_humidity_topic_stay(self):
        sat = read("SATcontrol.ino")
        for n in ("bSummerSimmer", "satUpdateSummerSimmer", "sat/summer_simmer_enable"):
            self.assertIn(n, sat, "the summer cutoff stays (entries 190, 597): " + n)
        self.assertIn("sat/ble_humidity", read("SATble.ino"))

    def test_retired_entity_lines_cover_the_removed_retained_topics(self):
        disc = read("MQTTHaDiscovery.cpp")
        for t in ("/sat/thermal_comfort", "/sat/humidity_timeout_s"):
            self.assertRegex(disc, re.escape(t) + r'"\s*\},\s*//\s*RETIRED-SAT-ENTITY', t)


if __name__ == "__main__":
    unittest.main(verbosity=2)
