#!/usr/bin/env python3
"""One Markdown status board from the Backlog.md task files and the per-build ledgers (otgw-docs, 2026-12-19).

Read-only: it never writes a task file or a ledger, starts no service and talks to no device. It writes one file,
OTGW-field-data/_comms/status_board.md, and nothing else.

  python scripts/status_report.py                      # tasks from this repo, ledgers from ../OTGW-field-data/_builds
  python scripts/status_report.py --out board.md --tasks-dir backlog/tasks --builds-dir <dir> --no-git
  python scripts/status_report.py --since-beta 650     # builds without a ledger: only dev bumps from beta.650 on

Sources and why:
  * Tasks: the files in backlog/tasks (read-only parse of status, milestone, labels and the "- [ ] #n" acceptance criteria). The
    backlog CLI answers the same question but takes minutes when the machine is loaded; the CLI stays the only way to WRITE a task.
  * Builds: OTGW-field-data/_builds/<build>.md (scripts/buildledger.py format: a STATUS block and an append-only Log table
    "| time | who | type | fact | evidence |").
  * Builds that exist but have no ledger: the _VERSION_PRERELEASE bumps of src/OTGW-firmware/version.h on origin/dev (git log -G).

Columns per build: tasks named in its Log rows as TASK-NNNN, booted on a unit (a bench row, or a build row written by the
bench-tester), soak (rows of type soak, DONE when a row says DONE), published (a publish row), waiting for bench (a build row, no
bench evidence, not published). Rule of 2026-12-19: every ledger row names its TASK id; rows without one are listed per build.
An open AC counts as bench/field when its text names bench, soak, field, a unit, a tester, a capture or a screenshot.
Standard library only.
"""
import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
STATUSES = ("To Do", "In Progress", "In Review", "Done")
BENCH_AC = re.compile(r"bench|soak|field|on a unit|on the unit|on a real|real unit|hardware|tester|capture|screenshot|\.63|\.76", re.I)
TASK_REF = re.compile(r"TASK-(\d+(?:\.\d+)?)")
ROW = re.compile(r"^\|\s*(\d{4}-\d\d-\d\d \d\d:\d\d)\s*\|\s*([^|]*?)\s*\|\s*([a-z]+)\s*\|\s*(.*?)\s*\|\s*(.*?)\s*\|\s*$")


def _frontmatter(text):
    if not text.startswith("---"):
        return ""
    parts = text.split("---", 2)
    return parts[1] if len(parts) > 2 else ""


def read_tasks(tasks_dir):
    """Every task file as a dict: id, title, status, milestone, labels, acs (number, checked, text)."""
    tasks = []
    for path in sorted(Path(tasks_dir).glob("*.md")):
        text = path.read_text(encoding="utf-8", errors="replace")
        fm = _frontmatter(text)
        m_id = re.search(r"^id:\s*(?:task-|TASK-)?([\d.]+)", fm, re.M)
        if not m_id:
            continue
        m_st = re.search(r"^status:\s*(.+)$", fm, re.M)
        status = m_st.group(1).strip().strip("'\"") if m_st else "?"
        m_ms = re.search(r"^milestone:\s*(.+)$", fm, re.M)
        m_ti = re.search(r"^title:\s*(?:>-?|\|-?)?\s*(.*(?:\n[ ]+.*)*)", fm, re.M)
        title = re.sub(r"\s+", " ", m_ti.group(1)).strip(" '\"") if m_ti else ""
        m_lb = re.search(r"^labels:\s*\n((?:[ ]+- .*\n)+)", fm + "\n", re.M)
        labels = [x.strip(" '\"") for x in re.findall(r"-\s*(.+)", m_lb.group(1))] if m_lb else []
        acs = [(int(n), c == "x", t.strip()) for c, n, t in re.findall(r"^- \[( |x)\] #(\d+) (.*)$", text, re.M)]
        tasks.append({"id": m_id.group(1), "title": title, "status": status, "labels": labels,
                      "milestone": m_ms.group(1).strip().strip("'\"") if m_ms else "", "acs": acs})
    return tasks


def open_bench_acs(task):
    return [(n, t) for n, done, t in task["acs"] if not done and BENCH_AC.search(t)]


