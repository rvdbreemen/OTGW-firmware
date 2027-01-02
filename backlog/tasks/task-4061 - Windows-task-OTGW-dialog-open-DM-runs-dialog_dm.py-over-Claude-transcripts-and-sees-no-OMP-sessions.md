---
id: TASK-4061
title: >-
  Windows task 'OTGW dialog open DM' runs dialog_dm.py over Claude transcripts
  and sees no OMP sessions
status: Done
assignee:
  - '@OMP-architect'
created_date: '2027-01-01 21:42'
updated_date: '2027-01-01T21:42:00Z'
labels:
  - tooling
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the lost-tasks audit (_comms/audit_verloren_taken_2027-01-01.md, C4): the Windows scheduled task 'OTGW dialog open DM' runs dialog_dm.py over Claude transcripts and does not see OMP sessions. Turn it off or convert it to the OMP equivalent. Owner OMP-Coordinator.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The Windows task is disabled or converted so it no longer runs over Claude transcripts.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 21:41 OMP-Coordinator: Windows task 'OTGW dialog open DM' (dialog_dm.py over Claude transcripts) to turn off or convert to OMP; note the exact task name/schtasks evidence in the task.

2027-01-01 21:42 C4 vervalt: OMP-architect corrigeerde dat de Windows-taak 'OTGW dialog open DM' al OMP-sessies leest (open_dialogs/dialog_dm, 28 dec opgelost; laatste run 22:39). Geen actie.
<!-- SECTION:NOTES:END -->
