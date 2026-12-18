#!/usr/bin/env python3
"""TASK-3529 AC#1: compare a unit's `espefuse summary` with what the firmware reports in /api/v2/device/info.

Read-only on both sides. The bench-tester runs, per unit:

    espefuse --chip esp32s3 --port <COMx> summary > <unit>-espefuse.txt     (esptool v5; v4: espefuse.py)
    python scripts/efuse_check.py --summary <unit>-espefuse.txt --host <ip>  (or --info <device-info.json>)

The firmware reads eFuse BLOCK1 at the esptool positions (platformReadModuleEfuse() in
src/libraries/Platform/src/platform_esp32.h) and reports the raw codes as efuse_pkg, efuse_flash_cap,
efuse_flash_vendor, efuse_psram_cap (PSRAM_CAP with PSRAM_CAP_3 as bit 2) and efuse_psram_vendor, plus chip_model
and module_kind (src/libraries/Platform/src/module_kind.h). This script checks that each raw code equals the
espefuse value, prints the firmware's verdict, and prints the line for the build ledger and the tuple for the
CASES table in tests/test_platform_module_kind.py. It does not decode the codes itself: that is module_kind.h,
covered by the host test.

esptool 5.1.0 does not cap bitstring; with bitstring 5.x espefuse stops at "cannot import name 'BitStream'". Then
install "bitstring<5" in the Python that runs espefuse (seen 2026-12-18 in the PlatformIO penv and in a fresh venv).
Only the esptool v5 summary format is tested (tests/fixtures/efuse/).

Exit 0 when every code matches, 1 on a mismatch, 2 on unusable input. Standard library only.
"""
import argparse
import json
import re
import sys
import urllib.request

FIELDS = ("PKG_VERSION", "FLASH_CAP", "FLASH_VENDOR", "PSRAM_CAP", "PSRAM_CAP_3", "PSRAM_VENDOR")
LINE = re.compile(r"^(?P<name>[A-Z0-9_]+) \(BLOCK\d+\).*=\s*(?P<meaning>.*?)\s+R/[W-]\s+\(0b(?P<bits>[01]+)\)\s*$")


def parse_summary(text):
    """Return {field: (int code, meaning)} for the module fields of an espefuse summary."""
    out = {}
    for raw in text.splitlines():
        m = LINE.match(raw.rstrip())
        if m and m.group("name") in FIELDS:
            out[m.group("name")] = (int(m.group("bits"), 2), m.group("meaning").strip())
    return out


def expected_codes(fields):
    """The raw codes as device/info reports them (PSRAM_CAP_3 folded in as bit 2, as the firmware does)."""
    return {
        "efuse_pkg": fields["PKG_VERSION"][0],
        "efuse_flash_cap": fields["FLASH_CAP"][0],
        "efuse_flash_vendor": fields["FLASH_VENDOR"][0],
        "efuse_psram_cap": (fields["PSRAM_CAP_3"][0] << 2) | fields["PSRAM_CAP"][0],
        "efuse_psram_vendor": fields["PSRAM_VENDOR"][0],
    }


def load_info(args):
    if args.info:
        with open(args.info, encoding="utf-8") as f:
            data = json.load(f)
    else:
        with urllib.request.urlopen(f"http://{args.host}/api/v2/device/info", timeout=10) as r:
            data = json.loads(r.read().decode("utf-8"))
    return data.get("device", data) if isinstance(data, dict) else {}


def check(summary_text, info, unit):
    fields = parse_summary(summary_text)
    missing = [f for f in FIELDS if f not in fields]
    if missing:
        return 2, [f"FAIL {unit}: espefuse summary lacks {', '.join(missing)}"]
    exp = expected_codes(fields)
    lines, bad = [], 0
    for key, want in exp.items():
        got = info.get(key)
        ok = got == want
        bad += not ok
        lines.append(f"{'ok  ' if ok else 'FAIL'} {key:20} espefuse {want:>2}  device/info {got}")
    meaning = ", ".join(f"{f}={fields[f][1]}" for f in FIELDS)
    lines.append(f"espefuse: {meaning}")
    model, kind = info.get("chip_model"), info.get("module_kind")
    lines.append(f"firmware: chip_model={model} module_kind={kind}")
    verdict = "match" if not bad else f"{bad} mismatch(es)"
    lines.append(f"ledger: bench | {unit}: espefuse summary vs device/info eFuse codes {verdict}; "
                 f"chip_model {model}, module_kind {kind}; codes pkg/flash/fvendor/psram/pvendor "
                 f"{exp['efuse_pkg']}/{exp['efuse_flash_cap']}/{exp['efuse_flash_vendor']}/"
                 f"{exp['efuse_psram_cap']}/{exp['efuse_psram_vendor']}")
    lines.append(f"test case: \"{unit}\": (({exp['efuse_pkg']}, {exp['efuse_flash_cap']}, {exp['efuse_flash_vendor']}, "
                 f"{exp['efuse_psram_cap']}, {exp['efuse_psram_vendor']}), (\"{kind}\", \"{model}\", ...)),")
    return (1 if bad else 0), lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--summary", required=True, help="file with the output of `espefuse summary`")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--host", help="gateway address; reads http://<host>/api/v2/device/info")
    src.add_argument("--info", help="file with a saved /api/v2/device/info response")
    ap.add_argument("--unit", default="unit", help="unit name for the report (e.g. lolin-s3mini-bench)")
    args = ap.parse_args(argv)
    try:
        with open(args.summary, encoding="utf-8", errors="replace") as f:
            text = f.read()
        info = load_info(args)
    except (OSError, ValueError) as e:
        print(f"FAIL {args.unit}: {e}")
        return 2
    rc, lines = check(text, info, args.unit)
    print("\n".join(lines))
    return rc


if __name__ == "__main__":
    sys.exit(main())
