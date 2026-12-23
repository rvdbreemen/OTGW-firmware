#!/usr/bin/env python3
"""Push hygiene: mechanical checks on what a push ADDS (TASK-3460).

Until now the coordinator read every push by hand for dashes, gitlinks, unit ids and IP addresses. A stray
docs/sat/decisions gitlink reached a commit twice on 2026-12-16 (e7a5b55d0, a helper script commit) and was
caught by a person. This script does the same reading for a range of commits, in CI (the push-hygiene
workflow) and locally (`--range`, the dry run over old commits, the tests).

Checks, per non-merge commit in the range, on the ADDED lines of text files:
  dash      an en dash or an em dash (U+2013, U+2014): the project never writes them. Not flagged: the web UI
            data files and tests/ (the em dash is the UI's "unknown" glyph, a product string) and an
            adr-kit open-question line (its answer separator is " - **Answered" with an em dash)
  unit-id   the legacy remote telemetry id pattern otgw-<12 hex> (it embeds a MAC address)
  ipv4      a dotted IPv4 address, except the neutral ones (0.0.0.0, 127.x, 255.x masks, the three RFC 5737
            documentation ranges, the ESP SoftAP address and the public resolvers, all listed in
            NEUTRAL_IPS) and every line in a test fixture path (tests/, fixtures/). Under test/ the address
            exception of check_push_gate.py applies (test_address_ok)
            For these three checks the ALLOW table of check_push_gate.py counts here too, so CI and the
            local pre-push gate accept the same files (.wolf/ holds dashes written by the OpenWolf hooks)
  gitlink   a change of a submodule pointer (mode 160000). The only pointer that may move is
            docs/sat/decisions (the private register), and only in a commit whose subject says
            "register pointer". Second exception (TASK-3643, Robert 2026-12-21): src/libraries/OpenTherm, when
            it is the only gitlink in the commit and the subject says "library pointer" (the commit also
            needs its prerelease bump, see below). Every other gitlink change is a stray one
  bump      a commit that touches src/OTGW-firmware or src/libraries has its own _VERSION_PRERELEASE bump
            (scripts/check_prerelease_bump.py does the work, this script calls it)

`--staged` runs only the gitlink check on the index (the pre-commit hook, section 0): any gitlink change is
refused unless OTGW_GITLINK_ALLOW=1 is set (the coordinator sets it for the register pointer commit). During a
merge, a pointer equal to the one of MERGE_HEAD passes: the merge takes it over from the branch it merges.

Usage: check_push_hygiene.py --range A..B [--root DIR] [--json]
       check_push_hygiene.py --staged [--root DIR]
Exit 0 = nothing found, 1 = findings (listed), 2 = usage or git error.
"""
import argparse
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import check_prerelease_bump as bump  # noqa: E402
import check_push_gate as gate  # noqa: E402

REGISTER = "docs/sat/decisions"
LIBRARY = "src/libraries/OpenTherm"   # TASK-3643: the second pointer that may move, see the gitlink check above
DASH_RE = re.compile(r"[\u2013\u2014]")
UNIT_RE = re.compile(r"\botgw-[0-9a-f]{12}\b")
IPV4_RE = re.compile(r"(?<![\w.])((?:\d{1,3}\.){3}\d{1,3})(?![\w]|\.\d)")
DOC_NETS = gate.DOC_NETS
NEUTRAL_IPS = {"0.0.0.0", "192.168.4.1", "1.1.1.1", "8.8.8.8", "8.8.4.4", "9.9.9.9"}
DASH_SKIP_PREFIXES = ("src/OTGW-firmware/data/", "tests/")
ADR_OQ_RE = re.compile(r"^\s*- \[[ x]\] .*\u2014 \*\*")
FIXTURE_PARTS = ("tests/", "fixtures/", "fixture/")


