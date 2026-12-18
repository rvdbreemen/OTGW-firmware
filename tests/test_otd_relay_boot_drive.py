#!/usr/bin/env python3
"""TASK-3450: the OTGW32 bypass relay pin (GPIO47) is driven at boot on an OT-Direct boot.

PREMISE SETTLED BY THE MAINTAINER (2026-12-16, interactive, quoted in the TASK-3450 notes): the relay exists on the
OTGW32 ("Het relais zit er"). NodoShop's own OT Thing firmware calls GPIO47 "not connected on Nodo"
(Nodo-Shop/OT-Thing 2.36, Firmware/include/hwdef.h:19); that fact stays recorded, the maintainer's word decides. This
test shows a code fact (an OT-Direct boot leaves GPIO47 undriven on the old code) and that the fix drives it; the
relay click is bench-only and belongs to the bench-tester.

Tester report (tjfs, 2026-12): on the 2.x beta the relay on an OTGW32 with a fitted relay never
energises; his OT Thing port does. Cause: HAS_BYPASS_RELAY is defined nowhere, so the relay block
in initOTDirect() (OTDirect.ino) compiles out and GPIO47 stays a floating input.

Tester claims, not verified on hardware: GPIO47 HIGH = relay energised = normal pass-through
(OT Thing otcontrol.cpp:314, HIGH in every non-bypass mode); a unit without relay is unaffected.

The test compiles REAL code cut from OTDirect.ino with brace matching: otdModeFromSetting() and
initOTDirect() from its first line up to the call that enables the step-up converter. The hardware
(pinMode, digitalWrite) is a recording stub.

  test_ot_direct_boot_drives_pin_high_once   RED on origin/dev b600c9e57: "pin 47 never driven"
  test_pin_is_an_output_before_the_write     RED on b600c9e57 for the same reason
  test_control_*                             GREEN on old and new code: they prove the stub sees writes
                                             and that no other pin is written
  test_initotdirect_call_sites               GREEN on old and new code: source assertion (not behavioural)
                                             that initOTDirect() runs only at the three OT-Direct boot
                                             paths in OTGW-firmware.ino, so PIC and degraded boots never
                                             reach it

Limits: the stubs prove the call order and the guard only. The real pin level and the relay click
are bench-only (OTGW32 with a relay fitted). On the fix the guard flag is expected to be named
HAS_OTGW32_RELAY_DRIVE and set to 1 by the OTGW32 base (plan of TASK-3450); the prelude defines it
when the source does not.

Run against another tree with OTGW_SRC_DIR=<dir holding OTDirect.ino and OTGW-firmware.ino>.
Run: python tests/test_otd_relay_boot_drive.py
"""
import os
import re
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

PRELUDE = r"""
#include <cstdio>
#include <cstring>
#include <cstdint>
#include <cstdlib>
#include <string>
#include <sstream>
#include <iostream>
#include <vector>
#define HAS_DIRECT_OT 1
#ifndef HAS_BYPASS_RELAY
#define HAS_BYPASS_RELAY @RELAY_FLAG@
#endif
#ifndef HAS_OTGW32_RELAY_DRIVE
#define HAS_OTGW32_RELAY_DRIVE @DRIVE_FLAG@
#endif
#define F(x) x
#define PSTR(x) x
#define HIGH 1
#define LOW 0
#define OUTPUT 1
#define PIN_BYPASS_RELAY 47
#ifndef BOARD_CAP_BYPASS_RELAY
// ADR-357 (TASK-3523): the drive is gated on the board profile; this harness models the OTGW32 board.
#define BOARD_CAP_BYPASS_RELAY 0x02
static int comboActivePinMap() { return 0; }
static bool boardProfileHas(int, int) { return true; }
#endif
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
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
enum OTDirectMode : uint8_t { OTD_MODE_BYPASS = 0, OTD_MODE_GATEWAY = 1, OTD_MODE_MONITOR = 2,
                              OTD_MODE_MASTER = 3, OTD_MODE_LOOPBACK = 4 };
enum OTGWHardwareMode { HW_MODE_UNKNOWN = 0, HW_MODE_PIC = 1, HW_MODE_OT_DIRECT = 2, HW_MODE_DEGRADED = 3 };
struct {
  struct { int iMode = 1; bool bHasBypassRelay = false; float fSetbackTemp = 0; bool bSummerMode = false;
           bool bFailSafe = false; int iMsgInterval = 0; } otd;
} settings;
struct { struct { OTGWHardwareMode eMode = HW_MODE_OT_DIRECT; } hw; } state;
static OTDirectMode otCurrentMode = OTD_MODE_GATEWAY;
static float otSetbackTemp = 0; static bool otSummerMode = false; static bool otFailSafeEnabled = false;
static int otMinIntervalMs = 0; static unsigned otMasterStatusFlags = 0;
static void initFlameRatio() {}
static void enableStepUp() {}
#define IS_BYPASS_MODE() (otCurrentMode == OTD_MODE_BYPASS)
struct PinEvent { char kind; int pin; int val; };
static std::vector<PinEvent> g_events;
static void pinMode(int pin, int mode) { g_events.push_back({'M', pin, mode}); }
static void digitalWrite(int pin, int val) { g_events.push_back({'W', pin, val}); }
"""

