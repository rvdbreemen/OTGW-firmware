---
id: TASK-3695
title: >-
  SAT self-tune: why does it count hours in which the requested setpoint is at
  the 10 C minimum
status: To Do
assignee: []
created_date: '2026-12-22T02:40:17Z'
labels:
  - sat
dependencies: []
priority: medium
ordinal: 3676000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the field check of TASK-3575 AC2: in two of four units part of the counted hours outside the 2 hours after a target change have the requested setpoint at the 10 C minimum for at least half of the hour (10 of 24 and 5 of 17 hours), with a median offset of 15 to 17 C from the curve. The signal is the requested setpoint limited to the minimum, minus the curve (SATcontrol.ino:9381-9384), so such an hour reports a large negative offset and can pull the coefficient down. Why these ticks pass the exclusions of satTuneTickReason() is not traced. Evidence: OTGW-field-data/remote-telemetry/_ac2-3575-2026-12-22 (verify_floor.py, hourly tables) and docs/sat/research/2026-12-22-settle-gate-field-check-and-question-v6.md. No work before the coordinator starts it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The path by which an hour at the 10 C minimum is counted is traced in time order with file:line and checked on the logged ticks
- [ ] #2 The recorded SAT decisions about excluded hours are read and named by number; the notes say whether counting these hours follows them
- [ ] #3 If the behaviour is not covered by a decision, one question with options and a recommendation is drafted for Sergeant D; no code change before that
<!-- AC:END -->
