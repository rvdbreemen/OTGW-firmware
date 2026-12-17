---
id: TASK-3523
title: >-
  DIYLESS U2: board-profile table in boards.h for the existing three maps,
  accessors read it, no behaviour change
status: To Do
assignee: []
created_date: '2026-12-17T21:53:40Z'
labels:
  - combo
  - hardware
dependencies:
  - TASK-3522
priority: high
ordinal: 1446000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 option C. Move pins, capability bits (step-up, relay, W5500, status pixel, PIC watchdog), slug and name per board into one const table in the Platform library; active*(), boardPinReserved(), boardHasOutputPin(), hardwareTypeName() read the active profile. OTGW32 and Classic behaviour unchanged.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Bench regression on OTGW32 and Classic: same detection log lines, device/info identical except build id; evaluate.py --quick no new FAIL
<!-- AC:END -->
