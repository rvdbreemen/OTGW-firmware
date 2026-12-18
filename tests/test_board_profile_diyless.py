#!/usr/bin/env python3
"""TASK-3530 (ADR-357): a DIYLESS board (LOLIN S3 Mini with the DIYLESS OpenTherm shields) is a board of its own.

ADR-357 (Accepted 2026-12-17, Robert: "C + E1 + G3 en voeg eFuse uit lezing toe.") makes the DIYLESS stack a fourth
combo board profile, selected with boardmode 4, instead of PR 716's OT pin map on top of the OTGW32 board. These
tests pin what that profile must do. They are written before the fix (TASK-3523 profile table, TASK-3524 boardmode 4)
and are red on dev 9dd2475 for the reasons below.

Not re-implemented: each case cuts the real code out of the sources and compiles it with the real Platform boards.h
of the combo build (BOARD_NODOSHOP_ESP32_COMBO):
  - the [board-pin-reserved] block of OTGW-firmware.h (boardPinReserved()),
  - comboActivePinMap() from OTGW-firmware.h (brace matched),
  - enableStepUp() and the head of initOTDirect() up to the step-up call from OTDirect.ino (brace matched).
Hardware calls (pinMode, digitalWrite) are a recording stub.

The map value of the DIYLESS board is COMBO_MAP_DIYLESS_S3MINI = 3 (boardmode 4). The test prelude declares the enum
itself, like test_board_pin_reserved.py does, and test_enum_value_in_header asserts the header carries the same value.

Red on dev 9dd2475 (before TASK-3523):
  test_diyless_reserves_its_own_pins      the DIYLESS map falls through to the OTGW32 pin list: 35/36/13/11 free
  test_diyless_leaves_otgw32_pins_free    and 21/1/6/7/10 refused
  test_boardmode4_selects_diyless_map     boardmode 4 resolves to the auto path (Classic)
  test_no_relay_drive_on_diyless          initOTDirect() drives GPIO47 (the S3 Mini RGB pixel) as the OTGW32 relay
  test_no_stepup_drive_on_diyless         enableStepUp() drives GPIO10 (the S3 Mini D8 hole)
  test_enum_value_in_header               the header has no COMBO_MAP_DIYLESS_S3MINI
Green on dev and on the fix (controls): the OTGW32 map keeps its relay and step-up drive and its pin list.

Not covered here: the boardmode 4 fallback to Classic when a PIC answers or the module is not a LOLIN S3 Mini
(TASK-3524, needs the eFuse module kind of TASK-3529), and the line binding of PR 716 (TASK-3524).

Old-vs-fix: OTGW_FIRMWARE_H / OTGW_SRC_DIR / OTGW_BOARDS_H point at other copies.
Run: python tests/test_board_profile_diyless.py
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
HDR = Path(os.environ.get("OTGW_FIRMWARE_H", SRC / "OTGW-firmware.h"))
BOARDS = Path(os.environ.get("OTGW_BOARDS_H", REPO / "src" / "libraries" / "Platform" / "src" / "boards.h"))

DIYLESS = "COMBO_MAP_DIYLESS_S3MINI"

PRELUDE = r"""
#include <cstdio>
#include <cstdint>
#include <vector>
#define BOARD_NODOSHOP_ESP32_COMBO
#include "@BOARDS@"
enum ComboPinMap : unsigned char { COMBO_MAP_OTGW32 = 0, COMBO_MAP_CLASSIC = 1, COMBO_MAP_CLASSIC_PRO = 2,
                                   COMBO_MAP_DIYLESS_S3MINI = 3 };
#ifndef BOARD_CAP_BYPASS_RELAY
// Tree before ADR-357: no board capabilities; every board would get the OTGW32 drives.
#define BOARD_CAP_STEPUP       0x01
#define BOARD_CAP_BYPASS_RELAY 0x02
static bool boardProfileHas(unsigned, unsigned) { return true; }
#endif
#define HW_MODE_UNKNOWN 0
#define HW_MODE_PIC 1
#define HW_MODE_OT_DIRECT 2
#define HW_MODE_DEGRADED 3
struct { uint8_t iBoardMode = 0; struct { int iMode = 1; bool bHasBypassRelay = false; float fSetbackTemp = 0;
         bool bSummerMode = false; bool bFailSafe = false; int iMsgInterval = 0; } otd; } settings;
