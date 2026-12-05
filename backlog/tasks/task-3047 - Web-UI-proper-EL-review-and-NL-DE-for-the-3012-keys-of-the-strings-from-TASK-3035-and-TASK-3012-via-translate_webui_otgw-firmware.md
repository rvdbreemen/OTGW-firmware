---
id: TASK-3047
title: >-
  Web UI: proper EL review (and NL/DE for the 3012 keys) of the strings from
  TASK-3035 and TASK-3012 via translate_webui_otgw-firmware
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T05:56:00Z'
updated_date: '2026-12-05T06:24:00Z'
labels:
  - webui
  - i18n
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1148000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3035 and TASK-3012 added or changed strings in the language packs. EN, and NL/DE for the TASK-3035 copy, follow otgw-ux-designer's README (docs/reviews/2026-11-25_room-temperature-labels/README.md). The EL strings of both tasks, and the NL/DE strings of the two TASK-3012 keys (tools.sat_big_idle_anti_cycling, tools.sat_sub_stopped_takeover), were written by otgw-webui directly, NOT through the translate_webui_otgw-firmware skill (no glossary, no adversarial reviews, no editor pass): EL unreviewed. Keys: graph.series_room_thermostat, graph.sat_room_note, home.room_sat_label, home.room_thermostat_sub, home.room_thermostat_none, home.room_sat_tip (now with {{src}}), tools.legend_room_sat, tools.sat_room_src_other, tools.sat_big_idle_anti_cycling, tools.sat_sub_stopped_takeover; graph.series_room is back to its old value. Do it after the beta that carries TASK-3035/3012 (coordinator, 2026-11-25).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The EL strings of the keys above went through translate_webui_otgw-firmware (glossary, two adversarial reviews, editor pass) and the changes are committed
- [x] #2 The NL and DE strings of tools.sat_big_idle_anti_cycling and tools.sat_sub_stopped_takeover went through the same review
- [x] #3 tests/webui/i18n-*.test.mjs and python evaluate.py --quick show no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Process (translate_webui_otgw-firmware rules, run by hand: no Workflow, scope is 10 keys): glossary i18n/glossary.md read; two adversarial reads as read-only subagents (A: native Greek tone, grammar, terminology; B: clarity, placeholders, length, consistency, NL/DE); editor pass by otgw-webui judged each finding against the code and the sibling strings. Placeholders {{temp}} {{source}} {{src}} {{thermostat}} unchanged in all three packs.

EL changes accepted: home.room_thermostat_sub 'μέσω {{source}}' -> 'SAT: {{source}}' (μέσω takes the genitive, sources are nominative: 'μέσω αισθητήρας BLE', 'μέσω καμία'); home.room_sat_tip 'με την οποία' -> 'βάσει της οποίας'; tools.legend_room_sat 'Χώρος (SAT)' -> 'Εσωτερική (SAT)' (pairs with legend_room and legend_outside in the same legend); tools.sat_big_idle_anti_cycling 'Αδράνεια · παύση αντι-κύκλωσης' -> 'Σε αδράνεια · προστασία από συχνές εκκινήσεις' (siblings start 'Σε αδράνεια', glossary row 22, calque dropped); tools.sat_room_src_other 'εξωτερική' -> 'εξωτερική πηγή' (bare feminine adjective reads as the outdoor temperature in strings 2, 4, 6). NL 'extern' -> 'externe bron', DE 'extern' -> 'externe Quelle' (same fragment problem: 'via extern').

Rejected: reviewer B wanted home.room_sat_label 'ΧΩΡΟΣ · SAT'; kept 'ΕΣΩΤΕΡΙΚΗ · SAT' because v2.js:3205 swaps this text with h_home.svg_room ('ΕΣΩΤΕΡΙΚΗ') on the same tag element, so both must use the same word. DE 'Leerlauf · Taktsperre' kept (glossary row 22, sibling sat_boiler_anti_cycling, length). NL/DE tools.sat_sub_stopped_takeover unchanged: word-for-word prefix of sat_sub_stopped, same register. Open and out of scope: DE pack uses du-imperative 'Prüfe' in sat_sub_stopped(_takeover) while the glossary prefers the infinitive; de.json otd_remote_waiting says 'der Thermostat' where the pack otherwise says 'das'; the EN string 'via external' has the same fragment problem as NL/DE had. Native Greek speaker has not read these.

2026-12-05 otgw-docs bookkeeping sweep (coordinator order 07:21): AC1 and AC2 evidence is the note above (two adversarial reads, editor pass, tests/webui/i18n-el-review-3047.test.mjs red 0/4 on old packs, green 4/4); AC3 is the summary line (evaluate --quick 0 failed, i18n tests green). Nothing open; set Done. Not re-run today.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Evidence: tests/webui/i18n-el-review-3047.test.mjs (new, 4 tests): red 0/4 on the packs of origin/dev 34482bdf3 (OTGW_I18N_DIR=old copy), green 4/4 on the fix. One file per run: i18n-lang 6/6, i18n-no-hardcoded 3/3, i18n-followups 4/4, sat-chart-actual-flow 4/4 (Chrome count 0 before and after). python evaluate.py --quick: 110 checks, 103 passed, 0 failed, 0 warnings. Not verified: rendering (badge width of the longer EL idle badge, legend, tooltip); a native Greek reader; a bench screenshot run (coordinator arranges). No build, no push.
<!-- SECTION:FINAL_SUMMARY:END -->
