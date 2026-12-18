#!/usr/bin/env python3
"""TASK-3528: an OTGW32 with an ESP32-S3-WROOM-1 N8R8 (or N8R2) module is told apart from a LOLIN by eFuse, not by
PSRAM, and no GPIO33-37 is touched before the module type is known.

Robert, 2026-12-17 (interactive, 23:52 UTC): "A + stappen 1-3 (Recommended)": one qspi combo image, and
  1. module_kind.h says whether the in-package PSRAM is octal (ESP32-S3 datasheet Table 1-1: R8, R8V and R16V carry
     Octal SPI PSRAM; R2, RH2 and FH4R2 Quad SPI) and whether the module is a LOLIN (ESP32-S3FH4R2: in-package flash
     and PSRAM), with "unknown" when the eFuse codes are outside the table;
  2. isLolinModule() reads that verdict and falls back to psramFound() only when the eFuse is unknown;
     isOtgw32HardwarePossible() and startStatusPixel() use it instead of PSRAM (an N8R2 has quad PSRAM that the
     qspi build finds, so PSRAM no longer means LOLIN);
  3. before the settings are read, a module that is not a LOLIN gets the OTGW32 pin map, not the Classic one: no
     0x26 disarm on 35/36 (octal PSRAM data lines, datasheet section 2.3.5) and no IMU probe on 11/12.

The compiled cases use the real module_kind.h, the real comboActivePinMap(), isOtgw32HardwarePossible() and
isLolinModule() bodies (brace matched from OTGW-firmware.h) with stubs for the platform calls. The setup() and
startStatusPixel() checks read the source structure only; the bench regression (OTGW32, Classic, Classic Pro) and
an N8R8 sample (AC #1) close that gap.

Red before TASK-3528: no platformModuleLolinVerdict / platformModulePsramOctal / isLolinModule; the auto map is
Classic before detection on every module; isOtgw32HardwarePossible() says no on an N8R2.
Run: python tests/test_n8r8_module_gate.py
"""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TESTS = Path(__file__).resolve().parent
REPO = TESTS.parent
sys.path.insert(0, str(TESTS))
from test_sat_pwm_override import compile_cpp  # noqa: E402

SRC = Path(os.environ.get("OTGW_SRC_DIR", REPO / "src" / "OTGW-firmware"))
HDR = SRC / "OTGW-firmware.h"
INO = SRC / "OTGW-firmware.ino"
PLAT = REPO / "src" / "libraries" / "Platform" / "src"
MODULE_KIND = PLAT / "module_kind.h"
BOARDS = PLAT / "boards.h"