MAIN = r"""
int main() {
  std::string line;
  while (std::getline(std::cin, line)) {
    std::istringstream is(line);
    std::string c, v;
    is >> c >> v;
    if (c == "stored") settings.otd.iMode = atoi(v.c_str());
    else if (c == "relayset") settings.otd.bHasBypassRelay = v == "1";
    else if (c == "boot") initOTDirect();
    else if (c == "print") {
      for (const PinEvent& e : g_events) printf("%c %d %d\n", e.kind, e.pin, e.val);
      printf("end\n");
    }
  }
  return 0;
}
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


def build_source(relay_flag, drive_flag=1):
    otd = (SRC / "OTDirect.ino").read_text(encoding="utf-8")
    mode_from = cut_braced(otd, "static OTDirectMode otdModeFromSetting(")
    init = cut_braced(otd, "void initOTDirect()")
    # Everything up to the step-up enable: the mode restore and the relay block both sit before it.
    cut_at = init.find("enableStepUp();")
    if cut_at < 0:
        raise AssertionError("enableStepUp() not found in initOTDirect(); the cut marker moved")
    head = init[:cut_at] + "}\n"
    return PRELUDE.replace("@RELAY_FLAG@", str(relay_flag)).replace("@DRIVE_FLAG@", str(drive_flag)) + mode_from + "\n" + head + MAIN


class OtdRelayBootDrive(unittest.TestCase):
    tmp = None
    exes = {}

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        d = Path(cls.tmp.name)
        for flag in (0, 1, 2):   # 0 = fix path, 1 = old HAS_BYPASS_RELAY block, 2 = drive flag off (Classic)
            cpp = d / ("relay%d.cpp" % flag)
            cpp.write_text(build_source(1 if flag == 1 else 0, 0 if flag == 2 else 1), encoding="utf-8")
            exe = compile_cpp(cpp, d / ("relay%d.exe" % flag if os.name == "nt" else "relay%d" % flag))
            if exe is None:
                raise unittest.SkipTest("no C++ compiler")
            cls.exes[flag] = exe

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def run_script(self, lines, flag=0):
        out = subprocess.run([str(self.exes[flag])], input="\n".join(lines) + "\n", capture_output=True,
                             text=True, check=True).stdout
        events = []
        for row in out.splitlines():
            if row == "end":
                break
            k, pin, val = row.split()
            events.append((k, int(pin), int(val)))
        return events

    NEVER = ("pin 47 never driven: an OT-Direct boot must set GPIO47 OUTPUT and write HIGH (relay energised, "
             "normal pass-through) but initOTDirect() leaves the pin alone because HAS_BYPASS_RELAY is "
             "undefined (TASK-3450). ")

    def test_ot_direct_boot_drives_pin_high_once(self):
        ev = self.run_script(["stored 1", "boot", "print"])
        writes = [e for e in ev if e[0] == "W" and e[1] == 47]
        self.assertEqual(writes, [("W", 47, 1)], self.NEVER + "events=%r" % (ev,))

    def test_pin_is_an_output_before_the_write(self):
        ev = self.run_script(["stored 1", "boot", "print"])
        pin47 = [e for e in ev if e[1] == 47]
        self.assertEqual(pin47[:2], [("M", 47, 1), ("W", 47, 1)], self.NEVER + "events=%r" % (ev,))

    def test_control_no_other_pin_is_written(self):
        ev = self.run_script(["stored 1", "boot", "print"])
        others = [e for e in ev if e[1] != 47]
        self.assertEqual(others, [], "initOTDirect() head must touch only GPIO47: %r" % (others,))

    def test_control_dead_relay_block_is_visible_to_the_stub(self):
        # Compiled with HAS_BYPASS_RELAY=1 the old block runs. The stub must see it, and it shows the
        # dead code polarity: gateway mode writes LOW, only bypass mode writes HIGH (opposite of the
        # tester claim and of OT Thing). This proves the harness sees writes; it is not the fix.
        gw = self.run_script(["stored 1", "boot", "print"], flag=1)
        self.assertIn(("W", 47, 0), gw, "stub must record the dead relay block write: %r" % (gw,))
        byp = self.run_script(["stored 0", "relayset 1", "boot", "print"], flag=1)
        self.assertIn(("W", 47, 1), byp, "stub must record bypass mode HIGH in the dead block: %r" % (byp,))

    def test_drive_flag_off_leaves_the_pin_alone(self):
        # The Classic PCB (HAS_OTGW32_RELAY_DRIVE 0, no HAS_BYPASS_RELAY): GPIO47 is never touched.
        ev = self.run_script(["stored 1", "boot", "print"], flag=2)
        self.assertEqual([e for e in ev if e[1] == 47], [], "drive flag 0 must not touch GPIO47: %r" % (ev,))

    def test_boards_h_flag_per_board(self):
        # Source assertion: 1 in the OTGW32 block, 0 in the Classic block; the combo inherits the OTGW32 base.
        t = (REPO / "src" / "libraries" / "Platform" / "src" / "boards.h").read_text(encoding="utf-8")
        otgw32 = t.index("#if defined(BOARD_NODOSHOP_ESP32)")
        classic = t.index("#elif defined(BOARD_NODOSHOP_ESP32_CLASSIC)")
        self.assertIn("#define HAS_OTGW32_RELAY_DRIVE 1", t[otgw32:classic])
        self.assertIn("#define HAS_OTGW32_RELAY_DRIVE 0", t[classic:t.index("#else", classic)])
        self.assertEqual(t.count("HAS_OTGW32_RELAY_DRIVE"), 2, "defined once per fixed board, nowhere else in boards.h")

    def test_initotdirect_call_sites(self):
        # Source assertion, not behavioural: initOTDirect() runs only at the OT-Direct boot paths (DIYLESS
        # boardmode 4 from TASK-3524, forced OT-Direct, auto, fixed boards), so a PIC boot and a degraded Classic
        # boot (TASK-1730) never reach the relay drive. The relay itself is gated on BOARD_CAP_BYPASS_RELAY.
        ino = (SRC / "OTGW-firmware.ino").read_text(encoding="utf-8")
        calls = [m.start() for m in re.finditer(r"^\s*initOTDirect\(\);", ino, re.M)]
        diyless = "isDiylessModulePossible()" in ino
        self.assertEqual(len(calls), 4 if diyless else 3,
                         "unexpected number of initOTDirect() call sites: %d" % len(calls))
        before = [ino[max(0, c - 1000):c] for c in calls]   # TASK-3531: the not-a-LOLIN branch (restart) sits between guard and call
        self.assertTrue(any("isOtgw32HardwarePossible()" in b for b in before),
                        "the auto path must call initOTDirect() only when OTGW32 hardware is possible")
        if diyless:
            self.assertTrue(any("isDiylessModulePossible()" in b for b in before),
                            "the boardmode 4 path must call initOTDirect() only on a LOLIN S3 Mini module")
        degraded = ino.find("TASK-1730")
        self.assertGreater(degraded, 0, "degraded Classic branch marker TASK-1730 not found")
        tail = ino[degraded:degraded + 900]
        self.assertNotIn("initOTDirect();", tail.split("}")[0],
                         "the degraded Classic branch must not call initOTDirect()")


if __name__ == "__main__":
    unittest.main(verbosity=2)
