#!/usr/bin/env python3
"""Heap diagnostics: the DRAM figure is never a gate input, and the firmware leaves the PSRAM malloc limit alone.

Source checks on the real files. NOT proven here: the figures on a unit (bench).
Run: python tests/test_heap_diag_dram_and_psram_limit.py
"""
import re
import sys
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_ble_nopsram_refuse import function_body  # noqa: E402

FW = REPO / "src" / "OTGW-firmware"
PLATFORM = REPO / "src" / "libraries" / "Platform" / "src" / "platform_esp32.h"


def text(p):
    return p.read_text(encoding="utf-8").replace("\r\n", "\n")


class Dram(unittest.TestCase):
    def test_every_use_is_an_output_field(self):
        uses = []
        for p in sorted(FW.glob("*.ino")) + sorted(FW.glob("*.h")):
            for ln in text(p).splitlines():
                if re.search(r"platform(MaxFreeDramBlock|FreeDram)\(|dramFree|dramBlock|iWebCutLastDramBlock", ln):
                    uses.append(ln.strip())
        self.assertTrue(uses, "the DRAM figure is not reported")
        # TASK-3710 adds the note of a web answer that did not fit: the figure is read once, stored, logged and reported
        allowed = (r'je\.field\(F\("(dram_|hd_web_cut_last_dram_block")', r"snap->dramFree\s*=", r"uint32_t\s+dramFree;",
                   r"uint32_t\s+dramBlock = 0;", r"h\.dramBlock = platformMaxFreeDramBlock\(\);", r"uint16_t\s+iWebCutLastDramBlock\s*= 0;",
                   r"state\.heapdiag\.iWebCutLastDramBlock\s*= (0|cap16\(heap\.dramBlock\));",
                   r"\(unsigned long\)heap\.block, \(unsigned long\)heap\.dramBlock, \(unsigned\)state\.heapdiag\.iWebCutCount\);",
                   r"\(unsigned\)state\.heapdiag\.iWebCutLastFree, \(unsigned\)state\.heapdiag\.iWebCutLastDramBlock\);")
        for u in uses:
            self.assertRegex(u, "^(" + "|".join(allowed) + ")", u)

    def test_the_present_fields_keep_their_source(self):
        s = text(PLATFORM)
        self.assertIn("return ESP.getFreeHeap();", function_body(s, "inline uint32_t platformFreeHeap()"))
        self.assertIn("return ESP.getMaxAllocHeap();", function_body(s, "inline uint32_t platformMaxFreeBlock()"))


class Limit(unittest.TestCase):
    def test_nothing_changes_the_malloc_limit_of_the_framework(self):
        # TASK-3692: a lower limit was tried and removed. The Arduino core sets 4096 when it adds the PSRAM to the heap.
        files = [p for d in (FW, PLATFORM.parent) for p in sorted(d.rglob("*")) if p.suffix in (".ino", ".h", ".cpp", ".c")]
        self.assertGreater(len(files), 40)
        self.assertEqual([p.name for p in files if re.search(r"malloc_extmem_enable|psram_?malloc", text(p), re.I)], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
