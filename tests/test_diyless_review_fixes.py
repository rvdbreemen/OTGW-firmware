#!/usr/bin/env python3
"""TASK-3531: the six findings of the PR 721 review (2026-12-18), each as a test on the real code.

Sources of the findings: /code-review on PR 721 (5 findings) and the Codex P1 review comment 4971250152.
Each behaviour case cuts the real function out of the firmware sources (brace matched) and compiles it with the
real combo boards.h (BOARD_NODOSHOP_ESP32_COMBO); Wire, ledc, probes and the module eFuse are recording stubs.
The DIYLESS map is COMBO_MAP_DIYLESS_S3MINI = 3 (boardmode 4, ADR-357).

Red on 80df0b9 (before the fix):
  test_apply_resolved_pins_no_i2c_on_diyless   Wire.begin(-1,-1): Arduino-ESP32 3.3.5 reuses the last pins (35/36)
  test_init_watchdog_no_i2c_on_diyless         initWatchDog() begins I2C and probes 0x26 on the DIYLESS map
  test_init_oled_no_probe_on_diyless           initOLED() probes 0x3C on a board without an I2C bus
  test_led_helpers_skip_missing_pin            led1/led2 -1 reach ledc as pin 255
  test_no_otgw32_migration_on_diyless          legacyPinMigrated() moves S0 12 to the OTGW32 pad 5
  test_octal_psram_pins_reserved               GPIO 35 is free on an octal PSRAM module
  test_boot_skips_early_i2c_on_diyless_hint    (source gate) setup() runs the Pro probe and 0x26 disarm unguarded
  test_diyless_fallback_restarts               (source gate) the not-a-LOLIN branch keeps UART0 open, no restart
Controls (green before and after): the OTGW32 and Classic maps keep their I2C, LEDs and probes.

The two source gates check structure, not behaviour: setup() cannot run on the host. The bench run of the fix build
(TASK-3531 AC#5) and the DIYLESS field capture (TASK-3526) cover the real boot.

Old-vs-fix: OTGW_SRC_DIR / OTGW_BOARDS_H point at other copies.
Run: python tests/test_diyless_review_fixes.py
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
SRC = Path(os.environ.get("OTGW_SRC_DIR", ROOT / "src/OTGW-firmware"))
BOARDS_H = Path(os.environ.get("OTGW_BOARDS_H", ROOT / "src/libraries/Platform/src/boards.h")).resolve()

MAPS = {"otgw32": 0, "classic": 1, "pro": 2, "diyless": 3}


def read(name):
    return (SRC / name).read_text(encoding="utf-8")


def cut(src, sig, optional=False):
    """Definition of sig (followed by '{'), brace matched; skips declarations."""
    m = re.search(re.escape(sig) + r"\s*\{", src)
    if not m:
        if optional:
            return ""
        raise AssertionError(f"definition not found: {sig}")
    depth = 0
    for i in range(m.end() - 1, len(src)):
        depth += {"{": 1, "}": -1}.get(src[i], 0)
        if depth == 0:
            return src[m.start():i + 1]
    raise AssertionError(f"unbalanced braces after {sig}")


def between(src, a, b):
    i = src.find(a)
    j = src.find(b, i + 1)
    if i < 0 or j < 0:
        raise AssertionError(f"markers not found: {a!r} .. {b!r}")
    return src[i:j]


def statics(code):
    return code.replace("inline ", "static ", 1)


PRELUDE = r"""#include <cstdio>
#include <cstdint>
#include <cstring>
#include <vector>
#include <string>
#define BOARD_NODOSHOP_ESP32_COMBO
#include "%BOARDS%"
#undef HAS_RUNTIME_HW_DETECT
#define HAS_RUNTIME_HW_DETECT 1
enum ComboPinMap : unsigned char { COMBO_MAP_OTGW32=0, COMBO_MAP_CLASSIC=1, COMBO_MAP_CLASSIC_PRO=2, COMBO_MAP_DIYLESS_S3MINI=3 };
static ComboPinMap g_map; static ComboPinMap comboActivePinMap(){ return g_map; }
static std::vector<std::string> g_log;
static void logf(const char* fmt, int a, int b) { char s[64]; std::snprintf(s, sizeof s, fmt, a, b); g_log.push_back(s); }
struct WireStub {
  void begin(int sda, int scl) { logf("begin %d %d", sda, scl); }
  void end() { g_log.push_back("end"); }
  void beginTransmission(int a) { logf("tx %d %d", a, 0); }
  int write(int) { return 1; }
  int endTransmission(bool = true) { return 2; }
  int requestFrom(int, int) { return 0; }
  int available() { return 0; }
  int read() { return 0; }
} Wire;
"""


def accessors():
    h = read("OTGW-firmware.h")
    fns = [statics(cut(h, s)) for s in ("inline int activeI2cSda()", "inline int activeI2cScl()",
                                         "inline int activeButton()", "inline int activeLed1()",
                                         "inline int activeLed2()")]
    fns.append(statics(cut(h, "inline bool boardHasI2cBus()", optional=True)))
    return "\n".join(fns) + "\n"


def compile_run(src, args=()):
    cc = next((c for c in ("g++", "clang++") if shutil.which(c)), None)
    if not cc:
        raise unittest.SkipTest("no host C++ compiler")
    with tempfile.TemporaryDirectory() as d:
        cpp, exe = Path(d) / "t.cpp", Path(d) / "t"
        cpp.write_text(src.replace("%BOARDS%", BOARDS_H.as_posix()), encoding="utf-8")
        r = subprocess.run([cc, "-std=c++17", "-w", "-o", str(exe), str(cpp)], capture_output=True, text=True)
        if r.returncode:
            raise AssertionError("host compile failed:\n" + r.stderr[-3000:])
        return subprocess.run([str(exe), *map(str, args)], capture_output=True, text=True, check=True).stdout


MAIN_LOG = r"""
int main(int argc, char** argv) { g_map = (ComboPinMap)atoi(argv[1]); RUN; for (auto& s : g_log) std::printf("%s\n", s.c_str()); return 0; }
"""


class DiylessReviewFixes(unittest.TestCase):
    def run_log(self, body, call, board):
        src = PRELUDE + "#include <cstdlib>\n" + body + MAIN_LOG.replace("RUN", call)
        return compile_run(src, [MAPS[board]]).split("\n")

    # ---- finding 1 (Codex P1): I2C on the DIYLESS OT lines ------------------------------------------------
    def apply_pins(self, board):
        ino = read("OTGW-firmware.ino")
        body = accessors() + "static void reinitLedDriver(){} static void initOLED(){}\n" + \
            cut(ino, "static void applyResolvedComboPins()")
        return self.run_log(body, "applyResolvedComboPins()", board)

    def test_apply_resolved_pins_no_i2c_on_diyless(self):
        log = self.apply_pins("diyless")
        self.assertFalse([l for l in log if l.startswith("begin")], f"I2C begun on the DIYLESS map: {log}")

    def test_apply_resolved_pins_control_otgw32(self):
        self.assertIn("begin 18 17", self.apply_pins("otgw32"))

    def watchdog(self, board):
        core = read("OTGW-Core.ino")
        stubs = r"""
