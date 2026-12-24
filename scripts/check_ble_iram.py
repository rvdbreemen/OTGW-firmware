#!/usr/bin/env python3
"""ADR-373 / TASK-3743: prove on a built ELF and its map that the BLE code block can be given to the heap.

A board without PSRAM adds [_otgw_btdm_iram_start, _otgw_btdm_iram_end) to the heap at boot. After that no code may run
in it or read from it. Red when:
  1. a symbol is missing, the block is empty, or it starts below _diram_i_start (no data address there);
  2. code follows the block in IRAM;
  3. code of another library lies in the block, or .iram1 code of libbtdm_app.a lies outside it;
  4. code outside the BLE libraries (libbtdm_app.a, libbt.a) refers to a symbol in the block (cross reference table);
  5. an l32r outside the block reads an address inside it (the linker lets functions share a constant);
  6. a stored 32-bit value outside the BLE libraries points into the block, unless its data item is in REVIEWED_ITEMS.

Usage: python scripts/check_ble_iram.py <firmware.elf> <firmware.map>
       ... --block 0xSTART 0xEND    look at an image that has no symbols yet (analysis only, skips rule 1)
Exit 0 = OK, 1 = a rule is broken, 2 = usage or input error.
"""
import bisect
import re
import struct
import sys
from pathlib import Path

START, END, DIRAM = "_otgw_btdm_iram_start", "_otgw_btdm_iram_end", "_diram_i_start"
IRAM = (0x40370000, 0x403E0000)
BLE_LIBS = ("libbtdm_app.a(", "libbt.a(")
# Data items outside the BLE libraries that may hold an address in the block, each with the reason why it is never used
# on a board without PSRAM. By name: the block moves with every build. Empty since the block is last in IRAM. A number can look like
# an address there (the double 24.6 has the high word 0x40389999): read the item, then add it here with the reason.
REVIEWED_ITEMS = {}


