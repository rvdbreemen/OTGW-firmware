---
id: TASK-3595
title: >-
  Website: rebuild the comparison page around SAT's strengths, not VTherm's
  feature table
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T19:39:00Z'
updated_date: '2026-12-19T19:40:00Z'
labels:
  - website
  - docs
  - sat
dependencies: []
priority: high
ordinal: 3593000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-19: "Ik wil vanuit de kracht van SAT deze pagina opzetten. Dus ik wil breken met de vergelijk die Vtherm maakt." Follow-up of TASK-3594. The page sat-vs-vtherm.html (en, nl, el, de, it) on OTGW-site still follows the structure of VTherm's own comparison (its 19-row feature table). Rebuild it on our own axes: what a good boiler control does, how SAT on the gateway does it, and where a room thermostat such as VTherm fits better. Keep the respectful tone of TASK-3594, every fact and the visual style (three columns, tables, check marks).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Plan with the new section structure agreed by Robert before any page edit
- [ ] #2 EN page rebuilt on SAT's own criteria; no technical fact changed or added without a source on the page or in the code; independent reader checks tone and facts
- [ ] #3 NL, EL, DE and IT follow; tools/check_site.py 0 problems; draft PR on OTGW-site, merge left to Robert
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Hero: SAT on the OpenTherm Gateway as boiler control: what it does, and that it runs on the gateway itself. URL sat-vs-vtherm.html stays (existing links); title and h1 change.
2. Section 'What a good boiler control does': our own yardstick in six criteria: low water temperature (condensing), use of modulation, burner protection at low load, fail-safe, works without Home Assistant, frost protection.
3. Section 'How SAT on the gateway does it': one card per criterion, with the numbers already on the page (3-4 starts per hour, minimum 3 min burn, 30 s setpoint, hand-back to the wall thermostat, 6-7 C frost).
4. Comparison table on those criteria: three columns (SAT on gateway, SAT 5.1.0, VTherm), check marks; built from the existing merit table. Plus the EU class table (ErP 811/2013) as is.
5. Section 'Where a room thermostat fits better': VTherm credited (rooms, every emitter, presence, windows, cooling, community), with a link to VTherm's site.
6. 'Using both': unchanged.
7. 'How we checked': unchanged.
Removed: the 19-row table that follows VTherm's comparison, and the paragraph that refers to it. Option B instead: keep it as a collapsed appendix. Recommendation A (drop it and link to VTherm's page), because that table answers VTherm's question, not ours.
8. EN first, independent reader for tone and facts, then NL/EL/DE/IT, draft PR; merge by Robert.
<!-- SECTION:PLAN:END -->
