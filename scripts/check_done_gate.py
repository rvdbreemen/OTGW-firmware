#!/usr/bin/env python3
"""Pre-commit gate: a backlog task file that goes to Done with an open acceptance criterion needs a quoted waiver
line for each open AC (TASK-3332, retro 2026-12-09 finding 2).

Why: a task was set Done with `- [ ]` ACs open (TASK-3282, commit 5881e7974) and a 23-analyst workflow was needed to
find what had been closed without evidence. The rule "a waiver is the maintainer's own words" (CLAUDE.md, AGENT-CORE)
was enforced only by reviewers who happened to read the file.

What is checked: every staged backlog/tasks/*.md (added, copied, modified, renamed) whose status is Done in the staged
version and was not Done in HEAD (a new file counts as not Done; a renamed file is compared with its old path). A task that was already Done and only gets a note is
never blocked. The open ACs are the `- [ ] #N` lines between <!-- AC:BEGIN --> and <!-- AC:END -->; Definition of Done
items are not ACs. Each open AC N needs one line in the file:

    Waiver AC<N> (Robert, DM <id> | interactive HH:MM): "<his words>" for "<the waived AC text or the option he chose>"

<N> is the plain integer of the AC in the task file (a split AC has its own number; a letter suffix such as AC5b does
not match). <id> is the Discord message id (15 to 25 digits), HH:MM the time of an interactive answer. His words are
quoted as he wrote them, 1 or more characters (a bare "A" counts: the for-text says what that A chose); the for-text is
10 or more characters. Quotes may be straight or curly. When he waives one half of an AC, the line names the AC, the
half goes in the for-text, and the Final Summary says met in one half, waived in the other (TASK-3401).
The gate checks the format, not the source: it cannot tell whether the quote is Robert's. Reviewers read the quote.
Not checked (known gap): a Done task whose ACs are all ticked but that has no Final Summary.

Mode: WARN (print the list, exit 0) until the coordinator switches it to refuse: set ENFORCE = True below. The environment
OTGW_DONE_GATE=enforce forces refusal (used by the tests); there is no bypass variable.

Usage: check_done_gate.py [--root DIR]      (called from .githooks/pre-commit when backlog/tasks/*.md is staged)
Exit 0 = fine or WARN, 1 = at least one task goes to Done with an open AC that has no waiver line (enforce mode only).
"""
import argparse
import os
import re
import subprocess
import sys

ENFORCE = False   # WARN since 2026-12-09; switching to True needs the coordinator's OK (same decision as TASK-3331)

STATUS_RE = re.compile(r"^status:\s*(.+?)\s*$", re.M)
AC_BLOCK_RE = re.compile(r"<!--\s*AC:BEGIN\s*-->(.*?)<!--\s*AC:END\s*-->", re.S)
OPEN_AC_RE = re.compile(r"^- \[ \] #(\d+)\b", re.M)
WAIVER_RE = re.compile(
    r'^Waiver AC(\d+) \(Robert, (?:DM \d{15,25}|interactive \d{2}:\d{2})\): '
    r'["\u201c][^"\u201c\u201d\n]+["\u201d] for ["\u201c][^"\u201c\u201d\n]{10,}["\u201d][ \t]*$', re.M)


def _git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def status_of(text):
    """The status of the task: the first `status:` line of the front matter, or None."""
    head = text.split("\n---", 1)[0] if text.startswith("---") else text
    m = STATUS_RE.search(head)
    return m.group(1).strip("'\"") if m else None


def open_acs(text):
    """Numbers of the AC lines that are not ticked, in file order."""
    block = AC_BLOCK_RE.search(text)
    return [int(n) for n in OPEN_AC_RE.findall(block.group(1))] if block else []


def waived_acs(text):
    return {int(n) for n in WAIVER_RE.findall(text)}


def unwaived(new_text, old_text):
    """Open ACs without a waiver line when this change takes the task to Done; empty when it does not."""
    if status_of(new_text) != "Done" or status_of(old_text or "") == "Done":
        return []
    waived = waived_acs(new_text)
    return [n for n in open_acs(new_text) if n not in waived]


def staged_task_changes(root):
    """(path, path in HEAD) for each staged task file; a rename (the backlog CLI renames the file when the title
    changes) keeps its old path, so a task that was already Done is not taken for a new one."""
    r = _git(root, "diff", "--cached", "--name-status", "-M", "--diff-filter=ACMR", "--", "backlog/tasks/")
    out = []
    for line in r.stdout.splitlines():
        parts = line.split("	")
        if parts[0][:1] in ("R", "C") and len(parts) == 3:
            out.append((parts[2], parts[1]))
        elif len(parts) == 2:
            out.append((parts[1], parts[1]))
    return [(n, o) for n, o in out if n.endswith(".md")]


def staged_text(root, path):
    return _git(root, "show", ":" + path).stdout


def head_text(root, path):
    r = _git(root, "show", "HEAD:" + path)
    return r.stdout if r.returncode == 0 else ""


def check(root):
    """List of (path, [open AC numbers without a waiver]) for the staged task files."""
    bad = []
    for path, old_path in staged_task_changes(root):
        missing = unwaived(staged_text(root, path), head_text(root, old_path))
        if missing:
            bad.append((path, missing))
    return bad


def report(bad, enforce):
    word = "commit refused" if enforce else "WARN, this will refuse the commit once the gate is switched on"
    print(f"[done-gate] {word}: these task files go to Done with an open acceptance criterion and no waiver line:",
          file=sys.stderr)
    for path, acs in bad:
        print(f"[done-gate]   {os.path.basename(path)[:90]}: " + ", ".join(f"AC{n}" for n in acs), file=sys.stderr)
    print('[done-gate] Tick the AC with its evidence, or add one line per open AC to the task file, in the maintainer\'s own words:',
          file=sys.stderr)
    print('[done-gate]   Waiver AC<N> (Robert, DM <id> | interactive HH:MM): "<his words>" for "<the waived AC text or the option he chose>"',
          file=sys.stderr)
    print("[done-gate] Format and rules: docs/guides/backlog-cli.md (Done gate).", file=sys.stderr)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    a = ap.parse_args()
    enforce = ENFORCE or os.environ.get("OTGW_DONE_GATE", "") == "enforce"
    bad = check(a.root)
    if bad:
        report(bad, enforce)
        return 1 if enforce else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