def cut_braced(src, signature):
    at = src.find(signature)
    if at < 0:
        raise AssertionError(signature + " not found")
    start = src.find("{", at)
    depth = 0
    for i in range(start, len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if depth == 0:
            return src[at:i + 1]
    raise AssertionError("unbalanced braces in " + signature)


def run_cpp(code, name):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        cpp = td / (name + ".cpp")
        cpp.write_text(code, encoding="utf-8")
        exe = compile_cpp(cpp, td / (name + (".exe" if os.name == "nt" else "")))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr


# (pkg, flashCap, flashVendor, psramCap, psramVendor) -> (LOLIN verdict 1/0/-1, octal PSRAM)
VERDICTS = {
    "lolin_fh4r2": ((0, 2, 1, 2, 1), 1, False),
    "n8r8_s3r8":   ((0, 0, 0, 1, 1), 0, True),
    "s3r8v":       ((0, 0, 0, 1, 2), 0, True),
    "s3r16v":      ((0, 0, 0, 3, 2), 0, True),
    "n8r2_s3r2":   ((0, 0, 0, 2, 1), 0, False),
    "fn4":         ((0, 2, 1, 0, 0), 0, False),
    "bare_wroom":  ((0, 0, 0, 0, 0), 0, False),
    "bad_flash":   ((0, 3, 1, 0, 0), -1, False),
    "bad_psram":   ((0, 0, 0, 5, 1), -1, False),
    "bad_pkg":     ((2, 2, 1, 2, 1), -1, False),
}


class ModuleVerdict(unittest.TestCase):
    def test_verdict_and_octal(self):
        self.assertTrue(MODULE_KIND.exists(), "module_kind.h missing")
        main = "int main(){int bad=0; PlatformModuleEfuse e;\n"
        for name, (f, lolin, octal) in VERDICTS.items():
            main += (f"  e.pkg={f[0]}; e.flashCap={f[1]}; e.flashVendor={f[2]}; e.psramCap={f[3]}; e.psramVendor={f[4]};\n"
                     f"  if (platformModuleLolinVerdict(e) != {lolin}) {{ std::printf(\"FAIL {name} lolin %d expected {lolin}\\n\","
                     f" (int)platformModuleLolinVerdict(e)); bad++; }}\n"
                     f"  if (platformModulePsramOctal(e) != {str(octal).lower()}) {{ std::printf(\"FAIL {name} octal\\n\"); bad++; }}\n")
        main += "  return bad;}\n"
        code = "#include <cstdio>\n#include <cstdint>\n#include <cstring>\n" + f'#include "{MODULE_KIND.as_posix()}"\n' + main
        rc, out = run_cpp(code, "verdict")
        self.assertEqual(rc, 0, out)


PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#define BOARD_NODOSHOP_ESP32_COMBO
#include "@BOARDS@"
#define HAS_RUNTIME_HW_DETECT 1
enum ComboPinMap : unsigned char { COMBO_MAP_OTGW32 = 0, COMBO_MAP_CLASSIC = 1, COMBO_MAP_CLASSIC_PRO = 2,
                                   COMBO_MAP_DIYLESS_S3MINI = 3 };
#define HW_MODE_UNKNOWN 0
#define HW_MODE_PIC 1
#define HW_MODE_OT_DIRECT 2
struct { uint8_t iBoardMode = 0; } settings;
struct { struct { int eMode = HW_MODE_UNKNOWN; bool bClassicPro = false; } hw; } state;
static int g_verdict = 1;      // what platformModuleLolinVerdict() returns: 1 LOLIN, 0 not, -1 unknown
static bool g_psram = true;    // psramFound()
static bool g_pic = false;
static int8_t platformModuleLolinVerdict() { return (int8_t)g_verdict; }
static bool psramFound() { return g_psram; }
static bool platformHasPsram() { return g_psram; }
static bool isPICEnabled() { return g_pic; }
"""


def firmware_fn(signature):
    return cut_braced(HDR.read_text(encoding="utf-8"), signature).replace("inline ", "static ", 1)


class MapBeforeDetection(unittest.TestCase):
    """Settings not read (boardmode 0), PIC not probed: the map that the 0x26 disarm and the OLED use."""
    CASES = [
        # (verdict, psram, expected map before detection)
        (0, True, "COMBO_MAP_OTGW32"),    # N8R2 / N8R8: not a LOLIN, never the Classic pins
        (0, False, "COMBO_MAP_OTGW32"),   # FN4 / bare WROOM
        (1, True, "COMBO_MAP_CLASSIC"),   # control: LOLIN keeps the Classic default
        (-1, True, "COMBO_MAP_CLASSIC"),  # eFuse unknown: today's behaviour
    ]

    def test_non_lolin_gets_otgw32_map(self):
        body = firmware_fn("inline bool isLolinModule()") + "\n" + firmware_fn("inline ComboPinMap comboActivePinMap()")
        main = "int main(){int bad=0;\n"
        for v, ps, exp in self.CASES:
            main += (f"  g_verdict={v}; g_psram={str(ps).lower()}; settings.iBoardMode=0; state.hw.eMode=HW_MODE_UNKNOWN;\n"
                     f'  if (comboActivePinMap() != {exp}) {{ std::printf("FAIL verdict {v} psram {ps}: map %d expected {exp}\\n",'
                     f" (int)comboActivePinMap()); bad++; }}\n")
        main += "  return bad;}\n"
        rc, out = run_cpp(PRELUDE.replace("@BOARDS@", BOARDS.as_posix()) + body + "\n" + main, "map")
        self.assertEqual(rc, 0, out)

    def test_otgw32_map_keeps_i2c_off_33_to_37(self):
        main = ("int main(){ const BoardProfile& p = boardProfileAt(COMBO_MAP_OTGW32);\n"
                "  for (int g = 33; g <= 37; g++) if (p.i2cSda == g || p.i2cScl == g) { std::printf(\"FAIL I2C on %d\\n\", g); return 1; }\n"
                "  return 0; }\n")
        rc, out = run_cpp(PRELUDE.replace("@BOARDS@", BOARDS.as_posix()) + main, "i2c")
        self.assertEqual(rc, 0, out)


class Otgw32Possible(unittest.TestCase):
    CASES = [
        # (verdict, psram, expected isOtgw32HardwarePossible with no PIC)
        (0, True, True),     # N8R2: quad PSRAM found, still an OTGW32
        (0, False, True),    # FN4 / N8R8 on the qspi build
        (1, True, False),    # LOLIN without a PIC answering: not an OTGW32
        (-1, True, False),   # eFuse unknown: PSRAM decides, as today
        (-1, False, True),
    ]

    def test_eFuse_decides(self):
        body = firmware_fn("inline bool isLolinModule()") + "\n" + firmware_fn("inline bool isOtgw32HardwarePossible()")
        main = "int main(){int bad=0;\n"
        for v, ps, exp in self.CASES:
            main += (f"  g_verdict={v}; g_psram={str(ps).lower()};\n"
                     f'  if (isOtgw32HardwarePossible() != {str(exp).lower()}) {{ std::printf("FAIL verdict {v} psram {ps}\\n"); bad++; }}\n')
        main += "  return bad;}\n"
        rc, out = run_cpp(PRELUDE.replace("@BOARDS@", BOARDS.as_posix()) + body + "\n" + main, "otgw32")
        self.assertEqual(rc, 0, out)


class SourceStructure(unittest.TestCase):
    """Structure only: the boot path itself runs on the bench."""

    def test_imu_probe_only_on_a_lolin(self):
        ino = INO.read_text(encoding="utf-8")
        self.assertTrue("state.hw.bClassicPro = isLolinModule() && probeProImu();" in ino,
                        "the S3 Mini Pro IMU probe (11/12) must not run on a module that is not a LOLIN")

    def test_status_pixel_keys_on_the_module(self):
        body = cut_braced(INO.read_text(encoding="utf-8"), "void startStatusPixel()")
        self.assertIn("isLolinModule()", body)
        self.assertNotIn("psramFound()", body, "PSRAM is no LOLIN marker any more (an N8R2 has it)")


if __name__ == "__main__":
    unittest.main()
