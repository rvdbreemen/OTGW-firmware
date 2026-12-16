#!/usr/bin/env python3
"""OT-Direct pin map setting (otdpinmap): the OpenTherm lines on the OTGW32 GPIOs (default) or on DIYLESS OpenTherm
shields stacked on a LOLIN S3 Mini (Master shield in GPIO 35 / out 36, Slave shield in GPIO 13 / out 11).

Part 1 compiles the REAL code with g++ against a recording OpenTherm stub:
  - the otdDiylessPinMap()/otd*Pin() accessors, the line objects and otdBindLinePins(), cut from OTDirect.ino;
  - the DIYLESS and OTGW32 pin defines, read from boards.h;
and checks which GPIOs the lines end up on for both settings and that the OTGW32 default never rebuilds the objects.

Part 2 reads the real sources and checks that the setting is wired end to end: struct default (OTGW32), the
settings file writer and reader, GET /api/v2/settings, the POST whitelist, settingsHelp.h, the v2 Settings catalogue
and enum, the bind before begin() and probeOTBus().

Run against older copies with OTGW_SRC_DIR=<dir holding the firmware sources> (red on the code before this change).

Run: python tests/test_otd_diyless_pinmap.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
BOARDS = Path(os.environ.get("OTGW_BOARDS_H", REPO / "src" / "libraries" / "Platform" / "src" / "boards.h"))


def read(path):
    return Path(path).read_text(encoding="utf-8")


def cut_block(src, start_marker, end_marker):
    i = src.index(start_marker)
    j = src.index(end_marker, i)
    return src[i:j]


def cut_function(src, signature):
    i = src.index(signature)
    j = src.index("{", i)
    depth = 0
    for k in range(j, len(src)):
        if src[k] == "{":
            depth += 1
        elif src[k] == "}":
            depth -= 1
            if depth == 0:
                return src[i:k + 1]
    raise AssertionError("unbalanced braces in " + signature)


def board_define(name):
    m = re.search(r"#define\s+" + name + r"\s+(\d+)", read(BOARDS))
    if not m:
        raise AssertionError(name + " not in boards.h")
    return f"#define {name} {m.group(1)}\n"


PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <new>
@DEFINES@
enum class OtdPinMap : uint8_t { Otgw32 = 0, DiylessS3Mini = 1 };
struct OtdSettings { uint8_t iPinMap = 0; };
struct Settings { OtdSettings otd; } settings;

// Recording stand-in for the opentherm_library class: const pins, as in the library.
static int nBuilt = 0;
class OpenTherm {
public:
  OpenTherm(int in, int out, bool slave = false) : inPin(in), outPin(out), isSlave(slave) { nBuilt++; }
  virtual ~OpenTherm() {}
  const int inPin;
  const int outPin;
  const bool isSlave;
};
class OTDSlaveLine : public OpenTherm {
public:
  using OpenTherm::OpenTherm;
};
"""

MAIN = r"""
int main(int argc, char** argv) {
  settings.otd.iPinMap = (uint8_t)atoi(argv[1]);
  int builtAtStart = nBuilt;
  otdBindLinePins();
  printf("%d %d %d %d %d %d %d\n", otMaster.inPin, otMaster.outPin, otSlave.inPin, otSlave.outPin,
         otSlave.isSlave ? 1 : 0, nBuilt - builtAtStart, otdMasterInPin());
  return 0;
}
"""


