---
id: TASK-3522
title: >-
  DIYLESS U1: failing host tests for a DIYLESS board (pins 35/36/13/11 reserved,
  no relay/step-up drive, boardmode 4 fallbacks)
status: To Do
assignee: []
created_date: '2026-12-17T21:53:38Z'
labels:
  - combo
  - hardware
dependencies: []
priority: high
ordinal: 1445000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 Decision 1-4 and Decision Contract. Tests first: they fail on current dev and pass after U2/U3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 New host tests fail on current dev with the reason named, run via python scripts/run_tests.py
<!-- AC:END -->