struct { struct { int eMode = HW_MODE_UNKNOWN; bool bClassicPro = false; } hw; } state;
static bool isLolinModule() { return true; }   // TASK-3528: a LOLIN module (the DIYLESS and Classic cases)
"""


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


def block(text, begin, end):
    i, j = text.find(begin), text.find(end)
    if i < 0 or j < i:
        raise AssertionError(begin + " block not found")
    return text[i:j]


def run_cpp(body, main, name):
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        cpp = td / (name + ".cpp")
        cpp.write_text(PRELUDE.replace("@BOARDS@", BOARDS.as_posix()) + body + "\n" + main, encoding="utf-8")
        exe = compile_cpp(cpp, td / (name + (".exe" if os.name == "nt" else "")))
        if exe is None:
            raise unittest.SkipTest("no host C++ compiler")
        r = subprocess.run([str(exe)], capture_output=True, text=True)
        return r.returncode, r.stdout


def reserved_cases(cases):
    hdr = HDR.read_text(encoding="utf-8")
    body = block(hdr, "// [board-pin-reserved:begin]", "// [board-pin-reserved:end]").replace("inline bool", "static bool", 1)
    main = "int main(){int bad=0;\n"
    for m, pin, exp in cases:
        main += (f'  if (boardPinReserved({pin}, {m}) != {str(exp).lower()}) '
                 f'{{ std::printf("FAIL {m} GPIO{pin} reserved expected {exp}\\n"); bad++; }}\n')
    main += "  return bad;}\n"
    return run_cpp(body, main, "reserved")


# The DIYLESS stack: Master shield in D2 = GPIO35, out D1 = GPIO36; Slave shield in D6 = GPIO13, out D7 = GPIO11
# (PR 716, LOLIN S3 Mini pin table in docs/hardware/combo-esp32-s3-pinout.md); RGB pixel GPIO47; BOOT button GPIO0.
DIYLESS_RESERVED = [(DIYLESS, p, True) for p in (35, 36, 13, 11, 47, 0)]
# OTGW32-only pins that are free holes on an S3 Mini: OT lines 21/1/6/7, step-up 10 (D8), W5500 SCK 12 (D5).
DIYLESS_FREE = [(DIYLESS, p, False) for p in (21, 1, 6, 7, 10, 12)]
OTGW32_CONTROL = [("COMBO_MAP_OTGW32", p, True) for p in (21, 1, 6, 7, 10, 47)] + [("COMBO_MAP_OTGW32", 35, False)]


class DiylessPinReservation(unittest.TestCase):
    def test_diyless_reserves_its_own_pins(self):
        rc, out = reserved_cases(DIYLESS_RESERVED)
        self.assertEqual(rc, 0, "the DIYLESS map must reserve its OT lines, pixel and button:\n" + out)

    def test_diyless_leaves_otgw32_pins_free(self):
        rc, out = reserved_cases(DIYLESS_FREE)
        self.assertEqual(rc, 0, "OTGW32-only pins are free holes on the S3 Mini:\n" + out)

    def test_control_otgw32_list_unchanged(self):
        rc, out = reserved_cases(OTGW32_CONTROL)
        self.assertEqual(rc, 0, out)


class DiylessMapSelection(unittest.TestCase):
    CASES = [
        # (boardmode, eMode, classicPro, expected map)
        (4, "HW_MODE_OT_DIRECT", "false", DIYLESS),
        (4, "HW_MODE_UNKNOWN", "false", DIYLESS),      # before detection: the persisted mode picks the pins
        (2, "HW_MODE_OT_DIRECT", "false", "COMBO_MAP_OTGW32"),   # control
        (1, "HW_MODE_PIC", "false", "COMBO_MAP_CLASSIC"),        # control
        (0, "HW_MODE_UNKNOWN", "true", "COMBO_MAP_CLASSIC_PRO"), # control
    ]

    def test_boardmode4_selects_diyless_map(self):
        body = cut_braced(HDR.read_text(encoding="utf-8"), "inline ComboPinMap comboActivePinMap()")
        body = "#define HAS_RUNTIME_HW_DETECT 1\n" + body.replace("inline ComboPinMap", "static ComboPinMap", 1)
        main = "int main(){int bad=0;\n"
        for mode, em, pro, exp in self.CASES:
            main += (f"  settings.iBoardMode={mode}; state.hw.eMode={em}; state.hw.bClassicPro={pro};\n"
                     f'  if (comboActivePinMap() != {exp}) {{ std::printf("FAIL boardmode {mode} {em} pro={pro}: '
                     f'map %d, expected {exp}\\n", (int)comboActivePinMap()); bad++; }}\n')
        main += "  return bad;}\n"
        rc, out = run_cpp(body, main, "map")
        self.assertEqual(rc, 0, out)


HW_PRELUDE = r"""
#define F(x) x
#define PSTR(x) x
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define HAS_BYPASS_RELAY 0
#ifndef HAS_OTGW32_RELAY_DRIVE
#define HAS_OTGW32_RELAY_DRIVE 1
#endif
#define DebugTln(s) do {} while (0)
#define OTDDebugTln(s) do {} while (0)
#ifndef DebugTf
#define DebugTf(...) do {} while (0)
#endif
// TASK-3524: the OT line binding of initOTDirect() (profile pins); not under test here.
static void otdBindLinePins() {}
static int otdMasterInPin() { return 21; }
static int otdMasterOutPin() { return 1; }
static int otdSlaveInPin() { return 6; }
static int otdSlaveOutPin() { return 7; }
#define OTDDebugTf(...) do {} while (0)
static void delay(int) {}
enum OTDirectMode : uint8_t { OTD_MODE_BYPASS = 0, OTD_MODE_GATEWAY = 1, OTD_MODE_MONITOR = 2,
                              OTD_MODE_MASTER = 3, OTD_MODE_LOOPBACK = 4 };
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
static OTDirectMode otCurrentMode = OTD_MODE_GATEWAY;
static float otSetbackTemp = 0; static bool otSummerMode = false; static bool otFailSafeEnabled = false;
static int otMinIntervalMs = 0; static unsigned otMasterStatusFlags = 0;
static void initFlameRatio() {}
#define IS_BYPASS_MODE() (otCurrentMode == OTD_MODE_BYPASS)
static ComboPinMap g_map = COMBO_MAP_OTGW32;
static ComboPinMap comboActivePinMap() { return g_map; }
struct PinEvent { char kind; int pin; int val; };
static std::vector<PinEvent> g_events;
static void pinMode(int pin, int mode) { g_events.push_back({'M', pin, mode}); }
static void digitalWrite(int pin, int val) { g_events.push_back({'W', pin, val}); }
"""


def hw_run(map_name, what):
    otd = (SRC / "OTDirect.ino").read_text(encoding="utf-8")
    mode_from = cut_braced(otd, "static OTDirectMode otdModeFromSetting(")
    stepup = cut_braced(otd, "static void enableStepUp()")
    init = cut_braced(otd, "void initOTDirect()")
    cut_at = init.find("enableStepUp();")
    if cut_at < 0:
        raise AssertionError("enableStepUp() not found in initOTDirect(); the cut marker moved")
    head = init[:cut_at] + "}\n"
    call = "initOTDirect();" if what == "init" else "enableStepUp();"
    main = ("int main(){ g_map = %s; %s for (const PinEvent& e : g_events) std::printf(\"%%c %%d %%d\\n\", e.kind, "
            "e.pin, e.val); return 0; }\n") % (map_name, call)
    rc, out = run_cpp(HW_PRELUDE + mode_from + "\n" + stepup + "\n" + head, main, "hw_" + what)
    assert rc == 0, out
    return [tuple(int(x) if x.lstrip("-").isdigit() else x for x in row.split()) for row in out.splitlines()]


class DiylessDrives(unittest.TestCase):
    def test_no_relay_drive_on_diyless(self):
        ev = hw_run(DIYLESS, "init")
        self.assertEqual([e for e in ev if e[1] == 47], [],
                         "GPIO47 is the S3 Mini RGB pixel: an OT-Direct boot on the DIYLESS board must not drive it "
                         "as the OTGW32 bypass relay. events=%r" % (ev,))

    def test_no_stepup_drive_on_diyless(self):
        ev = hw_run(DIYLESS, "stepup")
        self.assertEqual([e for e in ev if e[1] == 10], [],
                         "GPIO10 is the S3 Mini D8 hole: the DIYLESS board has no step-up. events=%r" % (ev,))

    def test_control_otgw32_keeps_relay_and_stepup(self):
        self.assertIn(("W", 47, 1), hw_run("COMBO_MAP_OTGW32", "init"))
        self.assertIn(("W", 10, 1), hw_run("COMBO_MAP_OTGW32", "stepup"))


class HeaderEnum(unittest.TestCase):
    def test_enum_value_in_header(self):
        self.assertTrue("COMBO_MAP_DIYLESS_S3MINI = 3" in HDR.read_text(encoding="utf-8"),
                        "OTGW-firmware.h must declare the DIYLESS map value used by boardmode 4 (ADR-357)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
