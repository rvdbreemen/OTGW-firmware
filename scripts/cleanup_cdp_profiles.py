#!/usr/bin/env python3
"""Remove leftover headless-Chrome profile dirs (%TEMP%/otgw-cdp-*) from the web UI tests and the CDP page harnesses
(TASK-1492, TASK-3351).

The check is per directory: a dir is skipped when any running process still names it on its command line (Chrome carries
--user-data-dir=<dir>, and so do its child processes), so the headless Chrome of another session keeps its profile and no
global "no chrome.exe is running" guard is needed. Every other dir older than --min-age-minutes (default 1440, 24 h) is
removed. When the process list cannot be read nothing is removed and the exit code is 2.

Agents never delete these dirs by hand: run this script, with --dry-run first when in doubt.

Run: python scripts/cleanup_cdp_profiles.py [--dry-run] [--min-age-minutes N]
"""
import argparse
import glob
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

PREFIX = "otgw-cdp-"
DEFAULT_MIN_AGE_MINUTES = 1440.0


class ProcessListError(RuntimeError):
    pass


def process_command_lines():
    """Command lines of the running processes that mention PREFIX. The filter runs inside the process listing, so the
    command lines of other processes are never read out here."""
    if sys.platform == "win32":
        ps = ("[Console]::OutputEncoding = [Text.Encoding]::UTF8; "
              "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*" + PREFIX + "*' } "
              "| ForEach-Object { $_.CommandLine }")
        cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps]
    else:
        cmd = ["ps", "-eo", "args="]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60)
    except (OSError, subprocess.SubprocessError) as e:
        raise ProcessListError(f"{type(e).__name__}: {e}") from e
    if r.returncode != 0:
        raise ProcessListError(f"{cmd[0]} exited {r.returncode}: {r.stderr.strip()[:200]}")
    return [line for line in r.stdout.splitlines() if PREFIX in line.lower()]


def names_in_use(cmdlines, names):
    """The dir names (last path component) that a command line names. Case-insensitive, and independent of the path
    before the name, which a command line may carry in 8.3 short form. A longer name with the same start does not count."""
    blob = "\n".join(cmdlines).lower()
    return {n for n in names if re.search(r"(?<![\w-])" + re.escape(n.lower()) + r"(?![\w-])", blob)}


def run(root, min_age_minutes=DEFAULT_MIN_AGE_MINUTES, dry_run=False, list_cmdlines=process_command_lines,
        now=None, out=None, err=None):
    out = out or sys.stdout
    err = err or out
    cut = (time.time() if now is None else now) - min_age_minutes * 60
    old = sorted(d for d in glob.glob(os.path.join(glob.escape(root), PREFIX + "*"))
                 if os.path.isdir(d) and os.path.getmtime(d) < cut)
    try:
        cmdlines = list_cmdlines() if old else []
    except Exception as e:  # not knowing which dirs are in use means removing none
        print(f"cannot read the process list ({type(e).__name__}: {e}), nothing removed", file=err)
        return 2
    busy = names_in_use(cmdlines, [os.path.basename(d) for d in old])
    todo = 0
    removed = 0
    for d in old:
        if os.path.basename(d) in busy:
            print(f"skip (in use) {d}", file=out)
            continue
        todo += 1
        if dry_run:
            print(f"would remove {d}", file=out)
            continue
        shutil.rmtree(d, ignore_errors=True)
        removed += 0 if os.path.exists(d) else 1
    print(f"found {todo} leftover profile dir(s) older than {min_age_minutes:g} min that no process names, "
          f"{len(busy)} in use (kept), removed {removed}" + (" (dry run)" if dry_run else ""), file=out)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description="Remove leftover otgw-cdp-* headless-Chrome profile dirs that no process uses.")
    ap.add_argument("--dry-run", action="store_true", help="list what would be removed, remove nothing")
    ap.add_argument("--min-age-minutes", type=float, default=DEFAULT_MIN_AGE_MINUTES,
                    help="age floor in minutes (default %(default)g, 24 h)")
    a = ap.parse_args(argv)
    return run(tempfile.gettempdir(), a.min_age_minutes, a.dry_run, out=sys.stdout, err=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
