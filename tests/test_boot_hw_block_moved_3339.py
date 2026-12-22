#!/usr/bin/env python3
"""TASK-3339 U2 (ADR-335 Decision 2 and 4): the combo hardware-mode block of setup() lives in ONE function, resolveHardwareMode(),
with ONE call site, and the boot order is unchanged by the move.

Text pins on src/OTGW-firmware/OTGW-firmware.ino (the move is a text move; the behaviour of the block itself is pinned by
tests/test_board_detect_persist_gate.py and tests/test_w5500_otdirect_only_on_otgw32.py, which compile and cut that very block).
What this file adds: exactly one definition, exactly one call, the call is in setup() after the OLED bring-up and inside the [boot-net-order] block (U3b:
the order against startWiFi() is per board, tests/test_boot_hw_before_wifi_3339.py), the block markers occur once and only inside the function, initEthernet() keeps one call site.
NOT proven here: that the moved code compiles and behaves on a unit (the build and the boot canary of the build that carries it).
Run: python tests/test_boot_hw_block_moved_3339.py   (OTGW_INO points at another copy)
"""
import os
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
INO = Path(os.environ.get("OTGW_INO", REPO / "src" / "OTGW-firmware" / "OTGW-firmware.ino"))
DEF = "static void resolveHardwareMode(bool earlyI2c) {"
CALL = "resolveHardwareMode(earlyI2c);"
MARK_START = "  if (settings.iBoardMode == 4) {"
MARK_END = "  // The resolved mode may select the other pin map"


def body(src):
    a = src.index(DEF)
    depth, i = 0, src.index("{", a)
    j = i
    while True:
        c = src[j]
        depth += (c == "{") - (c == "}")
        if depth == 0:
            return src[a:j + 1], a, j
        j += 1


def problems(src):
    out = []
    if src.count(DEF) != 1:
        out.append("definitions: %d" % src.count(DEF))
        return out
    fn, a, b = body(src)
    if src.count(CALL) != 1:
        out.append("calls: %d" % src.count(CALL))
    s0 = src.index("void setup() {")
    if not a < s0:
        out.append("function is not defined before setup()")
    c = src.find(CALL)
    if c >= 0:
        if not c > s0:
            out.append("call is not inside setup()")
        if src.find("initOLEDBeforeDetect();") > c:
            out.append("call before the OLED bring-up")
        # TASK-3339 U3b: the call sits in the [boot-net-order] block; which of startWiFi() and this call runs first is
        # decided there per board and tested in tests/test_boot_hw_before_wifi_3339.py.
        if not src.find("// [boot-net-order:start]") < c < src.find("// [boot-net-order:end]"):
            out.append("call outside the [boot-net-order] block")
    for m in (MARK_START, MARK_END):
        if src.count(m) != 1 or m not in fn:
            out.append("marker not exactly once inside the function: " + m.strip())
    if src.count("initEthernet();") != 1:
        out.append("initEthernet() call sites: %d" % src.count("initEthernet();"))
    return out


class Moved(unittest.TestCase):
    def test_the_real_file_is_clean(self):
        self.assertEqual(problems(INO.read_text(encoding="utf-8").replace("\r\n", "\n")), [])


class Mutants(unittest.TestCase):
    src = INO.read_text(encoding="utf-8").replace("\r\n", "\n")

    def test_a_second_call_is_caught(self):
        self.assertIn("calls: 2", problems(self.src.replace("blinkLED(LED1, 3, 100);", CALL + "\n  blinkLED(LED1, 3, 100);", 1)))

    def test_the_block_left_inline_as_well_is_caught(self):
        fn, a, b = body(self.src)
        inline = self.src.replace("void setup() {", "void setup() {\n" + MARK_START + "\n  }", 1)
        self.assertTrue(any("marker" in p for p in problems(inline)))

    def test_the_call_before_the_oled_bring_up_is_caught(self):
        m = self.src.replace("  " + CALL + "\n", "", 1).replace("void setup() {", "void setup() {\n  " + CALL, 1)
        self.assertIn("call before the OLED bring-up", problems(m))

    def test_a_second_initethernet_call_is_caught(self):
        self.assertTrue(any("initEthernet" in p for p in problems(self.src.replace("startNTP();", "initEthernet();\n  startNTP();", 1))))

    def test_the_function_after_setup_is_caught(self):
        fn, a, b = body(self.src)
        m = self.src[:a] + self.src[b + 1:]
        m = m.replace("void setup() {", "void setup() {", 1) + "\n" + fn
        self.assertTrue(any("before setup" in p for p in problems(m)))


if __name__ == "__main__":
    unittest.main()
