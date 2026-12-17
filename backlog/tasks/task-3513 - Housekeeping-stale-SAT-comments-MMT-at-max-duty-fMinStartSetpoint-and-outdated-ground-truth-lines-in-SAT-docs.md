---
id: TASK-3513
title: >-
  Housekeeping: stale SAT comments (MM=T at max duty, fMinStartSetpoint) and
  outdated ground-truth lines in SAT docs
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T17:48:00Z'
updated_date: '2026-12-17T17:50:00Z'
labels:
  - housekeeping
  - sat
  - docs
dependencies: []
priority: low
ordinal: 1418000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Item 5 of the 2026-12-17 VTherm comparison report. Comment and doc fixes, no behaviour change: (a) SATcontrol.ino comments near :1238 and :9237 describe MM=T at maximum PWM duty, but satPwmAtMaxDuty() (:1242) has no caller and satComputeMM never returns SAT_MM_T, so MM=T is only sent in the hand-back (entry 505 comment at :9228-9229); (b) SATtypes.h:578 says fMinStartSetpoint is not wired in, but satMinStartFloor/satPreFlameCarryFloor use it (SATcontrol.ino:1294-1321); (c) docs/sat/sat-comparison.md still calls thermo-nova ground truth, against ADR-292/ADR-329 and the 2026-11-21 directive; (d) docs/sat/alex-sat-5.1.0-delta.md row 17 still says underfloor cold hysteresis 0.5, code has 0 (SATcontrol.ino:144).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Comments corrected; build of esp32-combo succeeds with the prerelease bump; host SAT tests unchanged
- [ ] #2 sat-comparison.md and alex-sat-5.1.0-delta.md corrected
- [ ] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
