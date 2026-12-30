---
id: TASK-3963
title: >-
  After the 2.0.2 release: remove ALL registrations from before 2.0.2 from the
  server and start clean
status: To Do
assignee: []
created_date: '2026-12-30 14:22'
updated_date: '2026-12-30T16:17:00Z'
labels:
  - registration
  - tooling
milestone: m-4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert accepted ADR-431 (interactive 2026-12-30 15:22, 'Akkoord met ADR-431') and answered B on the registrations from the old rule and yes on ADR-429. Follow-up, owner: server action (PocketBase), after the 2.0.2 release: remove the registration rows written by versions with the old rule (2.0.1-beta.2 to v2.0.1 and 2.0.2 betas without the fix); Robert is asked to approve the deletion itself as a separate action. Not before the 2.0.2 release.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The registration rows written by 2.0.1-beta.2 to v2.0.1 and by 2.0.2 betas without the fix are identified and removed after the 2.0.2 release, with Robert's separate approval for the deletion.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 15:39 Robert simplified the approach ('En alle registraties tot 2.0.2 verwijderen. En gewoon opnieuw beginnen?'): this task is broadened from the old-rule rows to ALL registrations from before 2.0.2, including rows from devices that clicked earlier; also copies/backups per ADR-328 where present; check what the server and derived collections contain. After that the start is clean: every gateway sees the normal dialog. Robert is asked for approval of the deletion itself as a separate action. The earlier answer B (only old-rule versions) is replaced.

2026-12-30 15:41 Robert answered A: all stored answers from before 2.0.2 (old yes and old no) no longer apply; 2.0.2 treats every gateway as unanswered. This task stays: remove ALL registrations from before 2.0.2 from the server after/at the 2.0.2 release, then start clean.

2026-12-30 15:44: delete on the firmware version recorded in the row, not on the creation date. Release notes of 2.0.2: state that even users who said no earlier get the question again.

2026-12-30 16:35 Robert answered interactively '2. Ja, akkoord met wissen van registraties van voor 2.0.2.' Approval for deleting all registrations from before 2.0.2: execution AFTER the 2.0.2 release; prepare the plan and server access now.

2026-12-30 ~17:15 Robert gave explicit approval in DM 1587866671874572421: 'Publicatie van 2.0.2 is expliciet hierbij gegeven. Met verwijdering van server-registraties van alles pre-2.0.2, behalve de Remote Telemetry. Het gaat alleen om de unit registratie, omdat daar iets fout gegaan was in verkrijgen van toestemming.' Server deletion: only unit registrations from before 2.0.2; Remote Telemetry excluded; execution after the 2.0.2 release. Release approval for 2.0.2 is given (recorded with the release preparation); the release still waits for green lanes + build/bench/soak.
<!-- SECTION:NOTES:END -->
