---
id: TASK-3663
title: >-
  Update channel: channels.json on gh-pages still names beta.694, bring it to
  beta.706 and find out why the Pages step was missed
status: To Do
assignee: []
created_date: '2026-12-21T23:24:39Z'
labels:
  - release
  - ota
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: high
ordinal: 3649000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
beta.706 was published on 2026-12-21 at 21:18, but the newest commit on gh-pages is 7017ae8f2 of 12:37 that day and channels.json there still names v2.0.0-beta.694 (read again on 2026-12-22 around 00:20). A gateway on an older beta is therefore not offered beta.706 by the update page. It is the third time with this effect, after beta.574 and beta.581 (TASK-3370). beta_publish.py pushes the Pages commit by default, so the step was skipped (--no-pages), failed, or the release was published outside the script. The cause is not in the repository; the ledger of beta.706 should show it.

Robert's standing permission (DM 1580549858341818459, 2026-12-10) covers the gh-pages push of a public 2.x beta.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F29) and chapter 14 (P24). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 channels.json on gh-pages names the newest published 2.x beta, and scripts/check_pages_release.py passes for that tag (output quoted)
- [ ] #2 The cause is named with its evidence: the ledger lines or the console output of the beta.706 publish
- [ ] #3 A publish outside beta_publish.py also ends with check_pages_release.py: the manual route in the beta-release-2x skill (Phase 5) has it as a required step, or a scheduled check reports a published beta that channels.json does not name
<!-- AC:END -->
