#!/usr/bin/env python3
"""TASK-3445 (GH #714): the BTHome v2 parser reads the Shelly BLU H&T ZB object IDs.

Shelly sends humidity 0x2E (u8, 1 %) before temperature 0x45 (s16, 0.1 C), plus the 0x3A button event (u8,
ignored). The old parser stopped at the first object ID it did not know, so it never reached 0x45. It must also skip
other BTHome v2 objects by their fixed length instead of stopping.

The real parseBLEBTHomeFormat() is cut from SATble.ino and compiled with a host compiler. OTGW_SATBLE_INO points at
another copy of SATble.ino (old-vs-fix).
Run: python tests/test_bthome_shelly_3445.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
SATBLE = Path(os.environ.get("OTGW_SATBLE_INO", SRC / "SATble.ino"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_pic_settings_cycle_drip import braced  # noqa: E402
from test_sat_pwm_override import compile_cpp  # noqa: E402

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <cstddef>
#define PROGMEM
#define pgm_read_byte(p) (*(const uint8_t*)(p))
static const uint8_t BTHOME_V2_FLAG_VERSION_BIT = 0x40;
static const uint8_t BTHOME_V2_FLAG_ENCRYPTED   = 0x01;
static const uint8_t BTHOME_OBJ_TEMPERATURE_S16 = 0x02;
static const uint8_t BTHOME_OBJ_HUMIDITY_U16    = 0x03;
static const uint8_t BTHOME_OBJ_BATTERY_U8      = 0x01;
static const uint8_t BTHOME_OBJ_HUMIDITY_U8     = 0x2E;
static const uint8_t BTHOME_OBJ_BUTTON_EVENT    = 0x3A;
static const uint8_t BTHOME_OBJ_TEMPERATURE_TENTH = 0x45;
"""

MAIN = r"""
static void run(const char *tag, const uint8_t *d, size_t n) {
  float t = -99.0f, h = -99.0f;
  uint8_t b = 0;
  bool ok = parseBLEBTHomeFormat(d, n, &t, &h, &b);
  printf("%s ok=%d t=%.1f h=%.1f b=%u\n", tag, ok ? 1 : 0, t, h, (unsigned)b);
}
int main() {
  // Captured Shelly BLU H&T ZB shape: flags, packet id, humidity 0x2E, temperature 0x45, button 0x3A, battery 0x01.
  static const uint8_t shelly[] = {
    0x40, 0x00, 0x42, 0x2E, 0x3B, 0x45, 0x11, 0x01, 0x3A, 0x01, 0x01, 0x55 };
  // An unknown-to-parser BTHome v2 object (0x12 CO2, 2 bytes) before temperature must be skipped.
  static const uint8_t skipping[] = {
    0x40, 0x00, 0x01, 0x12, 0x90, 0x01, 0x2E, 0x3B, 0x45, 0x11, 0x01 };
  run("shelly", shelly, sizeof(shelly));
  run("skipping", skipping, sizeof(skipping));
  return 0;
}
"""


def source():
    src = SATBLE.read_text(encoding="utf-8").replace("\r\n", "\n")
    m = re.search(r"static const uint8_t BTHOME_OBJ_LEN\[0x68\] PROGMEM = \{.*?\};", src, re.S)
    table = m.group(0) if m else ""
    return PRE + table + braced(src, r"static bool parseBLEBTHomeFormat\(const uint8_t\* data, size_t len, float\* temp, float\* hum, uint8_t\* batt\)\s*\{") + MAIN


class ShellyBTHome(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cpp = Path(cls.tmp.name) / "t.cpp"
        cpp.write_text(source(), encoding="utf-8")
        cls.exe = compile_cpp(cpp, Path(cls.tmp.name) / ("t.exe" if os.name == "nt" else "t"))
        if cls.exe is None:
            raise unittest.SkipTest("no host C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def out(self):
        r = subprocess.run([str(self.exe)], capture_output=True, text=True, timeout=20, check=True)
        return {ln.split()[0]: ln for ln in r.stdout.strip().splitlines()}

    def test_shelly_humidity_temperature_button_and_battery(self):
        self.assertEqual(self.out()["shelly"], "shelly ok=1 t=27.3 h=59.0 b=85")

    def test_other_bthome_objects_are_skipped_by_length(self):
        self.assertEqual(self.out()["skipping"], "skipping ok=1 t=27.3 h=59.0 b=0")


if __name__ == "__main__":
    unittest.main(verbosity=2)
