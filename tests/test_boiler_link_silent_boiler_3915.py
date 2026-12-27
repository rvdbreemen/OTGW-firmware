#!/usr/bin/env python3
"""TASK-3915 (GitHub #747): what the firmware reports when the boiler stops and the thermostat keeps talking.

REAL code: evaluateOTBusLiveness() is cut from src/OTGW-firmware/OTGW-Core.ino and compiled with a host compiler.
Simulated: the clock, one thermostat frame per second, one boiler frame per second until the boiler stops, and the line in
OTDirect.ino that clears bOnline when a status request gets no answer.
The page reads the two flags as otgwconnected (bOnline) and boilerconnected (bBoilerState). It showed the boiler as connected
whenever bOnline was true. The page itself is tested in tests/webui/otd-thermostat-link-3732.test.mjs.

Run: python tests/test_boiler_link_silent_boiler_3915.py
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_pic_settings_cycle_drip import braced, read  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

PRE = r"""
#include <cstdio>
#include <cstdint>
#include <cstdlib>
typedef long long sim_time;
#define time_t sim_time
static sim_time g_now = 1000;
static sim_time simTime(void*) { return g_now; }
#define time(x) simTime(x)
#define nullptr 0
enum class OTBusLivenessTrigger : uint8_t { Frame, FirstFrame, Tick };
struct { struct { bool bOnline = false, bBoilerState = false, bThermostatState = false; sim_time tBoilerLastSeen = 0, tThermostatLastSeen = 0; } otBus; } state;
static bool isFlashing() { return false; }
static void publishBoilerConnectedState() {} static void publishThermostatConnectedState() {} static void publishOTGWConnectedState() {}
static void publishHvacMode(bool) {} static void publishHvacAction(bool) {}
"""
MAIN = r"""
// argv: thermostat (0/1). Per second after the boiler stopped: online boiler.
int main(int argc, char** argv) {
  const bool therm = argv[1][0] == '1';
  for (int s = -10; s < 60; s++, g_now++) {
    if (s < 0) { state.otBus.tBoilerLastSeen = g_now; evaluateOTBusLiveness(OTBusLivenessTrigger::Frame); }
    else state.otBus.bOnline = false;                         // OTDirect.ino: a status request got no answer
    if (therm) { state.otBus.tThermostatLastSeen = g_now; evaluateOTBusLiveness(OTBusLivenessTrigger::Frame); }
    if (s % 3 == 0) evaluateOTBusLiveness(OTBusLivenessTrigger::Tick);
    if (s >= 0) printf("%d%d ", state.otBus.bOnline, state.otBus.bBoilerState);
  }
  return 0;
}
"""


class SilentBoiler(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="boiler3915_"))
        cpp = cls.tmp / "t.cpp"
        cpp.write_text(PRE + braced(read("OTGW-Core.ino"), r"void evaluateOTBusLiveness\(OTBusLivenessTrigger trigger\)\s*\{") + MAIN, encoding="utf-8")
        cls.exe = compile_cpp(cpp, cls.tmp / ("t.exe" if os.name == "nt" else "t"))

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_sim(self, therm):
        if self.exe is None:
            self.skipTest("no host C++ compiler")
        out = subprocess.run([str(self.exe), therm], capture_output=True, text=True, check=True).stdout.split()
        return [(x[0] == "1", x[1] == "1") for x in out]

    def test_thermostat_keeps_the_gateway_online_without_a_boiler(self):
        s = self.run_sim("1")
        self.assertTrue(all(online for online, _ in s), "otgwconnected stays true for the whole minute: the fault of the old page")
        self.assertFalse(any(b for _, b in s[30:]), "boilerconnected is false from 30 s on")

    def test_without_a_thermostat_the_loss_shows_at_once(self):
        s = self.run_sim("0")
        self.assertFalse(any(online for online, _ in s), "otgwconnected is false at the first unanswered request")
        self.assertTrue(s[5][1], "boilerconnected alone would be true for up to 30 s more: so the page needs both")


if __name__ == "__main__":
    unittest.main()
