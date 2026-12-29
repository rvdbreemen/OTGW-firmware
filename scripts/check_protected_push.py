#!/usr/bin/env python3
"""Pre-push check for two hard stops (TASK-3670): a push to a release branch, and a force-push or delete of a release line.

Robert's explicit yes is needed for each of them (CLAUDE.md, AGENT-CORE block, "Roles"). This check refuses:
  release every push to refs/heads/release/* (release/1.x, release/2.x, any release/*): a new commit, a reset or a delete
  force   a push that is not a fast-forward, or a delete, on dev, otgw-1.x.x or release/*

After his yes, for that one push:   OTGW_HARDSTOP_OK="<his words, quoted>" git push ...
The words are printed and go nowhere else; the task notes or the release record hold the quote with its message id.
It is a guard against a slip, not a lock: --no-verify or a machine without the hooks path passes it. The branch protection on GitHub
(no force-push, no delete) is the second line.

Usage: check_protected_push.py --pre-push [--root DIR]     (ref lines on stdin, from the hook)
Exit 0 = nothing found or allowed, 1 = refused.
"""
import argparse
import os
import subprocess
import sys

ZERO = "0" * 40


def is_line(ref):
    return ref in ("refs/heads/dev", "refs/heads/otgw-1.x.x") or ref.startswith("refs/heads/release/")


def is_ancestor(root, old, new):
    """True, False, or None when the old remote tip is not in this repository."""
    def git(*a):
        return subprocess.run(["git", "-C", root, *a], capture_output=True, stdin=subprocess.DEVNULL).returncode
    if git("cat-file", "-e", old + "^{commit}") != 0:
        return None
    return git("merge-base", "--is-ancestor", old, new) == 0


def problems(root, lines):
    out = []
    for line in lines:
        parts = line.split()
        if len(parts) < 4:
            continue
        local, ref, remote = parts[1], parts[2], parts[3]
        if ref.startswith("refs/heads/release/"):
            out.append(f"a push to {ref[len('refs/heads/'):]} (a release branch)")
        if not is_line(ref) or remote == ZERO:
            continue
        name = ref[len("refs/heads/"):]
        if local == ZERO:
            out.append(f"a delete of {name}")
            continue
        ff = is_ancestor(root, remote, local)
        if ff is None:
            out.append(f"a push to {name} whose remote tip {remote[:9]} is not in this repository (git fetch first)")
        elif not ff:
            out.append(f"a force-push to {name} ({remote[:9]} is not in {local[:9]})")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pre-push", action="store_true", required=True)
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    found = problems(a.root, sys.stdin.read().splitlines())
    if not found:
        return 0
    words = os.environ.get("OTGW_HARDSTOP_OK", "").strip()
    if words:
        print(f"[hard-stop] allowed: {'; '.join(found)}. Robert's words: \"{words}\"", file=sys.stderr)
        return 0
    print(f"[hard-stop] push refused: {'; '.join(found)}.\n[hard-stop] This needs Robert's explicit yes for this one action. After it: "
          "OTGW_HARDSTOP_OK=\"<his words>\" git push ...", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
