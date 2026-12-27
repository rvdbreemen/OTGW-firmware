"""TASK-3906: the code of the heap (malloc, free) runs from flash instead of internal memory.

ESP-IDF has a setting for this, CONFIG_HEAP_PLACE_FUNCTION_INTO_FLASH, but our framework libraries are prebuilt without it. This module
makes the same change in our copy of sections.ld (scripts/ble_iram_ld.py, ADR-373): the lines that place parts of libheap.a in internal
memory go out, the .iram1 sections of libheap.a are left out of the general rule, and one rule in flash takes all of it.

The help text of that setting says when it is safe: "only if no functions from esp_heap_caps.h or esp_heap_trace.h are called from IRAM ISR
which runs when cache is disabled". scripts/check_heap_flash.py checks on every build what that rests on.

Pure Python (no SCons). The framework package is never changed. A file that moved stops the build.
"""
import hashlib
import re
from pathlib import Path

from ble_iram_ld import OTHER_IRAM1, LinkerScriptError

LIB = "libheap.a"
LIB_SHA256 = "0fbe4a465d63ad15e46c64e3f43ca6adda9fd5c8103667d3008d6045633c37da"
IRAM_LINE = re.compile(r"    \*libheap\.a:(?:multi_heap|multi_heap_poisoning|tlsf)\.\*\(\.literal\.\w+ \.text\.\w+\)\n")
IRAM_LINES = 36                          # in internal memory in sections.ld of ESP-IDF 5.5.1
IRAM1 = "    *(EXCLUDE_FILE(*libbtdm_app.a *libheap.a) .iram1 EXCLUDE_FILE(*libbtdm_app.a *libheap.a) .iram1.*)\n"
FLASH_ANCHOR = "    *libheap.a:multi_heap.*("
FLASH_RULE = "    *libheap.a:(.iram1 .iram1.* .literal .literal.* .text .text.*)\n"


def patch(text):
    """The text of our copy of sections.ld -> the same with the heap in flash. Every anchor must be there exactly as often as expected."""
    head, sep, rest = text.partition("  .iram0.text :\n")
    body, sep2, tail = rest.partition("  } > iram0_0_seg\n")
    if not sep or not sep2 or body.count(OTHER_IRAM1) != 1 or len(IRAM_LINE.findall(body)) != IRAM_LINES:
        raise LinkerScriptError("sections.ld: the heap rules for internal memory are not where TASK-3906 expects them")
    if tail.count(FLASH_ANCHOR) != 1:
        raise LinkerScriptError("sections.ld: the heap rules for flash are not where TASK-3906 expects them")
    body = IRAM_LINE.sub("", body.replace(OTHER_IRAM1, IRAM1))
    if LIB in body.replace(IRAM1, ""):
        raise LinkerScriptError("sections.ld: a rule for libheap.a in internal memory is left")
    return head + sep + body + sep2 + tail.replace(FLASH_ANCHOR, FLASH_RULE + FLASH_ANCHOR)


def patcher(libs_dir):
    """patch() after a check of the pinned library of the framework, for ble_iram_ld.generate()."""
    path = Path(libs_dir) / "lib" / LIB
    if not path.is_file():
        raise LinkerScriptError(f"{path} not found")
    got = hashlib.sha256(path.read_bytes()).hexdigest()
    if got != LIB_SHA256:
        raise LinkerScriptError(f"{LIB} has sha256 {got[:12]}, expected {LIB_SHA256[:12]}: read scripts/heap_flash_ld.py first")
    return patch
