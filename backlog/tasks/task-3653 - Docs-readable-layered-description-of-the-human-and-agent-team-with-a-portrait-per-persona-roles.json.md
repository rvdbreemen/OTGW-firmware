---
id: TASK-3653
title: >-
  Docs: readable layered description of the human and agent team, with a
  portrait per persona (roles.json)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T22:24:00Z'
updated_date: '2026-12-21T22:44:00Z'
labels:
  - docs
  - process
dependencies: []
priority: medium
ordinal: 3639000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-21: update the agentic-setup document to the current state, understandable, showing the layers of the approach: the human side, how people communicate through Discord with BlueFlame, how the maintainer and Sergeant D work together, the channels, and above all how the development team works together, with every persona of roles.json described well. The 5400 line version of 2026-11-29 stays as a dated reference.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every role in roles.json (10 roles, read 2026-12-21) has its own portrait with task, limits, hand-over and partners
- [x] #2 The document explains the human side, the channels and the cooperation between Robert and Sergeant D in plain Dutch
- [x] #3 All Mermaid diagrams render and all file:line citations in the new document resolve
- [x] #4 No private data: no ids, IP addresses, local paths or register content; the push gate passes
- [x] #5 Workflows document with one breakdown per route (Discord, GitHub issue, PR, own findings to release), the commands, and one overview plate
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed on dev in merge 60d44fb388 (PR 739, 2026-12-21). Follow-up in the same task: agentic-setup.html rebuilt in the new style (ten personas, selectable routes, workflow plate); checked in headless Chromium at 1280 and 390 px, no page errors, no sideways scroll.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
agentic-setup.md rewritten for lay readers in five layers with ten persona cards (one icon each) from roles.json; new agentic-workflows.md with 13 workflows, 5 side routes and the commands; new overview plate. Evidence, session 2026-12-21: 25 of 25 Mermaid diagrams render (mermaid 11.4.1, headless Chromium); all links, anchors and cited line numbers exist; an independent reader checked the first version of the portraits against roles.json and the runbook, its 18 points were weighed and the ones that hold for the final text applied; the workflows document had no independent reader. evaluate.py --quick: 108 passed, 0 failed. The old description is kept as agentic-setup-reference-2026-11-29.md. Not updated: agentic-setup.html and plates A, B and overview (as of 2026-11-29). Done when it lands on dev.
<!-- SECTION:FINAL_SUMMARY:END -->
