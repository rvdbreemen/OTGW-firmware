"""ADR-373 / TASK-3743: generate the firmware's copy of the framework linker script sections.ld.

The copy has one change: the .iram1 code of libbtdm_app.a (the BLE controller) becomes the last code of .iram0.text,
between the symbols _otgw_btdm_iram_start and _otgw_btdm_iram_end. A board without PSRAM never runs BLE (ADR-257) and
gives that block to the heap at boot (platformReleaseBleMemory() in platform_esp32.h).

The package itself is never changed. Everything the change was reviewed against is pinned here; a value that moved stops
the build. Then look at the change again (ADR-373, Decision Contract) and only after that put the new value here.

Pure Python (no SCons), so tests/test_ble_iram_3743.py calls it directly.
"""
import hashlib
import re
from pathlib import Path

SECTIONS_SHA256 = "fa9067eb49adc1a01d0998968572e7904c05826d320c4015c7b19f330312e3b2"
BTDM_SHA256 = "3bf9d91c51ee834d718bd38df8a417f3656c2c9a0d88e66e22acbbea86a0fa00"
IDF_VERSION = (5, 5, 1)
OUT_NAME = "otgw_sections.ld"

ANY_IRAM1 = "    *(.iram1 .iram1.*)\n"
OTHER_IRAM1 = "    *(EXCLUDE_FILE(*libbtdm_app.a) .iram1 EXCLUDE_FILE(*libbtdm_app.a) .iram1.*)\n"
TEXT_START = "    _iram_text_start = ABSOLUTE(.);\n"
SECTION_END = "  } > iram0_0_seg\n"
BLE_BLOCK = """    /* ADR-373: the BLE controller code is the last code in IRAM, so that a board without PSRAM can give it to the heap */
    . = ALIGN(4);
    _otgw_btdm_iram_start = ABSOLUTE(.);
    *libbtdm_app.a:(.iram1 .iram1.*)
    . = ALIGN(4);
    _otgw_btdm_iram_end = ABSOLUTE(.);
"""
BLE_ASSERT = """/* ADR-373: IRAM below _diram_i_start has no data address and can never be heap */
ASSERT(_otgw_btdm_iram_start >= _diram_i_start,
          "ADR-373: the BLE code block starts below _diram_i_start and cannot become heap.")
"""


class LinkerScriptError(RuntimeError):
    pass


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def patch(text):
    """The text of sections.ld -> the text of our copy. Every anchor must be there exactly once, in .iram0.text."""
    head, sep, rest = text.partition("  .iram0.text :\n")
    if not sep:
        raise LinkerScriptError("sections.ld has no .iram0.text section")
    body, sep2, tail = rest.partition(SECTION_END)
    if not sep2 or body.count(TEXT_START + ANY_IRAM1) != 1 or text.count(ANY_IRAM1) != 1:
        raise LinkerScriptError("sections.ld: the .iram1 rule is not where ADR-373 expects it")
    body = body.replace(ANY_IRAM1, OTHER_IRAM1) + BLE_BLOCK
    return head + sep + body + sep2 + tail + ("" if tail.endswith("\n") else "\n") + BLE_ASSERT


def check_framework(libs_dir, memory_type):
    """Stop on anything else than the framework the change was reviewed against. Returns the text of sections.ld."""
    libs = Path(libs_dir)
    ld, btdm = libs / memory_type / "sections.ld", libs / "ld" / "libbtdm_app.a"
    ver, cfg = libs / "include/esp_common/include/esp_idf_version.h", libs / memory_type / "include" / "sdkconfig.h"
    for p in (ld, btdm, ver, cfg):
        if not p.is_file():
            raise LinkerScriptError(f"{p} not found")
    again = "look at the change of ADR-373 again before a new value goes in scripts/ble_iram_ld.py"
    vtext = ver.read_text(encoding="utf-8")
    found = tuple(int(m.group(1)) if m else -1 for m in
                  (re.search(rf"#define\s+ESP_IDF_VERSION_{p}\s+(\d+)", vtext) for p in ("MAJOR", "MINOR", "PATCH")))
    if found != IDF_VERSION:
        raise LinkerScriptError(f"ESP-IDF is {found}, expected {IDF_VERSION}: {again}")
    if re.search(r"^\s*#define\s+CONFIG_ESP_SYSTEM_MEMPROT_FEATURE\s+1", cfg.read_text(encoding="utf-8"), re.M):
        raise LinkerScriptError("CONFIG_ESP_SYSTEM_MEMPROT_FEATURE is on: the heap may not use instruction memory then")
    for p, want in ((ld, SECTIONS_SHA256), (btdm, BTDM_SHA256)):
        got = _sha(p.read_bytes())
        if got != want:
            raise LinkerScriptError(f"{p.name} has sha256 {got[:12]}, expected {want[:12]}: {again}")
    return ld.read_bytes().decode("utf-8")


def generate(libs_dir, memory_type, out_dir, more=()):
    """Write the copy in out_dir and return its path. The file is only touched when the text differs. Each function in more gets the
    text and gives back the text with its own change (TASK-3905)."""
    text = patch(check_framework(libs_dir, memory_type))
    for change in more:
        text = change(text)
    out = Path(out_dir) / OUT_NAME
    out.parent.mkdir(parents=True, exist_ok=True)
    if not out.is_file() or out.read_bytes() != text.encode("utf-8"):
        out.write_bytes(text.encode("utf-8"))
    return out


def use_in_linkflags(flags, ld_path):
    """Replace the argument of `-T sections.ld` by our copy. It must be there exactly once."""
    hits = [i for i in range(1, len(flags)) if flags[i] == "sections.ld" and flags[i - 1] == "-T"]
    if len(hits) != 1:
        raise LinkerScriptError(f"LINKFLAGS has -T sections.ld {len(hits)} times, expected once")
    return flags[:hits[0]] + [Path(ld_path).as_posix()] + flags[hits[0] + 1:]
