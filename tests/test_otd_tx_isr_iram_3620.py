#!/usr/bin/env python3
"""TASK-3620: the OpenTherm TX interrupt reaches the pin without flash code, at interrupt priority 3.

Source gate on the OpenTherm submodule (src/libraries/OpenTherm/src/OpenTherm.cpp), ESP32 GPTimer path:
  * onTxTimer() calls no Arduino digitalWrite()/micros() (flash code with CONFIG_ARDUINO_ISR_IRAM off);
  * setActiveState()/setIdleState() are IRAM functions that write the level with gpio_ll_set_level() on that path,
    with the same levels as before (active = txIdleLevel, idle = !txIdleLevel);
  * the GPTimer is requested at intr_priority 3 and falls back to the driver default when that fails.

The real proof is the disassembly of the built ELF (TASK-3620 AC1: every per-edge call target in 0x4037xxxx).
This gate keeps the source from sliding back. Old-vs-fix: OTGW_OPENTHERM_CPP points at the file before TASK-3620.

Run: python tests/test_otd_tx_isr_iram_3620.py
"""
import os
import re
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
CPP = Path(os.environ.get("OTGW_OPENTHERM_CPP", REPO / "src" / "libraries" / "OpenTherm" / "src" / "OpenTherm.cpp"))


def body(src, signature):
    i = src.find(signature)
    if i < 0:
        return None
    j = src.find("{", i)
    depth = 0
    for k in range(j, len(src)):
        depth += {"{": 1, "}": -1}.get(src[k], 0)
        if depth == 0:
            return src[i:k + 1]
    return None


def code(text):
    return "\n".join(l.split("//", 1)[0] for l in text.splitlines())


class TxIsrIram(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = CPP.read_text(encoding="utf-8")

    def test_tx_isr_calls_no_flash_arduino_helpers(self):
        b = body(self.src, "OpenTherm::onTxTimer(")
        self.assertIsNotNone(b)
        c = code(b)
        self.assertNotIn("micros()", c, "onTxTimer calls micros() (flash code)")
        self.assertNotIn("digitalWrite", c)
        self.assertIn("esp_timer_get_time()", c)

    def test_edge_write_is_iram_register_write_with_same_levels(self):
        for name, level in (("setActiveState", "txIdleLevel ? 1 : 0"), ("setIdleState", "txIdleLevel ? 0 : 1")):
            b = body(self.src, "OpenTherm::%s()" % name)
            self.assertIsNotNone(b, name)
            head = self.src[self.src.rfind("\n", 0, self.src.find("OpenTherm::%s()" % name)):self.src.find("OpenTherm::%s()" % name)]
            self.assertIn("OT_TX_ISR_ATTR", head, "%s is not marked for IRAM" % name)
            gp = code(b).split("#else")[0]
            self.assertRegex(gp, r"gpio_ll_set_level\(&GPIO, \(uint32_t\)outPin, %s\);" % re.escape(level), name)
        self.assertRegex(self.src, r"#define OT_TX_ISR_ATTR IRAM_ATTR")

    def test_gptimer_priority_3_with_fallback(self):
        b = code(body(self.src, "bool OpenTherm::begin(void (*handleInterruptCallback)(void))") or "")
        self.assertIn(".intr_priority = 3,", b)
        self.assertRegex(b, r"tConfig\.intr_priority = 0;\s*timerErr = gptimer_new_timer\(&tConfig, &txTimer\);")


if __name__ == "__main__":
    unittest.main(verbosity=2)
