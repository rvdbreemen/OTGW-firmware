---
id: TASK-3247
title: Script the stable release manifest step in /release-2x (TASK-3240 follow-up)
status: To Do
assignee: []
created_date: 2026-12-04 00:05
updated_date: '2026-12-05T07:54:00Z'
labels:
  - oneclick
milestone: 2.0.0
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3240 added the Pages manifest writer and gate for the beta script (scripts/beta_publish.py step 3b) and a documented call of scripts/release_manifest.publish in the /release-2x skill. The stable release has no script, so the gate is only a documented call. Script it next to the stable release step, with the same checks (re-read, hash and size equal the manifest, channels.json names the release), host-tested on a temp directory, no Pages push without Robert's DM yes. Not to be built now (coordinator 2026-12-04).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A script or skill step runs release_manifest.publish for a stable tag and refuses a mismatch; host test red on a corrupted file, green on the real one
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
milestone 2.0.0 intended; backlog CLI 1.40.0 has no milestone option on create or edit (coordinator and otgw-docs 2026-12-04), so it is not set in the file. Not to be built now.

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0. Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that one-click upgrade is IN 2.0.0.
<!-- SECTION:NOTES:END -->
