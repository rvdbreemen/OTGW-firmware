---
id: TASK-3734
title: '"OT bus offline" is reported after one missed answer to MsgID 0'
status: To Do
assignee: []
created_date: '2026-12-23T10:48:56Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3701000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On OT-Direct one unanswered status request (MsgID 0) marks the bus offline: OTDirect.ino:2736-2744. Field numbers, without unit names: two testers see it 42 to 58 times an hour in master mode; a 24 hour run had 2.4 percent of the requests unanswered.
First count how many answers are really missing and list every reader of state.otBus.bOnline; then a proposal to Robert before any code.
Start after RC1. Robert, interactive 2026-12-23 11:38: "Ja, na RC1 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A measurement says how many answers to MsgID 0 are really missing (count, run time, mode), separated from late or rejected answers
- [ ] #2 Every reader of state.otBus.bOnline is listed with file:line and what it does on a false "offline"
- [ ] #3 Robert has seen a proposal with the numbers and the readers before any code
<!-- AC:END -->
