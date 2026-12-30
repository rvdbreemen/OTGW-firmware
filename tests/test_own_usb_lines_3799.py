#!/usr/bin/env python3
"""TASK-3799 (ADR-389): our own two lines on USB do not depend on the log level of the Arduino core.

The image is built with CORE_DEBUG_LEVEL=0. log_e() of the core is an empty macro then, so a line of our own that uses it
is gone without a warning. The test cuts the REAL code out of the firmware, the whole initOLEDBeforeDetect() of OLED.ino
and the statement that prints the board detection in OTGW-firmware.ino, compiles it on the host with log_e() as that empty
macro and with esp_rom_printf() as a recorder, and compares the text byte for byte. With log_e() put back, the same program
prints nothing, which is the red case.

It also checks the rule in evaluate.py that refuses a new log_e() in the firmware.

NOT proven here: that esp_rom_printf() reaches USB and not the PIC on a real board. By the linker file of the IDF it is the
same ROM function as ets_printf(), where log_e() ends, so platformMuteUart0Console() covers both; the bench shows it.
Run: python tests/test_own_usb_lines_3799.py
"""
import configparser
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(REPO))
import evaluate  # noqa: E402
import hostcc  # noqa: E402
from test_eth_switch_clears_ap_fallback_3630 import braced  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
OLED = (FW / "OLED.ino").read_text(encoding="utf-8")
INO = (FW / "OTGW-firmware.ino").read_text(encoding="utf-8")

OLED_LINE = "[oled] no display on the Original OTGW I2C pins, found one on 17/18 before board detection\r\n"
DETECT_LINE = "[combo] detect: eMode=1 picEnabled=1 boardMode=3 pro=1 (RST=12 RX=44 TX=43 I2C=35/36)\r\n"

PROG = r"""
#include <cstdarg>
#include <cstdio>
#include <cstring>
#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif
#define HAS_RUNTIME_HW_DETECT 1
#define COMBO_MAP_CLASSIC 1
#define PIN_I2C_SDA 17
#define PIN_I2C_SCL 18
#define PIN_PIC_RX 44
#define PIN_PIC_TX 43
#define log_e(format, ...) do { } while (0)        // esp32-hal-log.h with CORE_DEBUG_LEVEL=0
static int esp_rom_printf(const char* fmt, ...) { va_list a; va_start(a, fmt); int n = vprintf(fmt, a); va_end(a); return n; }
struct { void end() {} void begin(int, int) {} } Wire;
struct { struct { int eMode; bool bClassicPro; } hw; } state = {{1, true}};
struct { int iBoardMode; } settings = {0};
static bool oledPresent = false, g_found = true;
static void initOLED() {}
static bool probeOLED() { return g_found; }
static void oledStart(bool) {}
static int comboActivePinMap() { return COMBO_MAP_CLASSIC; }
static bool isPICEnabled() { return true; }
static int activePicRst() { return 12; }
static int activeI2cSda() { return 35; }
static int activeI2cScl() { return 36; }
@@OLED_FN@@
static void detectLine() {
  @@DETECT@@
}
int main(int argc, char** argv) {
#ifdef _WIN32
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  if (!strcmp(argv[1], "oled")) initOLEDBeforeDetect();
  if (!strcmp(argv[1], "none")) { g_found = false; initOLEDBeforeDetect(); }
  if (!strcmp(argv[1], "detect")) { settings.iBoardMode = 3; detectLine(); }
  return 0;
}
"""


def program(oled=OLED, ino=INO):
    fn = braced(oled, r"^void initOLEDBeforeDetect\(\) \{")
    stmt = re.search(r'^  \w+\("\[combo\] detect:.*?\);$', ino, re.M | re.S)
    if fn is None or stmt is None:
        raise AssertionError("initOLEDBeforeDetect() or the [combo] detect line is not found in the firmware")
    return PROG.replace("@@OLED_FN@@", fn).replace("@@DETECT@@", stmt.group(0).strip())


def build(folder, name, text):
    cpp = Path(folder) / f"{name}.cpp"
    cpp.write_text(text, encoding="utf-8")
    return hostcc.compile_cpp(cpp, Path(folder) / name)


def out(exe, case):
    return subprocess.run([str(exe), case], capture_output=True, check=True, timeout=30).stdout.decode("ascii")


@unittest.skipIf(hostcc.pick() is None, "no host C++ compiler")
class OwnLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.now = build(cls.tmp.name, "now", program())

    def test_the_display_line_is_printed_without_the_core_log(self):
        self.assertEqual(out(self.now, "oled"), OLED_LINE)

    def test_no_display_prints_nothing(self):
        self.assertEqual(out(self.now, "none"), "")

    def test_the_detection_line_is_printed_without_the_core_log(self):
        self.assertEqual(out(self.now, "detect"), DETECT_LINE)

    def test_log_e_put_back_is_red(self):
        old = build(self.tmp.name, "old", program(OLED.replace("esp_rom_printf(", "log_e("), INO.replace("esp_rom_printf(", "log_e(")))
        self.assertEqual((out(old, "oled"), out(old, "detect")), ("", ""))


class NoCoreLogRule(unittest.TestCase):
    """evaluate.py: a log call of the Arduino core in our own source is left out of the image, so it is refused."""

    def result(self, files):
        with tempfile.TemporaryDirectory() as d:
            for name, text in files.items():
                (Path(d) / name).write_text(text, encoding="utf-8")
            with mock.patch.object(evaluate.config, "FIRMWARE_ROOT", Path(d)):
                ev = evaluate.WorkspaceEvaluator.__new__(evaluate.WorkspaceEvaluator)
                got = []
                ev.add_result = got.append
                ev.check_no_core_log_calls()
        self.assertEqual(len(got), 1)
        return got[0]

    def test_each_silent_call_is_refused(self):
        for call in ("log_e", "log_w", "log_i", "log_d", "log_v", "isr_log_e", "log_buf_e", "ESP_LOGE", "ESP_EARLY_LOGW"):
            with self.subTest(call=call):
                r = self.result({"a.ino": f'void f() {{\n  {call} ("x");\n}}\n'})
                self.assertEqual(r.status, "FAIL")
                self.assertIn("a.ino:2", r.details)

    def test_comments_other_names_and_c_files_pass(self):
        r = self.result({
            "a.ino": '// log_e("x")\n/* log_w(1)\n log_i(2) */\nvoid f() { catalog_e(1); esp_rom_printf("x"); }\n',
            "b.c": 'void g(void) { ESP_LOGE("t", "IDF"); }\n'})
        self.assertEqual(r.status, "PASS")

    def test_the_firmware_has_none(self):
        self.assertEqual(self.result({p.name: p.read_text(encoding="utf-8", errors="replace")
                                      for p in evaluate.collect_firmware_source_files(FW)}).status, "PASS")


class Flag(unittest.TestCase):
    """The normal image has the flag, once, and nothing after it sets another level."""

    def test_the_normal_image_is_built_with_level_0(self):
        cp = configparser.ConfigParser(interpolation=None, strict=False, inline_comment_prefixes=(";",))
        cp.read(REPO / "platformio.ini", encoding="utf-8")
        flags = cp["env"]["build_flags"].split() + cp["env:esp32-combo"]["build_flags"].split()
        self.assertEqual([f for f in flags if "CORE_DEBUG_LEVEL" in f or "ARDUHAL_LOG" in f], ["-DCORE_DEBUG_LEVEL=0"])
        self.assertNotIn("CORE_DEBUG_LEVEL", cp["env:esp32-combo"].get("build_unflags", ""))


if __name__ == "__main__":
    unittest.main(verbosity=2)
