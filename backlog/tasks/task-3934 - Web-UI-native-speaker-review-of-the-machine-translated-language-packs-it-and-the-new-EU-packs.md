---
id: TASK-3934
title: >-
  Web UI: native-speaker review of the machine-translated language packs (it and
  the new EU packs)
status: In Progress
assignee:
  - '@claude-docs'
created_date: '2026-12-29T10:57:06Z'
updated_date: '2026-12-30T12:22:00Z'
labels:
  - i18n
  - webui
milestone: 2.1.0
dependencies: []
priority: low
type: task
ordinal: 3888000
field_updated_at:
  content: '2026-12-29T19:45:19.800Z'
workflow_history:
  - at: '2026-12-29T10:57:23Z'
    status: To Do
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked for the firmware web UI in all EU official languages (DM 1587423941482512419, 2026-12-29 ~12:25: "Do hetzelfde voor de webUI van de firmware. Voor 2.0.1") after the OTGW-site translation request (DM 1587423637412118540). The web UI packs are machine translated first and need a native-speaker review before they can be labelled reviewed.

Context: existing packs en built-in, nl/de/el local, it remote (machine translated, not yet native-reviewed). TASK-3929 (pl) and TASK-3930 (fr) exist; the remaining EU languages task (17) and the review task cover the rest. The translate_webui_otgw-firmware skill already uses a named native reviewer per language (TASK-1724 #1).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A named native reviewer per language is recorded, or an explicit "machine translated, not yet reviewed" marker is kept in the language menu and docs.
- [ ] #2 Reviewed status is recorded in the skill and in the web UI help.
- [ ] #3 Reviews run in batches per language group; the first batch covers the existing it pack.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
