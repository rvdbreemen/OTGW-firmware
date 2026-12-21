---
id: TASK-3655
title: >-
  Docs: technical reference of the agentic setup refreshed to dev of 2026-12-21,
  plates A, B and overview regenerated, readable pages corrected
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T22:57:23Z'
updated_date: '2026-12-21T23:00:43Z'
labels:
  - docs
  - process
dependencies: []
priority: medium
ordinal: 3641000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-21: update the documentation to the latest insights. TASK-3653 landed the readable version the same evening and left the technical reference of 2026-11-29 and the three plates as they were. This task refreshes those, adds findings F29 to F36 and proposals P24 to P31, and corrects three facts in agentic-setup.md and agentic-workflows.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every path:line citation in the reference resolves on d7b640337 and every changed source line was opened again
- [x] #2 All Mermaid diagrams render; plates A, B and overview carry the date 2026-12-21
- [x] #3 No private data: no ids, IP addresses, local paths or register content
- [x] #4 evaluate.py --quick shows no new FAIL; docs, core-block and ADR governance tests pass
- [x] #5 Robert decides on the push to dev
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC5: Robert, interactive in the Cowork session, 2026-12-22 (answer read at 00:00): 'ja, dit mag naar dev'. No build lock was held at 00:00; no push slot was requested from the coordinator.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Session 2026-12-21/22 (Cowork). AC1: about 3,700 citations moved from 0243dfbfc to d7b640337 by script, 828 changed places opened again, 4,084 citations checked for an existing file and line. AC2: 80 of 80 Mermaid blocks render; plates A, B and overview regenerated and viewed. AC3: push_check.py and check_push_hygiene.py report 0 findings. AC4: evaluate.py --quick 108 passed, 0 failed, 1 warning (other-projects not checked out in the cloud clone); tests for docs dashes, core block, ADR governance and SAT block pass. AC5 open: Robert decides on the push. Not done: no second adversarial reader per chapter; Discord, the private register and the build ledgers were not read.
<!-- SECTION:FINAL_SUMMARY:END -->
