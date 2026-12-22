---
id: TASK-3170
title: >-
  Docs: refresh the agentic-setup architecture description to the setup on dev
  of 2026-11-29 (successor of TASK-1984, PR 703 closed)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-29T07:41:00Z'
updated_date: '2026-12-22T05:45:14Z'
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
- [x] #1 The branch is merged with current origin/dev and its diff against origin/dev touches no .wolf/ file
- [x] #2 Every chapter of agentic-setup.md reflects the setup on dev as of 2026-11-29 with path:line citations, checked by adversarial verifiers
- [x] #3 All Mermaid diagrams render in mermaid 11.4.1 (headless check) and are in English
- [x] #4 agentic-setup.html, the image brief and the three plates (SVG, PNG, 2x PNG, PDF for the overview) show the refreshed facts and numbers
- [x] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-29: twaalf feitenbladen (stand dev 0243dfbfc) bijgewerkt en adversarieel geverifieerd; hoofdstukken worden herschreven met per hoofdstuk een adversariele review; plaatscripts (plate_a.py, plate_b.py, plate_overview.py) bijgewerkt naar de geverifieerde stand: peildatum, beta-ritme (max 1 per 3 uur, 07-22 u), SAT-rangorde (ADR-292), privé-register, OTGW32-regel, comms-sessie BlueFlame, tellingen (43 checks/35 quick, 380 tests, 289 ADR's, 766 taken, 8 workflows, 19 beta's, 1.351 commits).

2026-11-29: hoofdstukken 3-14 herschreven (twaalf schrijvers, twaalf adversariele reviewers: 2.466 citaten heropend, 113 correcties, 63 aanvullingen), hoofdredactie (kop, 1, 2, 15, 16) met eindreview, documentbrede critici (consistentie 39, volledigheid 10, privacy en stijl 35, citatensteekproeven 33 bevindingen) en zes fixers; samengesteld document 5.406 regels met 80 Mermaid-diagrammen, alle 80 renderen (mermaid 11.4.1, headless Chromium). evaluate.py --quick op bf1e609c7: 97 resultaten, 90 PASS, 0 FAIL, 7 INFO. Platen opnieuw gegenereerd (SVG, PNG, 2x-PNG 5120x2880, PDF).

2026-11-29: origin/dev (f6065328a, 31 commits na de peildatum 0243dfbfc) zonder conflicten in de branch gemerged; de beschrijving houdt peildatum 0243dfbfc.

2026-12-19: id collision resolved. A second task file also carried TASK-3170 ('Remove the esp32-combo-tlsdyn and esp32-combo-trim PoC envs from dev', rescued onto dev in 5d6386be2 on 2026-12-03); it is now TASK-3599. Every TASK-3170 in commits, PR 707 and docs/process/agentic-setup* means this task; only the subject of 5d6386be2 also names TASK-3170 for the env-removal task.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Bewijs per AC (sessie van 2026-11-29). AC1: branch gemerged met origin/dev f6065328a (merge d412aff81, geen conflicten); git diff --name-only origin/dev...HEAD bevat geen enkel .wolf/-bestand (alleen docs/process/agentic-setup*, docs/process/images/agentic-setup-*, tools/agentic-plates/* en de taakbestanden TASK-1984 en TASK-3170). AC2: twaalf feitenbladen tegen dev 0243dfbfc actualiseerd en adversarieel geverifieerd (2.207 oude claims getoetst, 206 correcties waarvan 5 weerleggingen); hoofdstukken 3-14 elk door een schrijver en een adversariele reviewer (2.466 citaten heropend, 113 correcties, 63 aanvullingen), hoofdredactie met eindreview (74 citaten, 9 correcties), documentbrede critici (consistentie 39, volledigheid 10, privacy en stijl 35, citatensteekproeven 33) met zes fixers; elke claim met pad:regel of commit. AC3: scratchpad/mmd/check.js (mermaid 11.4.1, headless Chromium) op docs/process/agentic-setup.md: 80 ok, 0 fail, 80 total; diagramteksten Engels (privacy- en stijlcriticus). AC4: agentic-setup.html bijgewerkt en gesynchroniseerd met het definitieve document (shot3.js op 1440 en 400 px: geen fouten, geen horizontale scroll, drie platen geladen; 206 kB); beeldbrief gesynchroniseerd met de plaatscripts en PNG's; platen A, B en overzicht opnieuw gegenereerd: SVG, PNG (2560x1440 en 1920x1080), 2x-PNG 5120x2880 en PDF. AC5: python3 evaluate.py --quick op d412aff81: 97 resultaten, 90 PASS, 0 WARN, 0 FAIL, 7 INFO; governance- en drifttests (test_adr_governance, test_agent_core_block, test_claude_md_core, test_sat_ground_truth_block) OK. Afgesloten 2026-12-22 (otgw-architect): de voorwaarde uit de vorige versie van deze tekst (Done pas als het document op dev landt) is vervuld: merge d412aff81 is een ancestor van origin/dev en docs/process/agentic-setup.md staat daar, sindsdien bijgewerkt door TASK-3653 tot TASK-3656. De regel voor veldbewijs geldt hier niet: de taak raakt geen firmware en geen enkel AC vraagt een bench of een beta. Niet opnieuw gedraaid op 2026-12-22: de Mermaid-controle en evaluate.py.
<!-- SECTION:FINAL_SUMMARY:END -->
