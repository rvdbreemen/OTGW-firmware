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

## `--changed [REF]`

Selects tests from `git diff --name-only REF` (default `origin/dev`, includes uncommitted
edits) plus untracked files. Changes under `docs/`, `backlog/`, `.wolf/`, `.claude/` and
`*.md` are ignored. A test is selected when:

1. the test file itself changed,
2. its source text mentions the basename of a changed file (`SATcontrol.ino`, `v2.js`), or
3. its name shares a word of 4+ letters with the changed file (`otgw_capture.py` selects
   `test_capture_*`).

The runner prints which tests were selected and why. When nothing maps, it runs the full
suite. The selection is a heuristic for fast feedback: run the full suite before a push.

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
on the Windows host ran 5 and skipped 2. The `test/host` MSVC harnesses stay Windows only; the runner does not
start WSL for you.
