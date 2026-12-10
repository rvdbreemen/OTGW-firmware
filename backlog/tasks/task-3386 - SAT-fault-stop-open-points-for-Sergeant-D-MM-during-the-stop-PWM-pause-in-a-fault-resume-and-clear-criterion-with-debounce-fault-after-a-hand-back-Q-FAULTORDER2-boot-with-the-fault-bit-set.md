---
id: TASK-3386
title: >-
  SAT fault stop: open points for Sergeant D (MM during the stop, PWM pause in a
  fault, resume and clear criterion with debounce, fault after a hand-back
  (Q-FAULTORDER2), boot with the fault bit set)
status: To Do
assignee: []
created_date: '2026-12-10T21:31:55Z'
updated_date: '2026-12-10T22:26:22Z'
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
- [ ] #5 A fault that begins AFTER a hand-back already happened: Q-FAULTORDER2 (posted 2026-12-10 13:04:58 UTC, Discord 1580571029384859671, asked, no answer recorded; register entry 630 corrects our earlier label) and the boot decision with the fault bit set; asked, answered and recorded
- [ ] #6 The OT-loss hand-back against a fault was never asked of Sergeant D (it appears only as our stated reading in the Q-FAULTORDER1 context, entry 630); decide whether to ask it; if asked, answered and recorded; for every answer in this task that changes behaviour an implementation task with a red/green host test is created
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Correction 2026-12-10 23:2x (otgw-docs): the title and AC6 called Q-FAULTORDER2 'the OT-loss hand-back', copied from the Open line of register entry 629. The posted question (Discord 1580571029384859671, read by otgw-docs) asks what SAT does when a fault starts after a hand-back; the OT-loss hand-back against a fault was never asked. Register entry 630 records the correction. Title, AC5 and AC6 reworded; nothing else changed.
<!-- SECTION:NOTES:END -->
