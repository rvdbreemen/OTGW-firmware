#!/usr/bin/env python3
"""Facts for the hourly update, no prose (TASK-3610, otgw-docs).

Prints to stdout what the coordinator needs to write the hourly text: new commits on origin/dev with their
TASK ids, the current prerelease and the last published beta tag, the day's build and bench rows from the
build ledgers, and the open slots from the limits tool. Every section prints one line even when its source is
missing or empty (never silence). The only clock value is the stamp given as an argument; the script never reads
the clock.

    python scripts/hourly_facts.py --stamp "2026-12-20 12:26" --since 3679a17bb
    python scripts/hourly_facts.py --stamp "2026-12-20 12:26" --since 3679a17bb --limits path/to/limits.py

Exit code: 0 always when it printed; 2 on a bad argument.
"""
import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASK_RE = re.compile(r"TASK-\d+(?:\.\d+)?")
TAG_RE = re.compile(r"^v2\.0\.0-beta\.(\d+)$")
ROW_RE = re.compile(r"^\|\s*(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|")


def git(root, *args):
    r = subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=str(root), capture_output=True,
                       text=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL)
    return r.returncode, r.stdout


def commits_section(root, since, ref):
    if not since:
        return ["commits: no --since given, nothing compared"]
    rc, out = git(root, "log", "--format=@@%h|%s", "--name-only", f"{since}..{ref}")
    if rc != 0:
        return [f"commits: cannot read {since}..{ref} (git exit {rc})"]
    items, cur = [], None
    for line in out.splitlines():
        if line.startswith("@@"):
            sha, _, subj = line[2:].partition("|")
            cur = {"sha": sha, "subj": subj, "areas": set()}
            items.append(cur)
        elif line.strip() and cur is not None:
            top = line.split("/", 1)[0]
            cur["areas"].add("src" if top == "src" else "backlog" if top == "backlog" else
                             "tests" if top in ("tests", "test") else "docs" if top == "docs" else "other")
    if not items:
        return [f"commits since {since}: 0"]
    lines = [f"commits since {since}: {len(items)}"]
    for it in items:
        ids = ",".join(dict.fromkeys(TASK_RE.findall(it["subj"]))) or "-"
        lines.append(f"  {it['sha']} [{','.join(sorted(it['areas'])) or '-'}] {ids} {it['subj'][:90]}")
    return lines


def version_section(root, ref):
    rc, out = git(root, "show", f"{ref}:src/OTGW-firmware/version.h")
    m = re.search(r"_VERSION_PRERELEASE\s+\"?([\w.\-]+)", out) if rc == 0 else None
    lines = [f"prerelease on {ref}: {m.group(1) if m else 'not readable'}"]
    rc, out = git(root, "tag", "--list", "v2.0.0-beta.*")
    nums = sorted((int(TAG_RE.match(t).group(1)), t) for t in out.split() if TAG_RE.match(t))
    lines.append(f"last published beta tag: {nums[-1][1] if nums else 'none found'}")
    return lines


def ledger_section(builds_dir, day):
    d = Path(builds_dir)
    if not d.is_dir():
        return [f"ledgers: directory not found ({d.name})"]
    counts, builds = {}, []
    for f in sorted(d.glob("*.md")):
        try:
            text = f.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in text.splitlines():
            m = ROW_RE.match(line)
            if m and m.group(1) == day:
                typ = m.group(4).strip()
                counts[typ] = counts.get(typ, 0) + 1
                if typ == "build":
                    builds.append(f"{f.stem}")
    if not counts:
        return [f"ledger rows dated {day}: 0"]
    parts = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    lines = [f"ledger rows dated {day}: {sum(counts.values())} ({parts})"]
    if builds:
        lines.append("  builds with a build row today: " + ", ".join(sorted(set(builds))))
    return lines


def limits_section(limits):
    if not limits:
        return ["slots: no --limits given"]
    p = Path(limits)
    if not p.is_file():
        return [f"slots: limits tool not found ({p.name})"]
    try:
        r = subprocess.run([sys.executable, str(p), "--live"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60, stdin=subprocess.DEVNULL)
    except Exception as e:  # noqa: BLE001 - a tool failure is a fact, not a crash
        return [f"slots: limits tool failed ({type(e).__name__})"]
    out = [x.strip() for x in r.stdout.splitlines() if x.strip()]
    if r.returncode != 0 or not out:
        return [f"slots: limits tool gave no usable output (exit {r.returncode})"]
    return ["slots: " + " / ".join(out[-3:])]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--stamp", required=True, help='given clock stamp "YYYY-MM-DD HH:MM" (never read from the clock)')
    ap.add_argument("--since", help="sha or ref of the last post; commits after it are listed")
    ap.add_argument("--ref", default="origin/dev")
    ap.add_argument("--root", default=str(ROOT))
    ap.add_argument("--builds", help="ledger directory (default: OTGW-field-data/_builds next to the repo)")
    ap.add_argument("--limits", help="path to limits.py of the coordinator tools")
    a = ap.parse_args(argv)
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})", a.stamp)
    if not m:
        print("hourly_facts: --stamp must look like 'YYYY-MM-DD HH:MM'", file=sys.stderr)
        return 2
    root = Path(a.root)
    builds = a.builds or str(root.parent / "OTGW-field-data" / "_builds")
    lines = [f"stamp: {a.stamp} (given)"]
    lines += commits_section(root, a.since, a.ref)
    lines += version_section(root, a.ref)
    lines += ledger_section(builds, m.group(1))
    lines += limits_section(a.limits)
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
