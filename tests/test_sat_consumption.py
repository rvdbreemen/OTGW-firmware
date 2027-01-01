#!/usr/bin/env python3
"""TASK-1484 / TASK-1506: sat/consumption (CH) and sat/consumption_dhw (gas m3/h) follow the min/max settings.

thermo-nova "Current Consumption (Device)" (custom_components/sat/sensor.py:219-262, pinned
7beaaf5): the sensor exists only when minimum and maximum consumption are both > 0
(sensor.py:62-66); its value is 0 unless the coordinator is active (for the OpenTherm Gateway via MQTT: the boiler's
CH-mode bit, coordinator/mqtt/opentherm.py:60-61) and the flame is on (sensor.py:252), otherwise
min + modulation/100 * (max - min), rounded to 3 decimals (sensor.py:252-259).

TASK-1506 (Sergeant D entries 144, 145): the consumption is split. sat/consumption is the CH value:
flame on AND the boiler's CH-mode bit (0x02) set AND the DHW-active bit (0x04) not set. The new
sat/consumption_dhw is flame on AND the DHW-active bit. Both are 0 with the flame off.

Behaviour part: the test cuts the REAL "Gas consumption m3/h" block out of satPublishMQTT() in
src/OTGW-firmware/SATcontrol.ino (brace-matched from its comment anchor), wraps it in stubs
(settings, state, satIsFlameOn, isCentralHeatingActive, OTcurrentSystemState, a publishIfChangedF that records topic and
value) and compiles it with a host C++ compiler. Without a compiler the cases are skipped.

Persistence part: the new keys must round-trip through the REAL settings writer/reader
(writeJsonFloatKV -> parseJsonKVLine -> clampSettingFloat, the harness of
tests/test_settings_float_roundtrip.py), and the REST GET field, POST whitelist, v2 UI field and
help text must name them (source checks).

Old-vs-fix: OTGW_SAT_INO=<old SATcontrol.ino> and OTGW_SETTINGSTUFF_INO=<old settingStuff.ino>
(read by the round-trip harness) point at another revision.

Run: python tests/test_sat_consumption.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_published_curve import compile_cpp  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
SRC = REPO / "src" / "OTGW-firmware"
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", SRC / "SATcontrol.ino"))
ANCHOR = "// Gas consumption m3/h (Task #52)"

STUBS = r"""
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <cmath>
using std::isnan; using std::isfinite; using std::isinf;
struct __FlashStringHelper;
#define F(s) (reinterpret_cast<const __FlashStringHelper*>(s))
struct SatSettings { float fMinConsumption = 0, fMaxConsumption = 0; bool bSimulation = false; };
struct Settings { SatSettings sat; };
struct SatState { bool bActive = false; };
struct State { SatState sat; };
struct OTSys { float RelModLevel = 0; unsigned char SlaveStatus = 0; };
struct SATShadowF { float last; unsigned short nextRepublishS; bool valid; };
static Settings settings; static State state; static OTSys OTcurrentSystemState;
static SATShadowF s_consumption, s_consumption_dhw;
static const float SAT_EPS_FRACTION = 0.005f;
static bool g_flame = false;
static bool satIsFlameOn() { return g_flame; }
static bool isCentralHeatingActive() { return OTcurrentSystemState.SlaveStatus & 0x02; }
static bool isDomesticHotWaterActive() { return OTcurrentSystemState.SlaveStatus & 0x04; }
static int g_pub = 0; static float g_ch = -1, g_dhw = -1; static bool g_haveCh = false, g_haveDhw = false;
static bool publishIfChangedF(const __FlashStringHelper* t, float v, SATShadowF&, float, int dec, bool) {
  g_pub++; (void)dec;
  const char* n = reinterpret_cast<const char*>(t);
  if (!strcmp(n, "sat/consumption")) { g_ch = v; g_haveCh = true; }
  else if (!strcmp(n, "sat/consumption_dhw")) { g_dhw = v; g_haveDhw = true; }
  else { g_pub += 100; }   // unexpected topic
  return true;
}
"""

MAIN = r"""
// argv: min max satActive flame mod slaveStatusBits sim
int main(int argc, char** argv) {
  if (argc != 8) return 2;
  settings.sat.fMinConsumption = (float)atof(argv[1]);
  settings.sat.fMaxConsumption = (float)atof(argv[2]);
  state.sat.bActive = atoi(argv[3]) != 0;
  g_flame = atoi(argv[4]) != 0;
  OTcurrentSystemState.RelModLevel = (float)atof(argv[5]);
  OTcurrentSystemState.SlaveStatus = (unsigned char)atoi(argv[6]);
  settings.sat.bSimulation = atoi(argv[7]) != 0;
  run_block();
  printf("pub=%d ch=%s%.4f dhw=%s%.4f\n", g_pub, g_haveCh ? "" : "none:", g_ch, g_haveDhw ? "" : "none:", g_dhw);
  return 0;
}
"""


def extract_block(src: str) -> str:
    i = src.find(ANCHOR)
    if i < 0:
        raise AssertionError("consumption block anchor not found in " + str(SAT_INO))
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        depth += src[k] == "{"
        depth -= src[k] == "}"
        if depth == 0:
            return src[j:k + 1]
    raise AssertionError("unterminated consumption block")


class ConsumptionPublish(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        src = SAT_INO.read_text(encoding="utf-8")
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(STUBS + "static void run_block()\n" + extract_block(src) + "\n" + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    CH, DHW = 0x02, 0x04

    def run_block(self, mn, mx, active, flame, mod, status=0x02, sim=False):
        """Returns (publish count, CH value or None, DHW value or None)."""
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), str(mn), str(mx), str(int(active)), str(int(flame)), str(mod),
                              str(status), str(int(sim))],
                             capture_output=True, text=True, check=True).stdout
        m = re.match(r"pub=(\d+) ch=(none:)?(-?[\d.]+) dhw=(none:)?(-?[\d.]+)", out)
        self.assertIsNotNone(m, out)
        return (int(m.group(1)), None if m.group(2) else float(m.group(3)),
                None if m.group(4) else float(m.group(5)))

    def flow(self, mod, mn=0.3, mx=2.5):
        return mn + mod / 100.0 * (mx - mn)

    def test_ch_mode_flame_on_ch_value_dhw_zero(self):
        pub, ch, dhw = self.run_block(0.3, 2.5, True, True, 40, self.CH)
        self.assertEqual(pub, 2, "both topics are published when min/max > 0")
        self.assertAlmostEqual(ch, self.flow(40), places=4)
        self.assertEqual(dhw, 0.0)

    def test_full_and_zero_modulation(self):
        self.assertAlmostEqual(self.run_block(0.3, 2.5, True, True, 100)[1], 2.5, places=4)
        self.assertAlmostEqual(self.run_block(0.3, 2.5, True, True, 0)[1], 0.3, places=4)

    def test_dhw_active_flame_on_dhw_value_ch_zero(self):
        pub, ch, dhw = self.run_block(0.3, 2.5, True, True, 40, self.DHW)
        self.assertEqual(pub, 2)
        self.assertAlmostEqual(dhw, self.flow(40), places=4)
        self.assertEqual(ch, 0.0, "a hot-water draw is not CH consumption")

    def test_dhw_active_with_ch_bit_still_set_counts_as_dhw_only(self):
        # Entry 145: CH consumption is flame AND CH bit AND NOT DHW bit. A boiler that keeps the CH
        # bit while it makes hot water must not be counted twice.
        _, ch, dhw = self.run_block(0.3, 2.5, True, True, 40, self.CH | self.DHW)
        self.assertEqual(ch, 0.0)
        self.assertAlmostEqual(dhw, self.flow(40), places=4)

    def test_zero_when_flame_off(self):
        for status in (self.CH, self.DHW, self.CH | self.DHW):
            pub, ch, dhw = self.run_block(0.3, 2.5, True, False, 40, status)
            self.assertEqual((pub, ch, dhw), (2, 0.0, 0.0), f"status {status:#x}")

    def test_flame_on_without_ch_or_dhw_bit_is_zero(self):
        self.assertEqual(self.run_block(0.3, 2.5, True, True, 40, 0x00)[1:], (0.0, 0.0))

    def test_simulation_flame_stands_in_for_ch_mode(self):
        # Simulation has no boiler status; the thermo-nova simulator's flame implies active
        # (coordinator/simulator/__init__.py:58-63). No DHW draw in simulation.
        _, ch, dhw = self.run_block(0.3, 2.5, True, True, 40, 0x00, sim=True)
        self.assertAlmostEqual(ch, self.flow(40), places=4)
        self.assertEqual(dhw, 0.0)
        self.assertEqual(self.run_block(0.3, 2.5, True, False, 40, 0x00, sim=True)[1:], (0.0, 0.0))

    def test_not_published_unless_both_settings_above_zero(self):
        for mn, mx in ((0, 0), (0.3, 0), (0, 2.5)):
            self.assertEqual(self.run_block(mn, mx, True, True, 40)[0], 0, f"min={mn} max={mx} must not publish")


class ConsumptionSettings(unittest.TestCase):
    KEYS = ("SATminconsumption", "SATmaxconsumption")

    @classmethod
    def setUpClass(cls):
        from test_settings_float_roundtrip import FloatRoundTrip
        FloatRoundTrip.setUpClass()   # compiles the real writer/reader; SkipTest without a compiler
        cls.rt = FloatRoundTrip

    @classmethod
    def tearDownClass(cls):
        cls.rt.tearDownClass()

    def test_keys_round_trip_through_settings_ini(self):
        cases = []
        sstuff = Path(os.environ.get("OTGW_SETTINGSTUFF_INO", SRC / "settingStuff.ino")).read_text(encoding="utf-8")
        for key, field in zip(self.KEYS, ("fMinConsumption", "fMaxConsumption")):
            # the updateSetting() line of this key assigns to its own field, clamped from that field
            pat = (r'strcasecmp_P\(field, PSTR\("' + key + r'"\)\) == 0\)\s*settings\.sat\.' + field
                   + r'\s*=\s*clampSettingFloat\(newValue, settings\.sat\.' + field + r',')
            self.assertIsNotNone(re.search(pat, sstuff), key + ": updateSetting() must assign settings.sat." + field)
        for key in self.KEYS:
            self.assertIn(key, self.rt.decimals, key + ": not written by writeSettings()")
            self.assertEqual(self.rt.rng.get(key), (0.0, 8.0), key + ": clamp range in updateSetting() must be 0..8")
            for v in (0.0, 0.35, 2.5, 8.0):
                cases.append((key, v, self.rt.decimals[key], 0.0, 8.0))
        cases.append(("SATmaxconsumption", 9.5, self.rt.decimals["SATmaxconsumption"], 0.0, 8.0))  # clamps
        out = self.rt.run_cases(self.rt, cases)
        print("\n  key, text in file, value read back:", out)
        for (key, v, *_), (_, _, got) in zip(cases, out):
            self.assertAlmostEqual(float(got), min(v, 8.0), places=4, msg=key)

    def test_rest_ui_help_name_the_keys(self):
        rest = (SRC / "restAPI.ino").read_text(encoding="utf-8")
        v2 = Path(os.environ.get("OTGW_V2_JS", str(SRC / "data" / "v2.js"))).read_text(encoding="utf-8")   # mutant runs point it at an edited copy
        hlp = (SRC / "settingsHelp.h").read_text(encoding="utf-8")
        types = (SRC / "SATtypes.h").read_text(encoding="utf-8")
        for f in ("fMinConsumption", "fMaxConsumption"):
            self.assertRegex(types, r"float\s+" + f + r"\s*=\s*0\.0f;", f + " missing in SatSettings (default 0 = off)")
        start = rest.index("static const char* const PROGMEM knownSettings[] = {")
        whitelist = rest[start:rest.index("};", start)]
        for k in ("satminconsumption", "satmaxconsumption"):
            self.assertRegex(rest, r'addNum\(F\("' + k + r'"\),\s*tmpBuf, "f", 0, 8\)', k + ": no REST GET field")
            self.assertIn('"' + k + '"', whitelist, k + ": not in the POST whitelist (knownSettings)")
            self.assertRegex(v2, k + r":\s*\{ cat: 'sat'", k + ": no v2 label entry")
            # TASK-3284 moved the settings into the SAT Settings tab: SAT_TOPICS lists the topics and their cards (TASK-3345; the old SAT_L3 var is gone)
            bands = v2[v2.index("var SAT_TOPICS"):v2.index("var SAT_GROUP_DESC")]
            self.assertIn("'" + k + "'", bands, k + ": not in a SAT Settings card (SAT_TOPICS)")
            hidden = v2[v2.index("var SAT_NOT_IN_FORMS"):v2.index("};", v2.index("var SAT_NOT_IN_FORMS"))]
            self.assertNotIn(k + ":", hidden, k + ": hidden from the forms (SAT_NOT_IN_FORMS)")
            self.assertIn('"' + k + '":', hlp, k + ": no settingsHelp entry")


if __name__ == "__main__":
    unittest.main(verbosity=2)