#define F(x) x
static void OTDebugTln(const char*) {}
static void delay(int) {}
#define strlcpy(a,b,c) ((void)0)
typedef int esp_err_t; typedef unsigned char byte;
#define ESP_OK 0
#define ESP_ERR_INVALID_STATE 1
struct esp_task_wdt_config_t { int timeout_ms; int idle_core_mask; bool trigger_panic; };
static esp_err_t esp_task_wdt_reconfigure(const esp_task_wdt_config_t*) { return 0; }
static esp_err_t esp_task_wdt_init(const esp_task_wdt_config_t*) { return 0; }
static esp_err_t esp_task_wdt_status(void*) { return 0; }
static esp_err_t esp_task_wdt_add(void*) { return 0; }
#define EXT_WD_I2C_ADDRESS 0x26
static bool s_twdtReady = false; static bool s_extWdPresent = false;
"""
        body = accessors() + stubs + cut(core, "void initWatchDog(char* reasonBuf, size_t reasonSize)")
        return self.run_log(body, "char r[40]; initWatchDog(r, sizeof r)", board)

    def test_init_watchdog_no_i2c_on_diyless(self):
        log = self.watchdog("diyless")
        self.assertFalse([l for l in log if l.startswith(("begin", "tx"))], f"I2C traffic on the DIYLESS map: {log}")

    def test_init_watchdog_control_classic(self):
        log = self.watchdog("classic")
        self.assertIn("begin 35 36", log)
        self.assertIn("tx 38 0", log)

    def oled(self, board):
        body = accessors() + r"""
