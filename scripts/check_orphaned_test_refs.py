#!/usr/bin/env python3
"""Warn (later: refuse) when a push removes or renames an identifier in src/ that a test still uses (TASK-3331).

Retro 2026-12-09 finding 1: commit 90b748952 (TASK-3284) removed `SAT_L3` and left three tests red
(tests/test_sat_consumption.py and two tests/webui/*.mjs) for about two days; six repair commits followed in
48 hours. Nothing at push time looked for test files that still name something the push deleted.

What it does, for every non-merge commit the push adds that changes a path under src/:
  1. Take the identifier-like tokens of 6 or more characters ([A-Za-z_][A-Za-z0-9_]{5,}) from the removed
     lines of the src/ diff (git show -U0) that appear in no added line of the same commit: those were
     removed or renamed. Identifier-like means the token has an underscore, a digit, or a capital letter
     after its first character (SAT_L3, sendApiBusyLowHeap, satSetL2, satNoteMqttReconnect).
     KNOWN BLIND SPOT: names that are one lowercase word (for example `process`) are not seen. The filter
     exists because plain English words in test text (`widest`, `divided`: 3 false alarms in the last
     50 src commits, all from commit 6620332fc) made the unfiltered check noisy; the cost is this gap.
  2. Keep a token only when it is gone from src/ at that commit (git grep -w), so an identifier that merely
     moved inside src/ never counts.
  3. Drop the tokens listed in the allow-list file (default scripts/orphaned_test_refs.allow).
  4. Search tests/ and test/host/ at the pushed tip for the remaining tokens (git grep -lw). A test file that
     any commit of the same push touches is not reported: the range already fixes it, or it is a test that
     deliberately names the removed token.
The files that remain are printed with the tokens they still use and the commit that removed each token.

Which commits: those reachable from the pushed tip and not from the remote's old tip or from <ref>
(default origin/dev), so commits that are already on dev never block a later push. Branches only; deletes,
tags, `main` and `release/*` are skipped (the same rules as check_prerelease_bump.py).

Mode: WARN (exit 0) before REFUSE_FROM, REFUSE (exit 1) from that date on. REFUSE_FROM is the EARLIEST
moment, not an automatism: the switch to refuse happens only after the false-alarm overview of the first
week and the coordinator's confirmation (TASK-3331 notes); until then move the date forward instead of
letting it pass. `--mode warn|refuse` overrides it (tests, audits). Bypass in the hook: OTGW_ORPHANREF_HOOK_DISABLE=1.

False positives: a token that is a common word or a name a test intentionally keeps (for example a test
that asserts the old name is gone) goes into scripts/orphaned_test_refs.allow, one token per line, `#`
starts a comment. Say why in the comment line above the entry.

Usage: check_orphaned_test_refs.py --pre-push [--ref origin/dev] [--root DIR]   (ref lines on stdin)
       check_orphaned_test_refs.py --range A..B [--root DIR]                    (for tests and audits)
Exit 0 = nothing found or warn mode, 1 = findings in refuse mode.
"""
import argparse
import datetime
import os
import re
import subprocess
import sys

ZERO = "0" * 40
# Moved from 2026-12-16 to 2026-12-23 by the coordinator review of 2026-12-16: the switch to refuse needs the
# false-alarm overview of the first week and the coordinator's confirmation, and neither existed on 2026-12-16.
REFUSE_FROM = "2026-12-23"   # earliest date the push may be refused; see the module docstring
TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_]{5,}")
TEST_PATHS = ("tests", "test/host")
ALLOW_DEFAULT = "scripts/orphaned_test_refs.allow"


def _git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def _exists(root, sha):
    return _git(root, "cat-file", "-e", sha + "^{commit}").returncode == 0


def load_allow(path):
    allowed = set()
    try:
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                line = line.split("#", 1)[0].strip()
                if line:
                    allowed.add(line)
    except OSError:
        pass
    return allowed


def touches_src(root, sha):
    r = _git(root, "diff-tree", "--root", "--no-commit-id", "-r", "--name-only", sha, "--", "src/")
    return bool(r.stdout.split())


def identifier_like(tok):
    return "_" in tok or any(c.isdigit() for c in tok) or any(c.isupper() for c in tok[1:])


def removed_tokens(root, sha):
    """Tokens in removed src/ lines that no added line of the same commit contains."""
    d = _git(root, "show", "--format=", "-U0", "--no-color", sha, "--", "src/").stdout
    rem, add, in_hunk = set(), set(), False
    for line in d.splitlines():
        if line.startswith("diff --git"):
            in_hunk = False
        elif line.startswith("@@"):
            in_hunk = True
        elif in_hunk and line[:1] == "-":
            rem.update(TOKEN.findall(line[1:]))
        elif in_hunk and line[:1] == "+":
            add.update(TOKEN.findall(line[1:]))
    return {t for t in rem - add if identifier_like(t)}


