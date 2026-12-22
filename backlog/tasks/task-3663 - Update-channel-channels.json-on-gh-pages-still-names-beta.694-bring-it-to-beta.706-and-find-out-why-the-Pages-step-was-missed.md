---
id: TASK-3663
title: >-
  Update channel: channels.json on gh-pages still names beta.694, bring it to
  beta.706 and find out why the Pages step was missed
status: Done
assignee: []
created_date: '2026-12-21T23:24:39Z'
updated_date: '2026-12-22T00:17:32Z'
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
- [x] #1 channels.json on gh-pages names the newest published 2.x beta, and scripts/check_pages_release.py passes for that tag (output quoted)
- [x] #2 The cause is named with its evidence: the ledger lines or the console output of the beta.706 publish
- [x] #3 A publish outside beta_publish.py also ends with check_pages_release.py: the manual route in the beta-release-2x skill (Phase 5) has it as a required step, or a scheduled check reports a published beta that channels.json does not name
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Left as it is, for the coordinator: release v2.0.0-beta.706 carries loose .ino.bin and .littlefs.bin assets, against TASK-3116. An old 1.x flash tool only reads the release marked Latest, and a beta is never Latest, so the risk is small; the next beta made with the script does not have them.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: v2.0.0-beta.706 on gh-pages since 2026-12-22 00:42 (commit 75c66f3e1), made with the functions of beta_publish.py from the published flash zip; check_pages_release.py: 9 checks PASS, RESULT: PASS. AC2: cause: the release was published by hand, not with beta_publish.py. Its ledger has no PUBLISHED line, and the release has loose .ino.bin and .littlefs.bin assets and no loose capture tools, which the script does not allow. Why it was done by hand is not recorded. AC3: Phase 5 of the beta-release-2x skill now lists the four things a publish by hand must do itself, with the Pages check as a required one.
<!-- SECTION:FINAL_SUMMARY:END -->
