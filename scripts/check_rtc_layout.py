#!/usr/bin/env python3
"""TASK-1918: the main firmware keeps its RTC_NOINIT records out of the first 32 B of RTC slow memory.
TASK-3828: every record keeps the place it has in the last public release.

    python scripts/check_rtc_layout.py <firmware.elf>                     # exit 0 OK, 1 violation, 2 tool error
    python scripts/check_rtc_layout.py --write <firmware.elf>             # after a public release: store its records
    python scripts/check_rtc_layout.py --accept <firmware.elf> "<reason>" # a move on purpose: store it with the reason

The safeboot updater (ADR-191) has an initialised .rtc.force_slow segment of 0x20 B at 0x50000200 (the IDF variable
s_sleep_sub_mode_ref_cnt). The bootloader loads it every time safeboot starts, so anything the main firmware keeps
in 0x50000200-0x5000021F is overwritten on the way through safeboot (an app OTA). The main firmware reserves that
range with the guard array g_rtcSafebootGuard (initialised RTC data, .rtc.data, which the IDF linker script
places before .rtc_noinit) and keeps every RTC_NOINIT record at or above 0x50000220.

The check reads the ELF symbol table with the toolchain nm (-n -S) and fails when the guard is missing or not at
0x50000200 with at least 0x20 B, when _rtc_noinit_start is not exactly 0x50000220 (the records keep their address
across versions), or when a sized symbol inside [_rtc_noinit_start, _rtc_noinit_end) starts below 0x50000220.

The linker chooses the order of the records, so one of them can move without a change in its source. New firmware rejects a
record that moved (its magic word is not there), so what the old firmware kept is lost once at the update. For g_fsOtaRtc that
is settings.ini during a filesystem update. scripts/rtc_layout_release.json holds the name, address and size of every record of
the last public release. The check fails when a record of that release moved or changed size, when another record lies in the
place of one that was removed, and when a new record starts before the end of the last old one. "moved_on_purpose" in that file
accepts one new place of one record, with the reason; every reason goes into the release notes. A field that gets another
meaning at the same size cannot be seen here: change the magic word then.

TASK-3848: the records are the members of one struct, g_rtcRecords (src/OTGW-firmware/RtcRecords.h). The ELF then shows one symbol. The
check takes the place and size of each record from the RTC_RECORD lines of that header; static_assert in the header makes the compiler
prove them. An ELF of an older build, with a symbol per record, is read as before. A byte range of the struct without a line is
reported: a record that is no longer used keeps its member and its line.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

SAFEBOOT_RTC_END = 0x50000220      # end of safeboot's 0x20 B .rtc.force_slow load at 0x50000200
GUARD = "g_rtcSafebootGuard"
RELEASE_FILE = Path(__file__).resolve().parent / "rtc_layout_release.json"
STRUCT = "g_rtcRecords"
HEADER = Path(__file__).resolve().parent.parent / "src" / "OTGW-firmware" / "RtcRecords.h"


def find_nm():
    for cand in (shutil.which("xtensa-esp-elf-nm"), shutil.which("xtensa-esp32s3-elf-nm")):
        if cand:
            return cand
    roots = [os.environ.get("PLATFORMIO_CORE_DIR", ""), r"D:\DevData\platformio", str(Path.home() / ".platformio")]
    for root in filter(None, roots):
        for name in ("xtensa-esp-elf-nm.exe", "xtensa-esp-elf-nm"):
            p = Path(root) / "packages" / "toolchain-xtensa-esp-elf" / "bin" / name
            if p.exists():
                return str(p)
    return None


def parse_nm(text):
    """nm -n -S output -> (markers {name: addr}, sized [(addr, size, name)])."""
    markers, sized = {}, []
    for line in text.splitlines():
        parts = line.split()
        if len(parts) == 3:
            markers[parts[2]] = int(parts[0], 16)
        elif len(parts) == 4:
            sized.append((int(parts[0], 16), int(parts[1], 16), parts[3]))
    return markers, sized


def check(nm_text):
    """Returns a list of violation strings (empty = OK)."""
    markers, sized = parse_nm(nm_text)
    start, end = markers.get("_rtc_noinit_start"), markers.get("_rtc_noinit_end")
    if start is None or end is None:
        return ["_rtc_noinit_start/_rtc_noinit_end not in the symbol table"]
    bad = []
    if start != SAFEBOOT_RTC_END:
        bad.append(f"_rtc_noinit_start is 0x{start:08x}, must be exactly 0x{SAFEBOOT_RTC_END:08x}: the records must keep "
                   "their address across versions, so the reason the old firmware wrote is found after an OTA")
    guard = [(a, s, n) for a, s, n in sized if GUARD in n]
    if not guard:
        bad.append(f"{GUARD} (the 32 B safeboot guard) is not in the ELF")
    for a, s, n in guard:
        if a != 0x50000200 or s < SAFEBOOT_RTC_END - 0x50000200:
            bad.append(f"{GUARD} at 0x{a:08x} size 0x{s:x}: must start at 0x50000200 and cover 0x20 B")
    for a, s, n in sized:
        if start <= a < end and GUARD not in n and a < SAFEBOOT_RTC_END:
            bad.append(f"{n} at 0x{a:08x} (size 0x{s:x}) lies in safeboot's RTC range 0x50000200-0x5000021f")
    return bad


def plain_name(symbol):
    """_ZL17g_rtcRebootReason$lto_priv$0 -> g_rtcRebootReason (the compiler additions can change per build)."""
    name = re.split(r"[$.]", symbol)[0]
    m = re.match(r"_ZL?(\d+)(\w+)$", name)
    return m.group(2)[:int(m.group(1))] if m else name


def records(nm_text):
    """The RTC_NOINIT records of an ELF: [{name, address, size}] by address."""
    markers, sized = parse_nm(nm_text)
    start, end = markers.get("_rtc_noinit_start"), markers.get("_rtc_noinit_end")
    if start is None or end is None:
        return []
    return [{"name": plain_name(n), "address": f"0x{a:08x}", "size": s}
            for a, s, n in sorted(sized) if start <= a < end and GUARD not in n]


def members(header_text):
    """[(name, offset, size)] of the RTC_RECORD lines of RtcRecords.h, by offset."""
    rx = r"^RTC_RECORD\(\s*\w+\s*,\s*(\w+)\s*,\s*\w+\s*,\s*(0x[0-9A-Fa-f]+|\d+)\s*,\s*(\d+)\s*\);"
    return sorted(((n, int(o, 0), int(s)) for n, o, s in re.findall(rx, header_text, re.M)), key=lambda m: m[1])


def expand(now, header_text):
    """Replaces the struct in the records of an ELF by its members: (records, violations)."""
    out, bad = [], []
    for r in now:
        if r["name"] != STRUCT:
            out.append(r)
            continue
        base, at, lines = int(r["address"], 16), 0, members(header_text)
        for name, offset, size in lines + [("the end of " + STRUCT, r["size"], 0)]:
            if offset < at:
                bad.append(f"{name} starts at 0x{offset:x} of {STRUCT}, inside the record before it (that ends at 0x{at:x})")
            elif offset > at:
                bad.append(f"{offset - at} B at 0x{at:x} of {STRUCT} have no RTC_RECORD line in {HEADER.name}")
            at = max(at, offset + size)
            if size:
                out.append({"name": name, "address": f"0x{base + offset:08x}", "size": size})
    return sorted(out, key=lambda r: int(r["address"], 16)), bad


def span(rec):
    return int(rec["address"], 16), int(rec["address"], 16) + rec["size"]


def deviations(now, release):
    """[(record of now, text)] for every record that is not where the last public release allows it."""
    old = {r["name"]: r for r in release["records"]}
    names = {r["name"] for r in now}
    gone = [r for r in release["records"] if r["name"] not in names]
    old_end = max(span(r)[1] for r in release["records"])
    out = []
    for r in now:
        was, (a, e) = old.get(r["name"]), span(r)
        if was:
            if r["address"] != was["address"]:
                out.append((r, f"{r['name']} moved from {was['address']} to {r['address']}"))
            elif r["size"] != was["size"]:
                out.append((r, f"{r['name']} at {r['address']} changed size from {was['size']} to {r['size']} B"))
            continue
        hit = [g["name"] for g in gone if a < span(g)[1] and span(g)[0] < e]
        if hit:
            out.append((r, f"new record {r['name']} at {r['address']} lies in the place of {', '.join(hit)}, which was removed: "
                           "leave that place empty"))
        elif a < old_end:
            out.append((r, f"new record {r['name']} at {r['address']} starts before the end of the last old one (0x{old_end:08x})"))
    return out


def compare(now, release):
    """Violation strings against the last public release; a place in moved_on_purpose with a reason is accepted."""
    ok = [(m["name"], m["address"], m["size"]) for m in release.get("moved_on_purpose", []) if str(m.get("reason", "")).strip()]
    return [text + f" (last public release: {release['version']})" for r, text in deviations(now, release)
            if (r["name"], r["address"], r["size"]) not in ok]


def save(release):
    RELEASE_FILE.write_text(json.dumps(release, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def main(argv):
    args = argv[1:]
    mode = args.pop(0) if args and args[0] in ("--write", "--accept") else ""
    if len(args) != (2 if mode == "--accept" else 1) or args[0].startswith("-"):
        print(__doc__)
        return 2
    elf = Path(args[0])
    nm = find_nm()
    if not nm:
        print("check_rtc_layout: toolchain nm not found")
        return 2
    r = subprocess.run([nm, "-n", "-S", "-C", str(elf)], capture_output=True, text=True, errors="replace")
    if r.returncode != 0:
        print(f"check_rtc_layout: nm failed: {r.stderr.strip()[:300]}")
        return 2
    bad, now = check(r.stdout), records(r.stdout)
    if not bad and any(x["name"] == STRUCT for x in now):
        try:
            now, bad = expand(now, HEADER.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            print(f"check_rtc_layout: the members of {STRUCT} cannot be read: {e!r}")
            return 2
    if mode == "--write" and not bad:
        version = re.search(r"-(\d+\.\d+\.\d+(?:-[a-z]+\.\d+)?\+[0-9a-f]{7,})\.elf$", elf.name)
        if not version or not now:
            print("check_rtc_layout: --write needs the ELF of a public build under its release name (...-<version>+<githash>.elf)")
            return 2
        save({"version": version.group(1), "records": now, "moved_on_purpose": []})
        print(f"{RELEASE_FILE.name}: {len(now)} records of {version.group(1)}")
        return 0
    if not bad:
        try:
            release = json.loads(RELEASE_FILE.read_text(encoding="utf-8"))
            if mode == "--accept":
                if not args[1].strip():
                    print("check_rtc_layout: --accept needs a reason")
                    return 2
                release["moved_on_purpose"] = [{**rec, "reason": args[1].strip()} for rec, _ in deviations(now, release)]
                save(release)
                print(f"{RELEASE_FILE.name}: {len(release['moved_on_purpose'])} records accepted. Put the reason in the release notes.")
            bad = compare(now, release)
        except (OSError, ValueError, KeyError) as e:
            print(f"check_rtc_layout: {RELEASE_FILE.name} cannot be used: {e!r}")
            return 2
    if bad:
        print("RTC layout check FAILED (TASK-1918, TASK-3828):")
        for b in bad:
            print("  " + b)
        if any("last public release" in b for b in bad):
            print("What the old firmware kept in these records is lost once at the update. Put them back in their old place, or accept it:")
            print(f'  python scripts/check_rtc_layout.py --accept "{elf}" "<reason>"')
            print("Commit scripts/rtc_layout_release.json with that line and put the reason in the release notes. Then build again.")
        return 1
    print(f"RTC layout check OK: no RTC_NOINIT record in safeboot's 0x50000200-0x5000021f, {len(now)} records against the last public release")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
