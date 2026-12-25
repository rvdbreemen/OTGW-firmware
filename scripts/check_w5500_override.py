#!/usr/bin/env python3
"""TASK-3846 / ADR-402: prove on a build that the firmware uses our copy of the W5500 driver.

src/OTGW-firmware/esp_eth_mac_w5500.c must take the place of libesp_eth.a(esp_eth_mac_w5500.c.obj):

  1. The linker map names our object and nowhere the one of the library.
  2. The ELF holds the text of the repair, which the driver in the library does not have.
  3. The driver task is defined once, and the interrupt handler is in IRAM, as in the library.

Exit 0 when every check passes, 1 otherwise. A build before TASK-3846 (beta.883) fails 1 and 2.
Run: python scripts/check_w5500_override.py --elf <firmware.elf> --map <firmware.map>
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from check_esp_ipc_override import IRAM, in_range, symbols, toolchain_bin  # noqa: E402

LIBRARY = "libesp_eth.a(esp_eth_mac_w5500.c.obj)"
OURS = "src/esp_eth_mac_w5500.c.o"
REPAIR = b"RX buffer corruption detected"


def problems(map_text, elf_bytes, syms):
    out = []
    if LIBRARY in map_text:
        out.append("map: the driver is still taken from libesp_eth.a")
    if OURS not in map_text.replace("\\", "/"):
        out.append("map: our object is not in it")
    if REPAIR not in elf_bytes:
        out.append("elf: the text of the repair is missing")
    if len(syms.get("emac_w5500_task", [])) != 1:
        out.append("elf: emac_w5500_task is defined %d times, expected once" % len(syms.get("emac_w5500_task", [])))
    handler = syms.get("w5500_isr_handler", [])
    if len(handler) != 1 or not in_range(handler[0][0], IRAM):
        out.append("elf: w5500_isr_handler is not once in IRAM: %s" % handler)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--elf", required=True)
    ap.add_argument("--map", required=True)
    a = ap.parse_args()
    found = problems(Path(a.map).read_text(encoding="utf-8", errors="replace"), Path(a.elf).read_bytes(), symbols(toolchain_bin(), a.elf))
    for f in found:
        print("FAIL " + f)
    if not found:
        print("PASS: the W5500 driver comes from src/OTGW-firmware/esp_eth_mac_w5500.c")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
