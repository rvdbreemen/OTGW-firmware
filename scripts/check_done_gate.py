#!/usr/bin/env python3
"""Pre-commit gate: a backlog task file that goes to Done with an open acceptance criterion needs a quoted waiver
line for each open AC (TASK-3332, retro 2026-12-09 finding 2).

Why: a task was set Done with `- [ ]` ACs open (TASK-3282, commit 5881e7974) and a 23-analyst workflow was needed to
find what had been closed without evidence. The rule "a waiver is the maintainer's own words" (CLAUDE.md, AGENT-CORE)
was enforced only by reviewers who happened to read the file.

What is checked: every staged task file in backlog/tasks, backlog/completed and backlog/archive/tasks (added, copied, modified, renamed) whose status is Done in the staged
version and was not Done in HEAD (a new file counts as not Done; a renamed file is compared with its old path). A task that was already Done and only gets a note is
never blocked. The open ACs are the `- [ ] #N` lines between <!-- AC:BEGIN --> and <!-- AC:END -->; Definition of Done
items are not ACs. Each open AC N needs one line in the file:

    Waiver AC<N> (Robert, DM <id> | interactive HH:MM): "<his words>" for "<the waived AC text or the option he chose>"

<N> is the plain integer of the AC in the task file (a split AC has its own number; a letter suffix such as AC5b does
not match). <id> is the Discord message id (15 to 25 digits), HH:MM the time of an interactive answer; when
that minute is not known: `interactive, between HH:MM and HH:MM, exact minute not recorded`. His words are
quoted as he wrote them, 1 or more characters (a bare "A" counts: the for-text says what that A chose); the for-text is
10 or more characters. Quotes may be straight or curly. When he waives one half of an AC, the line names the AC, the
half goes in the for-text, and the Final Summary says met in one half, waived in the other (TASK-3401).
The gate checks the format, not the source: it cannot tell whether the quote is Robert's. Reviewers read the quote.
Not checked (known gap): a Done task whose ACs are all ticked but that has no Final Summary.

Mode: WARN (print the list, exit 0) until the coordinator switches it to refuse: set ENFORCE = True below. The environment
OTGW_DONE_GATE=enforce forces refusal (used by the tests); there is no bypass variable.

Usage: check_done_gate.py [--root DIR]      (called from .githooks/pre-commit when a task file is staged)
Exit 0 = fine or WARN, 1 = at least one task goes to Done with an open AC that has no waiver line (enforce mode only).
"""
import argparse
import glob
import os
import re
import subprocess
import sys

TASK_DIRS = ("backlog/tasks", "backlog/completed", "backlog/archive/tasks")   # Backlog 2.x finishes into completed/ (TASK-3739)
ENFORCE = False   # WARN since 2026-12-09; switching to True needs the coordinator's OK (same decision as TASK-3331)

