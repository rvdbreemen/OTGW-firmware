---
id: TASK-3435
title: CI builds esp32-combo fully via build.py, proof run on a throwaway branch
status: Done
assignee:
  - '@claude'
created_date: '2026-12-12T12:48:57Z'
updated_date: '2026-12-22T08:56:17Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1320000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Option B of the CI build offload memo (OTGW-field-data/_comms/ci_build_offload_memo_2026-12-12.md, step 2 and 3). Robert 2026-12-12: yes to a throwaway branch with a CI workflow, two runs, then delete (DM 1581290132735004703); direction B (DM 1581288694428598303). One new workflow file triggered only by push on the proof branch lane/ci-proof-3435 runs ./build.sh on ubuntu-latest. Pass if the full build/ file set appears and the githash in the zip name equals the commit. No secrets, no release, no tag, no new cache save, no local build.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Workflow file .github/workflows/ci-proof-build.yml is the only changed file on the branch; coordinator saw the file and diff stat before the push
- [x] #2 Run 1 (cold) green: build.sh exit 0, full build/ set plus SHA256SUMS uploaded as an artifact with retention-days 3; duration per step recorded
- [ ] #3 Run 2 (empty commit push) green; cold vs warm duration recorded
- [ ] #4 File list of the CI artifact compared with a local build of the same commit (names and sizes); hashes expected to differ (build stamps date and time); githash in the zip name equals the pushed commit
- [ ] #5 Remote branch lane/ci-proof-3435 and the worktree deleted; run logs and artifact list kept in OTGW-field-data
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-16 (Robert decision A: lane branch first, CI builds, bench-tester tests the CI artifact, then dev). One new push workflow on lane/** and dev runs build.sh --no-archive on ubuntu-latest as proven on 12 Dec, uploads the whole build/ set plus SHA256SUMS as one artifact named by commit sha. The bench-tester fetches it with gh run download and puts githash and sha256 in the ledger. Local build.bat stays as iteration and fallback. Details (a) to (e) are in the notes of 16 Dec; full text in OTGW-poc-dev-evidence/2026-12-16/ci_build_plan_TASK-3435.md. No workflow edit and no push yet.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Proof 2026-12-12 on throwaway branch ci-proof/TASK-3435-20261212 (one file, 148 lines, push trigger ci-proof only, read-only token, no cache). Run 1 id 48977516629: success, cold 4 min 50 s (venv 7 s, pio pkg install 95 s, ./build.sh --no-archive 173 s exit 0). Run 2 id 48978094746 (one push of two empty commits started exactly one run, head only): success, 5 min 25 s (install 105 s, build 195 s). Both runs cold by design, no warm number measured.

Output check, both runs: 13 of 13 expected esp32-combo files OK, flash zip 6,984,197 B and 6,984,135 B (Discord limit 10 MB), githash in zip name equals commit, RTC layout check OK line present. Run 1 artifact downloaded: 15 files, 9 names with plus sign intact, 13 of 13 sha256 equal the run SHA256SUMS. ino.bin same size 2,291,984 B in both runs but different sha256, as expected (githash and build time are stamped).

Findings: (a) build.py prints WARNING mklittlefs not found yet at start and skips the LittleFS minimum-size line in CI (package tool-mklittlefs is installed only during the build); patch_pio_libs looks for mklittlefs.exe only; both harmless, littlefs.bin is 655,360 B as locally. (b) git status after the build shows settingsHelpGz.h modified: scripts/webui_pages.py gzip_bytes uses level 9 mtime 0 (no timestamp); local Python 3.12.9 zlib 1.3.1 regenerates it byte-identical to the committed file, Python 3.14.2 with zlib-ng gives a different settingsHelpGz.h and an identical otgwSimulationFixtureZ.h, the same pattern as CI. So the bytes depend on the deflate implementation; the CI zlib version was not printed (hypothesis for CI). A CI that builds from a clean checkout must not treat that header as a clean-tree check. (c) ~/.platformio is 5.0 GB after the build, so a cache of it would not fit the repository cache limit of 10 GB next to the existing entry; decide the cache design before moving CI to build.py.

Cleanup done: remote branch deleted, worktree and local branch removed, no workflow change on dev. Evidence and logs: OTGW-field-data/_ci_proof/ (SUMMARY.md, both full run logs, artifact_run1). Not verified: same-commit local byte comparison (not needed, hashes differ by design), CI zlib version, behaviour of a CI-built binary on a device. Acceptance criteria are not ticked by me: coordinator decides.

2026-12-16 otgw-poc-dev CI plan. ## Facts the plan rests on (verified in this session unless marked)
- build.yml on origin/dev b600c9e57 runs `pio run -e esp32-combo` (push to dev with paths-ignore docs/**, backlog/**, .claude/**, **/*.md; PRs to dev, 1.4.*, 1.5.*, feature-dev-*, release/**) and uploads only .pio/build/esp32-combo/firmware.bin.
- Proof run 1 (id 48977516629, head 82574d322) and run 2 (id 48978094746, head 6023a0080), ./build.sh --no-archive on ubuntu-latest, python 3.11, platformio 6.1.19, no cache: both success, 4 min 50 s and 5 min 25 s wall (venv 7 s, pio pkg install 95 and 105 s, build.sh 173 and 195 s), 13 of 13 expected files, flash zip 6,984,197 B, githash in the zip name equals the commit, artifact 15 files 27.5 MB, 13 of 13 sha256 equal the run's SHA256SUMS after `gh run download`.
- Image: ubuntu26 release 20261129.15 ("Hosted Compute Agent"). Disk after build: ~/.platformio 5.0 GB, .pio 136 MB.
- One push of two commits started one run, for the head commit only.

2026-12-16 otgw-poc-dev CI plan. ## (a) What build.py produces and what CI must upload
build/ holds, per the proof artifact (names with the plus sign intact): `OTGW-firmware-esp32-combo-<ver>+<hash7>.ino.bin` (2.29 MB), `.littlefs.bin` (655,360 B), `.elf` (27.4 MB, needed for crash decode and the RTC layout check of ADR-239), `-merged.bin`, `-merged-full.bin`, `-migrate-0x0.bin`, `-migrate-rest.bin`, `-flash.zip` (6.98 MB, under Discord's 10 MB), `OTGW-safeboot-<ver>+<hash7>.bin`, `esp32-combo-bootloader.bin`, `esp32-combo-partitions.bin`, `flash_otgw.bat`, `flash_otgw.sh`, plus `SHA256SUMS` made in CI and `logs/ci-timestamped.log`.
Proposal: CI uploads the whole build/ directory as ONE artifact named `otgw-esp32-combo-<full 40 char commit sha>` (the proof used `ci-proof-build-<sha>`), with SHA256SUMS inside. Retention 14 days for lane builds (the proof used 3; a bench cycle plus a soak needs days; the 90 day default is longer than needed). Dev pushes: same artifact, so the soaked file and the released file can be the same file. Do not upload the .pio directory.
Open: repository artifact quota and the current usage are not read (a 27.5 MB artifact per push times the number of lane pushes per day is the load).

2026-12-16 otgw-poc-dev CI plan. ## (b) Does build.py run on ubuntu-latest, in time and RAM
Yes, proven twice: exit 0, 13 of 13 files, 4 min 50 s and 5 min 25 s cold with no cache. The cold numbers include the platform install, so a cache only saves about 95 to 105 s. Runner size (4 vCPU, 16 GB) is from the GitHub docs as quoted in the memo, not read from the proof log; peak RAM during the build was not logged, so I cannot say the margin. Known harmless findings: build.py prints "mklittlefs not found yet" at the start and skips the LittleFS minimum size line in CI (littlefs.bin is 655,360 B as locally); settingsHelpGz.h is regenerated byte-different by CI's zlib (Python 3.11) than by local Python 3.12 (a tracked file, not committed, not part of a push); the CI binary has not been run on a device (that is the first bench run, AC below).
Cannot know: peak RAM, behaviour when the repository Actions cache stays at its limit (the proof ran without a cache), a failure of the external downloads at build time (pioarduino platform zip, AceTime tag; not mirrored), runner queueing, cost beyond "free for public repositories" (docs, not verified).

2026-12-16 otgw-poc-dev CI plan. ## (c) Trigger so a lane push builds, docs-only pushes do not
New workflow (proposal ci-build.yml; build.yml stays or is folded in, coordinator's choice) with `on: push: branches: ["lane/**", dev]` and the same paths-ignore as build.yml (docs/**, backlog/**, .claude/**, **/*.md). A push builds the head commit only (proof). `permissions: contents: read`, no secrets, no pull_request_target. `concurrency` group per ref with cancel-in-progress so a quick second push replaces the first. A push trigger uses the workflow file of the pushed commit, so the first lane push carries the file itself; after it lands on dev every lane gets it by rebase.
Branch names: the pattern needs the prefix `lane/`; current local lane `lane-poc-nopsram` (hyphen) would not match. A branch push to origin is a hard stop that needs Robert's yes naming that branch; none is made by this plan.
Open: whether a push of only docs plus one src file builds (it does: paths-ignore skips only when every changed file matches); whether CI also runs evaluate.py on lane pushes (evaluate.yml triggers only on dev and PRs; not proposed here).

