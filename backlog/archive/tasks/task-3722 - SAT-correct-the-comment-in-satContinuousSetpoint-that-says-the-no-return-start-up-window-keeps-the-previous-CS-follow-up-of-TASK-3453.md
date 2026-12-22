---
id: TASK-3722
title: >-
  SAT: correct the comment in satContinuousSetpoint() that says the no-return
  start-up window keeps the previous CS (follow-up of TASK-3453)
status: To Do
assignee: []
created_date: '2026-12-22T22:28:19Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3686000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Comment only, no behaviour change. Robert decided on 2026-12-22 (interactive, 23:00, register entry 696) that entry 263 covers the PWM start only. In continuous mode the no-return start-up window sends the request with the pre-flame floor (SATcontrol.ino:2805-2807 at 16e6e0871, ADR-359). The comment at :2805 still says 'as the PWM start (it keeps the previous CS)'. src was frozen for beta.750, so this goes into the next firmware commit that touches SATcontrol.ino.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The comment in satContinuousSetpoint() says what the code does: the continuous no-return start-up window sends the request with the pre-flame floor; no code line changes (git diff shows comment lines only)
- [ ] #2 The commit carries its own prerelease bump and the SAT tests that cut satContinuousSetpoint() are green
<!-- AC:END -->