STATUS_RE = re.compile(r"^status:\s*(.+?)\s*$", re.M)
AC_BLOCK_RE = re.compile(r"<!--\s*AC:BEGIN\s*-->(.*?)<!--\s*AC:END\s*-->", re.S)
OPEN_AC_RE = re.compile(r"^- \[ \] #(\d+)\b", re.M)
WAIVER_RE = re.compile(
    r'^Waiver AC(\d+) \(Robert, (?:DM \d{15,25}|interactive \d{2}:\d{2}|'
    r'interactive, between \d{2}:\d{2} and \d{2}:\d{2}, exact minute not recorded)\): '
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


# TASK-3497: a waiver-looking line that does not match the form is quoted in the output, so the form drift is seen at once.
NEAR_RE = re.compile(r"^Waiver AC.*$", re.M)
# TASK-3497 step 2 (Robert approved the narrow form as "A ja", DM 1583012354218532888, relayed by the coordinator):
#   Superseded AC<N>: TASK-<id> | <reason, 10+ characters>      or      Superseded AC<N>: <githash 7-40 hex> | <reason>
# Only for an AC that is met elsewhere: the replacement task must exist with status Done or In Review, a hash must be an
# ancestor of HEAD. It records where the AC is met; it is not a waiver and carries no quote of Robert.
SUPERSEDED_RE = re.compile(r"^Superseded AC(\d+): (TASK-\d+(?:\.\d+)*|[0-9a-f]{7,40}) \| (\S.{8,}\S)[ \t]*$", re.M)
FINAL_SUMMARY_RE = re.compile(r"<!--\s*SECTION:FINAL_SUMMARY:BEGIN\s*-->(.*?)<!--\s*SECTION:FINAL_SUMMARY:END\s*-->", re.S)


def near_misses(text):
    """Lines that start with `Waiver AC` and do not match the form: quoted back, 120 characters at most."""
    return [ln.strip()[:120] for ln in NEAR_RE.findall(text) if not WAIVER_RE.match(ln)]


def ref_problem(root, ref):
    """Why a replacement named in a Superseded line does not count (None = fine)."""
    if ref.upper().startswith("TASK-"):
        tid = ref[5:].lower()
        hits = [f for d in TASK_DIRS for f in glob.glob(os.path.join(root, *d.split("/"), f"task-{tid} - *.md"))]
        if not hits:
            return f"{ref} has no task file"
        st = status_of(open(hits[0], encoding="utf-8", errors="replace").read())
        return None if st in ("Done", "In Review") else f"{ref} is {st}, not Done or In Review"
    r = _git(root, "merge-base", "--is-ancestor", ref, "HEAD")
    return None if r.returncode == 0 else f"commit {ref} is not an ancestor of HEAD"


def superseded_acs(text, root="."):
    """({AC number: ref} that count, [problem lines]) from the Superseded lines of the task."""
    ok, bad = {}, []
    for n, ref, _why in SUPERSEDED_RE.findall(text):
        why = ref_problem(root, ref)
        if why:
            bad.append(f"Superseded AC{n}: {why}")
        else:
            ok[int(n)] = ref
    for ln in re.findall(r"^Superseded AC.*$", text, re.M):
        if not SUPERSEDED_RE.match(ln):
            bad.append(ln.strip()[:120])
    return ok, bad


def final_summary_names(text, refs):
    m = FINAL_SUMMARY_RE.search(text)
    return bool(m) and all(r in m.group(1) for r in refs)


def unwaived(new_text, old_text, root="."):
    """Open ACs without a waiver line when this change takes the task to Done; empty when it does not."""
    return details(new_text, old_text, root)["missing"]


def details(new_text, old_text, root="."):
    """What the gate found for one task: open ACs with no waiver and no valid Superseded line (`missing`), the
    superseded ones (`sup`), waiver-looking lines of the wrong form (`near`), problems with Superseded lines (`bad`).
    A task whose every open AC is superseded also needs its Final Summary to name each replacement."""
    out = {"missing": [], "sup": {}, "near": [], "bad": [], "transition": False}
    if status_of(new_text) != "Done" or status_of(old_text or "") == "Done":
        return out
    out["transition"] = True
    waived = waived_acs(new_text)
    sup, bad = superseded_acs(new_text, root)
    opened = open_acs(new_text)
    out["sup"] = {n: r for n, r in sup.items() if n in opened and n not in waived}
    out["bad"] = bad
    out["near"] = near_misses(new_text)
    out["missing"] = [n for n in opened if n not in waived and n not in out["sup"]]
    if out["sup"] and not out["missing"] and not waived & set(opened) \
            and not final_summary_names(new_text, set(out["sup"].values())):
        out["missing"] = sorted(out["sup"])
        out["bad"].append("every open AC is superseded: the Final Summary must name each replacement ("
                          + ", ".join(sorted(set(out["sup"].values()))) + ")")
        out["sup"] = {}
    return out


def staged_task_changes(root):
    """(path, path in HEAD) for each staged task file; a rename (the backlog CLI renames the file when the title
    changes) keeps its old path, so a task that was already Done is not taken for a new one. A rename with the same
    content (R100) cannot change the status and is left out: the Backlog 2.x migration moves 1285 files in one commit."""
    r = _git(root, "-c", "core.quotePath=false", "diff", "--cached", "--name-status", "-M", "--diff-filter=ACMR", "--", *TASK_DIRS)
    out = []
    for line in r.stdout.splitlines():
        parts = line.split("	")
        if parts[0] == "R100":
            continue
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


def check_all(root):
    """[(path, details)] for each staged task file that goes to Done."""
    res = []
    for path, old_path in staged_task_changes(root):
        d = details(staged_text(root, path), head_text(root, old_path), root)
        if d["transition"]:
            res.append((path, d))
    return res


def check(root):
    """List of (path, [open AC numbers without a waiver]) for the staged task files."""
    return [(p, d["missing"]) for p, d in check_all(root) if d["missing"]]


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
    res = check_all(a.root)
    for path, d in res:        # visible in every mode (TASK-3497)
        for n, ref in sorted(d["sup"].items()):
            print(f"[done-gate] SUPERSEDED AC{n} by {ref} ({os.path.basename(path)[:60]})", file=sys.stderr)
    bad = [(p, d["missing"]) for p, d in res if d["missing"]]
    if bad:
        report(bad, enforce)
        for path, d in res:
            for ln in d["near"] + d["bad"]:
                print(f"[done-gate]   line not accepted ({os.path.basename(path)[:40]}): {ln}", file=sys.stderr)
        return 1 if enforce else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
