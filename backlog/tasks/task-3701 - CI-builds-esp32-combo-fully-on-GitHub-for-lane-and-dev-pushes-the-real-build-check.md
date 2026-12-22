---
id: TASK-3701
title: >-
  CI builds esp32-combo fully on GitHub for lane and dev pushes: the real build
  check
status: To Do
assignee: []
created_date: '2026-12-22T08:53:20Z'
updated_date: '2026-12-22T12:09:46Z'
labels:
  - ci
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3677000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3435, whose proof runs of 2026-12-12 showed that ./build.sh --no-archive passes on ubuntu-latest (13 of 13 files). build.yml still runs only pio run -e esp32-combo and uploads firmware.bin. Plan and facts: the notes of 2026-12-16 in TASK-3435. Robert 2026-12-22 (interactive 09:38, question 13) let the proof count.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A workflow builds with ./build.sh --no-archive on pushes to lane/** and dev and uploads the whole build/ set plus SHA256SUMS as one artifact named by the commit sha
- [ ] #2 One lane push gives a green run with the 15 files plus SHA256SUMS and the githash in the zip name equals the head commit (run URL)
- [ ] #3 A docs-only push starts no run (run list)
- [ ] #4 The bench-tester flashes the CI artifact on a bench unit, the unit reports the githash and the ledger line holds run id and sha256
- [ ] #5 The build tooling decision is recorded in an ADR and the build guide names local build.bat as the fallback
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
