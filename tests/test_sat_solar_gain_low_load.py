#!/usr/bin/env python3
"""TASK-3455 (SAT decision register entry 673): when solar gain calls the boiler output low.

Rule, as Alex Wijn's SAT 5.1.0 (9c2fad9, custom_components/sat/solar_gain.py:101-109, const.py:38): the flame is off, or
the flame is on and a reported modulation is 20.0 % or less. Flame on without a reported modulation is not low.

Nothing is re-implemented: the real satUpdateSolarGain() and satIsFlameOn() are cut out of SATcontrol.ino (build_cpp() of
test_sat_solar_gain_no_sun) and called once per simulated minute, with a room that rises 3 C/h, a high sun and open valves,
so only the low output rule and our own 10 minutes decide.

OTGW_SAT_INO points at another copy of SATcontrol.ino for the old-vs-fix run. Red on the code before this task:
flame_off_high, exactly_20, unknown, sim_low, sim_high and one_burst.

Run: python tests/test_sat_solar_gain_low_load.py
"""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_sat_pwm_override import compile_cpp  # noqa: E402
from test_sat_solar_gain_no_sun import SAT_INO, STUBS, build_cpp  # noqa: E402

MAIN = r"""
static void boiler(bool flame, float mod) { OTcurrentSystemState.Statusflags = flame ? 0x08 : 0; OTcurrentSystemState.RelModLevel = mod; }
int main(int argc, char** argv) {
  const char* sc = argv[1];
  auto is = [&](const char* n) { return !strcmp(sc, n); };
  for (int m = 0; m <= 40; m++) {
    g_ms = 1000 + (uint32_t)m * 60000UL;
    g_room = 20.0f + 3.0f * (float)m / 60.0f;
    state.sat.fSunElevation = 30.0f; state.sat.bSunElevationValid = true; state.sat.iSunElevLastMs = g_ms;
    if (is("flame_off_high"))    boiler(false, 80.0f);
    if (is("flame_off_unknown")) { boiler(false, 0.0f); g_modReportedAt = 0; }
    if (is("on_10"))             boiler(true, 10.0f);
    if (is("exactly_20"))        boiler(true, 20.0f);
    if (is("just_above_20"))     boiler(true, 20.5f);
    if (is("unknown"))           { boiler(true, 0.0f); g_modReportedAt = 0; }
    if (is("one_burst"))         boiler(m == 8, 80.0f);         // one minute at 80 % while the 10 minutes run
    if (is("burst_when_active")) boiler(true, m < 20 ? 10.0f : 80.0f);   // boiler starts to work hard after solar gain switched on
    if (is("sim_low") || is("sim_high")) {                      // simulation: the simulated boiler counts, not the bus
      settings.sat.bSimulation = true; g_modReportedAt = 0;
      state.sat.bSimFlameOn = true; state.sat.iSimModulation = is("sim_low") ? 10 : 50;
      boiler(false, is("sim_low") ? 90.0f : 0.0f);
    }
    satUpdateSolarGain();
    printf("%d %d\n", m, (int)state.sat.bSolarGainActive);
  }
  return 0;
}
"""


class SolarGainLowLoad(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.TemporaryDirectory()
        d = Path(cls.dir.name)
        stubs = STUBS[:STUBS.index("int main(")] + MAIN
        cpp = d / "t.cpp"
        cpp.write_text(build_cpp(SAT_INO.read_text(encoding="utf-8").replace("\r\n", "\n"), stubs), encoding="utf-8")
        cls.exe = compile_cpp(cpp, d / "t.exe")

    @classmethod
    def tearDownClass(cls):
        cls.dir.cleanup()

    def on(self, sc):
        """The minutes in which solar gain is active."""
        if not self.exe:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), sc], capture_output=True, text=True, check=True).stdout
        return [int(m) for m, a in (ln.split() for ln in out.strip().split("\n")) if a == "1"]

    def assert_starts(self, sc):
        on = self.on(sc)
        self.assertTrue(on, f"{sc}: low output, so solar gain starts")
        self.assertGreater(on[0], 10, f"{sc}: not before our 10 minutes")
        return on[0]

    def test_flame_off_is_low_whatever_the_last_modulation(self):
        self.assert_starts("flame_off_high")

    def test_flame_off_is_low_without_a_modulation_value(self):
        self.assert_starts("flame_off_unknown")

    def test_flame_on_at_10_percent_is_low(self):
        self.assert_starts("on_10")

    def test_flame_on_at_exactly_20_percent_is_low(self):
        self.assert_starts("exactly_20")

    def test_flame_on_above_20_percent_is_not_low(self):
        self.assertEqual(self.on("just_above_20"), [])

    def test_flame_on_without_a_modulation_value_is_not_low(self):
        self.assertEqual(self.on("unknown"), [])

    def test_one_burst_restarts_the_10_minutes(self):
        self.assertGreater(self.assert_starts("one_burst"), 18)

    def test_a_working_boiler_does_not_end_an_active_solar_gain(self):
        on = self.on("burst_when_active")   # unchanged by entry 673: only the rise rate and the sun end it
        self.assertTrue(on and on[0] < 20, "premise: active before the boiler starts")
        self.assertEqual(on[-1], 40)

    def test_simulation_uses_the_simulated_boiler(self):
        self.assert_starts("sim_low")
        self.assertEqual(self.on("sim_high"), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
