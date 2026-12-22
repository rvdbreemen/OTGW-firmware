---
id: TASK-3467
title: >-
  Research: a build stamp that does not change when only the commit hash changes
  (a hash of the build inputs instead of the git hash); research only, poc-dev
  owns it
status: To Do
assignee: []
created_date: '2026-12-16T12:24:34Z'
updated_date: '2026-12-22T12:04:11Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 1377000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided on 2026-12-16, interactive, relayed by the coordinator, his words: "Ja, eerst onderzoeken (Recommended)". Problem (pipeline analysis 2026-12-16, 'What does not' item 1): the githash is inside the firmware image, so every rebase changes the binary and costs one rebuild and one extra OTA round; one candidate was built three times today. Facts found by the architect with git grep on origin/dev (matches of githash, git hash or GIT_HASH): build.py 7, scripts/buildledger.py 33, scripts/beta_publish.py 32, scripts/autoinc-semver.py 22, scripts/diag_decode.py 3, scripts/check_pages_release.py 2, scripts/assert-head.sh 1, scripts/README.md 5; the coordinator names more users: crash decode through the .elf, the build ledger, the refusal in discord-post-build.sh, the release asset names and the version.h stamp. This task is research only: poc-dev owns it, no code, and no change without Robert's OK on the plan.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A complete list of every tool, script, workflow, skill and doc that uses the githash, found by search and not from memory (the search commands are in the evidence), with for each: what it uses the hash for and what it would do with another stamp.
- [ ] #2 A proposal for a stamp computed from the build INPUTS (for example a hash over the source files, data files, platformio.ini and the version fields) instead of the commit hash, with: how it is computed, that two builds of the same inputs give the same stamp (shown by two builds or by a stated reason why that cannot be shown), and that a changed input changes it. The proposal says whether the commit hash stays in the image for support (for example in a field that the binary comparison ignores).
- [ ] #3 A list of what breaks or needs a new rule: crash decode of an old .elf against a stamp, the ledger rule that a different binary needs its own soak line (the stamp decides what counts as a different binary), the discord-post-build.sh refusal that the zip githash is HEAD, release asset names, and the existing ledger rule of TASK-3358 (a rebuild with an empty diff counts as the same benched binary). Each with the file and line read.
- [ ] #4 A measurement of the effect on today's case: for the builds of 2026-12-16 that were rebuilt after a rebase, would the input hash have been equal? Evidence: the real inputs of those builds compared, not a guess. Not known today: the answer.
- [ ] #5 The Final Summary is the plan for Robert's OK; nothing in firmware, build scripts or the ledger changes before his OK, and the follow-up implementation task id is named, or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
