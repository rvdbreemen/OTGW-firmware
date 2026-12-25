#!/usr/bin/env python3
"""TASK-1174 host harness: which OpenTherm data-ids does the firmware suppress
as reserved once a v4.x device is seen?

    python test/host/test_ot_reserved_range.py            # working tree
    python test/host/test_ot_reserved_range.py --rev HEAD # any git revision

The code under test is sliced out of src/OTGW-firmware/OTGW-Core.ino by anchor
(declaration line up to the matching closing brace), never copied, so a change
to the firmware is picked up on the next run and an old revision can be tested
for the old-vs-fix comparison. Compiler: picked by tests/hostcc.py, MSVC on a
Windows PC without g++ (OTGW_HOST_CXX pins it).
Exit code: 0 PASS, 1 FAIL (mismatch against OT spec v4.2), 2 harness error.
"""
import argparse
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "tests"))
import hostcc  # noqa: E402  (tests/hostcc.py picks the compiler)
GEN = HERE / "generated"
SOURCE = "src/OTGW-firmware/OTGW-Core.ino"

ANCHORS = [
    r"^enum OTSpecCompatMode\b",
    r"^static OTSpecCompatMode gOTSpecCompatMode\b",
    r"^static bool isLegacyPreV42CompatibilityId\(",
    r"^static bool useV4xReservedIdRules\(",
    r"^static bool isMsgIdReservedInActiveProfile\(",
]


def read_source(rev, path=None):
    if path is not None:
        return Path(path).read_text(encoding="utf-8", errors="replace")
    if rev is None:
        return (REPO / SOURCE).read_text(encoding="utf-8", errors="replace")
    return subprocess.run(["git", "-C", str(REPO), "show", f"{rev}:{SOURCE}"],
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", check=True).stdout


def slice_by_anchor(lines, pattern):
    """Return the declaration starting at the line matching `pattern`, up to the
    matching closing brace (or the terminating ';' for a one-line statement)."""
    rx = re.compile(pattern)
    for start, line in enumerate(lines):
        if rx.search(line):
            break
    else:
        raise SystemExit(f"anchor not found: {pattern}")
    depth, seen_brace, out = 0, False, []
    for line in lines[start:]:
        out.append(line)
        depth += line.count("{") - line.count("}")
        seen_brace = seen_brace or "{" in line
        if seen_brace and depth == 0:
            return "\n".join(out)
        if not seen_brace and line.rstrip().endswith(";"):
            return "\n".join(out)
    raise SystemExit(f"unterminated declaration for: {pattern}")


def find_vcvars():
    bat = hostcc.vcvars()
    if not bat:
        raise SystemExit("no MSVC with the C++ tools found: Visual Studio Build Tools required")
    return bat


def host_cxx_build(sources, exe, includes=(), defines=(), workdir=None, std="c++17"):
    """TASK-3020: build a C++17 host test with the compiler tests/hostcc.py picks (TASK-3646): MSVC cl on a Windows PC
    without g++, g++/clang++ elsewhere (the NAS runs the suite in python:3.12-alpine + g++). Returns (ok, output). `defines` are NAME or NAME=VALUE strings."""
    exe = Path(exe)
    sources = [str(s) for s in sources]
    choice = hostcc.choose()
    if choice is None:
        raise SystemExit("no C++ compiler: MSVC (Windows) or g++/clang++ required")
    cc, detail = choice
    if cc == "cl":
        workdir = Path(workdir or exe.parent)
        # TASK-3821: a folder of its own for every build. With one name in a shared folder, two tests that ran at the same time
        # compiled each other's source.
        with tempfile.TemporaryDirectory(prefix="_build_", dir=workdir, ignore_cleanup_errors=True) as own:
            fwd = own.replace("\\", "/")
            bat = Path(own) / "_compile_host.bat"
            bat.write_text("@echo off\r\n"
                           f'call "{detail}" >nul 2>nul\r\n'
                           f"cl /nologo /EHsc /W3 /std:{std} /utf-8 /D_CRT_SECURE_NO_WARNINGS "
                           + "".join(f"/D{d} " for d in defines)
                           + f'/Fo:"{fwd}/" /Fe:"{exe}" ' + " ".join(f'"{s}"' for s in sources) + " "
                           + " ".join(f'/I"{i}"' for i in includes) + "\r\n", encoding="ascii", newline="")
            c = subprocess.run(["cmd.exe", "/c", str(bat)], capture_output=True, text=True, errors="replace")
        return c.returncode == 0 and exe.exists(), c.stdout + c.stderr
    c = subprocess.run([cc, f"-std={std}", "-o", str(exe), *sources, *(f"-I{i}" for i in includes),
                        *(f"-D{d}" for d in defines)], capture_output=True, text=True, errors="replace")
    return c.returncode == 0 and exe.exists(), c.stdout + c.stderr


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--rev", help="git revision to slice from (default: working tree)")
    ap.add_argument("--file", help="slice from this OTGW-Core.ino instead (e.g. the 1.x worktree)")
    args = ap.parse_args()

    lines = read_source(args.rev, args.file).splitlines()
    parts = [slice_by_anchor(lines, a) for a in ANCHORS]
    GEN.mkdir(exist_ok=True)
    origin = args.file or (f"git {args.rev}" if args.rev else "working tree")
    (GEN / "ot_reserved_range.inc").write_text(
        f"// GENERATED from {SOURCE} ({origin}) by test_ot_reserved_range.py. Do not edit.\n"
        + "\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"== sliced {len(parts)} declarations from {SOURCE} ({origin})")

    exe = GEN / "test_ot_reserved_range.exe"
    if exe.exists():
        exe.unlink()
    ok, out = host_cxx_build([HERE / "test_ot_reserved_range.cpp"], exe, includes=[HERE], workdir=GEN)
    if not ok:
        print(out[-5000:])
        print("COMPILATION FAILED")
        return 2
    r = subprocess.run([str(exe)], capture_output=True, text=True)
    print(r.stdout, end="")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
