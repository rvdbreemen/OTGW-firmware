---
id: TASK-3495
title: >-
  Pre-push check that the generated headers are current when settingsHelp.h,
  i18n or data files change, plus the web UI length tests
status: To Do
assignee:
  - '@poc-dev'
created_date: '2026-12-17T05:58:47Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1402000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 2. TASK-3269's lane commit ids changed repeatedly (the retro takes '5 changes' from the task brief and confirmed only the final commit and the transcript volume). Evidence in the retro: final commit 1e26659c4 (86 files, 925 insertions, 395 deletions) includes the regenerated src/OTGW-firmware/settingsHelpGz.h (611 lines); lane transcript f1fafa03 lines 45685 to 45711 show the manual regeneration through webui_pages.write_asset_headers; single-purpose repair commits in the window: 2664868c8 (realign three source anchors), e4df4c755 (stub satFlameRequestBreak in two harnesses), dc0a8d61b and e3e94c1fb after db9f40ad2 (test assertion aligned two days late). Each id change invalidates bench and ledger lines keyed to the commit (build ledger rule). The architect verified that scripts/webui_pages.py, src/OTGW-firmware/settingsHelpGz.h and src/OTGW-firmware/otgwSimulationFixtureZ.h exist on origin/dev 63c5d7fe3; the lane commits themselves were not read. Proposal: a pre-push (or gate) check that regenerates settingsHelpGz.h and otgwSimulationFixtureZ.h to a temporary file and compares, and runs the web UI length tests, whenever settingsHelp.h, i18n or data/* is part of the push. Retro estimate: 1 hour, a few seconds of runtime, read-only compare. Owner: poc-dev. No src change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Check: a push that changes settingsHelp.h (or an i18n or data file the headers are built from) without regenerating the header is refused and the message names the stale header; red run shown on the old hook
- [ ] #2 Same push after regeneration passes; a push that touches none of the inputs does not run the check; the three runs are shown
- [ ] #3 The web UI length tests (settings help and fixture header sizes) run in the same check and fail on a header that no longer fits; evidence of one red and one green run
- [ ] #4 The check only reads and compares (no file in the tree is changed by a push); run time is stated; python scripts/run_tests.py shows no new failure
<!-- AC:END -->
