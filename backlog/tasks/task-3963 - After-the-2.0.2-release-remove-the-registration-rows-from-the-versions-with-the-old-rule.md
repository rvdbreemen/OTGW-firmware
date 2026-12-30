---
id: TASK-3963
title: >-
  After the 2.0.2 release: remove the registration rows from the versions with
  the old rule
status: To Do
assignee: []
created_date: '2026-12-30 14:22'
updated_date: '2026-12-30T14:23:00Z'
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