def read_ledger(path):
    """One build ledger: rows (time, who, type, fact, evidence) from the Log table, and the STATUS stage line."""
    text = Path(path).read_text(encoding="utf-8", errors="replace")
    stage = ""
    m = re.search(r"^- Stage:\s*(.*)$", text, re.M)
    if m:
        stage = m.group(1).strip()
    log = text.split("## Log", 1)[1] if "## Log" in text else ""
    rows = []
    for line in log.splitlines():
        m = ROW.match(line)
        if m:
            rows.append(dict(time=m.group(1), who=m.group(2), type=m.group(3), fact=m.group(4), evidence=m.group(5)))
    return {"name": Path(path).stem, "stage": stage, "rows": rows}


def build_summary(ledger):
    rows = ledger["rows"]
    tasks = sorted({t for r in rows for t in TASK_REF.findall(r["fact"] + " " + r["evidence"])}, key=lambda x: float(x))
    benched = any(r["type"] == "bench" or (r["type"] == "build" and "bench" in r["who"]) for r in rows)
    soaks = [r for r in rows if r["type"] == "soak"]
    soak_done = any(re.search(r"\bDONE\b", r["fact"]) for r in soaks)
    published = any(r["type"] == "publish" for r in rows) or bool(re.search(r"publish", ledger["stage"], re.I) and "not published" not in ledger["stage"].lower())
    has_build = any(r["type"] == "build" for r in rows)
    unnamed = [r for r in rows if r["type"] in ("build", "bench", "soak", "test", "waiver", "publish") and not TASK_REF.search(r["fact"] + " " + r["evidence"])]
    return {"tasks": tasks, "booted": benched, "soak_rows": len(soaks), "soak_done": soak_done, "published": published,
            "waiting_bench": has_build and not benched and not published, "unnamed": unnamed, "nrows": len(rows)}


def beta_number(name):
    m = re.search(r"beta\.(\d+)", name)
    return int(m.group(1)) if m else None


def bumps_from_log(text):
    """Beta numbers from a `git log -p` of version.h: the lines '+#define _VERSION_PRERELEASE beta.NNN'."""
    return sorted({int(n) for n in re.findall(r"^\+#define _VERSION_PRERELEASE beta\.(\d+)", text, re.M)})


def git_bumps(repo, ref="origin/dev"):
    try:
        out = subprocess.run(["git", "log", ref, "-G_VERSION_PRERELEASE", "-p", "--format=", "--", "src/OTGW-firmware/version.h"],
                             cwd=repo, capture_output=True, stdin=subprocess.DEVNULL, timeout=120).stdout.decode("utf-8", "replace")
    except (OSError, subprocess.SubprocessError):
        return None
    return bumps_from_log(out)


