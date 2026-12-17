#!/usr/bin/env python3
"""TASK-3521 (ADR-354 item 8): the ESP32-S3 module type comes from eFuse, not from the flash and PSRAM sizes.

Robert, 2026-12-17 (interactive, 21:52 UTC): "C + E1 + G3 en voeg eFuse uit lezing toe." psramFound() stops being
a LOLIN marker once the planned OTGW32 with an ESP32-S3-WROOM-1 N8R8 has PSRAM (TASK-3520). The chip itself records
in eFuse BLOCK1 what is inside its package: FLASH_CAP, PSRAM_CAP (+ PSRAM_CAP_3), PSRAM_VENDOR and PKG_VERSION.
A WROOM module carries its flash outside the package, so an N8R8 reads "no in-package flash, 8 MB PSRAM" (S3R8)
while a LOLIN S3 Mini reads "4 MB flash, 2 MB PSRAM" (S3FH4R2).

Field codes and bit positions: esptool's espefuse definition (tool-esptoolpy espefuse/efuse_defs/esp32s3.yaml) and
its decode (esptool/targets/esp32s3.py get_flash_cap / get_psram_cap / get_psram_vendor / get_chip_features):
  FLASH_CAP     BLOCK1 bit 123, 3 bits  0 none, 1 8 MB, 2 4 MB
  FLASH_VENDOR  BLOCK1 bit 128, 3 bits
  PSRAM_CAP     BLOCK1 bit 131, 2 bits  + PSRAM_CAP_3 at bit 179 as bit 2: 0 none, 1 8 MB, 2 2 MB, 3 16 MB, 4 4 MB
  PSRAM_VENDOR  BLOCK1 bit 135, 2 bits  1 AP_3v3, 2 AP_1v8
  PKG_VERSION   BLOCK1 bit 117, 3 bits  0 QFN56, 1 PICO-1 (LGA56)

Not re-implemented: the cases compile the real src/libraries/Platform/src/module_kind.h (the decode has no ESP
includes; platform_esp32.h only reads the fields). The expected bench values are the datasheet values of each part;
the espefuse summary of the bench units (AC #1, through the bench-tester) confirms or corrects them.

Red before TASK-3521: module_kind.h does not exist.
Old-vs-fix: OTGW_MODULE_KIND_H points at another copy.
Run: python tests/test_platform_module_kind.py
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

HDR = Path(os.environ.get("OTGW_MODULE_KIND_H",
                          REPO / "src" / "libraries" / "Platform" / "src" / "module_kind.h"))

# (pkg, flashCap, flashVendor, psramCap, psramVendor) -> (kind slug, name, flash MB, psram MB)
CASES = {
    # LOLIN S3 Mini and S3 Mini Pro: ESP32-S3FH4R2, in-package 4 MB flash and 2 MB quad PSRAM
    "lolin_s3_mini":    ((0, 2, 1, 2, 1), ("flash-psram", "ESP32-S3FH4R2", 4, 2)),
    # OTGW32 today if its module carries an ESP32-S3FN8-like part: in-package flash, no PSRAM
    "in_package_fn8":   ((0, 1, 1, 0, 0), ("flash", "ESP32-S3FN8", 8, 0)),
    "in_package_fn4":   ((0, 2, 1, 0, 0), ("flash", "ESP32-S3FN4", 4, 0)),
    # OTGW32 today if it is a WROOM-1 N4/N8: bare ESP32-S3, flash outside the package (or eFuse not burned)
    "wroom_bare":       ((0, 0, 0, 0, 0), ("bare", "ESP32-S3", 0, 0)),
    # Planned OTGW32 with an ESP32-S3-WROOM-1 N8R8: ESP32-S3R8, 8 MB octal PSRAM in the package, flash outside
    "wroom_n8r8":       ((0, 0, 0, 1, 1), ("psram", "ESP32-S3R8", 0, 8)),
    # 1.8 V PSRAM parts carry a V: ESP32-S3R8V, ESP32-S3R16V
    "s3r8v":            ((0, 0, 0, 1, 2), ("psram", "ESP32-S3R8V", 0, 8)),
    "s3r16v":           ((0, 0, 0, 3, 2), ("psram", "ESP32-S3R16V", 0, 16)),
    # PSRAM_CAP_3 set: code 4 = 4 MB
    "psram_cap3":       ((0, 0, 0, 4, 1), ("psram", "ESP32-S3R4", 0, 4)),
    "s3r2":             ((0, 0, 0, 2, 1), ("psram", "ESP32-S3R2", 0, 2)),
    # PICO-1 package
    "pico1":            ((1, 1, 1, 2, 1), ("flash-psram", "ESP32-S3-PICO-1", 8, 2)),
    # codes outside the table are unknown, never guessed
    "bad_flash_code":   ((0, 3, 1, 0, 0), ("unknown", "unknown", 0, 0)),
    "bad_psram_code":   ((0, 0, 0, 5, 1), ("unknown", "unknown", 0, 0)),
    # an unknown package makes kind and name unknown; the capacity codes stay valid on their own
    "bad_pkg":          ((2, 2, 1, 2, 1), ("unknown", "unknown", 4, 2)),
}

DRIVER = r"""
#include <cstdio>
#include <cstdint>
#include <cstring>
#include "@HDR@"
int main(int argc, char** argv) {
  PlatformModuleEfuse e;
  e.pkg = (uint8_t)atoi(argv[1]); e.flashCap = (uint8_t)atoi(argv[2]); e.flashVendor = (uint8_t)atoi(argv[3]);
  e.psramCap = (uint8_t)atoi(argv[4]); e.psramVendor = (uint8_t)atoi(argv[5]);
  char name[32];
  platformModuleNameFrom(e, name, sizeof(name));
  const PlatformModuleKind k = platformModuleKindFrom(e);
  printf("%s|%s|%u|%u\n", platformModuleKindSlug(k), name,
         (unsigned)platformModuleFlashMB(e), (unsigned)platformModulePsramMB(e));
  // a too-small buffer is still terminated
  char tiny[4];
  platformModuleNameFrom(e, tiny, sizeof(tiny));
  if (strlen(tiny) >= sizeof(tiny)) return 3;
  return 0;
}
"""


class ModuleKindTest(unittest.TestCase):
    exe = None

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        work = Path(cls.tmp.name)
        cpp = work / "drv.cpp"
        cpp.write_text("#include <cstdlib>\n" + DRIVER.replace("@HDR@", HDR.as_posix()), encoding="utf-8")
        if not HDR.exists():
            cls.missing = True
            return
        cls.missing = False
        cls.exe = compile_cpp(cpp, work / "drv")
        if cls.exe is None:
            raise unittest.SkipTest("no C++ compiler")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_case(self, fields):
        self.assertFalse(self.missing, f"{HDR} does not exist (TASK-3521 not implemented)")
        r = subprocess.run([str(self.exe)] + [str(v) for v in fields], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, "driver failed: " + r.stdout + r.stderr)
        slug, name, fmb, pmb = r.stdout.strip().split("|")
        return slug, name, int(fmb), int(pmb)


def _make(name, fields, expected):
    def t(self):
        self.assertEqual(self.run_case(fields), expected)
    t.__name__ = "test_" + name
    return t


for _n, (_f, _e) in CASES.items():
    setattr(ModuleKindTest, "test_" + _n, _make(_n, _f, _e))


class EfuseReadTest(unittest.TestCase):
    """platform_esp32.h reads the fields at the esptool bit positions, PSRAM_CAP_3 included."""

    def test_reader_uses_esptool_positions(self):
        src = (REPO / "src" / "libraries" / "Platform" / "src" / "platform_esp32.h").read_text(encoding="utf-8")
        at = src.find("inline PlatformModuleEfuse platformReadModuleEfuse(")
        self.assertGreaterEqual(at, 0, "platformReadModuleEfuse() not found in platform_esp32.h")
        body = src[at:src.find("\n}\n", at)]
        for offset, bits in ((117, 3), (123, 3), (128, 3), (131, 2), (135, 2), (179, 1)):
            self.assertIn(f"EFUSE_BLK1, &v, {offset}, {bits}", body.replace("  ", " "),
                          f"BLOCK1 bit {offset} ({bits} bits) not read")


if __name__ == "__main__":
    unittest.main()