def gone_from_src(root, sha, token):
    return _git(root, "grep", "-qwF", "-e", token, sha, "--", "src/").returncode != 0


def files_touched(root, commits):
    out = set()
    for sha in commits:
        r = _git(root, "diff-tree", "--root", "--no-commit-id", "-r", "--name-only", sha)
        out.update(r.stdout.splitlines())
    return out


def tests_using(root, tip, token):
    r = _git(root, "grep", "-lwF", "-e", token, tip, "--", *TEST_PATHS)
    return [ln.split(":", 1)[1] for ln in r.stdout.splitlines() if ":" in ln]


def find_orphans(root, commits, allow):
    """-> {test file: {token: removing commit}} for the commits of one push."""
    if not commits:
        return {}
    tip = commits[-1]
    touched = files_touched(root, commits)
    found = {}
    seen = {}
    for sha in commits:
        if not touches_src(root, sha):
            continue
        for tok in sorted(removed_tokens(root, sha)):
            if tok in allow or tok in seen or not gone_from_src(root, tip, tok):
                continue
            seen[tok] = sha
            for f in tests_using(root, tip, tok):
                if f not in touched:
                    found.setdefault(f, {})[tok] = sha
    return found


def rev_list(root, tip, exclude):
    r = _git(root, "rev-list", "--no-merges", "--reverse", tip, "--not", *exclude)
    return r.stdout.split() if r.returncode == 0 else []


def checked_ref(remote_ref):
    if not remote_ref.startswith("refs/heads/"):
        return False
    name = remote_ref[len("refs/heads/"):]
    return name != "main" and not name.startswith("release/")


def report(root, found, refuse):
    word = "push refused" if refuse else "warning (warn-only, refuse not before %s)" % REFUSE_FROM
    print("[orphan-ref] %s: tests still use identifiers this push removed or renamed in src/:" % word,
          file=sys.stderr)
    for f in sorted(found):
        for tok, sha in sorted(found[f].items()):
            subj = _git(root, "log", "-1", "--format=%h", sha).stdout.strip()
            print("[orphan-ref]   %s  uses %s  (removed in %s)" % (f, tok, subj), file=sys.stderr)
    print("[orphan-ref] Fix the test in the same push, or add the token to %s with a reason "
          "(a test that asserts the old name is gone, a common word)." % ALLOW_DEFAULT, file=sys.stderr)


def run(root, commits, allow_file, mode, today):
    allow = load_allow(allow_file)
    found = find_orphans(root, commits, allow)
    if not found:
        return 0
    refuse = (mode == "refuse") or (mode == "auto" and today >= REFUSE_FROM)
    report(root, found, refuse)
    return 1 if refuse else 0


def pre_push(root, ref, allow_file, mode, today):
    have_ref = _exists(root, ref)
    if not have_ref:
        print("[orphan-ref] warning: %s is not fetched; only the remote's old tip limits the range" % ref,
              file=sys.stderr)
    rc, seen = 0, set()
    for line in sys.stdin.read().splitlines():
        parts = line.split()
        if len(parts) < 4 or parts[1] == ZERO or not checked_ref(parts[2]):
            continue
        local, remote_sha = parts[1], parts[3]
        exclude = [ref] if have_ref else []
        if remote_sha != ZERO and _exists(root, remote_sha):
            exclude.append(remote_sha)
        if not exclude:
            print("[orphan-ref] warning: no base for %s; skipped" % parts[2], file=sys.stderr)
            continue
        commits = [c for c in rev_list(root, local, exclude) if c not in seen]
        seen.update(commits)
        rc |= run(root, commits, allow_file, mode, today)
    return rc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--ref", default="origin/dev")
    ap.add_argument("--pre-push", action="store_true")
    ap.add_argument("--range")
    ap.add_argument("--allow", help="allow-list file (default %s under --root)" % ALLOW_DEFAULT)
    ap.add_argument("--mode", choices=("auto", "warn", "refuse"), default="auto")
    ap.add_argument("--today", default=datetime.date.today().isoformat(), help="YYYY-MM-DD, for tests")
    a = ap.parse_args()
    allow_file = a.allow or os.path.join(a.root, ALLOW_DEFAULT)
    if a.pre_push:
        return pre_push(a.root, a.ref, allow_file, a.mode, a.today)
    if a.range:
        base, tip = a.range.split("..", 1)
        return run(a.root, rev_list(a.root, tip, [base]), allow_file, a.mode, a.today)
    ap.error("give --pre-push or --range")


if __name__ == "__main__":
    sys.exit(main())
