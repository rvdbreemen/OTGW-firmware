#!/usr/bin/env python3
"""Parallel host test runner (stdlib only).

Runs every tests/test_*.py and every test/host/test_*.py (the MSVC harnesses that compile
sliced firmware sources; Windows only) as its own subprocess (each file runs standalone),
N at a time, with a per-file timeout. See docs/guides/test-runner.md.

    python scripts/run_tests.py                 # full suite, 4 parallel
    python scripts/run_tests.py --no-host       # tests/ only, without the test/host harnesses
    python scripts/run_tests.py -j 8 --timeout 900
    python scripts/run_tests.py --changed       # only tests affected vs origin/dev
    python scripts/run_tests.py --changed HEAD~3 --list
    python scripts/run_tests.py --webui         # plus node --test tests/webui/*.test.mjs

Exit code: 0 when every selected file passed or was skipped, 1 otherwise.
"""
import argparse
import concurrent.futures as cf
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = ROOT / "tests"
WEBUI = TESTS / "webui"
HOST = ROOT / "test" / "host"   # compiled with MSVC through vswhere: Windows only
# TASK-3538: scripts/skiplog/sitecustomize.py logs the reason of every unittest skip, so the runner can count
# skipped tests and name those skipped for lack of a host C++ compiler.
SKIPLOG_DIR = ROOT / "scripts" / "skiplog"
COMPILER_SKIP_RE = re.compile(r"compiler|g\+\+|clang|\bcl\b|msvc", re.I)

# Files that must not run inside the parallel pool; they run serially after it.
# Fill in with a reason when a file proves to collide in parallel (see the doc).
SERIAL_ONLY = {
    # "test_example.py": "reason",
    # TASK-1723: drives headless Chrome with fixed waits; under -j 4 the browser starves and a
    # check times out (seen by system32-78). Alone it passes 5/5.
    "otd-mode-running-note.test.mjs": "headless Chrome timing under a loaded pool",
    # TASK-1723: its local HTTP servers time out under -j 4 (test_busy_page_is_retried,
    # urlopen timed out, seen by otgw-firmware-6b); standalone 20/20.
    "test_ota_flash.py": "local-server timeouts under a loaded pool",
    # 2026-12-03 full run -j 4 while other sessions built and tested: 520.0 s timeout in the pool (12 tests with real waits and retries);
    # alone it passes (274 s under load, 147 s in a quiet family run).
    "test_flash_migrate_restore_retry.py": "real waits and retries starve under a loaded pool",
    # TASK-1723, full run -j 2 on 2026-11-08 (other builds on the machine): these failed or timed out
    # in the pool and pass alone (refresh_storm 39 OK in 120 s vs 596 s and 14 failures pooled; the
    # three headless-Chrome pages 1/1 alone vs 600 s timeouts pooled).
    "test_refresh_storm.py": "timing assertions under a loaded pool",
    "room-tile-sat-target.test.mjs": "headless Chrome timing under a loaded pool",
    "settings-reboot-badge.test.mjs": "headless Chrome timing under a loaded pool",
    "v2-settings-sat-followups.test.mjs": "headless Chrome timing under a loaded pool",
}

# Files that need longer than --timeout; their timeout is the larger of the two.
# TASK-1723: test_sat_lowload_contract runs its full simulation matrix in about 644 s.
MIN_TIMEOUT = {
    "test_sat_lowload_contract.py": 1200,
    # TASK-1853: about 40 serial MSVC mutant builds; 1500 s alone to RESULT: PASS (d3, 2026-11-12).
    "test_dhw_water_meter.py": 1800,
    # TASK-3020: the tuner convergence simulations ran past 900 s on the NAS (g++, -j 2), 33 s on the laptop (MSVC).
    "test_sat_tuner_convergence.py": 2400,
    # TASK-3870: 21 cases that wait for the timers of the page; 655 s for 22 cases on the laptop (2026-12-26).
    "registration-3835.test.mjs": 1200,
    # TASK-3789: 72 cases, 36 per script, about 20 s each on the laptop under load (30 of 66 in 600 s, 2026-12-30).
    "test_flash_unfinished_update_3789.py": 2700,
}

# Words too generic to link a changed file to a test by name.
GENERIC_WORDS = {"test", "tests", "src", "firmware", "otgw", "main", "index",
                 "data", "docs", "script", "scripts", "build", "readme"}
