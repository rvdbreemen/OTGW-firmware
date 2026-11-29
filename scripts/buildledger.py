#!/usr/bin/env python3
"""Per-build ledger: the single truth for one build (TASK-3176).

A ledger is one Markdown file per build, OTGW-field-data/_builds/<build>.md (for example 2.0.0-beta.504.md): a STATUS block the
coordinator rewrites and an append-only Log below the line '## Log', one table row per fact:
  | time | who | type | fact | evidence |
Types: build | bench | soak | test | decision | waiver | publish | note | issue.

  python scripts/buildledger.py add <build> <who> <type> "<fact>" ["<evidence>"]
  python scripts/buildledger.py open <build>
  python scripts/buildledger.py check <build> --for publish
  python scripts/buildledger.py archive --days 7 [--dry-run]

Ledger directory: env OTGW_BUILD_LEDGER_DIR, else <repo>/../OTGW-field-data/_builds (the repo is the one that holds this file; worktrees sit
next to OTGW-field-data too). Standard library only. The time comes from the machine clock (--now YYYY-MM-DD HH:MM overrides it for tests).
"""
import argparse
import datetime
import os
import re
import shutil
import sys
from pathlib import Path

TYPES = ("build", "bench", "soak", "test", "decision", "waiver", "publish", "note", "issue")
LOG_HEADER = "## Log (append-only)"
TEMPLATE = """# Build {build}: the one truth for this build (ledger)

Every fact about this build goes in the Log below with a time from the machine clock (scripts/buildledger.py add). A fact that is not in
the Log does not count. The STATUS block is rewritten by the coordinator; the Log is append-only.

## STATUS (coordinator rewrites this block)

- Stage: not published.
- Source:
- Binary:
- NOT verified:

{log_header}

| time | who | type | fact | evidence |
|---|---|---|---|---|
"""


def repo_root():
    return Path(__file__).resolve().parent.parent


def ledger_dir():
    env = os.environ.get("OTGW_BUILD_LEDGER_DIR")
    if env:
        return Path(env)
    return repo_root().parent / "OTGW-field-data" / "_builds"


def ledger_path(build, directory=None):
    return Path(directory or ledger_dir()) / f"{build}.md"


def clean(text):
    return str(text).replace("\r", " ").replace("\n", " ").replace("|", "/").strip()


def now_text(now=None):
    if now:
        return now
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M")


def open_ledger(build, directory=None):
    path = ledger_path(build, directory)
    if path.exists():
        return path, False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.format(build=build, log_header=LOG_HEADER), encoding="utf-8", newline="\n")
    return path, True


def add(build, who, typ, fact, evidence="", directory=None, now=None):
    """Append one row. Returns the ledger path, or None when the build has no ledger (never creates one)."""
    if typ not in TYPES:
        raise ValueError(f"type must be one of {', '.join(TYPES)}")
    path = ledger_path(build, directory)
    if not path.exists():
        return None
    row = f"| {now_text(now)} | {clean(who)} | {typ} | {clean(fact)} | {clean(evidence)} |\n"
    with open(path, "a", encoding="utf-8", newline="\n") as handle:
        handle.write(row)
    return path


def read_rows(path):
    """The Log rows as dicts: time, who, type, fact, evidence."""
    rows, in_log = [], False
    for line in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        if line.startswith("## Log"):
            in_log = True
            continue
        if not in_log or not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) < 4 or cells[0] in ("time", "---") or set(cells[0]) <= set("-|: "):
            continue
        cells += [""] * (5 - len(cells))
        rows.append(dict(zip(("time", "who", "type", "fact", "evidence"), cells[:5])))
    return rows


def status_block(path):
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    start = text.find("## STATUS")
    end = text.find("## Log")
    return text[start:end].strip() if start >= 0 and end > start else ""


def check_for_publish(build, directory=None):
    """The list of what is missing for a publish (empty = ready). Only line-type checks; the STATUS block is for the human."""
    path = ledger_path(build, directory)
    if not path.exists():
        return [f"no ledger for {build} ({path})"], ""
    rows = read_rows(path)
    missing = []
    builds = [r for r in rows if r["type"] == "build"]
    if not any(re.search(r"\b[0-9a-f]{7,40}\b", r["fact"]) and re.search(r"sha256", r["fact"], re.I) and re.search(r"ino\.bin", r["fact"], re.I)
               for r in builds):
        missing.append("a 'build' line with the githash and the sha256 prefix of the .ino.bin")
    if not any(r["type"] in ("soak", "waiver") for r in rows):
        missing.append("a 'soak' line or a 'waiver' line (a soak that was waived by name)")
    if not any(r["type"] in ("bench", "test") for r in rows):
        missing.append("a 'bench' or 'test' line")
    return missing, status_block(path)


def parse_time(text):
    return datetime.datetime.strptime(text.strip()[:16], "%Y-%m-%d %H:%M")


def archive(days, dry_run=False, directory=None, now=None):
    """Move ledgers whose LAST 'publish' line that says PUBLISHED is older than `days` into archive/<year>/. Returns (moved, kept)."""
    base = Path(directory or ledger_dir())
    current = parse_time(now) if now else datetime.datetime.now()
    moved, kept = [], []
    for path in sorted(base.glob("*.md")):
        published = [r for r in read_rows(path) if r["type"] == "publish" and "PUBLISHED" in r["fact"]]
        if not published:
            kept.append((path.name, "no PUBLISHED line"))
            continue
        when = parse_time(published[-1]["time"])
        age = (current - when).total_seconds() / 86400.0
        if age <= days:
            kept.append((path.name, f"published {age:.1f} days ago"))
            continue
        target = base / "archive" / str(when.year) / path.name
        moved.append((path.name, str(target), f"published {age:.1f} days ago"))
        if not dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.move(str(path), str(target))
    return moved, kept


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=None, help="ledger directory (default: env OTGW_BUILD_LEDGER_DIR or ../OTGW-field-data/_builds)")
    ap.add_argument("--now", default=None, help="override the clock, 'YYYY-MM-DD HH:MM' (tests)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("build"); a.add_argument("who"); a.add_argument("type", choices=TYPES); a.add_argument("fact"); a.add_argument("evidence", nargs="?", default="")
    o = sub.add_parser("open")
    o.add_argument("build")
    c = sub.add_parser("check")
    c.add_argument("build"); c.add_argument("--for", dest="purpose", default="publish", choices=("publish",))
    r = sub.add_parser("archive")
    r.add_argument("--days", type=float, default=7); r.add_argument("--dry-run", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "open":
        path, created = open_ledger(args.build, args.dir)
        print(("created " if created else "exists ") + str(path))
        return 0
    if args.cmd == "add":
        path = add(args.build, args.who, args.type, args.fact, args.evidence, args.dir, args.now)
        if path is None:
            print(f"no ledger for {args.build} (run: buildledger.py open {args.build})")
            return 3
        print("ok", now_text(args.now))
        return 0
    if args.cmd == "check":
        missing, status = check_for_publish(args.build, args.dir)
        if status:
            print(status)
            print()
        if missing:
            print(f"NOT READY to publish {args.build}, missing:")
            for item in missing:
                print("  - " + item)
            return 1
        print(f"ledger {args.build}: the required lines are there")
        return 0
    moved, kept = archive(args.days, args.dry_run, args.dir, args.now)
    for name, target, why in moved:
        print(("would move " if args.dry_run else "moved ") + f"{name} -> {target} ({why})")
    for name, why in kept:
        print(f"kept {name} ({why})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
