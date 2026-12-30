---
id: TASK-3973
title: >-
  Prepare the 2.0.2 release notes and CHANGELOG (draft; no release without the
  coordinator's sign)
status: To Do
assignee: []
created_date: '2026-12-30T16:09:00Z'
updated_date: '2026-12-30T16:17:00Z'
labels:
  - release
  - docs
dependencies: []
priority: high
ordinal: 3900000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prepare 2.0.2 release documentation: CHANGELOG [2.0.2] section and docs/releases/RELEASE_NOTES_2.0.2.md, listing the tasks since v2.0.1 and today's landings, honest about what was not tested. Held in a docs lane until the coordinator signs that the 2.0.2 lanes are green. After the 2.0.2 release, dev goes to 2.0.3-beta.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 CHANGELOG [2.0.2] and RELEASE_NOTES_2.0.2.md drafted with the landed tasks and the not-tested list; held for the coordinator's sign before dev push.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 ~17:15 Robert gave explicit publication approval for 2.0.2 in DM 1587866671874572421: 'Publicatie van 2.0.2 is expliciet hierbij gegeven. Met verwijdering van server-registraties van alles pre-2.0.2, behalve de Remote Telemetry. Het gaat alleen om de unit registratie, omdat daar iets fout gegaan was in verkrijgen van toestemming.' The release still goes only after the green lanes + build/bench/soak; the server cleanup of pre-2.0.2 unit registrations (excluding Remote Telemetry) runs after the release (TASK-3963).
<!-- SECTION:NOTES:END -->
