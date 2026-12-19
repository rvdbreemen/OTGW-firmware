---
id: TASK-3595
title: >-
  Website: rebuild the comparison page around SAT's strengths, not VTherm's
  feature table
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T19:39:00Z'
updated_date: '2026-12-19T20:04:00Z'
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
- [x] #1 Plan with the new section structure agreed by Robert before any page edit
- [x] #2 EN page rebuilt on SAT's own criteria; no technical fact changed or added without a source on the page or in the code; independent reader checks tone and facts
- [x] #3 NL, EL, DE and IT follow; tools/check_site.py 0 problems; draft PR on OTGW-site, merge left to Robert
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Hero: two controls with a different purpose. VTherm decides per room how long each radiator, valve or heater gets heat; SAT decides at the boiler how warm the water is. URL sat-vs-vtherm.html stays; title and h1 change.
2. Section 'Two purposes, side by side': two columns, room control vs boiler control: what it decides, what it acts on, which equipment, where it runs, what it saves (room control: heat in empty or unused rooms; boiler control: lower water temperature, condensing, fewer burner starts), what happens when Home Assistant is down.
3. Section 'What a good boiler control does', SAT's yardstick in six criteria: low water temperature (condensing), use of modulation, burner protection at low load, fail-safe hand-back, works without Home Assistant, frost protection; per criterion a card with how SAT on the gateway does it (3-4 starts/h, min 3 min burn, 30 s setpoint, hand-back to the wall thermostat, 6-7 C frost).
4. Comparison table on those criteria: three columns (SAT on gateway, SAT 5.1.0, VTherm), check marks, from the existing merit table; then the EU class table (ErP 811/2013) with its note that it measures boiler controls only.
5. Section 'What a room control does better': VTherm credited (per room, every emitter, presence, windows, cooling, community), link to VTherm's site.
6. 'Using both': the two purposes complement each other; current advice and test result unchanged.
7. 'How we checked': unchanged.
Removed: the 19-row table that follows VTherm's comparison. Option A (recommended): drop it and link to VTherm's page, because it answers VTherm's question, not ours. Option B: keep it as a collapsed appendix.
8. EN first, independent reader for tone and facts, then NL/EL/DE/IT, draft PR; merge by Robert.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-19 (interactive, mid-turn): "Nadruk daarom op de verschillen in bedoeling van de twee regelingen." Plan updated: the difference in purpose (room control vs boiler control) becomes the spine of the page.

Robert (interactive, 19:41 UTC): "Akkoord met optie A". Plan approved; the 19-row table is dropped and VTherm's page is linked instead.

EN rebuilt (OTGW-site ab832d3, review fixes d2accbc). Independent reader: every statement on the new page was on the old page or restates it; fixes applied: SAT 5.1.0 connections listed fully, 'presets' dropped, 'instead of only switching on and off', card titles 'Limits burner starts' and 'Falls back safely', VTherm strengths from the removed table restored (direct valve control, central mode, thermostat lock), heat-pump stop/restart and heating-failure detection named as plugins since 13.0, 'power shedding' without qualifier, repetition of 'switches the boiler on and off' reduced, two-SATs sentence early, 'Details per project', JSON-LD breadcrumb. Screenshots EN 1280/390 checked (sent to Robert).

NL, EL, DE, IT translated by four agents (tag structure identical to EN, reused existing wording where unchanged); own polish: NL 'bedoelingen'->'doelen', 'afgiftetoestel'->'radiator, radiatorkraan of kachel' / 'warmte-afgifte'; DE learning sentence subject fixed. check_site 21 pages, 1762 references, 0 problems; six section ids in every language. OTGW-site 86c5667, draft PR https://github.com/rvdbreemen/OTGW-site/pull/32; merge (= public deploy) left to Robert.

Robert (interactive, 20:02 UTC from date): "Merge PR 32". Merged as af13efb; Check and package + Deploy to GitHub Pages success; live h1 verified by curl in en, nl, el, de, it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Comparison page rebuilt around the difference in purpose (room control vs boiler control) and SAT on the gateway's strengths, in EN, NL, EL, DE and IT; the 19-row table that followed VTherm's comparison is replaced by a link (option A, Robert's choice). AC1: plan with the section structure approved by Robert ("Akkoord met optie A"). AC2: independent reader compared with the previous live page; every statement sourced there or a restatement; fixes applied (see notes); tone respectful, VTherm strengths restored. AC3: check_site 21 pages, 1762 references, 0 problems; draft PR OTGW-site#32 merged on Robert's "Merge PR 32" (af13efb), Pages deploy success, live pages verified. Risk left: EL, DE and IT not proofread by native speakers. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
