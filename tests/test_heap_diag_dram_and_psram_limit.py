#!/usr/bin/env python3
"""Heap diagnostics: the DRAM figure is never a gate input, and the PSRAM malloc limit is a prerelease experiment only.

Source checks on the real files. NOT proven here: the figures and the effect of the limit on a unit (bench).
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


def prerelease_only(src, needle):
    """True when every line with needle sits inside an #if defined(_VERSION_PRERELEASE) region."""
    stack, found = [], False
    for ln in src.splitlines():
        s = ln.strip()
        if re.match(r"#\s*if", s):
            stack.append("_VERSION_PRERELEASE" in s and "!" not in s)
        elif re.match(r"#\s*else|#\s*elif", s) and stack:
            stack[-1] = False
        elif re.match(r"#\s*endif", s) and stack:
            stack.pop()
        elif needle in ln:
            found = True
            if not any(stack):
                return False
    return found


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
    rest = text(FW / "restAPI.ino")

    def test_the_route_is_prerelease_only(self):
        self.assertTrue(prerelease_only(self.rest, "handleDebugPsramMalloc"))
        for p in sorted(FW.glob("*.ino")) + sorted(FW.glob("*.h")):
            if "platformSetPsramMallocLimit(" in text(p):
                self.assertTrue(prerelease_only(text(p), "platformSetPsramMallocLimit("), p.name)

    def test_the_route_checks_auth_board_and_range_before_it_sets(self):
        b = function_body(self.rest, "static void handleDebugPsramMalloc(")
        at = b.index("platformSetPsramMallocLimit(")
        for need in ("checkHttpAuth()", "platformHasPsram()", "n < 1024 || n > PLATFORM_PSRAM_MALLOC_LIMIT_DEFAULT"):
            self.assertLess(b.index(need), at, need)

    def test_an_ota_upload_sets_the_default_before_update_begin(self):
        s = text(FW / "OTGW-ModUpdateServer-esp32.h")
        b = function_body(s, "void _handleUploadStart(")
        self.assertLess(b.index("platformSetPsramMallocLimit(PLATFORM_PSRAM_MALLOC_LIMIT_DEFAULT);"), b.index("if (!Update.begin("))

    def test_the_shim_does_nothing_without_psram(self):
        b = function_body(text(PLATFORM), "inline bool platformSetPsramMallocLimit(")
        self.assertLess(b.index("if (!platformHasPsram()) return false;"), b.index("heap_caps_malloc_extmem_enable("))


if __name__ == "__main__":
    unittest.main(verbosity=2)
