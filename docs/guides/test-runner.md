# Host test runner

`scripts/run_tests.py` (Python stdlib only) runs the host test suite in parallel.
Every `tests/test_*.py` file and every `test/host/test_*.py` file is started as its own
subprocess (each file already runs standalone with `python tests/test_x.py`), so coverage is
the same as running them one by one, only faster.

The `test/host` files are the MSVC harnesses: each slices real firmware code by anchor into a
`generated/` directory and compiles it with `cl` found through vswhere, so they run on Windows
only (the runner prints a note and leaves them out elsewhere). They sit outside `tests/` for
historical reasons; before TASK-1582 the sweep never ran them and two of them stopped compiling
unnoticed. `--no-host` runs `tests/` alone. `test_dhw_water_meter.py` builds about 40 mutants and
takes several minutes: keep `--timeout` at 600 or more.

```bash
python scripts/run_tests.py                  # all files, 4 in parallel, 600 s timeout each
python scripts/run_tests.py -j 8 --timeout 900
python scripts/run_tests.py sat_pid          # only files whose name contains "sat_pid"
python scripts/run_tests.py --changed        # only tests affected by git diff origin/dev (+ untracked)
python scripts/run_tests.py --changed HEAD~3 --list   # show the selection, do not run
python scripts/run_tests.py --webui          # also node --test tests/webui/*.test.mjs
```

Output is one line per file (`PASS`, `FAILED`, `SKIP`, `TIMEOUT`, seconds), then the last
40 lines of every failing file, then a summary (files, passed, failed, total time).
Exit code is 1 when any file fails or times out. `SKIP` means a file ran zero tests.
The summary counts `skipped files` (ran zero tests) and `skipped tests` (every unittest skip, also in a
file that passed). See "No host C++ compiler" below for what a skipped C++ test means.
A timed-out file is killed together with its child processes (compilers).
Node tests count as `PASS` when the exit code is 0 and the output has `ℹ fail 0`.

## `scripts/gate.py`: one command per area (TASK-3462)

`run_tests.py` is the parallel sweep. `scripts/gate.py` is the gate before a push or a build: the list of tests per
area lives in the script, the files run ONE AT A TIME, and the counts go to the build ledger.

```
python scripts/gate.py sat        # every tests/test_sat_*.py, one at a time (any SATcontrol.ino change)
python scripts/gate.py otd        # every tests/test_otd_*.py, one at a time
python scripts/gate.py webui      # test_webui*.py, test_web_*.py and tests/webui/*.test.mjs (headless Chrome: Chrome run lock)
python scripts/gate.py full       # everything; refuses a dirty tree (--allow-dirty says DIRTY in the ledger line)
python scripts/gate.py artifact build/OTGW-firmware-esp32-combo-<build>.ino.bin   # sha256 against the ledger of that build
```

Each area run prints one result per file and a total, exits non-zero on any failure, and appends one `test` line to
`OTGW-field-data/_builds/<build>.md` (files passed/failed/skipped, test count, git sha, clean or DIRTY tree). A build
without a ledger file gets no line (open it first with `scripts/buildledger.py open <build>`). `--only <file>` runs a
subset and marks the line PARTIAL. A new `tests/test_<family>_*.py` whose family is in no area fails
`tests/test_gate.py` until the family is added to `FULL_ONLY_FAMILIES` in `scripts/gate.py` on purpose.

## `--changed [REF]`

Selects tests from `git diff --name-only REF` (default `origin/dev`, includes uncommitted
edits) plus untracked files. Changes under `docs/`, `backlog/`, `.wolf/`, `.claude/` and
`*.md` are ignored. A test is selected when:

1. the test file itself changed,
2. its source text mentions the basename of a changed file (`SATcontrol.ino`, `v2.js`), or
3. its name shares a word of 4+ letters with the changed file (`otgw_capture.py` selects
   `test_capture_*`).

The runner prints which tests were selected and why. When only docs or task files changed, it runs no test and says
so (TASK-4005); that is not a test result. A script on an ignored path, such as a hook in `.claude/`, does not count
as docs. When nothing maps for another reason, it runs the full suite: look with `--list` first. The selection is a heuristic for fast feedback. Which change needs which tests, and when the full
suite runs, is in one table: `pr-checklist.md`, "What to run, and what not to run again".

Two rules for the selection (TASK-3389):

- **Make it again after every rebase or merge.** Fetch, then run `--changed` against the new `origin/dev`. Never
  reuse a list from before it: other files changed.
- **Read it on the files that really changed.** Every firmware commit also changes the version line at the top of
  many files, and each of those files selects tests. Measured on 2026-12-31 for commit 668b6a48b: 77 changed files
  select 538 of the 795 test files; the 55 files in which only the version line changed select 475 on their own,
  the other 22 select 204. A test that is selected only by a version line is not a reason to run it. The runner
  names the file behind each choice, at most three per test.

## Parallel safety

Tests that compile C++ use their own temporary directories, so they do not collide.
Files that prove to collide are listed in `SERIAL_ONLY` in the script and run one by one
after the pool. See the measurements recorded with the task that introduced the runner.
A file that needs longer than `--timeout` gets its own floor in `MIN_TIMEOUT` (the larger of
the two applies): `test_sat_lowload_contract.py` runs about 644 s and has 1200 s (TASK-1723).

## No host C++ compiler (TASK-3538)

About 80 test files compile firmware code with `g++` or `clang++` and skip themselves when neither is in
PATH (`SkipTest: no host C++ compiler`). A file with one skipped test still reads `PASS`, so a green run on
a machine without a compiler is not C++ coverage. The runner now says so:

- The summary line shows `skipped tests: N` next to `skipped files`.
- When tests were skipped for lack of a compiler it prints a block that starts with
  `!! HOST C++ TESTS SKIPPED: N tests in M files` and lists the files. The reason is read from each
  skip message (compiler, g++, clang, cl or MSVC in the text), through `scripts/skiplog/sitecustomize.py`,
  which the runner puts on `PYTHONPATH` of each test process. No test file needs a change.
- With nothing skipped it prints `host C++ tests: 0 skipped for lack of a compiler`, so the line is never missing.
- `--require-cxx` (or `OTGW_REQUIRE_CXX=1`) turns those skips into exit code 1, for a machine that must have a compiler.
- `python evaluate.py --quick` prints one line saying whether a compiler is in PATH.

Run the C++ tests on a Windows machine without a compiler through WSL (a distribution with `g++` and
`python3` installed; check with `wsl.exe -l -v`). From Git Bash the path conversion must be off, and the
test file is run directly, not through `python3 -m unittest`:

```bash
MSYS2_ARG_CONV_EXCL='*' wsl.exe -e bash -lc "cd /mnt/d/<path to the repo> && python3 tests/test_otd_diyless_pinmap.py"
```

Verified on 2026-12-19: that file ran 7 tests OK in WSL (Ubuntu, g++ 13.3, Python 3.12.3) where the same file
on the Windows host ran 5 and skipped 2. The runner does not start WSL for you.

The `test/host/test_*.py` harnesses build through `host_cxx_build` and also run with g++ (all but the MSVC-only
`test_local_recording_redaction.py`). Five of them rotted unseen until a WSL sweep on 2026-12-20 (TASK-3614), so run
`python scripts/host_cpp_sweep.py` in the test slot before each beta: it runs them one at a time in WSL (or directly on
Linux), prints PASS, FAIL or NEEDS-VS per file and exits 1 when one FAILs. Optional words select files by name.