def _git(root, *args):
    return subprocess.run(["git", "-C", root, *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def neutral_ip(ip):
    octets = ip.split(".")
    if any(int(o) > 255 for o in octets):
        return True        # not an address (a version string such as 1.2.3.456)
    if ip in NEUTRAL_IPS or ip.startswith("127.") or ip.startswith("255."):
        return True
    return ip.startswith(DOC_NETS)


def is_fixture(path):
    return any(path.startswith(p) or ("/" + p) in path for p in FIXTURE_PARTS)


def added_lines(root, sha):
    """Yield (path, line_number, text) for every added line of text files in one commit."""
    r = _git(root, "show", "--format=", "--unified=0", "--no-color", "--no-ext-diff", "-M", sha)
    path, lineno = None, 0
    for raw in r.stdout.splitlines():
        if raw.startswith("+++ "):
            path = raw[6:] if raw.startswith("+++ b/") else None
        elif raw.startswith("@@"):
            m = re.search(r"\+(\d+)", raw)
            lineno = int(m.group(1)) - 1 if m else 0
        elif raw.startswith("+") and not raw.startswith("+++"):
            lineno += 1
            if path:
                yield path, lineno, raw[1:]


def gitlink_changes(root, sha):
    r = _git(root, "diff-tree", "--root", "--no-commit-id", "-r", "--raw", "-M", sha)
    out = []
    for row in r.stdout.splitlines():
        meta, _, path = row.partition("\t")
        parts = meta.lstrip(":").split()
        if len(parts) >= 2 and "160000" in (parts[0], parts[1]):
            out.append(path)
    return out


def check_commit(root, sha):
    subject = _git(root, "log", "-1", "--format=%s", sha).stdout.strip()
    found = []
    for path, no, text in added_lines(root, sha):
        if (DASH_RE.search(text) and not path.startswith(DASH_SKIP_PREFIXES) and not ADR_OQ_RE.match(text)
                and not gate.allowed(path, "dash")):
            found.append(("dash", path, no, text.strip()[:100]))
        if UNIT_RE.search(text) and not gate.allowed(path, "unitid"):
            found.append(("unit-id", path, no, "otgw-<12 hex> id"))
        if not is_fixture(path) and not gate.allowed(path, "ipv4"):
            for m in IPV4_RE.finditer(text):
                if not neutral_ip(m.group(1)) and not gate.test_address_ok(path, m.group(1)):
                    found.append(("ipv4", path, no, m.group(1)))
    links = gitlink_changes(root, sha)
    for path in links:
        if path == REGISTER and "register pointer" in subject.lower():
            continue
        if path == LIBRARY and len(links) == 1 and "library pointer" in subject.lower():
            continue   # TASK-3643: the OpenTherm library pointer, alone, in a commit that says so
        found.append(("gitlink", path, 0, "pointer changed outside a register or library pointer commit"))
    return subject, found


def run_range(root, rng, as_json):
    base, _, tip = rng.partition("..")
    if not tip:
        print("[hygiene] give --range A..B", file=sys.stderr)
        return 2
    commits = bump.rev_list(root, tip, [base])
    findings = []
    for sha in commits:
        subject, found = check_commit(root, sha)
        for kind, path, no, detail in found:
            findings.append({"commit": sha[:9], "subject": subject[:80], "check": kind,
                             "path": path, "line": no, "detail": detail})
    for sha, paths in bump.missing_bumps(root, commits):
        subject = _git(root, "log", "-1", "--format=%s", sha).stdout.strip()
        findings.append({"commit": sha[:9], "subject": subject[:80], "check": "bump",
                         "path": paths[0], "line": 0, "detail": "no _VERSION_PRERELEASE bump of its own"})
    counts = {}
    for f in findings:
        counts[f["check"]] = counts.get(f["check"], 0) + 1
    if as_json:
        print(json.dumps({"commits": len(commits), "findings": findings, "counts": counts}, indent=1))
    else:
        for f in findings:
            where = f"{f['path']}:{f['line']}" if f["line"] else f["path"]
            print(f"[hygiene] {f['check']:8} {f['commit']} {where} {f['detail']}  ({f['subject']})")
        print(f"[hygiene] {len(commits)} commits, {len(findings)} findings {counts or ''}")
    return 1 if findings else 0


def _taken_from_merge_head(root, path, staged_sha):
    """True while a merge is in progress and the staged pointer is the one of the branch being merged: the merge
    takes that pointer over, nobody wrote it (merging dev into a lane after a register pointer commit, PR 733)."""
    r = _git(root, "rev-parse", "-q", "--verify", "MERGE_HEAD:" + path)
    return r.returncode == 0 and r.stdout.strip() == staged_sha


def run_staged(root):
    if os.environ.get("OTGW_GITLINK_ALLOW") == "1":
        return 0
    r = _git(root, "diff", "--cached", "--raw", "--no-renames", "--no-abbrev")
    bad = []
    for row in r.stdout.splitlines():
        meta, _, path = row.partition("\t")
        parts = meta.lstrip(":").split()
        if len(parts) >= 2 and "160000" in (parts[0], parts[1]):
            if len(parts) >= 4 and _taken_from_merge_head(root, path, parts[3]):
                continue
            bad.append(path)
    if not bad:
        return 0
    print("[gitlink] commit refused: it changes a submodule pointer: " + ", ".join(bad), file=sys.stderr)
    print("[gitlink] A pointer moves only in the coordinator's register or library pointer commit "
          "(OTGW_GITLINK_ALLOW=1, .githooks/README.md). Unstage it: git restore --staged <path>", file=sys.stderr)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--range")
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.staged:
        return run_staged(a.root)
    if a.range:
        return run_range(a.root, a.range, a.json)
    ap.error("give --range A..B or --staged")


if __name__ == "__main__":
    sys.exit(main())
