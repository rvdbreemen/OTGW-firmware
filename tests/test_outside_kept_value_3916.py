#!/usr/bin/env python3
"""TASK-3916: an outside temperature sent once with OT= stays fresh for SAT while the thermostat asks for MsgID 27.

REAL code, cut out of the firmware and compiled with a host compiler: the OT= branch and otdPicFloatF88(),
otdRelayRewrite() (OTDirect.ino), otFrameIsFreshOutsideTemp() (OTGW-Core.ino) and satResolveOutsideTemp() (SATcontrol.ino).
Simulated: the clock, and a thermostat that asks for MsgID 27 once a minute. The periodic write of the OTGW32 is left out.
This is the path of the OTGW32. A PIC does the same in SetOutsideT and MessageID27 of gateway.asm 6.8; that is assembler
and is not run here. The manual (chapters 4, 5 and 9) says what this test shows.

Run: python tests/test_outside_kept_value_3916.py
"""
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_pic_settings_cycle_drip import braced, read  # noqa: E402
from test_sat_outside_order import STUBS as SAT_STUBS  # noqa: E402
from test_outside_stamp_gateway_frames import STUBS as FRAME_STUBS  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

STUBS = r"""
#include <cstring>
#define F(x) x
enum { OT_VALSRC_GATEWAY };
static void clearWriteOverride(uint8_t) {} static bool enqueueWriteCommand(uint8_t, uint16_t, const char*) { return true; }
static void otdPsStoreOutside(uint16_t) {} static void recordValueSource(uint8_t, int) {}
static void synthesizeResponse(const char*, const char*) {}
static bool otBoilerCacheValid[128]; static uint16_t otBoilerCache[128]; static uint16_t otdDhwSetF88 = 0;
static void setOTParityBit(unsigned long&) {}
"""
MAIN = r"""
static void command(const char* value) {
  const char* buf = "OT"; char rspBuf[16]; (void)buf; (void)rspBuf; const char cmd0 = 'O', cmd1 = 'T';
  if (false) {} @BRANCH@
}
// argv: ask (0/1: the thermostat asks for MsgID 27), minutes, then the values of the OT= commands, all sent at the start.
int main(int argc, char** argv) {
  for (int i = 3; i < argc; i++) command(argv[i]);
  for (int m = 0; m < atoi(argv[2]); m++) {
    g_ms += 60000;
    unsigned long out = 0;
    if (argv[1][0] == '1' && otdRelayRewrite(27UL << 16, out)) {
      OpenthermData_t f; f.id = (out >> 16) & 0xFF; f.type = (out >> 28) & 7; f.rsptype = OTGW_REQUEST_BOILER;
      if (otFrameIsFreshOutsideTemp(f)) { state.otBus.iToutsideBoilerMs = g_ms; OTcurrentSystemState.Toutside = (int16_t)(out & 0xFFFF) / 256.0f; }
    }
  }
  state.sat.weather.bValid = true; state.sat.weather.iLastUpdateMs = g_ms - 1000; state.sat.weather.fTemperature = 7.0f;
  float v; uint32_t ms; const bool ok = satResolveOutsideTemp(&v, &ms);
  printf("%d %.1f %c\n", (int)ok, v, _sat_outsideSrc);
  return 0;
}
"""


def block(src, name):
    return re.search(rf"// --- {name} begin.*?\n(.*?)// --- {name} end", src, re.S).group(1)


class KeptOutsideValue(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        otd, core, sat = (read(n) for n in ("OTDirect.ino", "OTGW-Core.ino", "SATcontrol.ino"))
        branch = braced(otd, r"else if \(cmd0 == 'O' && cmd1 == 'T'\) \{")
        cls.tmp = Path(tempfile.mkdtemp(prefix="outside3916_"))
        cpp = cls.tmp / "t.cpp"
        cpp.write_text(SAT_STUBS.split("@OUTSIDE@")[0] + FRAME_STUBS + STUBS + block(otd, "otdPicFloat") + block(otd, "otdRelayRw")
                       + block(core, "otOutsideStamp") + block(sat, "satOutside") + MAIN.replace("@BRANCH@", branch), encoding="utf-8")
        cls.exe = compile_cpp(cpp, cls.tmp / "t.exe")

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def used(self, ask, minutes, *values):
        if not self.exe:
            self.skipTest("no host C++ compiler")
        return subprocess.run([str(self.exe), ask, str(minutes), *values], capture_output=True, text=True, check=True).stdout.split()

    def test_a_value_sent_once_goes_before_the_weather_hours_later(self):
        self.assertEqual(self.used("1", 180, "5"), ["1", "5.0", "O"])

    def test_without_a_question_of_the_thermostat_this_path_does_not_keep_it(self):
        self.assertEqual(self.used("0", 180, "5"), ["1", "7.0", "W"])

    def test_values_that_clear(self):
        for v in ("99", "64", "127", "127.99", "-", "", "x", "256"):
            self.assertEqual(self.used("1", 180, "5", v), ["1", "7.0", "W"], v)

    def test_values_that_do_not_clear(self):
        self.assertEqual(self.used("1", 180, "5", "63.9")[2], "O")
        self.assertEqual(self.used("1", 180, "5", "128"), ["1", "-128.0", "O"])
        self.assertEqual(self.used("1", 180, "5", "200"), ["1", "-56.0", "O"])


if __name__ == "__main__":
    unittest.main()
