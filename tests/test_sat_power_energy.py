#!/usr/bin/env python3
"""TASK-1258: host test for satUpdatePowerEnergy() (sat/power and the gas estimate).

The function under test is NOT re-implemented here. The test cuts the real
satUpdatePowerEnergy() text out of src/OTGW-firmware/SATcontrol.ino, wraps it in a
small stub header (settings, state, millis, satIsFlameOn) and compiles it with a host
C++ compiler (g++, clang++ or MSVC cl via vswhere). The cases then run against that
compiled code. Without a host compiler the test is skipped, it does not pass silently.

Cases: CH phase, DHW phase with and without a DHW capacity, flame off, the clamps,
the efficiency division and the rated-input switch/cap of the gas estimate.

TASK-3730: P = Pmin + MsgID 17 / 100 * (Pmax - Pmin) while the flame burns; per value a typed setting, then
MsgID 15, then the default maximum or the 20 % estimate. TASK-3736: satPowerIdleStep() when SAT does not control.
On a source from before those tasks the missing functions are stubbed empty, so the new cases fail there.

Run: python tests/test_sat_power_energy.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
# OTGW_SAT_INO points at another copy, e.g. `git show HEAD:src/OTGW-firmware/SATcontrol.ino` for old-vs-fix.
SAT_INO = Path(os.environ.get("OTGW_SAT_INO", REPO / "src" / "OTGW-firmware" / "SATcontrol.ino"))

STUBS = r"""
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
struct SatSettings { float fBoilerCapacity, fDhwCapacity, fBoilerRatedKW, fBoilerEfficiency, fBoilerMinPower; bool bSimulation; };
struct Settings { SatSettings sat; };
struct SatState { bool bDhwActive; bool bActive; uint8_t iSimModulation; float fCurrentPower, fEnergyTotal, fEnergyEstimatedKWh;
                  uint32_t iEnergyLastMs, iEstEnergyLastMs; };
