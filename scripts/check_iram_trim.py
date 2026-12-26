#!/usr/bin/env python3
"""ADR-392 / TASK-3745: prove on a built ELF and its map that the trimmed framework code is safe where it is now.

The ring buffer code runs from flash. During a flash write the flash cache is off, so then nothing may call it. Red when:
  1. a ring function (or an inner function or constant of it) is not in flash, or the ring code still comes out of libesp_ringbuf.a;
  2. code in internal memory, or a table there, holds the address of a ring function: such code can run during a flash write;
  3. an object file uses the ring that is not in KNOWN_USERS (cross reference table of the map);
  4. a source file under src/ asks for an interrupt that stays on during a flash write (ESP_INTR_FLAG_IRAM);
  5. a driver for a flash chip that we do not support is in the image, its name does not have the target of iram_trim.py, or
     the framework's table of chips does not end with the generic chip.

Usage: python scripts/check_iram_trim.py <firmware.elf> <firmware.map> [<source folder>]
Exit 0 = OK, 1 = a rule is broken, 2 = usage or input error.
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_ble_iram import Elf, parse_map  # noqa: E402
from iram_trim import DRIVER_NAMES, DRIVER_OBJECTS, RING_LIB, RING_OUT  # noqa: E402

FLASH_CODE = (0x42000000, 0x44000000)
RING_NAME = re.compile(r"^(?:xRingbuffer|vRingbuffer)[A-Za-z]+$")
# Every one was read for ADR-392: its interrupt is in flash and is switched off during a flash write, or it uses the ring from a
# normal task only. Before you add one, check how it asks for its interrupt.
KNOWN_USERS = {RING_OUT, "libesp_driver_uart.a(uart.c.obj)", "libesp_driver_usb_serial_jtag.a(usb_serial_jtag.c.obj)",
               "HWCDC.cpp.o", "cbuf.cpp.o", "esp32-hal-i2c-slave.c.o"}


def ring_users(uses):
    """{object file} that uses or defines a ring function. The .ltrans.o files are left out: the link step makes them from
    objects that the table also names, with "(symbol from plugin)" behind the name."""
    out = set()
    for name, files in uses.items():
        if RING_NAME.match(name):
            for f in files:
                f = re.sub(r"^.*[\\/]", "", f.replace(" (symbol from plugin)", "").strip())
                if not f.endswith(".ltrans.o"):
                    out.add(f)
    return out


def check_ring(elf, map_text):
    placed, uses = parse_map(map_text)
    bad = []
    ring = {v: n for v, _s, n, t in elf.symbols if t == 2 and RING_NAME.match(n)}
    if not ring:
        bad.append("rule 1: no ring function found in the image")
    for v, n in sorted(ring.items()):
        if not FLASH_CODE[0] <= v < FLASH_CODE[1]:
            bad.append(f"rule 1: {n} is at 0x{v:08x}, not in flash")
    if any(RING_LIB + "(" in f for _a, _s, _n, f in placed):
        bad.append(f"rule 1: code or data still comes out of {RING_LIB}")
    own = [(a, n) for a, _s, n, f in placed if f.endswith(RING_OUT) and n.startswith((".text", ".literal"))]
    if not own:
        bad.append(f"rule 1: no code of {RING_OUT} in the map")
    bad += [f"rule 1: {n} of {RING_OUT} is at 0x{a:08x}, not in flash" for a, n in own if not FLASH_CODE[0] <= a < FLASH_CODE[1]]
    for name, _typ, _flags, addr, _size, data in elf.sections:
        if name.startswith((".iram", ".dram")):
            for at in range(0, len(data) - 3, 4):
                word, = struct.unpack_from("<I", data, at)
                if word in ring:
                    bad.append(f"rule 2: 0x{addr + at:08x} in {name} holds the address of {ring[word]}")
    for f in sorted(ring_users(uses) - KNOWN_USERS):
        bad.append(f"rule 3: {f} uses the ring buffer and is not in KNOWN_USERS")
    return bad


def check_sources(root):
    """Rule 4. Comments do not count."""
    bad = []
    for p in sorted(Path(root).rglob("*")):
        if p.suffix.lower() in (".ino", ".h", ".hpp", ".c", ".cpp") and p.is_file():
            text = re.sub(r"/\*.*?\*/|//[^\n]*", "", p.read_text(encoding="utf-8", errors="replace"), flags=re.S)
            if "ESP_INTR_FLAG_IRAM" in text:
                bad.append(f"rule 4: {p} uses ESP_INTR_FLAG_IRAM")
    return bad


def check_drivers(elf, map_text):
    bad = [f"rule 5: {obj} is in the image" for obj in DRIVER_OBJECTS if obj in map_text]
    for name, target in DRIVER_NAMES.items():
        if not elf.address(name) or elf.address(name) != elf.address(target):
            bad.append(f"rule 5: {name} is not the same address as {target}")
    chips, generic = chip_table(elf), elf.address("esp_flash_chip_generic")
    if len(chips) < 2 or chips[-2:] != [generic, generic] or 0 in chips:
        bad.append("rule 5: the table of flash chips does not end with esp_flash_chip_generic twice: " + " ".join(map(hex, chips)))
    return bad


def chip_table(elf):
    """The addresses in the framework's table of flash chips, up to the empty entry at its end."""
    at = next((v for v, _s, n, _t in elf.symbols if n == "default_registered_chips"), None)
    for _n, _t, _f, addr, size, data in elf.sections:
        if at and data and addr <= at < addr + size:
            words = struct.unpack_from(f"<{(size - (at - addr)) // 4}I", data, at - addr)
            return list(words[:words.index(0)]) if 0 in words else []
    return []


def check(elf, map_text):
    return check_ring(elf, map_text) + check_drivers(elf, map_text)


def main(argv):
    if len(argv) not in (2, 3):
        print(__doc__)
        return 2
    try:
        elf = Elf(Path(argv[0]).read_bytes())
        bad = check(elf, Path(argv[1]).read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError) as err:
        print(f"check_iram_trim: {err}")
        return 2
    bad += check_sources(argv[2] if len(argv) == 3 else Path(__file__).resolve().parent.parent / "src")
    for b in bad:
        print("FAIL " + b)
    if bad:
        print("The unit can restart during a flash write. Read ADR-392 before you change this check.")
        return 1
    print("PASS: the trimmed framework code is where ADR-392 wants it")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
