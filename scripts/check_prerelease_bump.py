#!/usr/bin/env python3
"""Refuse a push in which a firmware commit has no _VERSION_PRERELEASE bump of its own (TASK-3306).

The pre-commit hook checks the bump per commit, but a rebase or a restack runs no commit hooks, so a
commit can lose its bump on the way to origin/dev without anyone noticing (retro 2026-12-07 finding 1:
five src commits reached dev without a bump). This check runs at push time on every commit the push
adds.

A commit needs a bump when it adds, copies, modifies or renames (git --diff-filter=ACMR, the same filter
as .githooks/pre-commit) a path under src/OTGW-firmware/ or src/libraries/ other than
src/OTGW-firmware/version.h and src/OTGW-firmware/data/version.hash. A submodule pointer change under
src/libraries/ counts, as in pre-commit. The commit has its own bump when its diff of version.h adds a
`#define _VERSION_PRERELEASE` line. Merge commits are skipped.

Which commits: those reachable from the pushed tip and not from the remote's old tip or from <ref>
(default origin/dev), so commits that are already on dev never block a later push.

Which refs: branches only. Deletes, tags, `main` and `release/*` are skipped (the stable release flow
comments the prerelease define out on release/2.x on purpose, .claude/skills/release-2x/SKILL.md).

Usage: check_prerelease_bump.py --pre-push [--ref origin/dev] [--root DIR]   (ref lines on stdin)
       check_prerelease_bump.py --range A..B [--root DIR]                    (for tests and audits)
Exit 0 = fine, 1 = at least one commit lacks its bump (the list is printed).
"""
import argparse
import re
import subprocess
import sys

ZERO = "0" * 40
EXEMPT = {"src/OTGW-firmware/version.h", "src/OTGW-firmware/data/version.hash"}
BUMP_RE = re.compile(r"^\+#define _VERSION_PRERELEASE ", re.M)


def _git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _exists(root, sha):
    return _git(root, "cat-file", "-e", sha + "^{commit}").returncode == 0


def triggering_paths(root, sha):
    r = _git(root, "diff-tree", "--root", "--no-commit-id", "-r", "--name-only", "--diff-filter=ACMR", sha)
    return [p for p in r.stdout.splitlines()
            if (p.startswith("src/OTGW-firmware/") or p.startswith("src/libraries/")) and p not in EXEMPT]


def has_bump(root, sha):
    r = _git(root, "show", "--format=", sha, "--", "src/OTGW-firmware/version.h")
    return bool(BUMP_RE.search(r.stdout))


def missing_bumps(root, commits):
    bad = []
    for sha in commits:
        paths = triggering_paths(root, sha)
        if paths and not has_bump(root, sha):
            bad.append((sha, paths))
    return bad


def rev_list(root, tip, exclude):
    r = _git(root, "rev-list", "--no-merges", "--reverse", tip, "--not", *exclude)
    return r.stdout.split() if r.returncode == 0 else []


def checked_ref(remote_ref):
    if not remote_ref.startswith("refs/heads/"):
        return False   # tags and other refs
    name = remote_ref[len("refs/heads/"):]
    return name != "main" and not name.startswith("release/")


def report(root, bad):
    print("[bump] push refused: these firmware commits have no _VERSION_PRERELEASE bump of their own:",
          file=sys.stderr)
    for sha, paths in bad:
        subj = _git(root, "log", "-1", "--format=%h %s", sha).stdout.strip()
        more = f" (+{len(paths) - 3} more)" if len(paths) > 3 else ""
        print(f"[bump]   {subj[:110]}", file=sys.stderr)
        print(f"[bump]     {', '.join(paths[:3])}{more}", file=sys.stderr)
    print("[bump] Every commit that changes src/OTGW-firmware or src/libraries carries its own bump "
          "(bin/bump-prerelease.sh, docs/guides/versioning-policy.md). A rebase can drop a bump: "
          "rebuild the lane so each commit has one, then push again.", file=sys.stderr)


def pre_push(root, ref):
    have_ref = _exists(root, ref)
    if not have_ref:
        print(f"[bump] warning: {ref} is not fetched; only the remote's old tip limits the range", file=sys.stderr)
    bad, seen = [], set()
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[1] == ZERO or not checked_ref(parts[2]):
            continue
        local, remote_sha = parts[1], parts[3]
        exclude = [ref] if have_ref else []
        if remote_sha != ZERO and _exists(root, remote_sha):
            exclude.append(remote_sha)
        if not exclude:
            print(f"[bump] warning: no base for {parts[2]}; the bump check is skipped for it", file=sys.stderr)
            continue
        commits = [c for c in rev_list(root, local, exclude) if c not in seen]
        seen.update(commits)
        bad += missing_bumps(root, commits)
    if bad:
        report(root, bad)
        return 1
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--ref", default="origin/dev")
    ap.add_argument("--pre-push", action="store_true")
    ap.add_argument("--range")
    a = ap.parse_args()
    if a.pre_push:
        return pre_push(a.root, a.ref)
    if a.range:
        base, tip = a.range.split("..", 1)
        bad = missing_bumps(a.root, rev_list(a.root, tip, [base]))
        if bad:
            report(a.root, bad)
            return 1
        return 0
    ap.error("give --pre-push or --range")


if __name__ == "__main__":
    sys.exit(main())
