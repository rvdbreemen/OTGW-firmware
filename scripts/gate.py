#!/usr/bin/env python3
"""gate.py: run the listed tests of one area, write the counts to the build ledger, check an artifact (TASK-3462).

The list of tests to run before a push used to be prose, and the gates were run by hand: on 2026-12-16 a seam
gap was missed (tests/test_sat_restart_quiet.py and tests/test_sat_ot_loss.py lacked a stub, so two host tests
were red on dev after a push) and a full sweep was started on a tip that was not final. This script makes the
list part of the code and leaves one line per run in the build ledger.

  python scripts/gate.py sat      every tests/test_sat_*.py, ONE file at a time
  python scripts/gate.py otd      every tests/test_otd_*.py, ONE file at a time
  python scripts/gate.py webui    tests/test_webui*.py, tests/test_web_*.py and tests/webui/*.test.mjs, one at a
                                  time. The .mjs files drive headless Chrome: follow the Chrome run lock
                                  (commit charge, no build running) of docs/guides/agent-build-and-bench.md.
  python scripts/gate.py full     every tests/test_*.py and every tests/webui/*.test.mjs, refuses a dirty tree
  python scripts/gate.py artifact <file> [--build <build>]
                                  sha256 of a build artifact against the sha the ledger of that build names

Options for the areas: --build <name> (default: <semver>-<prerelease>+<short HEAD>, the name of the build
ledger), --who <name> (ledger column, default otgw-dev), --no-ledger, --list, --timeout <s> per file,
--allow-dirty (full only; the ledger line then says dirty), --jobs <n> (full only, default 1), --only <file name>
(repeatable, the ledger line then says PARTIAL), env OTGW_GATE_ROOT (run on another checkout).

Exit code: 0 when every file passed or was skipped, 1 on any failure or timeout, 2 on a usage problem or when a
named ledger or artifact check cannot be done. The ledger line (scripts/buildledger.py, type test) holds the
area, files passed/failed/skipped, the test counts, the git sha, whether the tree was dirty, and the run time.
A build without a ledger file gets no line (buildledger never creates one) and the run says so.

Every file under tests/ named test_*.py (and every tests/webui/*.test.mjs) belongs to an area: sat, otd,
webui, or one of the families in FULL_ONLY_FAMILIES, which run in `full` only. tests/test_gate.py fails when a
new file belongs to none, so a new family is a conscious decision.
"""
import argparse
import concurrent.futures as cf
import hashlib
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import buildledger  # noqa: E402

ROOT = Path(os.environ.get("OTGW_GATE_ROOT") or Path(__file__).resolve().parent.parent)   # OTGW_GATE_ROOT: another checkout (tests, the seam-gap proof)
TESTS = ROOT / "tests"
REGISTER = "docs/sat/decisions"
AREAS = ("sat", "otd", "webui", "full")
BUILD_NAME_RE = re.compile(r"(\d+\.\d+\.\d+-[A-Za-z]+\.\d+\+[0-9a-f]{7,})")

# Families (the first word after test_) that run only in `full`. A file whose family is in none of the areas and
# not in this set fails tests/test_gate.py. Written 2026-12-16 from the 523 tracked tests/test_*.py of origin/dev.
# Line 9 added 2026-12-19 for the eleven files that landed on dev after that (none is a sat, otd or webui test).
# Line 10 added 2026-12-21 (TASK-3645) for the Ethernet, boot and link tests and three tooling tests.
# webhook added 2026-12-22 (TASK-3690): tests/test_webhook_task_when_used.py.
# setup added 2026-12-23 (TASK-3739): tests/test_setup_network_name_3720.py, on dev since 4c9e68046.
# Line 11 added 2026-12-24 for six files of TASK-1728, 3339, 3485, 3786 and 3808 (none is a sat or webui test).
# restart and room added 2026-12-25: the tests of TASK-3832 (network) and TASK-3771 (SAT, settings and OT-Direct in one file).
# labels and register added 2026-12-26: tests/test_labels_markers_locks_3817.py and tests/test_register_search.py.
# safeboot added 2026-12-31 (TASK-3982): tests/test_safeboot_upload_gap_3379.py, on dev since 9e119d04a.
# tools added 2026-12-31 (TASK-3982): tests/test_tools_failure_checklist_open_folder_2967.py, on dev since 31ec2b380.
FULL_ONLY_FAMILIES = frozenset("""
remote capture mqtt flash rest build fs ws settings beta pic wifi ot ha board ble weather update release
reboot location diag debug telnet sim setting open no migrate manual graph field espmqttclient done discord
dallas crashlog commit check bridge boiler backlog app adr w5500 usb uptime trim tlsdyn thermo telemetry tcp
submodule static selftune s0 run rtel rtc root reset replay refresh rec rebump push progmem prerelease prepush
platform pb partition outside ota net loop local loadtest legacy ipc ino heaphold heap health gpio fsexplorer
firmware favicon evaluate espasyncws esp elevation docs dl discovery device core control cleanup claude clamp
buildledger bridge25238 bootcount bat asynctcp assert ap analyze agentic agent gate hygiene
bump diyless efuse n8r8 openapi orphan page pr ps psramhold rbp status thermal
boot eth link hourly restack hostcc ledger pad protected rule setup webhook wolf worktree
otgw32 own timer timers weeks wire restart room statistics labels register safeboot tools
""".split())


