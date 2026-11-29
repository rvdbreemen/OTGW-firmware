---
id: TASK-3170
title: >-
  Docs: refresh the agentic-setup architecture description to the setup on dev
  of 2026-11-29 (successor of TASK-1984, PR 703 closed)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-29T07:41:00Z'
updated_date: '2026-11-29T09:01:00Z'
labels:
  - docs
  - process
dependencies: []
priority: medium
ordinal: 1208000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert closed PR 703 (2026-11-29): the description showed the setup of 15 Nov, its base was far behind dev, and it carried local .wolf/ tool state. Redo the inventory against current dev, update docs/process/agentic-setup.md (Dutch prose, English diagrams), the English explainer agentic-setup.html, the image brief and the plates (overview, A, B), with no .wolf/ changes in the branch diff.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The branch is merged with current origin/dev and its diff against origin/dev touches no .wolf/ file
- [ ] #2 Every chapter of agentic-setup.md reflects the setup on dev as of 2026-11-29 with path:line citations, checked by adversarial verifiers
- [ ] #3 All Mermaid diagrams render in mermaid 11.4.1 (headless check) and are in English
- [ ] #4 agentic-setup.html, the image brief and the three plates (SVG, PNG, 2x PNG, PDF for the overview) show the refreshed facts and numbers
- [ ] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-29: twaalf feitenbladen (stand dev 0243dfbfc) bijgewerkt en adversarieel geverifieerd; hoofdstukken worden herschreven met per hoofdstuk een adversariele review; plaatscripts (plate_a.py, plate_b.py, plate_overview.py) bijgewerkt naar de geverifieerde stand: peildatum, beta-ritme (max 1 per 3 uur, 07-22 u), SAT-rangorde (ADR-292), privé-register, OTGW32-regel, comms-sessie BlueFlame, tellingen (43 checks/35 quick, 380 tests, 289 ADR's, 766 taken, 8 workflows, 19 beta's, 1.351 commits).
<!-- SECTION:NOTES:END -->
