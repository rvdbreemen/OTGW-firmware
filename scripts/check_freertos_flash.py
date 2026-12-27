#!/usr/bin/env python3
"""TASK-3905: prove on a built ELF and its map that the FreeRTOS functions are where they belong.

During a flash write the flash cache is off. Code that runs then must be in internal memory, and may only call internal memory. Red when:
  1. a function of MOVED (scripts/freertos_flash_ld.py) is not in flash;
  2. any other function of libfreertos.a is not in internal memory;
  3. code or a table in internal memory holds the address of a moved function, and its owner is not in KNOWN_CALLERS.

A call from internal memory to flash is too far for a direct call, so the address is always there as a 32-bit word: rule 3 finds every one.

Usage: python scripts/check_freertos_flash.py <firmware.elf> <firmware.map>
Exit 0 = OK, 1 = a rule is broken, 2 = usage or input error.
"""
import bisect
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ble_iram import Elf, parse_map  # noqa: E402
from freertos_flash_ld import MOVED, base_name, goes_to_flash  # noqa: E402

FLASH_CODE = (0x42000000, 0x44000000)
IRAM = (0x40370000, 0x403E0000)
OBJECT = re.compile(r"libfreertos\.a\((\w+)\.c\.obj\)$|libfreertos\.a\((\w+)\.S\.obj\)$")
# Owner in internal memory -> why it never uses a moved function while the cache is off. Read the code before you add one. File names are
# those of ESP-IDF 5.5.1. While the cache is off no task runs except the one that writes the flash, and the only interrupts are those with
# ESP_INTR_FLAG_IRAM and the one of the WiFi driver.
_FLASH = "spi_flash/cache_utils.c: stops the scheduler before the cache goes off, and starts it after the cache is on again"
_LOG = "log/src/os/log_lock.c: only for ESP_LOGx from a task, whose own code is in flash"
_NEWLIB = "newlib/src/locks.c: no interrupt that runs while the cache is off reaches a lock of the C library (ADR-424, the calls were followed)"
_WIFI = "esp_wifi/esp32s3/esp_adapter.c: a mutex, so only for a task"
_BUS = "esp_hw_support/spi_bus_lock.c: only when an SPI driver of a task takes or gives the bus"
KNOWN_CALLERS = {
    "spi_flash_disable_interrupts_caches_and_other_cpu": _FLASH,
    "spi_flash_enable_interrupts_caches_and_other_cpu": _FLASH,
    "spi_flash_op_block_func": _FLASH,
    "spi_flash_os_yield": "spi_flash/spi_flash_os_func_app.c: waits only when the scheduler runs, and it does not while the cache is off",
    "start_cpu_other_cores": "esp_system/startup.c: the start of the second core, with the cache on",
    "ipc_task": "esp_system/esp_ipc.c: takes its work before the block function stops the scheduler, and reports after it is on again",
    "esp_log_impl_lock": _LOG,
    "esp_log_impl_lock_timeout": _LOG,
    "esp_log_impl_unlock": _LOG,
    "lock_init_generic": _NEWLIB,
    "lock_acquire_generic": _NEWLIB,
    "lock_release_generic": _NEWLIB,
    "_lock_close": _NEWLIB,
    "mutex_lock_wrapper": _WIFI,
    "mutex_unlock_wrapper": _WIFI,
    "g_wifi_osi_funcs": "esp_wifi/esp32s3/esp_adapter.c: the table of the WiFi driver; its interrupt reaches only pp_post, and that uses "
                        "none of the moved entries when it runs in an interrupt (the ADR of TASK-3905)",
    "spi_bus_lock_acquire_start": _BUS,
    "spi_bus_lock_acquire_end": _BUS,
    "spi_bus_lock_wait_bg_done": _BUS,
}


def freertos_code(placed):
    """[(address, object, section)] of the code of libfreertos.a. Linker relaxation can leave a literal section empty: not in the map."""
    out = []
    for addr, _size, sect, path in placed:
        m = OBJECT.search(path)
        if m and re.match(r"\.(text|literal)(\.|$)", sect):
            out.append((addr, m.group(1) or m.group(2), sect))
    return out


def pointers(elf, placed, moved):
    """(owner, file, section, function) for every word in internal memory that is the address of a function of moved {address: name}."""
    starts = [p[0] for p in placed]
    code = {(path, sect): addr for addr, size, sect, path in placed if size}
    for name, _typ, _flags, base, _size, data in elf.sections:
        if not name.startswith((".iram", ".dram")):
            continue
        for at in range(-base % 4, len(data) - 3, 4):
            word, = struct.unpack_from("<I", data, at)
            if word in moved:
                k = bisect.bisect_right(starts, base + at) - 1
                _a, _s, sect, path = placed[k] if k >= 0 and base + at < placed[k][0] + placed[k][1] else (0, 0, "?", "?")
                at_name = base + at
                if sect.startswith(".iram1.") and sect.endswith(".literal"):          # constants have no name: take that of their function
                    at_name = code.get((path, sect[:-len(".literal")]), at_name)
                items = elf.item_at(at_name)
                yield base_name(items[0] if items else sect), path, sect, moved[word]


def check(elf, map_text, known=None):
    known = KNOWN_CALLERS if known is None else known
    placed, _uses = parse_map(map_text)
    bad, moved, seen = [], {}, 0
    for addr, obj, sect in freertos_code(placed):
        if goes_to_flash(obj, sect):
            seen += base_name(sect) in MOVED.get(obj, ())
            if not FLASH_CODE[0] <= addr < FLASH_CODE[1]:
                bad.append(f"rule 1: {obj} {sect} is at 0x{addr:08x}, not in flash")
            if sect.startswith(".text"):
                moved[addr] = base_name(sect)
        elif not IRAM[0] <= addr < IRAM[1]:
            bad.append(f"rule 2: {obj} {sect} is at 0x{addr:08x}, not in internal memory")
    if not seen:
        bad.append("rule 1: no moved FreeRTOS function found in the image")
    for owner, path, sect, name in pointers(elf, placed, moved):
        if not OBJECT.search(path) and owner not in known:          # FreeRTOS itself: ESP-IDF made this list for its own code
            bad.append(f"rule 3: {owner} ({re.sub(r'^.*[/]', '', path.replace(chr(92), '/'))} {sect}) holds the address of {name}")
    return bad


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        bad = check(Elf(Path(argv[0]).read_bytes()), Path(argv[1]).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError) as err:
        print(f"check_freertos_flash: {err}")
        return 2
    for b in bad:
        print(f"check_freertos_flash: FAIL: {b}")
    if not bad:
        print("check_freertos_flash: OK: the FreeRTOS functions that no interrupt uses are in flash, the others in internal memory")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
