#!/usr/bin/env python3
"""TASK-3884: the telnet keys u and o write the output pin only when the board has one, it is free, and the output is on.

The keys wrote the pin of the setting without a check. The default pin is GPIO 16. On the OTGW32 that is the reset line of the
network chip, on an Original OTGW with an S3 Mini it is an LED of the board. The output itself (initOutputs(), setOutputState())
already refused such a pin.

HOST evidence, on the REAL code, cut out of the sources and compiled with the real boards.h: the two keys of handleDebugChar(),
outputs_ext.ino, and the checks boardHasOutputPin(), isBoardReservedPin() and settingGpioInRange(). STUBBED: the pin calls (a
write is printed) and the board that was found. NOT run here: a real pin, or the network chip.

Red on the old code: OTGW_DEBUG_INO and OTGW_OUTPUTS_INO point at older copies.
Run: python tests/test_telnet_output_keys_3884.py
"""
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_settings_decimal_comma_3733 import base, cut, text  # noqa: E402

REPO = Path(__file__).resolve().parent.parent
FW = REPO / "src" / "OTGW-firmware"
DEBUG = Path(os.environ.get("OTGW_DEBUG_INO", FW / "handleDebug.ino"))
OUTPUTS = Path(os.environ.get("OTGW_OUTPUTS_INO", FW / "outputs_ext.ino"))
HEADER = FW / "OTGW-firmware.h"
BOARDS = REPO / "src" / "libraries" / "Platform" / "src" / "boards.h"
OLD = "OTGW_DEBUG_INO" in os.environ or "OTGW_OUTPUTS_INO" in os.environ

PRE = r"""
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#define BOARD_NODOSHOP_ESP32_COMBO
#include "@@BOARDS@@"
enum ComboPinMap : unsigned char { COMBO_MAP_OTGW32 = 0, COMBO_MAP_CLASSIC = 1, COMBO_MAP_CLASSIC_PRO = 2 };
static ComboPinMap g_map = COMBO_MAP_CLASSIC;
static ComboPinMap comboActivePinMap() { return g_map; }
static bool platformModulePsramOctal() { return false; }
#define LOW 0
#define HIGH 1
#define OUTPUT 3
#define PSTR(s) (s)
#define F(s) (s)
#define DebugTf(...) printf(__VA_ARGS__)
#define DebugTln(s) printf("%s\n", s)
static void DebugFlush() {}
static struct { struct { bool bEnabled; int8_t iPin; int8_t iTriggerBit; } outputs; bool bMyDEBUG; } settings = {{false, 16, 0}, false};
static struct { uint16_t Statusflags; } OTcurrentSystemState;
static void pinMode(int p, int) { printf("<mode %d>\n", p); }
static void digitalWrite(int p, int v) { printf("<write %d %d>\n", p, v); }
static int digitalRead(int) { return 0; }
"""

MAIN = r"""
static void key(char c) {
  switch (c) {
@@KEYS@@
  }
}
// <map 0|1|2> <enabled 0|1> <pin> <boot 0|1> <keys>
int main(int, char** a) {
  g_map = (ComboPinMap)atoi(a[1]); settings.outputs.bEnabled = atoi(a[2]) != 0; settings.outputs.iPin = (int8_t)atoi(a[3]);
  if (atoi(a[4])) initOutputs();
  printf("== keys\n");
  for (const char* k = a[5]; *k; k++) key(*k);
  return 0;
}
"""


def program(debug, outputs):
    header = text(HEADER)
    keys = "".join(re.search(r"^            case '%s':\n.*?break;\n" % k, debug, re.S | re.M).group(0) for k in "uo")
    checks = "\n".join(header[header.index("// [%s:begin]" % n):header.index("// [%s:end]" % n)] for n in ("board-pin-reserved", "board-has-output"))
    rng = "\n".join(re.findall(r"^(?:static constexpr|constexpr|inline constexpr|#define)[^\n]*SETTING_GPIO_MAX[^\n]*$", header, re.M))
    onoff = "\n".join(re.findall(r"^#define O(?:N|FF) \w+", text(FW / "OTGW-firmware.ino"), re.M))
    return "\n".join((PRE.replace("@@BOARDS@@", BOARDS.as_posix()), onoff, checks,
                      cut(header, "inline bool isBoardReservedPin(int pin)"), rng,
                      cut(header, "inline bool settingGpioInRange(int pin) {", "}\n"), outputs[:outputs.index("/****", 100)], MAIN.replace("@@KEYS@@", keys)))


