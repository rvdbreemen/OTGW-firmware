---
id: TASK-3594
title: >-
  Website: rewrite the SAT vs Versatile Thermostat page to a neutral, respectful
  tone (all languages)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T19:10:00Z'
updated_date: '2026-12-19T19:19:00Z'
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
- [x] #1 Tone audit of the EN page with every adversarial passage listed and the replacement in the task notes
- [x] #2 EN page rewritten; an independent reader taking the VTherm author's perspective finds no passage that reads as belittling or unfair, and no technical fact changed
- [x] #3 NL, EL, DE and IT versions follow the new EN text; tools/check_site.py 0 problems; draft PR on OTGW-site, merge left to Robert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-19 (interactive, mid-turn): reference page https://www.versatile-thermostat.org/en/versus/smart-autotune-thermostat/ ; "Ik wil vanuit de kracht van SAT in mijn firmware redeneren. De visuele vergelijking vind ik wel goed gedaan." Tables, three columns and check marks kept.

Tone audit EN (old -> new): 'Judged as thermostats / A feature count is not a thermostat score' -> 'What SAT on the gateway adds / Built for the boiler'; 7/4/8 row classification ('only the first kind measures a thermostat') -> five SAT strengths (runs on the gateway, sets water temperature and uses modulation, burner protection 3-4 starts/h min 3 min, fail-safe hand-back, learns and applies curve) after crediting VTherm's room features; 'The bias is in the choice of rows...' removed, replaced by a sentence crediting VTherm's strengths; 'VTherm's table, re-checked' -> 'Feature overview'; 'VTherm column is VTherm's own claim' -> 'follows VTherm's own comparison table'; 'Our reading' -> 'Which one fits your system'; 'VTherm's home-automation rows do not change that' removed; 'Not in VTherm's table:' -> 'Added for boiler systems:'; 'whatever the boiler is set to' -> 'the boiler's own water-temperature setting applies'; 'fits no class better' -> 'class IV is also the closest fit'; EU section gains 'measures boiler controls only; says nothing about room-level savings'; Using-both: cause of the short cycling explicitly on SAT's side; '13.0 is an alpha' -> 'We read 13.0 while it was in alpha; the release may differ'; 'not relevant for a gas boiler' -> 'does not apply to a gas boiler'.

Independent reader (agent, VTherm author's perspective) on the first EN rewrite: 11 tone findings and 1 fact finding (my label 'burner protection' overstated SAT 5.1.0 and contradicted VTherm's per-room min on/off times; reverted to 'burner cycling at low load'). All applied. Fact check: all numbers, versions, class mappings and Yes/No/Partly values unchanged. Not applied: a new 'saves energy in unused rooms' row (SAT side needs a code check first). EN committed on OTGW-site branch claude/sat-vtherm-tone as 1a82952; check_site 21 pages, 1757 references, 0 problems.

NL, EL, DE, IT ported by four translation agents in parallel (each kept its page's existing terminology; each file 38+/36-, same footprint as EN); no leftovers of the removed phrases. check_site: 21 pages, 1757 references, 0 problems. OTGW-site commit f5a883d, draft PR https://github.com/rvdbreemen/OTGW-site/pull/31; merge (= public deploy) left to Robert. AC2 and AC3 ticked; task stays In Progress until Robert merges.

Robert (interactive, 19:18 UTC from date): "Merge PR 31". Merged as 7fbf0ce; Check and package + Deploy to GitHub Pages success; live check: EN shows 'Built for the boiler' and no 're-checked'/'bias in the choice'; nl/el/de/it show the new h1.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Comparison page rewritten to a neutral, respectful tone towards VTherm, reasoning from SAT on the gateway's strengths, in EN, NL, EL, DE and IT; tables, three columns and check marks kept. AC1: tone audit with every old->new passage in the notes. AC2: independent reader from the VTherm author's perspective; 11 tone and 1 fact finding applied, all numbers, versions, class mappings and Yes/No/Partly values unchanged. AC3: check_site 21 pages, 1757 references, 0 problems; draft PR OTGW-site#31, merged on Robert's "Merge PR 31" (7fbf0ce), Pages deploy success, live text verified by curl. Risk left: the four translations were done by agents and not proofread by native speakers. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