#define F(x) x
static bool oledPresent = false;
static void DebugTln(const char*) {}
static bool probeOLED() { g_log.push_back("probe"); return false; }
static void oledStart(bool) {}
""" + cut(read("OLED.ino"), "void initOLED()")
        return self.run_log(body, "initOLED()", board)

    def test_init_oled_no_probe_on_diyless(self):
        self.assertNotIn("probe", self.oled("diyless"))

    def test_init_oled_control_classic(self):
        self.assertIn("probe", self.oled("classic"))

    # ---- finding 3: LED pins -1 ------------------------------------------------------------------------------
    def leds(self, board):
        ino = read("OTGW-firmware.ino")
        region = between(ino, "#define LED1_LEDC_CHANNEL", "#else  // plain digitalWrite")
        body = accessors() + r"""
#define LED1 activeLed1()
#define LED2 activeLed2()
#define ON 1
#define OFF 0
struct { bool bLEDblink = true; } settings;
static void ledcAttachChannel(uint8_t p, int, int, int) { logf("attach %d %d", p, 0); }
static void ledcOutputInvert(uint8_t p, bool) {}
static void ledcWrite(uint8_t p, int v) { logf("write %d %d", p, v); }
static void ledcDetach(uint8_t) {}
""" + region
        return self.run_log(body, "setLed(LED1, ON); blinkLEDnow(LED2); reinitLedDriver(); setLed(LED2, ON)", board)

    def test_led_helpers_skip_missing_pin(self):
        log = self.leds("diyless")
        bad = [l for l in log if l and int(l.split()[1]) > 48]
        self.assertFalse(bad, f"ledc called with an invalid pin: {bad}")

    def test_led_helpers_control_classic(self):
        log = self.leds("classic")
        self.assertIn("attach 16 0", log)
        self.assertIn("write 4 5", log)

    # ---- finding 4: legacy pin migration ----------------------------------------------------------------
    def migrate(self, board, stored, legacy, classic, pro, otgw32):
        h = read("OTGW-firmware.h")
        block = between(h, "// [legacy-pin-defaults:begin]", "// [legacy-pin-defaults:end]").replace("inline ", "static ")
        main = f"int main(){{ std::printf(\"%d\\n\", legacyPinMigrated({stored},{legacy},(ComboPinMap){MAPS[board]},{classic},{pro},{otgw32},-1,-1)); }}"
        return int(compile_run(PRELUDE + block + "\n" + main).strip())

    def test_no_otgw32_migration_on_diyless(self):
        self.assertEqual(self.migrate("diyless", 12, 12, 13, 39, 5), 12)   # S0 legacy default
        self.assertEqual(self.migrate("diyless", 10, 10, 1000, 1000, 4), 10)   # Dallas legacy default (PIN_KEEP 1000 on the Classic maps)

    def test_migration_control_otgw32(self):
        self.assertEqual(self.migrate("otgw32", 12, 12, 13, 39, 5), 5)

    # ---- finding 5: octal PSRAM pins --------------------------------------------------------------------
    def reserved(self, board, octal, pin):
        h = read("OTGW-firmware.h")
        block = between(h, "// [board-pin-reserved:begin]", "// [board-pin-reserved:end]").replace("inline bool", "static bool", 1)
        line = statics(cut(h, "inline bool isBoardReservedPin(int pin)"))
        main = f"int main(){{ g_map=(ComboPinMap){MAPS[board]}; std::printf(\"%d\\n\", (int)isBoardReservedPin({pin})); }}"
        stub = f"static bool platformModulePsramOctal() {{ return {'true' if octal else 'false'}; }}\n"
        return compile_run(PRELUDE + stub + block + "\n" + line + "\n" + main).strip() == "1"

    def test_octal_psram_pins_reserved(self):
        for pin in (33, 34, 35, 36, 37):
            self.assertTrue(self.reserved("otgw32", True, pin), pin)

    def test_quad_psram_pins_free_control(self):
        self.assertFalse(self.reserved("otgw32", False, 35))
        self.assertTrue(self.reserved("classic", False, 35))   # Classic I2C SDA stays reserved

    # ---- finding 2 and 3: setup() structure (source gates) ---------------------------------------------
    def setup_src(self):
        # TASK-3339 U2: the combo hardware-mode block moved out of setup() into resolveHardwareMode(); the function body is put
        # back at its call site, so the text order is the boot order of before the move.
        ino = read("OTGW-firmware.ino")
        s = cut(ino, "void setup()")
        fn = cut(ino, "static void resolveHardwareMode(bool earlyI2c)", optional=True)
        return s.replace("resolveHardwareMode(earlyI2c);", fn, 1) if fn else s

    def test_boot_skips_early_i2c_on_diyless_hint(self):
        s = self.setup_src()
        hint, probe, rs = s.find("bootBoardModeHint()"), s.find("probeProImu()"), s.find("readSettings(true)")
        self.assertGreaterEqual(hint, 0, "setup() reads no board-mode hint before the early I2C")
        self.assertLess(hint, probe, "the hint must be read before the first Pro probe")
        self.assertLess(probe, rs)
        self.assertGreater(s.find("WatchDogEnabled(0)", rs), rs, "no deferred 0x26 disarm after readSettings for a stale hint")
        self.assertIn("storeBoardModeHint(", s)

    def test_diyless_fallback_restarts(self):
        s = self.setup_src()
        i = s.find("else if (!isDiylessModulePossible())")
        self.assertGreaterEqual(i, 0)
        branch = s[i:s.find("} else {", i)]
        self.assertIn("OTGWSerial.end()", branch)
        self.assertIn("doRestart(", branch)


    def test_diyless_recovery_uses_pro_pic_reset(self):
        # Codex P2 (comment 4971337149): on an S3 Mini Pro the PIC reset is GPIO40; GPIO12 is its I2C SDA. The
        # boardmode 4 recovery probe must bind the reset pin after the Pro probe and pick 40 on a Pro. Source gate.
        s = self.setup_src()
        i = s.find("settings.iBoardMode == 4")
        branch = s[i:s.find("detectPIC();", i)]
        rst = branch.find("setResetPin(")
        self.assertGreaterEqual(rst, 0)
        self.assertIn("PIN_CLASSIC_PRO_PIC_RST", branch[rst:branch.find(";", rst)],
                      "the DIYLESS recovery binds GPIO12 even on a Pro")
        probe = branch.find("probeProImu()")
        self.assertTrue(0 <= probe < rst, "the Pro probe must run before the reset pin is bound")

    # ---- Codex P2 (comment 4971449655): hardware identity, ADR-357 decision 6 --------------------------------
    def hw_type(self, mode, board_mode):
        h = read("OTGW-firmware.h")
        fn = statics(cut(h, "inline const __FlashStringHelper* hardwareTypeName()"))
        pre = r"""#include <cstdio>
