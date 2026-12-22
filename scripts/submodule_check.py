#!/usr/bin/env python3
"""TASK-1725: name a missing git submodule and the command that fixes it.

A fresh `git worktree add` (before .githooks/post-checkout existed, or with hooks off) leaves the
submodule directories empty; the firmware build and the C++ host harnesses then fail on a missing
OpenTherm.h instead of saying what is wrong. build.py and scripts/run_tests.py call check() first.

Each submodule is recognised by one file it must contain, so an empty directory counts as missing.
Standard library only.
"""

import os
import subprocess
import sys
from pathlib import Path

# name: (path, a file that exists once the submodule is checked out)
SUBMODULES = {
    "OpenTherm": ("src/libraries/OpenTherm", "src/OpenTherm.h"),
    "SimpleTelnet": ("src/libraries/SimpleTelnet", "library.properties"),
    # Read-only reference material (thermo-nova, the PIC source): tests that need it skip without it,
    # and CI has no access to it (.github/workflows/build.yml), so it is never required.
    "other-projects": ("other-projects", "CLAUDE.md"),
}
BUILD = {k: SUBMODULES[k] for k in ("OpenTherm", "SimpleTelnet")}


def missing(root, wanted):
    """The names in `wanted` whose marker file is absent under `root`."""
    root = Path(root)
    return [name for name, (path, marker) in wanted.items() if not (root / path / marker).is_file()]


def message(names):
    paths = [SUBMODULES[n][0] for n in names]
    lines = ["Missing git submodule(s): " + ", ".join(f"{n} ({p})" for n, p in zip(names, paths)) + "."]
    lines.append("The directory is empty, for example in a worktree made before TASK-1725. Fix:")
    lines.append("  git submodule update --init -- " + " ".join(paths))
    return "\n".join(lines)


def check(root, required=BUILD, optional=None):
    """Exit 2 with a clear message when a required submodule is missing; print a note for an
    optional one. Returns the list of missing optional names."""
    gone = missing(root, required)
    if gone:
        print(message(gone), file=sys.stderr)
        sys.exit(2)
    soft = missing(root, optional) if optional else []
    if soft:
        print("note: " + message(soft).replace("\n", "\n      ") + "\n      Tests that need it are skipped.",
              file=sys.stderr)
    return soft


# TASK-3639: the build also refuses when a compiled-in submodule is checked out at another commit than the gitlink in
# HEAD, or has modified tracked files: the image would carry a library the commit does not record (2026-12-21: OpenTherm
# checked out at 51aa68e while HEAD recorded e150abf). Read-only: it never checks anything out.
DRIFT_ENV = "OTGW_SUBMODULE_DRIFT_OK"


def _git(cwd, *args):
    try:
        r = subprocess.run(["git", "-C", str(cwd), *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _same(a, b):
    return os.path.normcase(str(Path(a).resolve())) == os.path.normcase(str(Path(b).resolve()))


def _emit(line, echo):
    if echo:
        print(line)
    return line


def check_drift(root, wanted=BUILD, echo=True):
    """One line on pass, skip or refusal. Exit 2 on drift unless OTGW_SUBMODULE_DRIFT_OK holds a reason.
    A submodule that is not checked out at all is left to check() (TASK-1725 message).
    Returns the pass, skip or WARNING line; with echo=False it is not printed, so build.py can print it once
    its log is open (the log starts after the build lock). A refusal is always printed, to stderr."""
    root = Path(root)
    top = _git(root, "rev-parse", "--show-toplevel")
    if top is None or not _same(top, root):
        return _emit("submodules: drift check skipped (not a git checkout or git not found)", echo)
    head = _git(root, "rev-parse", "--short", "HEAD") or "?"
    ok, drift, paths, edited = [], [], [], []
    for name, (path, marker) in wanted.items():
        sub = root / path
        tree = _git(root, "ls-tree", "HEAD", path)            # "160000 commit <sha>\t<path>"
        if not tree or not (sub / marker).is_file():
            continue                                         # no gitlink, or not checked out: check()'s business
        want = tree.split()[2]
        stop = _git(sub, "rev-parse", "--show-toplevel")
        if stop is None or not _same(stop, sub):
            continue                                         # empty dir inside the superproject: not initialised
        have = _git(sub, "rev-parse", "HEAD") or "?"
        dirty = _git(sub, "status", "--porcelain", "--untracked-files=no")
        if have != want:
            drift.append(f"{path} is checked out at {have[:7]} but HEAD {head} records {want[:7]}")
            paths.append(path)
        elif dirty:
            drift.append(f"{path} at {have[:7]} has modified tracked files")
            edited.append(path)
        else:
            ok.append(f"{name} {have[:7]}")
    if not drift:
        return _emit("submodules: " + (", ".join(ok) if ok else "none checked") + " match HEAD " + head, echo)
    reason = os.environ.get(DRIFT_ENV)
    if reason is not None and reason.strip():
        return _emit(f"WARNING: submodule drift allowed ({DRIFT_ENV}={reason.strip()}): " + "; ".join(drift), echo)
    fixes = []
    if paths:
        fixes.append("git submodule update -- " + " ".join(paths))
    for path in edited:   # a submodule update keeps local edits: name them instead
        fixes.append(f"git -C {path} status, then restore or commit the edits")
    empty = f" ({DRIFT_ENV} is set but empty)" if reason is not None else ""
    print("REFUSED: " + "; ".join(drift) + f". Fix: {'; '.join(fixes)}. A deliberate local library "
          f"commit: commit the gitlink, or set {DRIFT_ENV}=<reason>{empty}", file=sys.stderr)
    sys.exit(2)