OTGW32, ORIGINAL, PRO = "0", "1", "2"


class Keys:
    def __init__(self, debug=None, outputs=None):
        self.dir = tempfile.TemporaryDirectory()
        cpp = Path(self.dir.name) / "keys.cpp"
        cpp.write_text(program(debug or text(DEBUG), outputs or text(OUTPUTS)), encoding="utf-8")
        self.exe = base.compile_cpp(cpp, Path(self.dir.name) / "keys.exe")
        if self.exe is None:
            self.dir.cleanup()

    def press(self, board, enabled, pin, keys, boot=True):
        """(writes, other lines) after the boot"""
        p = subprocess.run([str(self.exe), board, "1" if enabled else "0", str(pin), "1" if boot else "0", keys], capture_output=True, text=True, timeout=60)
        lines = [l for l in p.stdout.split("== keys\n")[1].splitlines() if l.strip()]
        return [l for l in lines if l.startswith("<")], [l for l in lines if not l.startswith("<")]


class OutputKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.k = Keys()
        if cls.k.exe is None:
            raise unittest.SkipTest("no host C++ compiler, or the code does not compile")
        cls.addClassCleanup(cls.k.dir.cleanup)

    def refused(self, word, *args):
        """Nothing is written, and every key press says why."""
        writes, lines = self.k.press(*args, "uouo")
        self.assertEqual(writes, [], args)
        self.assertEqual([word in l and "nothing written" in l for l in lines], [True] * 4, lines)

    def test_1_the_otgw32_has_no_output_pin(self):
        for enabled in (False, True):
            for pin in (16, 5):
                with self.subTest((enabled, pin)):
                    self.refused("no output pin", OTGW32, enabled, pin)

    def test_1_a_pin_of_the_board(self):
        for board, pin in ((ORIGINAL, 16), (ORIGINAL, 12), (ORIGINAL, 19), (PRO, 12), (PRO, 7)):
            with self.subTest((board, pin)):
                self.refused("GPIO%d" % pin, board, True, pin)

    def test_1_a_number_that_is_no_pin(self):
        for pin in (-1, 22, 60):
            with self.subTest(pin):
                self.refused("GPIO%d" % pin, ORIGINAL, True, pin)

    def test_1_the_output_is_off(self):
        self.refused("off in the settings", ORIGINAL, False, 5)

    def test_2_a_free_pin_works_as_before(self):
        for board, pin in ((ORIGINAL, 5), (PRO, 16)):
            with self.subTest((board, pin)):
                writes, lines = self.k.press(board, True, pin, "uo")
                self.assertEqual(writes, ["<write %d 0>" % pin, "<write %d 1>" % pin])   # ON is LOW
                self.assertEqual([l.strip() for l in lines], ["gpio output on", "gpio output off"])


@unittest.skipIf(OLD, "the wrong variants are made from the present code")
class WrongVariants(unittest.TestCase):
    """The checks above see each check that is left out."""

    def variant(self, a, b):
        src = text(OUTPUTS)
        self.assertEqual(src.count(a), 1, a)
        k = Keys(outputs=src.replace(a, b))
        if k.exe is None:
            self.skipTest("no host C++ compiler, or the variant does not compile")
        self.addCleanup(k.dir.cleanup)
        return k

    def test_without_the_board_check(self):
        k = self.variant("  if (!boardHasOutputPin()) why = ", "  if (false) why = ")
        self.assertEqual(k.press(OTGW32, True, 5, "u")[0], ["<write 5 0>"])

    def test_without_the_switch(self):
        k = self.variant("  else if (!settings.outputs.bEnabled) why = ", "  else if (false) why = ")
        self.assertEqual(k.press(ORIGINAL, False, 5, "u")[0], ["<write 5 0>"])

    def test_without_the_check_for_a_board_pin(self):
        k = self.variant("!settingGpioInRange(pin) || isBoardReservedPin(pin)", "!settingGpioInRange(pin)")
        self.assertEqual(k.press(ORIGINAL, True, 16, "u")[0], ["<write 16 0>"])

    def test_without_the_check_of_the_range(self):
        k = self.variant("!settingGpioInRange(pin) || isBoardReservedPin(pin)", "isBoardReservedPin(pin)")
        self.assertEqual(k.press(ORIGINAL, True, 60, "u")[0], ["<write 60 0>"])


if __name__ == "__main__":
    unittest.main()