def family(name):
    m = re.match(r"test_([a-z0-9]+)(?:_.*|\.py)$", name)
    return m.group(1) if m else None


def classify(rel):
    """The area of one test file given as a path relative to the repo root, or None when it belongs to none."""
    rel = rel.replace("\\", "/")
    name = rel.rsplit("/", 1)[-1]
    if rel.startswith("tests/webui/") and name.endswith(".test.mjs"):
        return "webui"
    if rel.startswith("tests/") and "/" not in rel[len("tests/"):] and name.startswith("test_") and name.endswith(".py"):
        fam = family(name)
        if fam == "sat":
            return "sat"
        if fam == "otd":
            return "otd"
        if fam in ("webui", "web"):
            return "webui"
        if fam in FULL_ONLY_FAMILIES:
            return "full"
    return None


def tracked_tests(root=ROOT):
    """Every test file the gate knows about: git-tracked tests/test_*.py and tests/webui/*.test.mjs."""
    r = subprocess.run(["git", "-C", str(root), "ls-files", "tests"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = []
    for rel in r.stdout.splitlines():
        name = rel.rsplit("/", 1)[-1]
        if (rel.count("/") == 1 and name.startswith("test_") and name.endswith(".py")) or \
                (rel.startswith("tests/webui/") and name.endswith(".test.mjs")):
            out.append(rel)
    return sorted(out)


def files_for(area, root=ROOT):
    allf = tracked_tests(root)
    if area == "full":
        return allf
    return [f for f in allf if classify(f) == area]


def git(root, *args):
    return subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True,
                          encoding="utf-8", errors="replace")


def tree_state(root=ROOT):
    """(sha, dirty): the short HEAD and whether a tracked file differs (the register pointer is ignored)."""
    sha = git(root, "rev-parse", "--short=7", "HEAD").stdout.strip()
    st = git(root, "status", "--porcelain", "--untracked-files=no").stdout.splitlines()
    dirty = [row for row in st if row[3:].strip().strip('"') != REGISTER]
    return sha, bool(dirty)


def default_build(root=ROOT, sha=None):
    text = (Path(root) / "src" / "OTGW-firmware" / "version.h").read_text(encoding="utf-8", errors="replace")
    def d(key):
        m = re.search(r"#define _VERSION_" + key + r"\s+(\S+)", text)
        return m.group(1).strip('"') if m else None
    core = "%s.%s.%s" % (d("MAJOR"), d("MINOR"), d("PATCH"))
    pre = d("PRERELEASE")
    return "%s%s+%s" % (core, "-" + pre if pre else "", sha or tree_state(root)[0])


def run_file(rel, timeout, root=ROOT, below_normal=True):
    """Run one test file standalone. Returns dict(file, status, tests, skipped, secs, tail)."""
    path = Path(root) / rel
    if rel.endswith(".mjs"):
        cmd = ["node", "--test", str(path)]
    else:
        cmd = [sys.executable, str(path)]
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1"}
    flags = 0x00004000 if (below_normal and sys.platform == "win32") else 0   # BELOW_NORMAL_PRIORITY_CLASS
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=timeout, env=env, creationflags=flags)
    except subprocess.TimeoutExpired:
        return {"file": rel, "status": "TIMEOUT", "tests": 0, "skipped": 0, "secs": time.time() - t0, "tail": ""}
    except FileNotFoundError as e:
        return {"file": rel, "status": "FAIL", "tests": 0, "skipped": 0, "secs": time.time() - t0, "tail": str(e)}
    out = (p.stdout or "") + (p.stderr or "")
    tests = skipped = 0
    m = re.search(r"^Ran (\d+) tests?", out, re.M)
    if m:
        tests = int(m.group(1))
    else:
        m = re.search(r"^# tests (\d+)", out, re.M)          # node --test summary
        if m:
            tests = int(m.group(1))
    k = re.search(r"skipped=(\d+)", out)
    if k:
        skipped = int(k.group(1))
    else:
        k = re.search(r"^# skipped (\d+)", out, re.M)
        skipped = int(k.group(1)) if k else 0
    status = "OK" if p.returncode == 0 else "FAIL"
    if status == "OK" and tests and skipped >= tests:
        status = "SKIP"
    tail = "\n".join(out.strip().splitlines()[-6:])
    return {"file": rel, "status": status, "tests": tests, "skipped": skipped, "secs": time.time() - t0, "tail": tail}


