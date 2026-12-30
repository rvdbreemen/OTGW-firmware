---
id: TASK-3887
title: >-
  ADR: the names of the Dallas sensors are in dallas_labels.ini, not in
  settings.json
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2026-12-26T10:30:09Z'
updated_date: '2026-12-30T12:23:00Z'
labels:
  - docs
  - adr
milestone: m-4
dependencies: []
priority: low
ordinal: 3843000
field_updated_at:
  content: '2026-12-29T19:44:07.886Z'
workflow_history:
  - at: '2026-12-26T10:30:14Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-020 and ADR-033 say that the names of the Dallas temperature sensors are kept in settings.json. The firmware keeps them in their own file, /dallas_labels.ini. ADR-033 even rejects a separate file, and a separate file is what was built. A reader who follows the ADRs looks in the wrong place, for example for a backup.

Both ADRs are accepted, so they are not edited. A short new ADR amends them. No code changes.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:18: "Ja allebei", after RC3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A short ADR that amends ADR-020 and ADR-033 is accepted by Robert. It says that the names are in /dallas_labels.ini, that ADR-033 had rejected a separate file, and why the separate file stays
- [ ] #2 Every claim in it names the place in the code. The text of ADR-020 and ADR-033 itself does not change
- [ ] #3 The ADR lint shows 0 fail and docs/adr/README.md lists the new ADR
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