#define HAS_RUNTIME_HW_DETECT 1
struct __FlashStringHelper;
#define F(s) reinterpret_cast<const __FlashStringHelper*>(s)
enum HwMode { HW_MODE_UNKNOWN, HW_MODE_PIC, HW_MODE_OT_DIRECT, HW_MODE_DEGRADED };
struct { struct { HwMode eMode; bool bDiyless; } hw; } state;
"""
        main = (f"int main(){{ state.hw.eMode={mode}; state.hw.bDiyless={'true' if board_mode == 4 else 'false'};"
                " std::printf(\"%s\\n\", (const char*)hardwareTypeName()); }")
        return compile_run(pre + fn + "\n" + main).strip()

    def test_hardware_type_diyless(self):
        self.assertEqual(self.hw_type("HW_MODE_OT_DIRECT", 4), "diyless-s3mini")

    def test_hardware_type_controls(self):
        self.assertEqual(self.hw_type("HW_MODE_OT_DIRECT", 0), "otgw32")
        self.assertEqual(self.hw_type("HW_MODE_OT_DIRECT", 2), "otgw32")
        self.assertEqual(self.hw_type("HW_MODE_PIC", 1), "otgw-classic")
        self.assertEqual(self.hw_type("HW_MODE_PIC", 4), "otgw-classic")   # a DIYLESS setting on a Classic with a PIC

    def test_diyless_flag_set_only_on_the_diyless_start(self):
        # Source gate: bDiyless is set once, in the boardmode 4 branch, right before its initOTDirect().
        s = self.setup_src()
        sets = [m.start() for m in re.finditer(r"state\.hw\.bDiyless\s*=\s*true", s)]
        self.assertEqual(len(sets), 1)
        nxt = s.find("initOTDirect();", sets[0])
        self.assertTrue(0 < nxt - sets[0] < 200)
        self.assertGreater(sets[0], s.find("else if (!isDiylessModulePossible())"))

if __name__ == "__main__":
    sys.exit(unittest.main())
