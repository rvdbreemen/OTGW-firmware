#!/usr/bin/env python3
"""ADR-393 / TASK-3235: new (std::nothrow) in the image must be ours (src/OTGW-firmware/nothrowNew.cpp), not the one of libstdc++.

The one of libstdc++ calls the normal new and catches its error; without memory for that error the unit restarts. The cross
reference table of the linker map names, for each symbol, first the file that defines it. Red when:
  1. the map has no cross reference table (-Wl,-Map with --cref);
  2. operator new or operator new[] with std::nothrow_t is not in the table;
  3. the file that defines it is in libstdc++.

Usage: python scripts/check_nothrow_new.py <firmware.map>
Exit 0 = OK, 1 = a rule is broken, 2 = usage or input error.
"""
import re
import sys
from pathlib import Path

NAMES = {   # the linker prints demangled names; the mangled ones are for a toolchain that does not
    "operator new": ("operator new(unsigned int, std::nothrow_t const&)", "_ZnwjRKSt9nothrow_t"),
    "operator new[]": ("operator new[](unsigned int, std::nothrow_t const&)", "_ZnajRKSt9nothrow_t"),
}


def check(map_text):
    """Returns (list of violations, {name: file that defines it})."""
    _, found, cref = map_text.replace("\r\n", "\n").partition("\nCross Reference Table\n")
    if not found:
        return ["rule 1: the map has no cross reference table"], {}
    bad, defined = [], {}
    for name, spellings in NAMES.items():
        # a long name can push the file to the next line
        m = re.search(r"^(?:" + "|".join(map(re.escape, spellings)) + r")\s+(\S[^\n]*)$", cref, re.M)
        if not m:
            bad.append(f"rule 2: {name} with std::nothrow_t is not in the cross reference table")
            continue
        defined[name] = m.group(1).strip()
        if "libstdc++" in defined[name]:
            bad.append(f"rule 3: {name} with std::nothrow_t comes from {defined[name]}")
    return bad, defined


def main(argv):
    if len(argv) != 2 or not Path(argv[1]).is_file():
        print(__doc__)
        return 2
    bad, defined = check(Path(argv[1]).read_text(encoding="utf-8", errors="replace"))
    for line in bad:
        print(f"check_nothrow_new: {line}")
    if not bad:
        print("check_nothrow_new: OK: " + "; ".join(f"{n} from {Path(f).name}" for n, f in defined.items()))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
