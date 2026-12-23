#!/usr/bin/env python3
"""One command for the numbers a push slot needs (TASK-3603, otgw-docs).

Does what the coordinator did by hand before a push GO: fetch, left-right count against origin/dev, diff stat,
the added-line counts (dash, unit id, IPv4, local path), gitlinks, src or tests files in a docs commit, and whether
every changed path is a task file (backlog/tasks, completed or archive/tasks). It IMPORTS the rules of scripts/check_push_gate.py and carries no
pattern of its own, so the pre-push hook and this report cannot disagree.

Output: first line `push_check: OK|REFUSE|REBASE|NOTHING|ERROR ...`, then the numbers. Exit 0 only for OK.
It supports the coordinator; it never replaces the judgement (is the work in scope, is the slot free).

    python scripts/push_check.py                       # HEAD against origin/dev, after a fetch
    python scripts/push_check.py --no-fetch --base origin/dev --tip HEAD
    python scripts/push_check.py --taskfile-only       # also refuse when a path is outside backlog/tasks
"""
import argparse
import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("check_push_gate", HERE / "check_push_gate.py")
gate = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(gate)

RULES = ("gitlink", "dash", "unitid", "ipv4", "path", "codeindocs")


def git(root, *args):
    return gate._git(root, *args)


TASK_DIRS = ("backlog/tasks/", "backlog/completed/", "backlog/archive/tasks/")   # TASK-3739


def numbers(root, base, tip):
    lr = git(root, "rev-list", "--left-right", "--count", f"{base}...{tip}")
    if lr.returncode != 0:
        return None
    behind, ahead = (int(x) for x in lr.stdout.split())
    names = [p for p in git(root, "diff", "--name-only", base, tip).stdout.splitlines() if p.strip()]
    stat = git(root, "diff", "--shortstat", base, tip).stdout.strip() or "no changes"
    nonbacklog = [p for p in names if not p.startswith(TASK_DIRS)]
    raw = git(root, "diff", "--raw", base, tip).stdout.splitlines()
    gitlinks = sum(1 for ln in raw if len(ln.split()) > 1 and ln.split()[1] == "160000")
    return dict(behind=behind, ahead=ahead, files=len(names), nonbacklog=len(nonbacklog), stat=stat,
                gitlinks=gitlinks, nonbacklog_paths=nonbacklog)


def findings(root, base, tip):
    """Per-rule counts from the gate's own check_commit, plus the commits that carry them."""
    counts = {r: 0 for r in RULES}
    commits = gate.rev_list(root, tip, [base])
    found = gate.run(root, commits)
    for _sha, items in found:
        for rule, *_ in items:
            counts[rule] = counts.get(rule, 0) + 1
    return counts, len(commits), found


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--base", default="origin/dev")
    ap.add_argument("--tip", default="HEAD")
    ap.add_argument("--no-fetch", action="store_true", help="skip `git fetch origin` (tests, offline)")
    ap.add_argument("--taskfile-only", action="store_true", help="refuse when a changed path is outside backlog/tasks")
    a = ap.parse_args(argv)
    root = a.root
    if not a.no_fetch:
        f = git(root, "fetch", "-q", "origin")
        if f.returncode != 0:
            print(f"push_check: ERROR git fetch origin failed ({f.stderr.strip()[:80]})")
            return 1
    n = numbers(root, a.base, a.tip)
    if n is None:
        print(f"push_check: ERROR cannot compare {a.base}...{a.tip} (is the base fetched?)")
        return 1
    counts, ncommits, found = findings(root, a.base, a.tip)
    reasons = [f"{r} {c}" for r, c in counts.items() if c]
    if n["behind"]:
        verdict, why = "REBASE", f"behind {n['behind']}: fetch and rebase first, then run again"
    elif n["ahead"] == 0:
        verdict, why = "NOTHING", "0 commits ahead of " + a.base
    elif reasons:
        verdict, why = "REFUSE", ", ".join(reasons)
    elif a.taskfile_only and n["nonbacklog"]:
        verdict, why = "REFUSE", f"--taskfile-only and {n['nonbacklog']} path(s) outside backlog/tasks"
    else:
        verdict, why = "OK", "no findings"
    print(f"push_check: {verdict} ({why})")
    print(f"  behind {n['behind']}  ahead {n['ahead']}  (of {a.base})")
    print(f"  files {n['files']}  nonbacklog {n['nonbacklog']}  taskfile-only {'yes' if n['files'] and not n['nonbacklog'] else 'no'}")
    print(f"  diff {n['stat']}")
    print("  gitlink lines in diff " + str(n["gitlinks"]) + " (the gate allows only the register or the library pointer)  | gate counts: " + "  ".join(f"{r} {counts[r]}" for r in RULES)
          + f"  ({ncommits} commits checked)")
    for sha, items in found[:5]:
        subj = git(root, "log", "-1", "--format=%h %s", sha).stdout.strip()[:90]
        print(f"  finding in {subj}")
        for rule, path, lineno, text in items[:3]:
            print(f"    {rule} {path}:{lineno} {text[:80]}")
    if n["nonbacklog"] and n["nonbacklog"] <= 8:
        print("  outside backlog/tasks: " + ", ".join(n["nonbacklog_paths"]))
    return 0 if verdict == "OK" else 1


if __name__ == "__main__":
    sys.exit(main())