# Changed paths that never influence host tests.
IGNORED_PREFIXES = ("backlog/", ".wolf/", ".claude/", "docs/", "graphify-out/")
IGNORED_SUFFIXES = (".md",)
# TASK-4005: a script on an ignored path (a hook in .claude/, a script in docs/evidence/) is not a document.
CODE_SUFFIXES = (".py", ".sh", ".js", ".mjs", ".cjs", ".ps1", ".bat", ".cmd")


def kill_tree(proc):
    """Kill a process and its children (compilers started by a test)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            proc.kill()
    except Exception:
        pass


def run_one(cmd, timeout, skiplog=None):
    """Run cmd; return (rc or None on timeout, output, seconds). skiplog: a file that collects skip reasons."""
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
    if skiplog:
        env["OTGW_SKIPLOG"] = str(skiplog)
        env["PYTHONPATH"] = str(SKIPLOG_DIR) + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    t0 = time.time()
    proc = subprocess.Popen(cmd, cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    try:
        out, _ = proc.communicate(timeout=timeout)
        rc = proc.returncode
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        try:
            out, _ = proc.communicate(timeout=10)
        except Exception:
            out = b""
        rc = None
    return rc, out.decode("utf-8", "replace"), time.time() - t0


def classify_py(rc, out):
    if rc is None:
        return "TIMEOUT"
    if rc != 0:
        return "FAILED"
    m = re.search(r"^Ran (\d+) tests?", out, re.M)
    if m and int(m.group(1)) == 0:
        return "SKIP"
    if re.search(r"^(SKIP|SKIPPED)\b", out.strip(), re.M) and not m:
        return "SKIP"
    # TASK-1872: only unittest's own summary counts ("FAILED (failures=1)", "FAILED (errors=2)"),
    # not any line starting with FAILED: a C++ harness inside a passing test may print
    # "FAILED (4 failure(s))" for a mutant that is meant to fail (test_stream_real_cbuf.py).
    if re.search(r"^FAILED \((?:failures|errors|unexpected successes)=", out, re.M):
        return "FAILED"
    return "PASS"


def classify_node(rc, out):
    if rc is None:
        return "TIMEOUT"
    if rc == 0 and re.search(r"(ℹ|#)\s*fail 0", out):
        return "PASS"
    return "FAILED"


def read_skips(path):
    """Skip reasons logged by scripts/skiplog/sitecustomize.py for one test file (one per skipped test)."""
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return [ln.rstrip("\n") for ln in fh if ln.strip()]
    except OSError:
        return []


def is_compiler_skip(reason):
    return bool(COMPILER_SKIP_RE.search(reason))


def skip_report(skips, require_cxx, rel):
    """(lines to print, exit code contribution) for the skipped-tests part of the summary.
    skips: {test path: [reason, ...]}. Never silent (TASK-3538): one line also when nothing was skipped."""
    total = sum(len(v) for v in skips.values())
    cxx = {t: [r for r in v if is_compiler_skip(r)] for t, v in skips.items()}
    cxx = {t: v for t, v in cxx.items() if v}
    n_cxx = sum(len(v) for v in cxx.values())
    lines = []
    if not n_cxx:
        lines.append(f"host C++ tests: 0 skipped for lack of a compiler  (all skipped tests: {total})")
        return lines, 0
    lines.append("")
    lines.append(f"!! HOST C++ TESTS SKIPPED: {n_cxx} tests in {len(cxx)} files had no host C++ compiler.")
    lines.append("!! A green run here does NOT prove them. Run them with g++/clang++ or in WSL "
                 "(docs/guides/test-runner.md, section 'No host C++ compiler').")
    for t, v in sorted(cxx.items(), key=lambda kv: rel(kv[0])):
        lines.append(f"!!   {rel(t)}  ({len(v)})")
    if require_cxx:
        lines.append(f"FAIL: --require-cxx given and {n_cxx} tests were skipped for lack of a compiler")
        return lines, 1
    return lines, 0


def detail_py(out):
    m = re.search(r"^Ran (\d+) tests?", out, re.M)
    s = f"{m.group(1)} tests" if m else ""
    k = re.search(r"skipped=(\d+)", out)
    return s + (f", skipped={k.group(1)}" if k else "")


def git_lines(*args):
    # quotepath off: otherwise a name with an accent comes back in quotes and matches no prefix or suffix.
    r = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=str(ROOT), capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise SystemExit(f"git {' '.join(args)} failed: {r.stderr.strip()}")
    return [l.strip().replace("\\", "/") for l in r.stdout.splitlines() if l.strip()]


def words(name):
    return {w for w in re.split(r"[^a-z0-9]+", name.lower())
            if len(w) >= 4 and w not in GENERIC_WORDS and not w.isdigit()}


def is_ignored(path):
    return path.startswith(IGNORED_PREFIXES) or path.endswith(IGNORED_SUFFIXES)


def is_doc(path):
    if path.endswith(IGNORED_SUFFIXES):
        return True
    return is_ignored(path) and not path.startswith(".claude/") and not path.endswith(CODE_SUFFIXES)


def select_changed(ref, py_tests, mjs_tests):
    """Return (changed files that count, {test: reasons}, number of files when only docs changed, else 0)."""
    changed = set(git_lines("diff", "--name-only", ref))
    changed |= set(git_lines("ls-files", "--others", "--exclude-standard"))
    docs_only = len(changed) if all(is_doc(c) for c in changed) else 0
    changed = {c for c in changed if not is_ignored(c)}
    why = {}
    texts = {}
    for t in list(py_tests) + list(mjs_tests):
        try:
            texts[t] = t.read_text(encoding="utf-8", errors="replace")
        except OSError:
            texts[t] = ""
    for t in list(py_tests) + list(mjs_tests):
        rel = t.relative_to(ROOT).as_posix()
        reasons = []
        if rel in changed:
            reasons.append("test itself changed")
        t_words = words(t.stem)
        for c in sorted(changed):
            base = os.path.basename(c)
            if rel == c:
                continue
            if base in texts[t]:
                reasons.append(f"mentions {base}")
            else:
                shared = t_words & words(Path(c).stem)
                if shared:
                    reasons.append(f"name shares '{sorted(shared)[0]}' with {base}")
        if reasons:
            why[t] = reasons
    return changed, why, docs_only


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("-j", "--jobs", type=int, default=4, help="parallel files (default 4)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per file (default 600)")
    ap.add_argument("--changed", nargs="?", const="origin/dev", metavar="REF",
                    help="only tests affected by git diff REF (default origin/dev) + untracked")
    ap.add_argument("--webui", action="store_true", help="also run node --test tests/webui/*.test.mjs")
    ap.add_argument("--no-host", action="store_true", help="leave out the test/host/test_*.py harnesses")
    ap.add_argument("--host-gxx", action="store_true",
                    help="also run the test/host harnesses on a non-Windows host with g++/clang++ (TASK-3020)")
    ap.add_argument("--list", action="store_true", help="print the selection, do not run")
    ap.add_argument("--require-cxx", action="store_true",
                    help="exit 1 when any test was skipped for lack of a host C++ compiler "
                         "(also OTGW_REQUIRE_CXX=1) (TASK-3538)")
    ap.add_argument("--tests-dir", default=None, help=argparse.SUPPRESS)   # fixture directory for the runner's own test
    ap.add_argument("pattern", nargs="*", help="optional substrings to restrict test file names")
    a = ap.parse_args()

    # TASK-1725: an empty submodule directory (a worktree made without the post-checkout hook) breaks
    # the host harnesses with a missing OpenTherm.h; say which submodule and how to fix it instead.
    sys.path.insert(0, str(ROOT / "scripts"))
    import submodule_check
    if not a.list:
        submodule_check.check(ROOT, submodule_check.BUILD, {"other-projects": submodule_check.SUBMODULES["other-projects"]})

    tests_dir = Path(a.tests_dir).resolve() if a.tests_dir else TESTS
    py_tests = sorted(tests_dir.glob("test_*.py"))
    if a.no_host or a.tests_dir:
        a.no_host = True
    if not a.no_host:
        # TASK-3020: the test/host harnesses build with g++/clang++ too (host_cxx_build); on a non-Windows host they
        # run with --host-gxx or OTGW_HOST_GXX=1 until the NAS run is green for all of them, then this becomes default.
        host_gxx = a.host_gxx or os.environ.get("OTGW_HOST_GXX") == "1"
        if os.name == "nt" or (host_gxx and (shutil.which("g++") or shutil.which("clang++"))):
            py_tests += sorted(HOST.glob("test_*.py"))
        elif host_gxx:
            print("note: --host-gxx given but no g++/clang++ found; test/host harnesses left out", file=sys.stderr)
        else:
            print("note: test/host harnesses left out on this host (use --host-gxx to run them with g++)", file=sys.stderr)
    mjs_tests = sorted(WEBUI.glob("*.test.mjs")) if a.webui else []
    if a.pattern:
        py_tests = [t for t in py_tests if any(p in t.name for p in a.pattern)]
        mjs_tests = [t for t in mjs_tests if any(p in t.name for p in a.pattern)]

    if a.changed:
        changed, why, docs_only = select_changed(a.changed, py_tests, mjs_tests)
        print(f"changed files vs {a.changed} (+untracked, docs/backlog ignored): {len(changed)}")
        if why:
            for t, rs in why.items():
                print(f"  select {t.name}: {'; '.join(rs[:3])}")
            py_tests = [t for t in py_tests if t in why]
            mjs_tests = [t for t in mjs_tests if t in why]
        elif docs_only:
            py_tests, mjs_tests = [], []
            print(f"  only docs changed ({docs_only} files): no tests run. The checks for docs are in "
                  "docs/guides/pr-checklist.md, \"What to run, and what not to run again\"")
        else:
            print("  nothing maps to a test: running the full suite")

    jobs = [("py", t) for t in py_tests] + [("mjs", t) for t in mjs_tests]
    if a.list:
        for _, t in jobs:
            print(t.relative_to(ROOT).as_posix())
        print(f"{len(jobs)} files selected")
        return 0
    if not jobs:
        print("no tests selected")
        return 0
    if any(k == "mjs" for k, _ in jobs) and not shutil_which("node"):
        print("node not found on PATH; cannot run --webui tests", file=sys.stderr)
        return 1

    # TASK-1765: the web UI harness caps concurrent test Chromes machine-wide (default 1); let it
    # run as many as this pool runs files, unless the caller set the cap. run_one copies os.environ.
    os.environ.setdefault("OTGW_WEBUI_MAX_CHROME", str(max(1, a.jobs)))
    pool_jobs = [j for j in jobs if j[1].name not in SERIAL_ONLY]
    serial_jobs = [j for j in jobs if j[1].name in SERIAL_ONLY]
    results = []
    skips = {}

    def rel(t):
        try:
            return Path(t).relative_to(ROOT).as_posix()
        except ValueError:
            return str(t)

    def work(job):
        kind, t = job
        cmd = ([sys.executable, str(t)] if kind == "py"
               else ["node", "--test", str(t)])
        fd, logpath = tempfile.mkstemp(prefix="otgw-skiplog-", suffix=".txt")
        os.close(fd)
        try:
            rc, out, secs = run_one(cmd, max(a.timeout, MIN_TIMEOUT.get(t.name, 0)),
                                    skiplog=logpath if kind == "py" else None)
            reasons = read_skips(logpath) if kind == "py" else []
        finally:
            try:
                os.unlink(logpath)
            except OSError:
                pass
        if reasons:
            skips[t] = reasons
        status = classify_py(rc, out) if kind == "py" else classify_node(rc, out)
        return t, status, secs, out, (detail_py(out) if kind == "py" else "")

    def report(r):
        t, status, secs, _, det = r
        print(f"{status:<8} {secs:7.1f}s  {rel(t)}"
              + (f"  ({det})" if det else ""), flush=True)
        results.append(r)

    t0 = time.time()
    with cf.ThreadPoolExecutor(max_workers=max(1, a.jobs)) as ex:
        for fut in cf.as_completed([ex.submit(work, j) for j in pool_jobs]):
            report(fut.result())
    for j in serial_jobs:
        report(work(j))
    total = time.time() - t0

    bad = [r for r in results if r[1] in ("FAILED", "TIMEOUT")]
    for t, status, secs, out, _ in sorted(bad, key=lambda r: r[0].name):
        print(f"\n===== {status}: {rel(t)} (last 40 lines) =====")
        print("\n".join(out.splitlines()[-40:]))
        if status == "TIMEOUT":
            # TASK-1853: a cut-off run has no verdict; a FAIL line above may be a mutant's intended failure.
            print(f"INCOMPLETE: cut off after {secs:.0f} s before the test printed its verdict")
    n = lambda s: sum(1 for r in results if r[1] == s)
    print(f"\nfiles: {len(results)}  passed: {n('PASS')}  failed: {n('FAILED')}  "
          f"timeout: {n('TIMEOUT')}  skipped files: {n('SKIP')}  "
          f"skipped tests: {sum(len(v) for v in skips.values())}  total time: {total:.1f}s  (-j {a.jobs})")
    lines, skip_rc = skip_report(skips, a.require_cxx or os.environ.get("OTGW_REQUIRE_CXX") == "1", rel)
    print("\n".join(lines))
    return 1 if (bad or skip_rc) else 0


def shutil_which(name):
    import shutil
    return shutil.which(name)


if __name__ == "__main__":
    sys.exit(main())
