#!/usr/bin/env python3
"""TASK-3906: prove on a built ELF and its map that the heap runs from flash, and that there is no known way for an interrupt to need it during a flash write.

During a flash write the flash cache is off. An interrupt that then calls malloc or free stops the gateway. Red when:
  1. code of libheap.a is not in flash;
  2. code or a table in internal memory holds the address of a heap function, and its owner is not in KNOWN_CALLERS;
  3. the image can do more with Bluetooth than scan. The interrupts of a scan do not use the heap, the one for advertising does, and
     connections and periodic synchronisation were not cleared;
  4. our own build places a function in internal memory that is not in KNOWN_OWN.

Rule 4 is there because malloc and free themselves stay in internal memory (newlib), so a call of those leaves no address to find.

Usage: python scripts/check_heap_flash.py <firmware.elf> <firmware.map>
Exit 0 = OK, 1 = a rule is broken, 2 = usage or input error.
"""
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ble_iram import Elf, parse_map  # noqa: E402
from check_freertos_flash import FLASH_CODE, IRAM, pointers  # noqa: E402

LIB = "libheap.a("
CODE = re.compile(r"\.(text|literal|iram1)(\.|$)")
MORE_THAN_SCAN = re.compile(r"^(ble_gap_(adv|ext_adv|periodic_adv|connect|ext_connect)(_|\$|$)|.*NimBLE(Ext)?Advertising)")
# Owner in internal memory -> why it never uses the heap while the cache is off. Read the code before you add one. File names are those of
# ESP-IDF 5.5.1.
_NEWLIB = "newlib/src/heap.c: malloc and free themselves; who calls them is what rules 3 and 4 and the pinned libraries watch"
_TASK = "freertos: creates or deletes a task, queue, timer or event group, which only a task does"
_WIFI = "esp_wifi/esp32s3/esp_adapter.c: memory for the WiFi driver; its interrupt reaches only pp_post, which asks for none"
KNOWN_CALLERS = {
    **{n: _NEWLIB for n in ("malloc", "free", "cfree", "calloc", "realloc", "_malloc_r", "_free_r", "_calloc_r", "_realloc_r")},
    **{n: _TASK for n in ("pvPortMalloc", "vPortFree")},
    **{n: _WIFI for n in ("wifi_malloc", "wifi_calloc", "wifi_realloc", "zalloc_internal_wrapper", "calloc_internal_wrapper",
                          "realloc_internal_wrapper", "malloc_internal_wrapper", "esp_coex_common_malloc_internal_wrapper",
                          "g_wifi_osi_funcs")},
    "get_buffer_malloc": "spi_flash/spi_flash_os_func_app.c: esp_flash_read asks for its buffer before the cache goes off; a write uses the stack",
}
_NO_HEAP = "asks for no memory"
KNOWN_OWN = {n: _NO_HEAP for n in (
    "OpenTherm::setActiveState", "OpenTherm::isReady", "OpenTherm::setIdleState", "OpenTherm::onTxTimer", "OpenTherm::handBackPad",
    "OpenTherm::onRmtTxDone", "OpenTherm::handleInterrupt", "OpenTherm::handleInterruptHelper", "OTDTimingAccess::txIsr", "masterISR",
    "slaveISR", "IRQcounter", "w5500_isr_handler", "ipc_task", "OneWire::read_bit", "OneWire::write_bit", "OneWire::reset",
    "otdPadRxDone")}


def plain(name):
    """_ZN7OneWire5resetEv$isra$0 -> OneWire::reset; _ZL8slaveISRv$lto_priv$0 -> slaveISR. Enough for the names in KNOWN_OWN."""
    name = name.split("$")[0].split(".")[0]
    m = re.match(r"_Z(NK?|L)?(?=\d)", name)
    if not m:
        return name
    at, parts = m.end(), []
    while (n := re.match(r"L?(\d+)", name[at:])):
        at += n.end()
        parts.append(name[at:at + int(n.group(1))])
        at += int(n.group(1))
        if m.group(1) in (None, "L"):
            break
    return "::".join(parts)


def check(elf, map_text, known=None, own=None):
    known, own = KNOWN_CALLERS if known is None else known, KNOWN_OWN if own is None else own
    placed, _uses = parse_map(map_text)
    funcs = sorted((v, n) for v, _s, n, t in elf.symbols if t == 2)
    bad, ranges = [], []
    for addr, size, sect, path in placed:
        if LIB in path and size and CODE.match(sect):
            ranges.append((addr, addr + size))
            if not FLASH_CODE[0] <= addr < FLASH_CODE[1]:
                bad.append(f"rule 1: {path.rpartition('/')[2]} {sect} is at 0x{addr:08x}, not in flash")
    heap = {v: n for v, n in funcs if any(a <= v < b for a, b in ranges)}
    if not heap:
        bad.append("rule 1: no function of the heap found in the image")
    for owner, path, sect, name in pointers(elf, placed, heap):
        if LIB not in path and owner.split("$")[0] not in known:
            bad.append(f"rule 2: {owner} ({path.replace(chr(92), '/').rpartition('/')[2]} {sect}) holds the address of {name}")
    bad += [f"rule 3: {n} is in the image: this firmware may only scan" for _v, n in funcs if MORE_THAN_SCAN.match(n)]
    for addr, size, sect, path in placed:
        if size and IRAM[0] <= addr < IRAM[1] and not re.search(r"\.a\([^)]*\)$", path):
            bad += [f"rule 4: {plain(n)} is in internal memory and is not in KNOWN_OWN" for v, n in funcs
                    if addr <= v < addr + size and plain(n) not in own]
    return bad


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        bad = check(Elf(Path(argv[0]).read_bytes()), Path(argv[1]).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError) as err:
        print(f"check_heap_flash: {err}")
        return 2
    for b in bad:
        print(f"check_heap_flash: FAIL: {b}")
    if not bad:
        print("check_heap_flash: OK: the heap runs from flash, and there is no known way to need it during a flash write")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