def run_area(area, root=ROOT, timeout=900, jobs=1, below_normal=True, out=print, only=None):
    files = files_for(area, root)
    if only:
        files = [f for f in files if f.rsplit("/", 1)[-1] in only]
    if not files:
        out("[gate] no files for area %s" % area)
        return [], 0.0
    if area in ("sat", "otd", "webui"):
        jobs = 1                                              # never parallel: the point of the gate
    results = []
    t0 = time.time()
    if jobs <= 1:
        for rel in files:
            r = run_file(rel, timeout, root, below_normal)
            results.append(r)
            out("[gate] %-7s %-60s %4d tests %6.1fs" % (r["status"], rel.split("/", 1)[1], r["tests"], r["secs"]))
    else:
        with cf.ThreadPoolExecutor(max_workers=jobs) as ex:
            for r in ex.map(lambda f: run_file(f, timeout, root, below_normal), files):
                results.append(r)
                out("[gate] %-7s %-60s %4d tests %6.1fs" % (r["status"], r["file"].split("/", 1)[1], r["tests"], r["secs"]))
    return results, time.time() - t0


def totals(results):
    n = lambda s: sum(1 for r in results if r["status"] == s)
    return {"files": len(results), "passed": n("OK"), "failed": n("FAIL") + n("TIMEOUT"), "skipped": n("SKIP"),
            "tests": sum(r["tests"] for r in results)}


def ledger_fact(area, tot, sha, dirty, secs, only=None):
    part = (" PARTIAL (--only %s)" % ",".join(only)) if only else ""
    return ("gate %s%s: files %d passed %d failed %d skipped %d, tests %d, sha %s, tree %s, %.0f s"
            % (area, part, tot["files"], tot["passed"], tot["failed"], tot["skipped"], tot["tests"], sha,
               "DIRTY" if dirty else "clean", secs))


def cmd_area(a):
    root = ROOT
    sha, dirty = tree_state(root)
    if a.list:
        for f in files_for(a.area, root):
            print(f)
        return 0
    if a.area == "full" and dirty and not a.allow_dirty:
        print("[gate] refused: the tree is dirty (tracked files differ from HEAD %s); the full run must name a final "
              "commit. Commit or stash, or give --allow-dirty (the ledger line then says DIRTY)." % sha, file=sys.stderr)
        return 2
    print("[gate] area %s on %s (%s), one file at a time" % (a.area, sha, "DIRTY tree" if dirty else "clean tree"))
    results, secs = run_area(a.area, root, a.timeout, a.jobs, not a.no_below_normal, only=a.only)
    tot = totals(results)
    for r in results:
        if r["status"] in ("FAIL", "TIMEOUT"):
            print("[gate] --- %s %s\n%s" % (r["status"], r["file"], r["tail"]))
    print("[gate] %s: files %d, passed %d, failed %d, skipped %d, tests %d, %.0f s"
          % (a.area, tot["files"], tot["passed"], tot["failed"], tot["skipped"], tot["tests"], secs))
    if not a.no_ledger:
        build = a.build or default_build(root, sha)
        path = buildledger.add(build, a.who, "test", ledger_fact(a.area, tot, sha, dirty, secs, a.only), "scripts/gate.py " + a.area)
        print("[gate] ledger line written to %s" % path if path else
              "[gate] no ledger for build %s: no line written (buildledger open <build> first)" % build)
    return 1 if tot["failed"] else 0


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def cmd_artifact(a):
    path = Path(a.file)
    if not path.is_file():
        print("[gate] artifact not found: %s" % path, file=sys.stderr)
        return 2
    build = a.build
    if not build:
        m = BUILD_NAME_RE.search(path.name)
        if not m:
            print("[gate] cannot read the build name from %s; give --build" % path.name, file=sys.stderr)
            return 2
        build = m.group(1)
    ledger = buildledger.ledger_path(build)
    if not ledger.exists():
        print("[gate] no ledger for build %s (%s)" % (build, ledger), file=sys.stderr)
        return 2
    digest = sha256_of(path)
    text = ledger.read_text(encoding="utf-8", errors="replace")
    tokens = [t for t in buildledger.hex_tokens(text) if len(t) >= 12]
    hit = [t for t in tokens if digest.startswith(t[:64])]
    if hit:
        print("[gate] artifact OK: %s sha256 %s is named in the ledger of %s (as %s)" % (path.name, digest, build, hit[0][:16]))
        return 0
    print("[gate] artifact MISMATCH: %s has sha256 %s; the ledger of %s names no such sha (it names %d hex tokens of 12 or more "
          "characters). This is not the artifact of that build, or the ledger lacks its sha."
          % (path.name, digest, build, len(tokens)), file=sys.stderr)
    return 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for area in AREAS:
        p = sub.add_parser(area)
        p.set_defaults(area=area, func=cmd_area)
        p.add_argument("--build"); p.add_argument("--who", default="otgw-dev")
        p.add_argument("--no-ledger", action="store_true"); p.add_argument("--list", action="store_true")
        p.add_argument("--timeout", type=int, default=900); p.add_argument("--allow-dirty", action="store_true")
        p.add_argument("--jobs", type=int, default=1)
        p.add_argument("--only", action="append", help="run only this file name (repeatable); the ledger line says PARTIAL")
        p.add_argument("--no-below-normal", action="store_true", help="do not lower the priority of the test processes (Windows)")
    p = sub.add_parser("artifact")
    p.set_defaults(func=cmd_artifact)
    p.add_argument("file"); p.add_argument("--build")
    a = ap.parse_args(argv)
    return a.func(a)


if __name__ == "__main__":
    sys.exit(main())
