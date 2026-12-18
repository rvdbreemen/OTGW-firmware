#!/usr/bin/env python3
"""TASK-3523 (ADR-357): the board-profile table changes no pin of the three existing combo boards.

TASK-3523 (commit d3d57a9) replaced the per-map switch statements in OTGW-firmware.h (activeI2cSda/Scl, activeButton,
activeLed1/2, boardHasOutputPin, boardPinReserved) with one table, kBoardProfiles in the Platform boards.h. This test
proves that the table returns the same pins as the code before it for OTGW32 (map 0), Classic S3 Mini (map 1) and
Classic Pro (map 2).

Golden data: GOLDEN below is the output of the same harness compiled from the code BEFORE TASK-3523, commit 2f0050c
(parent of d3d57a9): OTGW-firmware.h and src/libraries/Platform/src/boards.h at that commit. The harness was run on
that old code and on the current code in the same session (2026-12-18); both printed these exact lines.

Not re-implemented: the accessors and the [board-pin-reserved] block are cut from the real OTGW-firmware.h (brace
matched) and compiled with the real boards.h of the combo build; only comboActivePinMap() is a stub that returns the
map under test. Reserved pins are listed for GPIO 0..48.

What it does not prove: that the firmware drives those pins on real hardware. The bench regression on OTGW32 and
Classic (TASK-3523 AC#1) covers that.

Old-vs-fix: OTGW_FIRMWARE_H / OTGW_BOARDS_H point at other copies (for example a 2f0050c checkout, where the test
must also pass).
Run: python tests/test_board_profile_equivalence.py
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FW_H = Path(os.environ.get("OTGW_FIRMWARE_H", ROOT / "src/OTGW-firmware/OTGW-firmware.h"))
BOARDS_H = Path(os.environ.get("OTGW_BOARDS_H", ROOT / "src/libraries/Platform/src/boards.h")).resolve()

GOLDEN = [
    "map 0 i2c 18/17 button 0 led 2/8 output 0 reserved 0 1 2 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20 21 26 27 28 29 30 31 32 47 48",
    "map 1 i2c 35/36 button 18 led 16/4 output 1 reserved 4 12 16 18 19 20 26 27 28 29 30 31 32 35 36 43 44 47",
    "map 2 i2c 12/11 button 13 led 14/41 output 1 reserved 7 8 11 12 13 14 19 20 26 27 28 29 30 31 32 40 41 43 44",
]

ACCESSORS = (
    "inline int activeI2cSda()",
    "inline int activeI2cScl()",
    "inline int activeButton()",
    "inline int activeLed1()",
    "inline int activeLed2()",
    "inline bool boardHasOutputPin(ComboPinMap map)",
)


def cut(src: str, sig: str) -> str:
    """Return the definition of sig (signature followed by '{'), brace matched; skips forward declarations."""
    m = re.search(re.escape(sig) + r"\s*\{", src)
    if not m:
        raise AssertionError(f"definition not found: {sig}")
    depth = 0
    for i in range(m.end() - 1, len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if depth == 0:
            return src[m.start():i + 1]
    raise AssertionError(f"unbalanced braces after {sig}")


def harness_source(header: str, boards_h: Path) -> str:
    fns = [cut(header, s).replace("inline ", "static ", 1) for s in ACCESSORS]
    i = header.find("// [board-pin-reserved:begin]")
    j = header.find("// [board-pin-reserved:end]")
    if i < 0 or j < 0:
        raise AssertionError("[board-pin-reserved] markers not found")
    reserved = header[i:j].replace("inline bool", "static bool", 1)
    prelude = f"""#include <cstdio>
#include <cstdint>
#define BOARD_NODOSHOP_ESP32_COMBO
#include "{boards_h.as_posix()}"
#define HAS_RUNTIME_HW_DETECT 1
enum ComboPinMap : unsigned char {{ COMBO_MAP_OTGW32=0, COMBO_MAP_CLASSIC=1, COMBO_MAP_CLASSIC_PRO=2, COMBO_MAP_DIYLESS_S3MINI=3 }};
static ComboPinMap g_map; static ComboPinMap comboActivePinMap(){{return g_map;}}
"""
    main = r"""int main(){ for(int m=0;m<3;m++){ g_map=(ComboPinMap)m;
 std::printf("map %d i2c %d/%d button %d led %d/%d output %d reserved", m, activeI2cSda(), activeI2cScl(),
   activeButton(), activeLed1(), activeLed2(), (int)boardHasOutputPin(g_map));
 for(int p=0;p<=48;p++) if(boardPinReserved(p,g_map)) std::printf(" %d",p); std::printf("\n"); } return 0; }"""
    return prelude + "\n".join(fns) + "\n" + reserved + "\n" + main


def compiler():
    for cc in ("g++", "clang++"):
        if shutil.which(cc):
            return cc
    return None


class BoardProfileEquivalence(unittest.TestCase):
    def test_maps_0_to_2_match_pre_table_code(self):
        cc = compiler()
        if not cc:
            self.skipTest("no host C++ compiler")
        src = harness_source(FW_H.read_text(encoding="utf-8"), BOARDS_H)
        with tempfile.TemporaryDirectory() as d:
            cpp, exe = Path(d) / "eq.cpp", Path(d) / "eq"
            cpp.write_text(src, encoding="utf-8")
            r = subprocess.run([cc, "-std=c++17", "-o", str(exe), str(cpp)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, "host compile failed:\n" + r.stderr[-3000:])
            out = subprocess.run([str(exe)], capture_output=True, text=True, check=True).stdout
        got = [ln.strip() for ln in out.splitlines() if ln.strip()]
        for want, have in zip(GOLDEN, got):
            self.assertEqual(have, want)
        self.assertEqual(len(got), len(GOLDEN))


if __name__ == "__main__":
    sys.exit(unittest.main())
