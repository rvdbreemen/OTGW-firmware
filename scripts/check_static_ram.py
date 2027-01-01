#!/usr/bin/env python3
"""Static internal RAM gate for the esp32-combo image (TASK-3651).

On the ESP32-S3, IRAM code and DRAM statics share the internal SRAM: every byte of .iram0.text, .dram0.data and
.dram0.bss moves the start of the main internal heap region up. On beta.704 about 2.4 KB of new statics (most of it the
RMT RX driver interrupt code of the prerelease pad capture) lowered the largest free block of a Classic with PSRAM (.63)
from 10740 B to 7668 B, under the 8192 B floor of /api/v2/device/info (restAPI.ino DEVICE_INFO_MIN_HEAP_BLOCK), so
device/info answered 503 on every call.

Usage:
  python scripts/check_static_ram.py <image.elf>                  check against scripts/static_ram_baseline.json
  python scripts/check_static_ram.py <image.elf> --record NOTE    write the image's numbers as the new baseline

Exit 0 = within the baseline, 1 = over it or a bench-only symbol is linked in, 2 = usage or tool error.
The gate also fails when a symbol of a bench tool is in the image: the pad capture (-DOTGW_PAD_CAPTURE) or the hold trace
(-DOTGW_HOLD_TRACE, TASK-3920).
Limit: the sum is a proxy. The largest free block also depends on what the boot allocates; only a unit shows it.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASELINE = ROOT / "scripts" / "static_ram_baseline.json"
SECTIONS = (".iram0.text", ".dram0.data", ".dram0.bss")
# Linked only by the pad capture: its own statics and the RMT RX driver interrupt path. The last one is of the hold trace.
BENCH_ONLY_SYMBOLS = ("otdPadSym", "otdPadRxDone", "rmt_isr_handle_rx_done", "rmt_rx_default_isr",
                      "__wrap_spi_flash_disable_interrupts_caches_and_other_cpu")


def _tool(name):
    """The xtensa binutils of the PlatformIO toolchain (PATH first, then the PlatformIO packages)."""
    exe = name + (".exe" if os.name == "nt" else "")
    for d in os.environ.get("PATH", "").split(os.pathsep):
        p = Path(d) / exe
        if p.is_file():
            return str(p)
    for base in (os.environ.get("PLATFORMIO_CORE_DIR"), "D:/DevData/platformio", str(Path.home() / ".platformio")):
        if base:
            p = Path(base) / "packages" / "toolchain-xtensa-esp-elf" / "bin" / exe
            if p.is_file():
                return str(p)
    return None


def sections(elf):
    size = _tool("xtensa-esp-elf-size")
    if not size:
        raise RuntimeError("xtensa-esp-elf-size not found")
    out = subprocess.run([size, "-A", str(elf)], capture_output=True, text=True, check=True).stdout
    got = {}
    for line in out.splitlines():
        m = re.match(r"^(\.\S+)\s+(\d+)\s+\d+", line)
        if m and m.group(1) in SECTIONS:
            got[m.group(1)] = int(m.group(2))
    missing = [s for s in SECTIONS if s not in got]
    if missing:
        raise RuntimeError("sections missing in the size output: " + ", ".join(missing))
    return got


def bench_symbols(elf):
    nm = _tool("xtensa-esp-elf-nm")
    if not nm:
        raise RuntimeError("xtensa-esp-elf-nm not found")
    out = subprocess.run([nm, "-C", str(elf)], capture_output=True, text=True, check=True).stdout
    return sorted({s for s in BENCH_ONLY_SYMBOLS if re.search(r"\b" + re.escape(s) + r"\b", out)})


def main(argv):
    if len(argv) < 2 or argv[1] in ("-h", "--help"):
        print(__doc__)
        return 2
    elf = Path(argv[1])
    if not elf.is_file():
        print("no such file: %s" % elf)
        return 2
    try:
        got = sections(elf)
        syms = bench_symbols(elf)
    except (RuntimeError, subprocess.CalledProcessError) as e:
        print("tool error: %s" % e)
        return 2
    total = sum(got.values())
    detail = " ".join("%s=%d" % (s, got[s]) for s in SECTIONS)
    if len(argv) >= 4 and argv[2] == "--record":
        BASELINE.write_text(json.dumps({"image": elf.name, "note": argv[3], "sections": got, "total": total},
                                       indent=2) + "\n", encoding="utf-8")
        print("recorded baseline: total=%d %s (%s)" % (total, detail, elf.name))
        return 0
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    limit = int(base["total"])
    ok = total <= limit and not syms
    print("static internal RAM: total=%d %s; baseline %d (%s); delta %+d" % (total, detail, limit, base["image"],
                                                                         total - limit))
    if syms:
        print("FAIL: bench-only symbols in the image: " + ", ".join(syms))
    elif total > limit:
        print("FAIL: over the baseline by %d B" % (total - limit))
    else:
        print("OK")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