def build_part1_source():
    ino = read(SRC / "OTDirect.ino")
    start = ino.index("static bool otdDiylessPinMap()")
    accessors = ino[start:ino.index("\n", ino.index("static int otdSlaveOutPin()")) + 1]
    m_start = ino.index("alignas(OpenTherm) static unsigned char otMasterStore")
    m_end = ino.index("\n", ino.index("static OpenTherm& otMaster")) + 1
    s_start = ino.index("alignas(OTDSlaveLine) static unsigned char otSlaveStore")
    s_end = ino.index("\n", ino.index("static OTDSlaveLine& otSlave")) + 1
    bind = cut_function(ino, "static void otdBindLinePins()")
    defines = "".join(board_define(n) for n in (
        "PIN_OT_MASTER_IN", "PIN_OT_MASTER_OUT", "PIN_OT_SLAVE_IN", "PIN_OT_SLAVE_OUT",
        "PIN_DIYLESS_OT_MASTER_IN", "PIN_DIYLESS_OT_MASTER_OUT", "PIN_DIYLESS_OT_SLAVE_IN", "PIN_DIYLESS_OT_SLAVE_OUT"))
    return ("#include <cstdlib>\n" + PRELUDE.replace("@DEFINES@", defines) + accessors +
            ino[m_start:m_end] + ino[s_start:s_end] + bind + "\n" + MAIN)


class TestPinBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            raise unittest.SkipTest("no host C++ compiler")
        cls.tmp = tempfile.mkdtemp()
        cpp = Path(cls.tmp) / "pinmap.cpp"
        cpp.write_text(build_part1_source(), encoding="utf-8")
        cls.exe = Path(cls.tmp) / "pinmap"
        subprocess.run([cc, "-std=c++17", "-o", str(cls.exe), str(cpp)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_map(self, value):
        out = subprocess.run([str(self.exe), str(value)], check=True, capture_output=True, text=True).stdout
        return [int(x) for x in out.split()]

    def test_default_keeps_otgw32_pins_without_rebuild(self):
        m_in, m_out, s_in, s_out, slave, rebuilt, probe = self.run_map(0)
        self.assertEqual((m_in, m_out, s_in, s_out), (21, 1, 6, 7))
        self.assertEqual(slave, 1)
        self.assertEqual(rebuilt, 0, "the OTGW32 map must not rebuild the line objects")
        self.assertEqual(probe, 21)

    def test_diyless_binds_shield_pins(self):
        m_in, m_out, s_in, s_out, slave, rebuilt, probe = self.run_map(1)
        self.assertEqual((m_in, m_out, s_in, s_out), (35, 36, 13, 11))
        self.assertEqual(slave, 1, "the thermostat line must stay in slave mode after the rebuild")
        self.assertEqual(rebuilt, 2)
        self.assertEqual(probe, 35, "probeOTBus() samples the master input of the selected map")


class TestWiring(unittest.TestCase):
    def test_struct_default_is_otgw32(self):
        self.assertRegex(read(SRC / "OTDirecttypes.h"), r"uint8_t\s+iPinMap\s*=\s*0;")

    def test_settings_file_write_and_read(self):
        s = read(SRC / "settingStuff.ino")
        self.assertIn('writeJsonIntKV(file, F("OTDpinmap"), settings.otd.iPinMap)', s)
        self.assertRegex(s, r'strcasecmp_P\(field, PSTR\("OTDpinmap"\)\) == 0\)\s+settings\.otd\.iPinMap =')

    def test_rest_get_and_post_whitelist(self):
        s = read(SRC / "restAPI.ino")
        self.assertIn('addInt(F("otdpinmap"), settings.otd.iPinMap, "i", 0, 1);', s)
        whitelist = cut_block(s, "static const char* const PROGMEM knownSettings[]", "};")
        self.assertIn('"otdpinmap"', whitelist)

    def test_help_and_web_ui(self):
        self.assertIn('"otdpinmap":', read(SRC / "settingsHelp.h"))
        js = read(SRC / "data" / "v2.js")
        self.assertRegex(js, r"otdpinmap:\s+\{ cat: 'otd'")
        self.assertRegex(js, r"otdpinmap: \[\[0, 'OTGW32'\], \[1, ")

    def test_lines_bound_before_begin(self):
        ino = read(SRC / "OTDirect.ino")
        init = cut_function(ino, "void initOTDirect()")
        self.assertLess(init.index("otdBindLinePins();"), init.index("otMaster.begin(masterISR);"))
        self.assertIn("otdMasterInPin()", cut_function(ino, "static bool probeOTBus()"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
