#!/usr/bin/env python3
"""TASK-3524 (ADR-354): the OpenTherm lines follow the active board profile; boardmode 4 selects the DIYLESS shields.

Adapted from tests/test_otd_diyless_pinmap.py of rvdbreemen/OTGW-firmware#716 by Crash-Evans (head 0020386), which
bound the lines through a separate otdpinmap setting. ADR-354 (Robert 2026-12-17, "C + E1 + G3 en voeg eFuse uit
lezing toe.") keeps one board setting: the pins come from boardProfileAt(comboActivePinMap()), and boardmode 4 is
the DIYLESS board. The line binding itself (placement new before the first begin(), because the library keeps its
pins const) is Crash-Evans's design.

Part 1 compiles the REAL code with g++ against a recording OpenTherm stub:
  - the otd*Pin() accessors, the line objects and otdBindLinePins(), cut from OTDirect.ino;
  - the real Platform boards.h of the combo build (profile table);
and checks the GPIOs of both lines for the OTGW32 and the DIYLESS map, and that the OTGW32 map never rebuilds them.

Part 2 reads the real sources: boardmode 4 is accepted by the settings parser and GET /api/v2/settings, the boot path
has a boardmode 4 branch that checks the module (eFuse) and the PIC, the lines are bound before begin(), and
probeOTBus() samples the master input of the active map.

Red before TASK-3524: no otdBindLinePins(), boardmode clamped to 0-3.
Old-vs-fix: OTGW_SRC_DIR / OTGW_BOARDS_H point at other copies.
Run: python tests/test_otd_diyless_pinmap.py
"""
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
BOARDS = Path(os.environ.get("OTGW_BOARDS_H", REPO / "src" / "libraries" / "Platform" / "src" / "boards.h"))


def read(path):
    return Path(path).read_text(encoding="utf-8")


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


PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <cstdlib>
#include <new>
#define BOARD_NODOSHOP_ESP32_COMBO
#include "@BOARDS@"
#define HAS_RUNTIME_HW_DETECT 1
enum ComboPinMap : unsigned char { COMBO_MAP_OTGW32 = 0, COMBO_MAP_CLASSIC = 1, COMBO_MAP_CLASSIC_PRO = 2,
                                   COMBO_MAP_DIYLESS_S3MINI = 3 };
static ComboPinMap g_map = COMBO_MAP_OTGW32;
static ComboPinMap comboActivePinMap() { return g_map; }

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
  g_map = (ComboPinMap)atoi(argv[1]);
  int builtAtStart = nBuilt;
  otdBindLinePins();
  printf("%d %d %d %d %d %d %d\n", otMaster.inPin, otMaster.outPin, otSlave.inPin, otSlave.outPin,
         otSlave.isSlave ? 1 : 0, nBuilt - builtAtStart, otdMasterInPin());
  return 0;
}
"""


def build_part1_source():
    ino = read(SRC / "OTDirect.ino")
    start = ino.index("static int otdMasterInPin()")
    accessors = ino[start:ino.index("\n}", ino.index("static int otdSlaveOutPin()")) + 3]
    m_start = ino.index("alignas(OpenTherm) static unsigned char otMasterStore")
    m_end = ino.index("\n", ino.index("static OpenTherm& otMaster")) + 1
    s_start = ino.index("alignas(OTDSlaveLine) static unsigned char otSlaveStore")
    s_end = ino.index("\n", ino.index("static OTDSlaveLine& otSlave")) + 1
    bind = cut_function(ino, "static void otdBindLinePins()")
    return (PRELUDE.replace("@BOARDS@", BOARDS.as_posix()) + accessors +
            ino[m_start:m_end] + ino[s_start:s_end] + bind + "\n" + MAIN)


class TestPinBinding(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cc = shutil.which("g++") or shutil.which("clang++")
        if not cc:
            raise unittest.SkipTest("no host C++ compiler")
        cls.tmp = tempfile.mkdtemp()
        cls.err = None
        try:
            src = build_part1_source()
        except (ValueError, AssertionError) as e:
            cls.err = "OTDirect.ino has no profile-bound line binding: " + str(e)
            return
        cpp = Path(cls.tmp) / "pinmap.cpp"
        cpp.write_text(src, encoding="utf-8")
        cls.exe = Path(cls.tmp) / "pinmap"
        subprocess.run([cc, "-std=c++17", "-o", str(cls.exe), str(cpp)], check=True)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def run_map(self, value):
        self.assertIsNone(self.err, self.err)
        out = subprocess.run([str(self.exe), str(value)], check=True, capture_output=True, text=True).stdout
        return [int(x) for x in out.split()]

    def test_otgw32_keeps_its_pins_without_rebuild(self):
        m_in, m_out, s_in, s_out, slave, rebuilt, probe = self.run_map(0)
        self.assertEqual((m_in, m_out, s_in, s_out), (21, 1, 6, 7))
        self.assertEqual(slave, 1)
        self.assertEqual(rebuilt, 0, "the OTGW32 map must not rebuild the line objects")
        self.assertEqual(probe, 21)

    def test_diyless_binds_shield_pins(self):
        m_in, m_out, s_in, s_out, slave, rebuilt, probe = self.run_map(3)
        self.assertEqual((m_in, m_out, s_in, s_out), (35, 36, 13, 11))
        self.assertEqual(slave, 1, "the thermostat line must stay in slave mode after the rebuild")
        self.assertEqual(rebuilt, 2)
        self.assertEqual(probe, 35, "probeOTBus() samples the master input of the selected map")


class TestWiring(unittest.TestCase):
    def test_settings_parser_accepts_boardmode_4(self):
        s = read(SRC / "settingStuff.ino")
        line = next(l for l in s.splitlines() if 'PSTR("boardmode")' in l and "settings.iBoardMode" in l)
        self.assertIn("m <= 4", line, "boardmode 4 must not be clamped to auto")

    def test_rest_get_range_0_4(self):
        self.assertTrue('addInt(F("boardmode"), (int)settings.iBoardMode, "i", 0, 4);' in read(SRC / "restAPI.ino"),
                        "GET /api/v2/settings must report boardmode with range 0-4")

    def test_boot_path_has_boardmode_4_branch(self):
        ino = read(SRC / "OTGW-firmware.ino")
        self.assertTrue("settings.iBoardMode == 4" in ino, "no boardmode 4 branch in the boot path")
        branch = ino[ino.index("settings.iBoardMode == 4"):]
        branch = branch[:branch.index("initOTDirect();") + 1] if "initOTDirect();" in branch else branch
        self.assertIn("detectPIC();", branch, "boardmode 4 probes for a PIC first (TASK-1031 recovery)")
        self.assertIn("isDiylessModulePossible()", branch, "boardmode 4 checks the module type (eFuse)")

    def test_diyless_module_check_reads_efuse(self):
        h = read(SRC / "OTGW-firmware.h")
        body = cut_function(h, "inline bool isDiylessModulePossible()")
        self.assertIn("platformModuleKind()", body)
        self.assertIn("MODULE_KIND_FLASH_PSRAM", body)
        self.assertIn("bClassicPro", body)

    def test_lines_bound_before_begin(self):
        ino = read(SRC / "OTDirect.ino")
        init = cut_function(ino, "void initOTDirect()")
        self.assertLess(init.index("otdBindLinePins();"), init.index("otMaster.begin(masterISR);"))
        self.assertIn("otdMasterInPin()", cut_function(ino, "static bool probeOTBus()"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
