#!/usr/bin/env python3
"""Which worktrees still hold work, and which ones have landed (TASK-3684). Reads only: it removes nothing.

  python scripts/worktree_report.py [--ref origin/dev] [--json] [--landed]

Per worktree one verdict:
  main        the main worktree, never removed
  landed      clean, and every commit is on <ref> (the same commit, or the same patch after a rebase: git cherry)
  open work   uncommitted changes, or commits whose patch is not on <ref>
  unclear     git could not tell (a broken worktree, a missing folder), or it is locked
Untracked files count as uncommitted work. Submodule folders are ignored. A new
lane without a commit of its own also shows as landed: check that nobody just made it. A squash or a hand-edited cherry-pick shows as open work: look before you
remove. The owner or the coordinator removes with: git worktree remove <path>  (never --force), then git branch -d <branch>.
"""
import argparse
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def git(cwd, *a):
    try:
        p = subprocess.run(["git", "-C", str(cwd), *a], capture_output=True, text=True, encoding="utf-8", errors="replace",
                           stdin=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout if p.returncode == 0 else None


def worktrees(root):
    out = []
    for block in (git(root, "worktree", "list", "--porcelain") or "").strip().split("\n\n"):
        d = {}
        for line in block.splitlines():
            k, _, v = line.partition(" ")
            d[k] = v or True
        if "worktree" in d:
            out.append(d)
    return out


def look(wt, first, root, ref):
    path = wt["worktree"]
    row = {"path": path, "branch": str(wt.get("branch", "(detached)")).replace("refs/heads/", ""), "last": "", "dirty": 0, "ahead": 0, "verdict": "unclear", "why": ""}
    if first:
        row.update(verdict="main")
        return row
    if "locked" in wt or "prunable" in wt or not Path(path).is_dir():
        row["why"] = "locked" if "locked" in wt else "folder is gone (git worktree prune)"
        return row
    row["last"] = (git(root, "log", "-1", "--format=%cs", wt.get("HEAD", "HEAD")) or "").strip()
    status = git(path, "status", "--porcelain", "--ignore-submodules=all")
    cherry = git(root, "cherry", ref, wt.get("HEAD", ""))
    if status is None or cherry is None:
        row["why"] = "git status or git cherry failed"
        return row
    row["dirty"] = len(status.splitlines())
    row["ahead"] = sum(1 for ln in cherry.splitlines() if ln.startswith("+"))
    row["verdict"] = "open work" if row["dirty"] or row["ahead"] else "landed"
    return row


def main(argv=None, root=ROOT):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", default="origin/dev")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--landed", action="store_true", help="only the worktrees that may go")
    a = ap.parse_args(argv)
    if git(root, "rev-parse", "--verify", "--quiet", a.ref + "^{commit}") is None:
        print(f"{a.ref} is not here: git fetch origin first", file=sys.stderr)
        return 2
    rows = [look(w, n == 0, root, a.ref) for n, w in enumerate(worktrees(root))]
    total = Counter(r["verdict"] for r in rows)
    if a.landed:
        rows = [r for r in rows if r["verdict"] == "landed"]
    if a.json:
        print(json.dumps(rows, indent=1))
        return 0
    for r in sorted(rows, key=lambda r: (r["verdict"], r["last"])):
        print(f"{r['verdict']:<10} {r['last'] or '-':<10} dirty {r['dirty']:<4} ahead {r['ahead']:<4} {r['branch']:<44} {r['path']}" + (f"  ({r['why']})" if r["why"] else ""))
    print("total: " + ", ".join(f"{k} {v}" for k, v in sorted(total.items())))
    return 0


if __name__ == "__main__":
    sys.exit(main())
