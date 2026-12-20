#!/usr/bin/env python3
"""Re-apply commits onto the current HEAD, staging ONLY the paths each original commit touched (TASK-3493).

Why: a restack that finishes with `git add -u` or `git add -A` stages whatever else is dirty in the tree, among
them the private register submodule docs/sat/decisions (a dirty gitlink moved the pointer backwards once, retro
2026-12-17). This tool names the paths, checks the staged set against them and refuses to commit when they differ.

    python scripts/restack.py pick <commit> [<commit> ...]   # cherry-pick --no-commit, then finish, in order
    python scripts/restack.py finish <commit>                # after you resolved a conflict by hand
    python scripts/restack.py pick --dry-run <commit>        # stage and check, do not commit

finish: `git add -A -- <the paths of <commit>>` (never -u, -A without paths or `.`), then the staged set must equal
those paths: any other staged path, a gitlink included, is reported and nothing is committed (exit 4). The commit
reuses the original message and author (`git commit -C <commit>`); hooks run as usual.

Exit codes: 0 done, 2 usage or git error, 3 conflict (resolve, then `finish <commit>`), 4 staged set differs from
the original paths, 5 nothing to commit (the change is already in HEAD).
"""
import argparse
import subprocess
import sys


def git(*args, check=True):
    r = subprocess.run(["git", *args], capture_output=True, text=True, errors="replace")
    if check and r.returncode:
        print(f"git {' '.join(args)} failed: {(r.stderr or r.stdout).strip()}", file=sys.stderr)
        sys.exit(2)
    return r


def paths(*args):
    out = git(*args).stdout
    return sorted(p for p in out.split("\0") if p)


def orig_files(commit):
    """Paths the original commit touched (a merge commit is refused: restack its parents instead)."""
    if len(git("rev-list", "--parents", "-n", "1", commit).stdout.split()) > 2:
        print(f"{commit} is a merge commit", file=sys.stderr)
        sys.exit(2)
    return paths("diff-tree", "--no-commit-id", "-r", "--root", "--name-only", "-z", commit)


def finish(commit, dry_run):
    want = orig_files(commit)
    if not want:
        print(f"{commit} touches no paths", file=sys.stderr)
        return 5
    git("add", "-A", "--", *want)
    got = paths("diff", "--cached", "--name-only", "-z")
    extra = [p for p in got if p not in want]
    if extra:
        print(f"REFUSED {commit}: staged paths that the original commit did not touch: {extra}", file=sys.stderr)
        return 4
    if not got:
        print(f"nothing to commit for {commit}: the change is already in HEAD", file=sys.stderr)
        return 5
    print(f"{commit}: staged {len(got)} of {len(want)} original paths" + (" (dry run, not committed)" if dry_run else ""))
    if not dry_run:
        git("commit", "-q", "-C", commit)
        print(f"committed {git('rev-parse', '--short', 'HEAD').stdout.strip()}")
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("action", choices=("pick", "finish"))
    ap.add_argument("commits", nargs="+")
    ap.add_argument("--dry-run", action="store_true", help="stage and check, do not commit")
    a = ap.parse_args()
    if a.action == "finish" and len(a.commits) != 1:
        ap.error("finish takes exactly one commit")
    for c in a.commits:
        if a.action == "pick":
            r = git("cherry-pick", "--no-commit", c, check=False)
            if r.returncode:
                conflicts = git("diff", "--name-only", "--diff-filter=U").stdout.split()
                print(f"CONFLICT picking {c}: {conflicts or (r.stderr or r.stdout).strip()}\n"
                      f"resolve, then: python scripts/restack.py finish {c}", file=sys.stderr)
                return 3
        rc = finish(c, a.dry_run)
        if rc or a.dry_run:
            return rc
    return 0


if __name__ == "__main__":
    sys.exit(main())
