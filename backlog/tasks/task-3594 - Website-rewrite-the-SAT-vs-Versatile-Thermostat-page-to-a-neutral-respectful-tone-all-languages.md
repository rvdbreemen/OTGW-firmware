---
id: TASK-3594
title: >-
  Website: rewrite the SAT vs Versatile Thermostat page to a neutral, respectful
  tone (all languages)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T19:10:00Z'
updated_date: '2026-12-19T19:11:00Z'
labels:
  - website
  - docs
  - sat
dependencies: []
priority: high
ordinal: 3592000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-19: "Ik wil geen pagina maken waar het lijkt alsof ik de Vtherm wil bashen. Of negatief wil laten lijken. Ik wil alleen wel een eerlijke vergelijking tussen producten die niet vergelijkbaar zijn." The live page sat-vs-vtherm.html (en, nl, el, de, it) on OTGW-site reads in places as a rebuttal of VTherm's own comparison page (e.g. 'The bias is in the choice of rows', 'VTherm's table, re-checked', 'A feature count is not a thermostat score', rows added only where SAT wins). Reframe as an honest guide to two tools for different layers of a heating system: credit VTherm's strengths, keep every fact and citation, keep the boiler-control facts, remove judgments about VTherm's page and motives.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Tone audit of the EN page with every adversarial passage listed and the replacement in the task notes
- [ ] #2 EN page rewritten; an independent reader taking the VTherm author's perspective finds no passage that reads as belittling or unfair, and no technical fact changed
- [ ] #3 NL, EL, DE and IT versions follow the new EN text; tools/check_site.py 0 problems; draft PR on OTGW-site, merge left to Robert
<!-- AC:END -->
