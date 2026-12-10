---
id: TASK-3386
title: >-
  SAT fault stop: open points for Sergeant D (MM during the stop, PWM pause in a
  fault, resume and clear criterion with debounce, fault after the hand-back,
  boot with the fault bit set, OT-loss hand-back)
status: To Do
assignee: []
created_date: '2026-12-10T21:31:55Z'
labels:
  - needs-sergeant-d
  - sat
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1320000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3328 (the fault stop: CS=10 and CH=0 every tick while MsgID 0 slave status bit 0 is set, the fault wins over the flow and the outside-temperature hand-back; built and in beta.588; register entries 606, 623, 625, 629). TASK-3328 was closed by the maintainer rule with these points NOT decided by Sergeant D and therefore NOT built (or left as the code happens to behave, not by a decision). Status only: this task changes no SAT behaviour by itself; every behaviour change waits for his recorded answer, one question per message through BlueFlame.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 MM during the stop: asked and answered (entry 623 gap d); what MM is sent during a fault is recorded as a register entry before any code
- [ ] #2 PWM during a fault: does the PWM pause (ADR-323 precedent only, not his words) or stay frozen; asked, answered and recorded; the current code freezes it by not running the PWM path in the fault block
- [ ] #3 Resume and clear criterion: when does a fault count as cleared (first status without bit 0, or after a delay or debounce; entry 606 open) and what SAT does when it resumes; asked, answered and recorded
- [ ] #4 Which faults count (the fault bit of MsgID 0 only, or OEM fault codes; entry 606 open) and the priority of a hot-water draw over the fault stop (today the draw returns before the fault block); asked, answered and recorded
- [ ] #5 A fault that begins AFTER a hand-back already happened (entry 629 interpretation) and the boot decision with the fault bit set; asked, answered and recorded
- [ ] #6 OT-loss hand-back against a fault (Q-FAULTORDER2, open in entry 629); asked, answered and recorded; for every answer that changes behaviour an implementation task with a red/green host test is created
<!-- AC:END -->
