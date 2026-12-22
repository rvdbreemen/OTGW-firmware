#!/usr/bin/env python3
"""commit-msg check (TASK-3671): a change of a rule needs a task, or a row in the directive changelog.

A rule change is a staged change of the AGENT-CORE block (CLAUDE.md, AGENTS.md, .github/copilot-instructions.md), of a file under
.claude/rules/, or of a hook in .githooks/ (its README does not count). It passes when the message names a TASK-NNN, or when the same
commit adds a table row to docs/process/directive-changelog.md. [no-task] is not enough.

ENFORCE = False prints a warning and lets the commit pass. A person sets it to True; there is no date in it.
Usage: check_rule_change.py <commit message file> [--root DIR]
"""
import argparse
import re
import subprocess
import sys

ENFORCE = False   # warn since 2026-12-22 (Robert: first as a warning); switching to True is a decision, not a date
CORE = ("CLAUDE.md", "AGENTS.md", ".github/copilot-instructions.md")
CHANGELOG = "docs/process/directive-changelog.md"
BLOCK = re.compile(r"<!-- AGENT-CORE START.*?AGENT-CORE END -->", re.S)


def git(root, *a):
    p = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return p.stdout if p.returncode == 0 else ""


def core_block(text):
    m = BLOCK.search(text.replace("\r\n", "\n"))
    return m.group(0) if m else ""


def changed_rules(root):
    out = []
    for f in git(root, "diff", "--cached", "--name-only", "--no-renames").splitlines():
        if f in CORE:
            if core_block(git(root, "show", "HEAD:" + f)) != core_block(git(root, "show", ":" + f)):
                out.append(f + " (AGENT-CORE block)")
        elif f.startswith(".claude/rules/") or (f.startswith(".githooks/") and not f.endswith(".md")):
            out.append(f)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("message")
    ap.add_argument("--root", default=".")
    ap.add_argument("--mode", choices=("auto", "warn", "refuse"), default="auto")
    a = ap.parse_args()
    rules = changed_rules(a.root)
    if not rules:
        return 0
    with open(a.message, encoding="utf-8", errors="replace") as h:
        text = "\n".join(ln for ln in h.read().split("# ------------------------ >8")[0].splitlines() if not ln.startswith("#"))
    if re.search(r"\bTASK-\d+", text, re.I):
        return 0
    if re.search(r"^\+\| \d{4}-\d\d-\d\d \|", git(a.root, "diff", "--cached", "-U0", "--", CHANGELOG), re.M):
        return 0
    refuse = a.mode == "refuse" or (a.mode == "auto" and ENFORCE)
    print(f"[rule-change] {'commit refused' if refuse else 'warning'}: a rule changes without a task or a changelog row: {', '.join(rules)}.\n"
          f"[rule-change] Name the TASK-NNN in the message, or add the row to {CHANGELOG} in this commit.", file=sys.stderr)
    return 1 if refuse else 0


if __name__ == "__main__":
    sys.exit(main())
