---
id: TASK-3597
title: >-
  Website: order SAT in OTGW-firmware first, then SAT 5.1.0, then alternatives,
  on the comparison page
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T20:07:00Z'
updated_date: '2026-12-19T20:15:00Z'
labels:
  - website
  - docs
  - sat
dependencies: []
priority: high
ordinal: 3595000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-19: "Ik wil altijd mijn eigen SAT firmware eerst, dan Alex's versie, en dan pas de alternatieven. Ook in de tabellen." Apply to sat-vs-vtherm.html in en, nl, el, de, it: table columns and rows, card order, lists and the order in which the text names the projects.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every table, card row and list on the page orders SAT in OTGW-firmware, then SAT 5.1.0, then Versatile Thermostat; text names them in that order
- [x] #2 Cell contents unchanged (only moved); check_site 0 problems; all five languages
- [x] #3 Draft PR on OTGW-site; merge left to Robert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Reordered in en, nl, el, de, it: two-purposes table columns (SAT boiler control first), EU class table rows (OTGW, 5.1.0, VTherm), details table columns (OTGW, 5.1.0, VTherm), Which-fits list (boiler, two SATs, rooms), method list (OTGW, 5.1.0, VTherm); text order in meta/og description, lead, purpose intro, rule of thumb, titles/h1/h2 ('Boiler control and room control'), Using-both heading and first sentence. Script check: every table cell and list item identical before and after (only order changed) in all five files. check_site 21 pages, 1762 references, 0 problems. OTGW-site e673093, draft PR https://github.com/rvdbreemen/OTGW-site/pull/33. Preference recorded in .wolf/cerebrum.md.

Robert read the preview first ("Eerst zelf lezen"), then (interactive, 20:13 UTC from date): "merge PR #33". Merged as 6a47426; Check and package + Deploy to GitHub Pages success; live h2 'Boiler control and room control' verified by curl in all five languages.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Comparison page now orders SAT in OTGW-firmware, then SAT 5.1.0, then Versatile Thermostat in every table, list and text passage, in EN, NL, EL, DE and IT. AC1: tables (two-purposes columns, EU rows, details columns), lists (Which fits, How we checked) and text (descriptions, lead, intro, rule of thumb, titles, Using both) reordered. AC2: script check shows every cell and list item unchanged, only moved; check_site 0 problems. AC3: draft PR OTGW-site#33, merged on Robert's "merge PR #33" (6a47426), deploy success, live verified. Preference recorded in .wolf/cerebrum.md. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
