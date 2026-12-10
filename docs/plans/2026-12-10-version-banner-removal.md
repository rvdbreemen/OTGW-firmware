# Plan: drop the per-file Version banner (TASK-3388)

Status: plan only. No code, no build and no push until the coordinator gives the freeze slot. It must come after the beta.593 stack has landed and with a coordinator-announced push freeze.

Written 2026-12-10 23:10 by otgw-poc-dev on branch `lane/poc-fieldproof`, base origin/dev 2f75e3807. Source: coordinator plan `opt_plan.md` section C1, and Robert's interactive decision of 2026-12-10 at 23:00, relayed by the coordinator at 23:01: banners "A: laten vallen als één gesequeneerde eenheid".

## 1. What is removed, and what is not

Remove the line `**  Version  : v2.0.0-beta.NNN` from the header comment of every source file. Delete it, do not replace it with a pointer to version.h. `version.h` stays the only version source. The other header lines (`Program`, `Copyright`, `TERMS OF USE`) stay.

Counted on 2f75e3807 with the exact regex that `scripts/autoinc-semver.py` uses (`((\*\*|//)\s*Version\s*:\s*v)(\d+\.\d+\.\d+)(.*)`), over tracked files with the tool's extension list:

| Where | Files | Maintained by a tool today |
|---|---|---|
| `src/OTGW-firmware`, code (`.h .ino .cpp`) | 56 | yes, `autoinc-semver.py` on every bump |
| `src/OTGW-firmware/data/FSexplorer.html` | 1 | yes, same walk (so 57 in total, the coordinator's number) |
| `src/libraries/Platform/src` (`boards.h`, `platform.h`, `platform_esp32.h`) | 3 | no: all three still say `alpha.137`, the tool only walks `src/OTGW-firmware` |

Not touched: `src/OTGW-firmware/safeTimers.h:4` (`**  Version : 1.0.0`, a static library version, not the project banner and not matched by the regex).

## 2. What does NOT read banner text (checked, so it needs no change)

| Reader candidate | Evidence | Result |
|---|---|---|
| `.githooks/pre-commit` bump check | `.githooks/pre-commit:26` greps the staged diff of `version.h` for `_VERSION_PRERELEASE` | unaffected |
| `.githooks/pre-push`, `scripts/check_prerelease_bump.py` | its docstring and `EXEMPT` (`:31`) name `version.h` and `data/version.hash` only | unaffected |
| ADR-027 filesystem mismatch warning | `checklittlefshash()` at `src/OTGW-firmware/helperStuff.ino:1093` compares `/version.hash` with `_VERSION_GITHASH` (`:1108`) | does not read `FSexplorer.html` or any banner |
| Gates that parse `file:line` | `evaluate.py`, `tests/test_sat_bench_scenarios_1412_20.py:209-216` check by function name, other hits are docstrings | no gate compares a cited line number with the source |
| `scripts/discord-post-build.sh:83` | only excludes `version.h` and `data/version.hash` from its "src clean" check | unaffected (simpler afterwards) |

## 3. Every reader of banner text (to change)

Found by `git grep` over src, data, safeboot, tests, scripts, bin, `.githooks`, `.github`, `.claude`, docs, CLAUDE.md, AGENTS.md. Grep for the literal `Version  :` in `data/`, `safeboot/` and `tests/` first: `data/` has one hit (`FSexplorer.html:4`), `safeboot/` none, `tests/` only `test_rebump_range.py`.

| # | File and line | What it does with the banner | Change |
|---|---|---|---|
| 1 | `scripts/autoinc-semver.py:179-240` `extract_version_from_file`, `update_version_in_file` | regex read and rewrite of the banner | delete both |
| 2 | `scripts/autoinc-semver.py:265-335` `update_files`, `:392` `ext_list`, `:395-427` mismatch scan and the call at `:426`, `:483` `--update-all` | walks `src/OTGW-firmware` and rewrites banners; `build.py` and `platformio_version.py` run it without `--update-all`, and the mismatch scan then rewrites banners on a plain build | delete the walk and the scan; keep the `version.h` and `data/version.hash` update and `--print-updated` (prints those two paths) |
| 3 | `bin/bump-prerelease.sh:21-23` | passes `--update-all`, stages every printed path | drop the flag and the comment; staging loop stays and now stages two files |
| 4 | `bin/rebump-range.sh:7-33`, `:77-89` `filter_real`, `:172-180` consistency warning | treats the banner line as version churn when comparing a replayed commit with the original; warns on mixed banners | drop `BANNER_RE`, the banner branch of `filter_real` and the consistency block; `version.h` and `version.hash` churn handling stays |
| 5 | `tests/test_rebump_range.py:104`, `:250`, `:260` | fixture writes banner files and asserts `Version  : v2.0.0-beta.N` in them | fixture without banners, assert `version.h` and `data/version.hash` only |
| 6 | `scripts/docs-scope-2x.sh:82-112` | skips files whose only change is the banner (`BANNER_ONLY`) | delete the banner-only branch and the counter |
| 7 | `.gitattributes:13-14` | `merge=ours` for `version.h` and `version.hash` | delete (see section 4, experiment) |
| 8 | `docs/guides/versioning-policy.md:21-30` | "syncs ALL version banners", "~43 banner updates" | rewrite to version.h and version.hash only |
| 9 | `scripts/README.md:5-34` | documents banner propagation and `--update-all` | rewrite |
| 10 | `docs/process/RELEASE_PROCESS.md:197,251,369,378` | "file header comments show the correct version", "propagates to file headers" | rewrite |
| 11 | `docs/guides/agent-build-and-bench.md:14,18` | review gate: "a banner-only bump of many files is expected", "the banners agree" | rewrite to "version.h and data/version.hash only" |
| 12 | `.claude/skills/beta-release-2x/SKILL.md:188-192` | `autoinc-semver.py ... --update-all --print-updated`, stage each listed file, FSexplorer.html by name | drop the flag, the list is `version.h` and `data/version.hash`, drop the FSexplorer.html note |
| 13 | `.claude/skills/release-2x/SKILL.md:125,237` | same call twice (production commit and next cycle) | drop `--update-all` |
| 14 | `.claude/skills/update-docs-2x/SKILL.md:19,68` | "every commit rewrites ~49 banners: banner-only files are skipped" | delete both statements |
| 15 | `.claude/commands/check_otgw_issues.md:242` | `autoinc-semver.py ... --update-all --increment-build 0` | drop `--update-all` |
| 16 | `CLAUDE.md:173` (outside the AGENT-CORE block, so no three-file sync) | "which stages every banner it touched" | "which stages version.h and data/version.hash"; line count unchanged (`tests/test_claude_md_core.py` budget) |
| 17 | `docs/process/directive-changelog.md` | records dated maintainer directives | add one line for 2026-12-10 23:00 |

Looked at and left alone: `.claude/.vscode/arduino.json:5` (legacy IDE prebuild, calls another tool), `.github/actions/build/action.yml:14` (the CI action calls `autoinc-semver.py --filename version.h` without `--update-all`; dev has no release CI, and the 1.x line keeps its own copy of the scripts), the many `autoinc-semver` mentions in `docs/superpowers/*`, `docs/archive/*`, `.full-review/*` (history, not instructions).

## 4. Findings that change the task text

1. **`data/version.hash` still changes on every bump.** It lives in the LittleFS image and holds the githash. Removing the banner only stops `FSexplorer.html` from changing; a bump-only commit still changes two files, `version.h` and `data/version.hash` (the coordinator plan's "a bump no longer changes the filesystem image" is therefore not true). TASK-3388 AC4 was corrected to say this.
2. **The result is a different binary.** The debug macros print `__LINE__` (`src/OTGW-firmware/debugStuff.h:91,95,97,125`), so deleting one header line in 57 files changes constants in the image and every `(NNNN)` line number in telnet debug text. `scripts/buildledger.py:165` lists `src/` in `SAME_BINARY_PATHS`: this build needs its own bench and soak line in the ledger, or Robert's quoted waiver. Decision for Robert, section 7, question B. Coordinator rule, 2026-12-10 23:16: banner removal is its own build with its own bench and soak line, never bundled with a behaviour change; no other `src/` commit is in that build (AC9 of TASK-3388).
3. **`file:line` citations drift by one line** in the 59 files. 5373 lines holding a `file:line` reference sit in 288 tracked non-backlog files (docs, skills, rules, CLAUDE.md). No gate checks them against the source. Recommendation: no mass rewrite; citations name a commit or build already, and the SAT rule says to open the location in the current session before citing it. Task notes and register entries are history.
4. **`merge=ours` is dead.** `git config merge.ours.driver` is empty here. Experiment in a temp repo (`.gitattributes` with `x merge=ours`, no driver, two conflicting commits): `git merge` printed `CONFLICT (content): Merge conflict in x` and wrote the default conflict markers. The attribute does nothing, so deleting the two lines changes no behaviour.
5. **A plain build already rewrites banners.** `build.py:719` and `platformio_version.py:47` run `autoinc-semver.py` without `--update-all`, but its mismatch scan (`:395-421`) then rewrites all banners when one differs from `version.h`. After the unit nothing in a build touches source files.

## 5. Sequence: one unit, five steps, each ends green before the next starts

All steps are local commits in one lane; one push slot at the end; each commit stands on its own (hooks: own bump per `src/` commit, task file staged).

- **Step 0, before the freeze (read only).** Re-run the counts on the then-current origin/dev (57 and 3). List in-flight lanes that touch `src/`: after the push each must restack once with `bin/rebump-range.sh` (its `-X ours` resolves a banner hunk to the base side, which after this unit has no banner, so the line simply stays deleted). Evidence: `git worktree list`, `git diff --stat origin/dev...<lane>`.
- **Step 1, tools and tests tolerate both trees.** Rewrite `tests/test_rebump_range.py` to a banner-free fixture and make the bump tools pass on a tree with banners and on one without. Red: the old test on a banner-free tree fails at `:250` and `:260` (asserts `Version  :`). Green: new test on both fixtures. No firmware file touched, so no bump.
- **Step 2, delete the banner lines.** One scripted commit (a small Python script run once, not committed): remove exactly the matched line in the 57 + 3 files. Checks: `git diff --numstat` shows `0 1` for each of the 60 files and nothing else; `git grep -c` of the banner pattern over `src` is 60 before and 0 after; `git diff -w --stat` shows no other change. Own bump through `bin/bump-prerelease.sh` (which, still unchanged here, stages up to 59 files; the script is fixed in step 3).
- **Step 3, remove the banner code in the tools.** Items 1-4 and 6-7 of section 3. Tests: `test_rebump_range.py`, a new small test that `autoinc-semver.py --prerelease beta.N --print-updated` on a banner-free tree prints exactly `version.h` and `data/version.hash`, `check_prerelease_bump.py --range` on a replay of the step 2 commit. `--update-all` is removed (recommendation, question A).
- **Step 4, docs and skills.** Items 8-17 of section 3.
- **Step 5, build and bench.** Own build, no other `src/` commit in it. Announce first, one esp32-combo build at the final commit (machine-wide lock, `OTGW_BUILD_JOBS=2`, commit charge < 82 %). Binary check beyond the version: compare `.text`, `.rodata` and `.data` section sizes of the image before and after on the same base, expecting a small drift only from `__LINE__` constants. Bench-tester: device reports the same `_VERSION_PRERELEASE` and githash as `version.h`, `/version.hash` matches (`checklittlefshash()` silent), and `FSexplorer.html` in the image has no banner line. Evidence goes into the build ledger.

Gates every step: `python evaluate.py --quick` no new FAIL, `python scripts/run_tests.py` green (full suite at step 3 because `scripts/autoinc-semver.py` and `bin/` are shared tooling), rebase onto origin/dev before the build, no `git add -A`.

## 6. Rollback

All five steps are local until one push. If the build or the bench fails, nothing is pushed and the lane is dropped. After the push, `git revert` of the five commits in reverse order restores banners (their text is in the step 2 diff).

## 7. Questions to Robert, through the coordinator (one per DM)

- **A. Keep `--update-all` as a no-op, or remove it?** Recommendation: remove. Every caller is listed in section 3 (items 3, 12, 13, 15) and a call that still passes it then fails loudly instead of doing nothing. Consequence if kept: five callers need no change now, but the flag stays as dead code.
- **B. New binary after the unit: soak, or waiver?** The change is comment lines only, but `__LINE__` moves in debug text, and the ledger rule says a different binary than the soaked one needs its own soak line or your quoted waiver. Recommendation: the usual bench OTA plus a short soak, because that is cheap next to arguing a waiver; a waiver is acceptable if you want it faster, with the text "binary differs only in __LINE__ constants of debug lines".

## 8. Not verified

- No file was changed to test the tools; every statement about what the tools do comes from reading them (`file:line` above).
- `.wolf/` hooks, the Claude hooks under `.claude/hooks/` and `other-projects/` were not read for banner use beyond the grep scope above.
- The 1.x line (`otgw-1.x.x`) keeps its own scripts and banners; effects on it were not examined and nothing here is to be ported.
- Whether a freshly built image differs from the old one only in `__LINE__`-derived constants is a plan for step 5, not a result.
- The count 5373 is a count of lines (not citations) matching `name.(ino|h|cpp):digits`, not a count of stale citations; AC7 of TASK-3388 says "citations" and means these lines.