def git_head(repo, ref="origin/dev"):
    try:
        out = subprocess.run(["git", "rev-parse", "--short", ref], cwd=repo, capture_output=True, stdin=subprocess.DEVNULL, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return "unknown"
    return out.stdout.decode("utf-8", "replace").strip() or "unknown"


def render(tasks, ledgers, bump_numbers, since_beta, now, source="n/a"):
    out = ["# Status board", "", f"Date {now:%Y-%m-%d}, generated {now:%H:%M} by scripts/status_report.py from origin/dev {source} "
           "(read-only; task files and build ledgers). A fact that is not in a ledger line is not evidence.", ""]
    out += ["## Tasks per status", "", "| status | tasks |", "|---|---|"]
    for s in STATUSES:
        out.append(f"| {s} | {sum(1 for t in tasks if t['status'] == s)} |")
    other = sorted({t["status"] for t in tasks} - set(STATUSES))
    for s in other:
        out.append(f"| {s} | {sum(1 for t in tasks if t['status'] == s)} |")
    out.append("")
    nomile = [t for t in tasks if t["status"] != "Done" and not t["milestone"]]
    out += [f"Open tasks without a milestone: {len(nomile)}.", ""]
    for s in ("In Progress", "In Review"):
        group = [t for t in tasks if t["status"] == s]
        out += [f"## {s} ({len(group)})", "", "| task | open ACs | open bench/field ACs | title |", "|---|---|---|---|"]
        for t in sorted(group, key=lambda t: float(t["id"])):
            openn = sum(1 for _, d, _ in t["acs"] if not d)
            bf = open_bench_acs(t)
            out.append(f"| {t['id']} | {openn}/{len(t['acs'])} | {', '.join('#%d' % n for n, _ in bf) or '-'} | {t['title'][:70].replace('|', '/')} |")
        out.append("")
    summaries = [(l, build_summary(l)) for l in ledgers]
    out += ["## Builds (ledgers)", "", "| build | tasks named | booted on a unit | soak | published | waiting for bench | rows without TASK id |",
            "|---|---|---|---|---|---|---|"]
    for l, s in sorted(summaries, key=lambda x: (beta_number(x[0]["name"]) or 0, x[0]["name"])):
        tn = ", ".join(s["tasks"][:8]) + (f" +{len(s['tasks']) - 8}" if len(s["tasks"]) > 8 else "") if s["tasks"] else "-"
        soak = ("done" if s["soak_done"] else f"{s['soak_rows']} row(s), no DONE") if s["soak_rows"] else "no"
        out.append(f"| {l['name']} | {tn} | {'yes' if s['booted'] else 'no'} | {soak} | {'yes' if s['published'] else 'no'} | "
                   f"{'YES' if s['waiting_bench'] else 'no'} | {len(s['unnamed'])} |")
    out.append("")
    waiting = [l["name"] for l, s in summaries if s["waiting_bench"]]
    out += ["## Builds waiting for bench", "", ", ".join(waiting) if waiting else "none", ""]
    have = {beta_number(l["name"]) for l in ledgers} - {None}
    if bump_numbers is None:
        out += ["## Builds without a ledger", "", "not checked (git not available or --no-git)", ""]
    else:
        floor = since_beta if since_beta is not None else (max(bump_numbers) - 40 if bump_numbers else 0)
        missing = [n for n in bump_numbers if n >= floor and n not in have]
        out += [f"## Builds without a ledger (dev version bumps from beta.{floor} on)", "",
                ", ".join(f"beta.{n}" for n in missing) if missing else "none", ""]
        out += ["A bump without a ledger may be a build nobody made; the ledger exists only for a build that was made and written down.", ""]
    unnamed = [(l["name"], r) for l, s in summaries for r in s["unnamed"]]
    out += [f"## Ledger rows without a TASK id ({len(unnamed)})", ""]
    if unnamed:
        out += ["| build | time | who | type | fact |", "|---|---|---|---|---|"]
        for name, r in unnamed[:60]:
            out.append(f"| {name} | {r['time']} | {r['who']} | {r['type']} | {r['fact'][:80].replace('|', '/')} |")
        if len(unnamed) > 60:
            out.append(f"| ... | {len(unnamed) - 60} more | | | |")
    else:
        out.append("none")
    out.append("")
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--tasks-dir", default=str(REPO / "backlog" / "tasks"))
    ap.add_argument("--builds-dir", default=str(REPO.parent / "OTGW-field-data" / "_builds"))
    ap.add_argument("--out", default=str(REPO.parent / "OTGW-field-data" / "_comms" / "status_board.md"))
    ap.add_argument("--since-beta", type=int, default=None, help="builds without a ledger: only version bumps from this beta on")
    ap.add_argument("--no-git", action="store_true", help="skip the version bump lookup")
    ap.add_argument("--now", default=None, help="YYYY-MM-DD HH:MM, for tests")
    a = ap.parse_args(argv)
    now = datetime.datetime.strptime(a.now, "%Y-%m-%d %H:%M") if a.now else datetime.datetime.now()
    tasks = read_tasks(a.tasks_dir)
    ledgers = [read_ledger(p) for p in sorted(Path(a.builds_dir).glob("*.md")) if re.search(r"\d", p.stem) and beta_number(p.stem) is not None]
    bumps = None if a.no_git else git_bumps(REPO)
    board = render(tasks, ledgers, bumps, a.since_beta, now, "n/a (--no-git)" if a.no_git else git_head(REPO))
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(board, encoding="utf-8", newline="\n")
    print(f"wrote {out} ({len(tasks)} tasks, {len(ledgers)} ledgers)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