class Elf:
    """The few parts of a 32-bit little-endian ELF this check needs."""

    def __init__(self, data):
        if data[:6] != b"\x7fELF\x01\x01":
            raise ValueError("not a 32-bit little-endian ELF")
        shoff, = struct.unpack_from("<I", data, 32)
        shentsize, shnum, shstrndx = struct.unpack_from("<HHH", data, 46)
        raw = [struct.unpack_from("<10I", data, shoff + i * shentsize) for i in range(shnum)]
        names = raw[shstrndx][4]
        self.sections, self.symbols = [], []
        for n, typ, flags, addr, off, size, link, _info, _al, entsize in raw:
            self.sections.append((self._str(data, names + n), typ, flags, addr, size,
                                  data[off:off + size] if typ == 1 and flags & 2 else b""))
            if typ == 2:
                stroff = raw[link][4]
                for i in range(size // entsize):
                    st_name, value, st_size, info, _o, shndx = struct.unpack_from("<IIIBBH", data, off + i * entsize)
                    if st_name and shndx and (info & 15) <= 2:
                        self.symbols.append((value, st_size, self._str(data, stroff + st_name), info & 15))

    @staticmethod
    def _str(data, at):
        return data[at:data.index(b"\0", at)].decode("utf-8", "replace")

    def address(self, name):
        return next((v for v, _s, n, _t in self.symbols if n == name), None)

    def item_at(self, addr):
        """The names of the data or code items that contain addr."""
        return sorted({n for v, s, n, _t in self.symbols if v <= addr < v + s})


def parse_map(text):
    """Linker map -> ([(addr, size, section, file)] sorted, {symbol: [files that use or define it]})."""
    _, _, body = text.partition("Linker script and memory map")
    body, _, cref = body.partition("\nCross Reference Table\n")
    if not body or not cref:
        raise ValueError("the map has no memory map or no cross reference table (-Wl,-Map with --cref)")
    placed = [(int(a, 16), int(s, 16), n, f.strip()) for n, a, s, f in re.findall(
        r"^ (\.\S+)\s+0x([0-9a-f]+)\s+0x([0-9a-f]+) (\S.*)$", body, re.M)]
    uses, name = {}, None
    for line in cref.splitlines():
        m = re.match(r"^(\S+)\s+(\S.*)$", line)
        if m:
            name = m.group(1)
            uses[name] = [m.group(2).strip()]
        elif name and line.startswith(" "):
            uses[name].append(line.strip())
    return sorted(p for p in placed if p[0] and p[1]), uses


def is_ble(path):
    return any(lib in path for lib in BLE_LIBS)


def check(elf, map_text, block=None):
    """Returns (list of violations, (start, end)). An empty list means OK."""
    placed, uses = parse_map(map_text)
    bad = []
    if block:
        start, end = block
    else:
        start, end, diram = (elf.address(n) for n in (START, END, DIRAM))
        if None in (start, end, diram):
            return [f"rule 1: {START}, {END} or {DIRAM} is not in the ELF"], None
        if end <= start:
            return ["rule 1: the BLE block is empty"], (start, end)
        if start < diram:
            bad.append(f"rule 1: the block starts at 0x{start:08x}, below {DIRAM} 0x{diram:08x}")

    def inside(a):
        return start <= a < end

    for name, typ, flags, addr, size, _d in elf.sections:
        if typ == 1 and flags & 4 and IRAM[0] <= addr < IRAM[1] and addr + size > end:
            bad.append(f"rule 2: {name} has {addr + size - end} B of code after the block")
    for addr, size, sect, path in placed:
        btdm = "libbtdm_app.a(" in path
        if addr < end and addr + size > start and not btdm:
            bad.append(f"rule 3: {path} {sect} lies in the block at 0x{addr:08x}")
        if btdm and sect.startswith(".iram1") and not (start <= addr and addr + size <= end):
            bad.append(f"rule 3: {path} {sect} lies outside the block at 0x{addr:08x}")
    for name in sorted({n for v, _s, n, _t in elf.symbols if inside(v) and n not in (START, END)}):
        for path in uses.get(name, []):
            if not is_ble(path):
                bad.append(f"rule 4: {path} refers to {name}")

    for name, typ, flags, addr, size, data in elf.sections:
        if not flags & 4 or not data:
            continue
        # l32r reads backwards only, at most 256 KB; every byte offset is tried, so no disassembler can hide one.
        for p in range(max(addr, end), min(addr + size - 2, end + 0x40000)):
            o = p - addr
            if data[o] & 15 == 1:
                target = ((p + 3) & ~3) - 0x40000 + 4 * (data[o + 1] | data[o + 2] << 8)
                if inside(target):
                    bad.append(f"rule 5: a possible l32r at 0x{p:08x} in {name} reads 0x{target:08x}")

    starts = [p[0] for p in placed]
    for name, typ, flags, addr, size, data in elf.sections:
        if not data or addr < 0x3C000000:
            continue
        skip = -addr % 4
        for i, (value,) in enumerate(struct.iter_unpack("<I", data[skip:skip + (len(data) - skip) // 4 * 4])):
            if not inside(value):
                continue
            at = addr + skip + 4 * i
            k = bisect.bisect_right(starts, at) - 1
            _a, _s, sect, path = placed[k] if k >= 0 and at < placed[k][0] + placed[k][1] else (0, 0, "?", "?")
            if inside(at) or is_ble(path) or sect.startswith(".text"):
                continue                               # .text holds instructions; its constants are in .literal
            if value == start and ".ltrans" in path:
                continue                               # our own use of the start symbol; rule 4 covers BLE functions
            items = elf.item_at(at)
            if not any(n in REVIEWED_ITEMS for n in items):
                bad.append(f"rule 6: {path} {sect} {'/'.join(items) or '(no name)'} at 0x{at:08x} holds 0x{value:08x}")
    return bad, (start, end)


def main(argv):
    block = None
    if "--block" in argv:
        i = argv.index("--block")
        block = (int(argv[i + 1], 16), int(argv[i + 2], 16))
        argv = argv[:i] + argv[i + 3:]
    if len(argv) != 2:
        print(__doc__)
        return 2
    try:
        bad, got = check(Elf(Path(argv[0]).read_bytes()), Path(argv[1]).read_text(encoding="utf-8", errors="replace"), block)
    except (OSError, ValueError, struct.error) as e:
        print(f"check_ble_iram: ERROR: {e}")
        return 2
    for b in bad:
        print(f"check_ble_iram: FAIL: {b}")
    if not bad:
        print(f"check_ble_iram: OK: BLE block 0x{got[0]:08x} to 0x{got[1]:08x}, {got[1] - got[0]} B")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