2026-12-16 otgw-poc-dev CI plan. ## (d) How the bench-tester gets a checkable artifact
1. `gh run list --workflow ci-build.yml --branch <lane> --json databaseId,headSha,conclusion` and pick the run whose headSha equals the commit the developer named (full sha) and conclusion is success.
2. `gh run download <id> -n otgw-esp32-combo-<sha> -D <empty dir>`; `sha256sum -c SHA256SUMS` inside it (this checks the transfer); the githash in the zip name must equal the first 7 characters of the commit.
3. After flashing, the unit reports that githash (device info), as today.
4. The build ledger line records run id, commit, sha256 of the flash zip and of ino.bin, taken from the downloaded SHA256SUMS. Every later step (soak, release asset) compares to that sha256. The hash cannot be reproduced by a local build: the date and time are stamped (autoinc-semver.py:362-364, `__DATE__`/`__TIME__`), proven by the two runs having equal sizes and different sha256.
Needs: gh authenticated on the bench machine (it is on this laptop; the bench-tester's session not checked).

2026-12-16 otgw-poc-dev CI plan. ## (e) Local build.bat
Stays as the iteration path and the fallback when CI is down. It is not the binary of record: a locally built binary and the CI artifact of the same commit are two different binaries (different stamp), so the existing ledger rule applies: a soak holds for the binary that was soaked. Local rules that change: "build verifies before push to dev" becomes "lane push, CI green, bench on the CI artifact, Robert's OK, then dev"; the build lock and the 4 job limit stay for local builds; discord-post-build.sh must accept the CI zip (it refuses unless the zip githash is HEAD and src is clean; a CI download outside the repo satisfies both, to be checked); the bump hook stays, the bump is in the commit that is pushed. A new ADR (build tooling change, adr-kit via otgw-architect) and edits to CLAUDE.md, agent-build-and-bench.md and the bench-tester skill are needed; none is written here.

2026-12-16 otgw-poc-dev CI plan. ## Proposed acceptance criteria for the real workflow (the five existing ACs belong to the proof of 12 Dec, whose evidence is in the notes)
1. Workflow file written, coordinator reads file and diff stat before any push.
2. One lane push builds, run green, artifact has the 15 files plus SHA256SUMS, githash equals the head commit.
3. A docs-only push to the same lane starts no run (run list shows none).
4. Bench-tester flashes the CI artifact on a bench unit, device reports the githash, ledger line holds run id and sha256 (the first run of a CI-built binary on a device).
5. ADR and rule edits done through the usual gates; local build.bat documented as fallback.

2026-12-16 otgw-poc-dev CI plan. ## Not verified
Peak RAM on the runner, artifact quota, whether evaluate-type gates should run on lane pushes, gh auth on the bench machine, GITHUB_TOKEN behaviour for release drafts (out of scope here).

2026-12-16, standing rule from Robert as relayed by the coordinator (interactive, today; recorded in OTGW-field-data/_comms/pipeline_analysis_2026-12-16.md, 'Robert's decisions'; this is the coordinator's wording, not Robert's verbatim words, so the coordinator adds his quote here when available): lane/** branches may be pushed to the public repository and Robert manages it; every lane branch is deleted after it has landed; no register content on a branch, only the pointer; the coordinator reports each push. For lane/** branches only this standing rule REPLACES the part of AC 1 that reads 'coordinator saw the file and diff stat before the push' (the plan step 1 of the same wording likewise); the rest of AC 1 (the workflow file is the only changed file) stays, and pushes to dev, main and release branches are not covered. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-16, CORRECTION of the note above (an append, because notes cannot be replaced without losing the older ones): the standing rule is now recorded in Robert's own words, which replace the coordinator's wording of that note. Robert, interactive in the coordinator session, 2026-12-16 (no clock time), his words verbatim: "Ja, lane/** mag, ik beheer het (Recommended)". The content as the coordinator reported it stays the reading: lane/** branches may be pushed to the public repository; each lane branch is deleted after landing; no register content on a branch, only the pointer; the coordinator reports each push; for lane/** only this replaces the part of AC 1 that reads 'coordinator saw the file and diff stat before the push'. At commit time this copy of the task file is rebased onto the then-current file on origin/dev plus the edits in the main tree (diff the two first, keep both), per the coordinator. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-17 otgw-dev, RENAME of the proof branch, Robert interactive 08:17 (CLI, relayed by the coordinator), his words: hernoem 3435. Reason: Robert standing push permission covers only lane/** branches, so the throwaway proof branch is now named lane/ci-proof-3435 and not ci-proof/**. Changed in this task: the description (workflow trigger text) and AC5. The workflow file name .github/workflows/ci-proof-build.yml in AC1 is a file name, not a branch, and stays. The notes of 2026-12-12 and 2026-12-16 keep the old name ci-proof/TASK-3435-20261212 because it is the historical name of the branch the first proof ran on (run ids 48977516629 and 48978094746); that branch is not the one to push now. Not created: the workflow file, any branch, any push. Sign 2026-12-17

2026-12-22 otgw-docs: AC2 ticked on the proof of 2026-12-12, run https://github.com/rvdbreemen/OTGW-firmware/actions/runs/48977516629 (cold, success, 4 min 50 s: venv 7 s, pio pkg install 95 s, build.sh --no-archive 173 s exit 0; 13 of 13 sha256 equal the run SHA256SUMS). Robert's answer on question 13 (DM 1584753696716103691) lets the proof count for the other four criteria; follow-up TASK-3701 (the real build check).

Waiver AC1 (Robert, interactive 09:38): "A. Ja, het telt (Recommended)" for "coordinator saw the file and diff stat before the push (option A: the proof counts although this was not recorded)"

Waiver AC3 (Robert, interactive 09:38): "A. Ja, het telt (Recommended)" for "cold vs warm duration recorded (option A: the proof counts although both runs were cold)"

Waiver AC4 (Robert, interactive 09:38): "A. Ja, het telt (Recommended)" for "file list compared with a local build of the same commit (option A: a local build of the same source counts)"

Waiver AC5 (Robert, interactive 09:38): "A. Ja, het telt (Recommended)" for "remote branch lane/ci-proof-3435 deleted (option A: the proof branch had another name)"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC2: run https://github.com/rvdbreemen/OTGW-firmware/actions/runs/48977516629 of 2026-12-12 was green on ubuntu-latest, 13 of 13 expected esp32-combo files, githash in the zip name equal to the commit; run 48978094746 was green too.
Waived by Robert (interactive 09:38, "A. Ja, het telt (Recommended)", question 13): AC1 (coordinator saw the file and diff stat before the push), AC3 (cold vs warm duration), AC4 (file list compared with a local build of the same commit), AC5 (remote branch lane/ci-proof-3435 deleted; the proof branch had another name and was deleted).
Risk that stays: no measured gain of a warm cache, and a CI-built binary never ran on a device. Follow-up: TASK-3701.
<!-- SECTION:FINAL_SUMMARY:END -->