struct State { SatState sat; };
struct OTSys { float RelModLevel; uint16_t MaxCapacityMinModLevel; float DHWFlowRate = 0; };  // DHWFlowRate: only the pre-TASK-1258 code reads it
static Settings settings; static State state; static OTSys OTcurrentSystemState;
static bool g_flame = true; static uint32_t g_ms = 0;
static uint32_t millis() { return g_ms; }
static bool satIsFlameOn() { return g_flame; }
static float satGetFlowTemp() { return 0; } static float satGetReturnTemp() { return 0; }  // pre-TASK-1258 code only
"""

MAIN = r"""
// argv: capacity dhwCap ratedKW eff dhwActive flame mod minPower msgid15HB msgid15LB sim simMod gapS
int main(int argc, char** argv) {
  if (argc != 14) return 2;
  settings.sat.fBoilerCapacity = (float)atof(argv[1]);
  settings.sat.fDhwCapacity    = (float)atof(argv[2]);
  settings.sat.fBoilerRatedKW  = (float)atof(argv[3]);
  settings.sat.fBoilerEfficiency = (float)atof(argv[4]);
  state.sat.bDhwActive = atoi(argv[5]) != 0;
  g_flame = atoi(argv[6]) != 0;
  OTcurrentSystemState.RelModLevel = (float)atof(argv[7]);
  settings.sat.fBoilerMinPower = (float)atof(argv[8]);
  OTcurrentSystemState.MaxCapacityMinModLevel = (uint16_t)((atoi(argv[9]) << 8) | atoi(argv[10]));
  settings.sat.bSimulation = atoi(argv[11]) != 0;
  state.sat.iSimModulation = (uint8_t)atoi(argv[12]);
  const uint32_t gapMs = (uint32_t)atoi(argv[13]) * 1000u;   // > 0: SAT stops for this long after the two ticks, then ticks once
  state.sat.bActive = true;
  g_ms = 1000;  satUpdatePowerEnergy();      // seeds the integrators
  g_ms = 1000 + 36000; satUpdatePowerEnergy();  // 36 s = 0.01 h
  satPowerIdleStep();                           // SAT controls: must change nothing
  if (gapMs) {
    state.sat.bActive = false; satPowerIdleStep();
    printf("%.4f ", state.sat.fCurrentPower);   // the power while SAT is stopped
    g_ms += gapMs; state.sat.bActive = true; satUpdatePowerEnergy();
  } else if (settings.sat.bSimulation && argc > 13 && argv[13][0] == '-') {   // gapS "-0": leave the simulation, two real ticks
    settings.sat.bSimulation = false;
    g_ms += 36000; satUpdatePowerEnergy();
    g_ms += 36000; satUpdatePowerEnergy();
  }
  printf("%.4f %.6f %.6f\n", state.sat.fCurrentPower, state.sat.fEnergyTotal, state.sat.fEnergyEstimatedKWh);
  return 0;
}
"""


def extract_function() -> str:
    src = SAT_INO.read_text(encoding="utf-8")
    m = re.search(r"^static void satUpdatePowerEnergy\(\)\s*\{.*?^\}\s*$", src, re.S | re.M)
    if not m:
        raise AssertionError("satUpdatePowerEnergy() not found in SATcontrol.ino")
    parts = [_optional(src, r"^enum SatPowerSrc[^\n]*$", TYPES), _optional(src, r"^struct SatPowerRange[^\n]*$", TYPES),
             _optional(src, r"^static const float SAT_BOILER_CAPACITY_DEFAULT_KW[^\n]*$"),
             _optional(src, r"^static const float SAT_MIN_POWER_EST_FRACTION[^\n]*$"),
             _optional(src, r"^static SatPowerRange satBoilerPowerRange\(\)\s*\{.*?^\}\s*$"),
             _optional(src, r"^static void satPowerIdleStep\(\)\s*\{.*?^\}\s*$") or "static void satPowerIdleStep() {}"]
    return "\n".join(parts + [m.group(0)])


TYPES = REPO / "src" / "OTGW-firmware" / "SATtypes.h"


def _optional(src, pattern, path=None):
    m = re.search(pattern, path.read_text(encoding="utf-8") if path else src, re.S | re.M)
    return m.group(0) if m else ""


def _vcvars():
    vswhere = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / \
        "Microsoft Visual Studio" / "Installer" / "vswhere.exe"
    if not vswhere.exists():
        return None
    out = subprocess.run([str(vswhere), "-latest", "-products", "*", "-requires",
                          "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                          "-property", "installationPath"],
                         capture_output=True, text=True).stdout.strip()
    bat = Path(out) / "VC" / "Auxiliary" / "Build" / "vcvars64.bat" if out else None
    return bat if bat and bat.exists() else None


def build(workdir: Path):
    cpp = workdir / "t.cpp"
    cpp.write_text(STUBS + extract_function() + MAIN, encoding="utf-8")
    exe = workdir / "t.exe"
    for cc in ("g++", "clang++"):
        if shutil.which(cc):
            subprocess.run([cc, "-std=c++17", "-Wall", "-o", str(exe), str(cpp)], check=True)
            return exe
    bat = _vcvars()
    if bat:
        cmd = f'call "{bat}" >nul && cl /nologo /std:c++17 /EHsc /Fe:"{exe}" /Fo:"{workdir}\\\\" "{cpp}"'
        subprocess.run(cmd, shell=True, check=True, cwd=workdir, capture_output=True)
        return exe
    return None


class SatPowerEnergy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        try:
            cls.exe = build(Path(cls.tmp.name))
        except subprocess.CalledProcessError as e:
            raise AssertionError(f"host compile failed: {e.stdout or e.stderr or e}")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def setUp(self):
        if not self.exe:
            self.skipTest("no host C++ compiler (g++, clang++ or MSVC)")

    def run_case(self, cap, dhw_cap, rated, eff, dhw, flame, mod, min_kw=0, hb=0, lb=0, sim=False, sim_mod=0, gap_s=0):
        out = subprocess.run([str(self.exe), str(cap), str(dhw_cap), str(rated), str(eff),
                              str(int(dhw)), str(int(flame)), str(mod), str(min_kw), str(hb), str(lb),
                              str(int(sim)), str(sim_mod), str(gap_s)],
                             capture_output=True, text=True, check=True).stdout.split()
        return tuple(float(x) for x in out)  # power kW, energy kWh, estimated gas kWh

    def test_ch_phase_uses_boiler_capacity(self):
        p, e, g = self.run_case(12, 23, 30, 0.9, False, True, 100)
        self.assertAlmostEqual(p, 12.0, places=3)
        self.assertAlmostEqual(e, 12.0 * 0.01, places=4)
        self.assertAlmostEqual(g, 12.0 / 0.9 * 0.01, places=4)

    def test_dhw_phase_uses_dhw_capacity(self):
        p, e, g = self.run_case(12, 23, 30, 0.9, True, True, 100)
        self.assertAlmostEqual(p, 23.0, places=3)           # not capped back to 12 x 1.1
        self.assertAlmostEqual(e, 23.0 * 0.01, places=4)
        self.assertAlmostEqual(g, 23.0 / 0.9 * 0.01, places=4)

    def test_dhw_capacity_zero_falls_back_to_boiler_capacity(self):
        p, _, _ = self.run_case(12, 0, 30, 0.9, True, True, 50)
        self.assertAlmostEqual(p, 7.2, places=3)            # estimated minimum 2.4 kW + half of the 9.6 kW above it (TASK-3730)

    def test_dhw_capacity_ignored_while_dhw_inactive(self):
        p, _, _ = self.run_case(12, 23, 30, 0.9, False, True, 50)
        self.assertAlmostEqual(p, 7.2, places=3)

    # --- TASK-3730: the minimum burner output ---
    def power(self, cap, mod, **kw):
        dhw_cap = kw.pop("dhw_cap", 0)
        dhw = kw.pop("dhw", False)
        return self.run_case(cap, dhw_cap, 0, 0.9, dhw, kw.pop("flame", True), mod, **kw)[0]

    def test_zero_modulation_with_flame_is_the_minimum(self):
        self.assertAlmostEqual(self.power(24, 0, hb=24, lb=20), 4.8, places=3)

    def test_middle_of_the_range(self):
        self.assertAlmostEqual(self.power(35, 0, hb=35, lb=25), 8.75, places=3)
        self.assertAlmostEqual(self.power(35, 50, hb=35, lb=25), 21.875, places=3)
        self.assertAlmostEqual(self.power(35, 100, hb=35, lb=25), 35.0, places=3)

    def test_hot_water_has_the_same_minimum_and_its_own_maximum(self):
        self.assertAlmostEqual(self.power(24, 50, hb=24, lb=20, dhw=True, dhw_cap=30), 17.4, places=3)

    def test_default_capacity_takes_the_boiler_maximum(self):
        self.assertAlmostEqual(self.power(24, 100, hb=35, lb=25), 35.0, places=3)
        self.assertAlmostEqual(self.power(24, 0, hb=35, lb=25), 8.75, places=3)

    def test_msgid15_wins_over_typed_values(self):
        # TASK-3784, Robert 2026-12-23: "nee, MsgID 15 moet winnen."
        self.assertAlmostEqual(self.power(28, 100, hb=35, lb=25), 35.0, places=3)             # typed 28 kW, boiler 35 kW
        self.assertAlmostEqual(self.power(24, 0, hb=35, lb=25, min_kw=5), 8.75, places=3)     # typed 5 kW, boiler 25 % of 35
        self.assertAlmostEqual(self.power(28, 0, hb=35, lb=25, min_kw=5), 8.75, places=3)

    def test_typed_values_apply_without_msgid15(self):
        self.assertAlmostEqual(self.power(28, 100), 28.0, places=3)
        self.assertAlmostEqual(self.power(24, 0, min_kw=3.5), 3.5, places=3)
        self.assertAlmostEqual(self.power(28, 0, hb=0, lb=10), 2.8, places=3)                # typed maximum, boiler minimum 10 % of it
        self.assertAlmostEqual(self.power(28, 0, hb=30, lb=0, min_kw=5), 5.0, places=3)      # boiler maximum, typed minimum

    def test_unknown_minimum_is_20_percent_of_the_maximum_not_zero(self):
        # TASK-3784, Robert 2026-12-23: "minimum = 20% van het maximum vermogen, niet 0"
        self.assertAlmostEqual(self.power(28, 0), 5.6, places=3)                              # typed maximum
        self.assertAlmostEqual(self.power(24, 0, hb=30, lb=0), 6.0, places=3)                 # reported maximum
        self.assertAlmostEqual(self.power(24, 0, dhw=True, dhw_cap=30), 4.8, places=3)        # hot water: the same burner minimum, 20 % of the boiler maximum

    def test_boiler_minimum_is_a_share_of_the_boiler_maximum(self):
        # 25 % of the 35 kW the boiler reports, not of the 28 kW that was typed
        self.assertAlmostEqual(self.power(28, 0, hb=35, lb=25), 8.75, places=3)

    def test_msgid15_absent_or_half_filled(self):
        self.assertAlmostEqual(self.power(24, 0), 4.8, places=3)                 # nothing: 20 % estimate of 24 kW
        self.assertAlmostEqual(self.power(24, 0, hb=30, lb=0), 6.0, places=3)    # no minimum: 20 % of the reported 30 kW
        self.assertAlmostEqual(self.power(24, 0, hb=0, lb=10), 2.4, places=3)    # no maximum: 10 % of 24 kW
        self.assertAlmostEqual(self.power(24, 0, hb=24, lb=150), 4.8, places=3)  # impossible percentage: the estimate

    def test_minimum_above_maximum_is_the_maximum(self):
        self.assertAlmostEqual(self.power(12, 0, min_kw=20), 12.0, places=3)
        self.assertAlmostEqual(self.power(12, 50, min_kw=8, dhw=True, dhw_cap=5), 5.0, places=3)

    def test_modulation_outside_the_scale(self):
        self.assertAlmostEqual(self.power(24, 140, hb=24, lb=20), 24.0, places=3)
        self.assertAlmostEqual(self.power(24, -5, hb=24, lb=20), 4.8, places=3)

    def test_flame_off_beats_the_minimum(self):
        self.assertEqual(self.power(24, 50, hb=24, lb=20, flame=False), 0.0)

    def test_simulation_uses_the_simulated_modulation(self):
        self.assertAlmostEqual(self.power(24, 80, hb=24, lb=20, sim=True, sim_mod=25), 6.0, places=3)

    def test_simulated_heat_is_not_counted(self):
        p, e, g = self.run_case(24, 0, 30, 0.9, False, True, 0, hb=24, lb=20, sim=True, sim_mod=50)
        self.assertAlmostEqual(p, 12.0, places=3)      # shown
        self.assertEqual((e, g), (0.0, 0.0))           # not counted: the counters are saved and retained as real energy

    def test_leaving_the_simulation_does_not_count_the_time_in_it(self):
        _, e, g = self.run_case(24, 0, 30, 0.9, False, True, 100, hb=24, lb=20, sim=True, sim_mod=50, gap_s="-0")
        self.assertAlmostEqual(e, 24.0 * 0.01, places=4)          # only the 36 s between the two real ticks
        self.assertAlmostEqual(g, 24.0 / 0.9 * 0.01, places=4)

    # --- TASK-3736: SAT stopped ---
    def test_stop_gives_zero_power_and_the_gap_is_not_counted(self):
        r = self.run_case(24, 0, 30, 0.9, False, True, 100, hb=24, lb=20, gap_s=1800)
        self.assertEqual(r[0], 0.0)                                  # while stopped
        self.assertAlmostEqual(r[1], 24.0, places=3)                 # back in control
        self.assertAlmostEqual(r[2], 24.0 * 0.01, places=4)          # only the 36 s before the stop
        self.assertAlmostEqual(r[3], 24.0 / 0.9 * 0.01, places=4)

    def test_flame_off_is_zero(self):
        self.assertEqual(self.run_case(12, 23, 30, 0.9, True, False, 100), (0.0, 0.0, 0.0))

    def test_gas_estimate_off_without_rated_input(self):
        p, _, g = self.run_case(12, 23, 0, 0.9, False, True, 100)
        self.assertAlmostEqual(p, 12.0, places=3)
        self.assertEqual(g, 0.0)

    def test_gas_estimate_capped_at_rated_input(self):
        # 24 kW / 0.5 = 48 kW gas, rated input 30 kW: capped to 30 (48 > 33 hits the clamp)
        _, _, g = self.run_case(24, 0, 30, 0.5, False, True, 100)
        self.assertAlmostEqual(g, 30.0 * 0.01, places=4)

    def test_gas_estimate_capped_just_above_rated_input(self):
        # 15 kW / 0.48 = 31.25 kW gas, just above the 30 kW rated input: capped to exactly 30
        _, _, g = self.run_case(15, 0, 30, 0.48, False, True, 100)
        self.assertAlmostEqual(g, 30.0 * 0.01, places=4)

    def test_zero_efficiency_does_not_divide(self):
        p, _, g = self.run_case(12, 0, 30, 0.0, False, True, 100)
        self.assertAlmostEqual(p, 12.0, places=3)
        self.assertEqual(g, 0.0)

    def test_power_clamp_uses_active_capacity(self):
        # modulation above 110 % of the active capacity falls back to the capacity itself
        p, _, _ = self.run_case(12, 23, 30, 0.9, True, True, 120)
        self.assertAlmostEqual(p, 23.0, places=3)


class DhwReplayFixture(unittest.TestCase):
    """The bench replay fixture for TASK-1258 must hold valid OT frames: the firmware
    drops a frame with odd parity, so a bad status frame would never set DHW active."""

    FIXTURE = Path(__file__).resolve().parent / "webui" / "fixtures" / "dhw-power-replay.txt"

    def frames(self):
        return [l.strip() for l in self.FIXTURE.read_text().splitlines() if l.strip()]

    def test_every_frame_has_even_parity(self):
        odd = [f for f in self.frames() if bin(int(f[1:], 16)).count("1") % 2]
        self.assertEqual(odd, [])

    def test_fixture_has_a_ch_phase_and_a_dhw_phase_at_full_modulation(self):
        status = {int(f[1:], 16) & 0xFF for f in self.frames()
                  if f[0] == "B" and (int(f[1:], 16) >> 16) & 0xFF == 0}
        self.assertIn(0x0A, status)   # CH active + flame
        self.assertIn(0x0C, status)   # DHW active + flame
        mod = {int(f[5:], 16) / 256 for f in self.frames()
               if f[0] == "B" and (int(f[1:], 16) >> 16) & 0xFF == 17}
        self.assertEqual(mod, {100.0})


if __name__ == "__main__":
    unittest.main(verbosity=2)
