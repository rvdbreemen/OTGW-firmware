---
id: TASK-3174
title: Public beta 2.0.0-beta.504
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-29T08:29:00Z'
updated_date: '2026-11-29T08:34:00Z'
labels:
  - release
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 1209000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tracking task for the public beta 2.0.0-beta.504 (slot 11:00, 29 Nov 2026): release notes, CHANGELOG rollover and README line in one docs-only commit on top of the benched candidate (no version bump, the candidate carries beta.504); then tag, assets and announcement by the coordinator.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Release notes docs/releases/RELEASE_NOTES_2.0.0-beta.504.md has no open marker, lists every user-visible change since beta.503 with its TASK number and states what is not verified
- [x] #2 CHANGELOG [Unreleased] rolled over to [2.0.0-beta.504] and the README beta line names beta.504
- [x] #3 Docs tests green and one push of the release commit
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Release commit 1d0c5e459 pushed to origin/dev 2026-11-29 09:36 (ff 1ed8c9f4e..1d0c5e459, fresh fetch showed 1d0c5e459). AC1: docs/releases/RELEASE_NOTES_2.0.0-beta.504.md has no TBD or TODO marker (grep count 0), lists TASK-3167, TASK-3163, TASK-3168 and TASK-3169, the only two commits that touch src/, scripts/, build.py or platformio.ini since v2.0.0-beta.503 (git log v2.0.0-beta.503..origin/dev -- src/ scripts/ build.py platformio.ini), and has Not verified lines; scripts/beta_publish.py make_body gives 118,080 characters (limit 125,000). AC2: CHANGELOG [Unreleased] rolled over to [2.0.0-beta.504] - 2026-11-29 with link refs; README line 13 names beta.504. AC3: test_docs_no_em_dash 2 passed, test_manual_generated 4 passed, evaluate --quick 90 passed 0 failed; one push. Not done by this task: version bump (none, the candidate carries beta.504), tag, assets, announcement (coordinator and release skill).
<!-- SECTION:FINAL_SUMMARY:END -->
