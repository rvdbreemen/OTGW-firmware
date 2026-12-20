#!/usr/bin/env python3
"""Run the test/host/test_*.py C++ harnesses one at a time and print a result table (TASK-3614).

Why: scripts/run_tests.py skips the host C++ tests that need g++ on a machine without one, so a harness can rot
unseen (five did, found 2026-12-20). Run this in the test slot before each beta, on a machine with g++ or
clang++: on Windows it runs each harness inside WSL (wsl.exe), elsewhere directly with python3.

    python scripts/host_cpp_sweep.py                  # every test/host/test_*.py, one at a time
    python scripts/host_cpp_sweep.py boiler dhw       # only files whose name contains one of the words
    python scripts/host_cpp_sweep.py --timeout 900

Result per file: PASS (exit 0), FAIL (anything else, with the first error or RESULT line), NEEDS-VS (the harness
builds with MSVC only; run it natively on Windows: python test/host/<file>.py). Exit code: 0 when no file FAILs,
1 otherwise, 2 when nothing could be run. One file at a time on purpose: the harnesses build with g++ and a mutant
loop each, so a parallel run would hog the machine.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOST = ROOT / "test" / "host"
NEEDS_VS_RX = re.compile(r"vswhere\.exe not found|Visual Studio Build Tools required", re.I)
ERROR_RX = re.compile(r"error:|^RESULT|COMPILATION FAILED|Traceback|FAIL", re.M)


def wsl_path(p):
    """/mnt/<drive>/... form of a Windows path."""
    s = str(p).replace("\\", "/")
    m = re.match(r"^([A-Za-z]):/(.*)$", s)
    return f"/mnt/{m.group(1).lower()}/{m.group(2)}" if m else s


def command_for(name):
    if os.name == "nt":
        if not shutil.which("wsl.exe"):
            return None
        return ["wsl.exe", "-e", "bash", "-c", f"cd '{wsl_path(HOST)}' && python3 {name}"]
    return [sys.executable, name]


def classify(rc, out):
    """(status, one-line detail)."""
    if rc == 0:
        return "PASS", ""
    if NEEDS_VS_RX.search(out):
        return "NEEDS-VS", "builds with MSVC only; run natively on Windows"
    lines = [l.strip() for l in out.splitlines() if ERROR_RX.search(l)]
    pick = next((l for l in lines if "error:" in l), lines[-1] if lines else f"exit code {rc}")
    return "FAIL", pick[-150:]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("words", nargs="*", help="only files whose name contains one of these")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per file (default 600)")
    ap.add_argument("--dir", default=None, help=argparse.SUPPRESS)
    a = ap.parse_args()
    global HOST
    if a.dir:
        HOST = Path(a.dir).resolve()
    files = sorted(HOST.glob("test_*.py"))
    if a.words:
        files = [f for f in files if any(w in f.name for w in a.words)]
    if not files:
        print("no host harness selected", file=sys.stderr)
        return 2
    rows = []
    for f in files:
        cmd = command_for(f.name)
        if cmd is None:
            print("wsl.exe not found: install WSL with g++ or run this on Linux", file=sys.stderr)
            return 2
        t0 = time.time()
        try:
            r = subprocess.run(cmd, cwd=HOST, capture_output=True, text=True, errors="replace", timeout=a.timeout)
            status, detail = classify(r.returncode, (r.stdout or "") + (r.stderr or ""))
        except subprocess.TimeoutExpired:
            status, detail = "FAIL", f"timeout after {a.timeout} s"
        rows.append((f.name, status, time.time() - t0, detail))
        print(f"{status:9} {rows[-1][2]:6.1f}s  {f.name}" + (f"   {detail}" if detail else ""), flush=True)
    n = {s: sum(1 for r in rows if r[1] == s) for s in ("PASS", "FAIL", "NEEDS-VS")}
    print(f"\nhost C++ sweep: {len(rows)} files, PASS {n['PASS']}, FAIL {n['FAIL']}, NEEDS-VS {n['NEEDS-VS']}")
    return 1 if n["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main())
