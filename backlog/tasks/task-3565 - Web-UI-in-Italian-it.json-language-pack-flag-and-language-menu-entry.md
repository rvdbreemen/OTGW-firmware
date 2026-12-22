---
id: TASK-3565
title: 'Web UI in Italian: it.json language pack, flag and language menu entry'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T23:13:12Z'
updated_date: '2026-12-22T16:46:29Z'
labels:
  - i18n
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3566
priority: medium
ordinal: 1445000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Remote telemetry (dashboard /api/units, 2026-12-18) shows units in NL (8), GB (2), DE (1), IT (1), one without position. The web UI has en/nl/de/el; Italian is missing. Robert asked in the session of 2026-12-18 (interactive, 00:04): 'vertaal de OTGW-firmware voor landen die missen'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 i18n/it.json has the same key set, the same {{...}} placeholders and the same HTML tags per key as i18n/de.json (validator output)
- [x] #2 v2.js I18N_LANGS and the v2.html language menu offer Italiano (IT) with a flag; the webui tests that list languages include it and pass
- [ ] #3 glossary.md has an Italian column, written before the pack
- [ ] #4 build.bat stages i18n/it.json.gz; evaluate.py --quick shows no new FAIL
- [x] #5 Screenshot of the UI in Italian against the fake device
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Italian glossary column. 2. Parity validator (keys, placeholders, tags). 3. Translate it.json from the English source in v2.js I18N_EN (subagents per key range, glossary binding), merge, validate. 4. I18N_LANGS, lang menu li, flags/it.svg, .flag-it CSS, tests. 5. bump-prerelease, build.bat, evaluate --quick, run_tests. 6. IT screenshot via OTGW-site tools/screenshots.mjs. Machine translation, no native review: say so.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 00:52 build.bat esp32-combo at 4724e7f4c (beta.652, rebased on origin/dev 627e827c4): rc=1, 'Build completed successfully' count 0. build.py: 'LittleFS budget exceeded: assets need 584 KiB + 96 KiB runtime reserve = 680 KiB, partition is 640 KiB (40 KiB over)'. it.json.gz is 38565 bytes.

Baseline: every dev build since 2026-12-07 (wt-3231 .. wt-3499, OTGW-firmware 80a2971) logs 'LittleFS minimum image size: 540 KiB', so dev has 4 KiB headroom (540 + 96 = 636 of 640). Any new language pack exceeds the budget. Blocked on a maintainer decision (repartition with USB reflash, smaller runtime reserve, packs off LittleFS, or hold Italian). Commit 4724e7f4c stays local on lane/i18n-it, not pushed.

Maintainer decision 2026-12-18 (interactive, 01:00): Robert answered "C" to the question how to make room for language packs, where C = language packs not on LittleFS, fetched by the browser from GitHub Pages as in ADR-321, English built in as offline fallback (A repartition, B smaller runtime reserve, D hold Italian were rejected).

2026-12-18 10:20: renumbered from TASK-3524 (ID clash with the DIYLESS TASK-3524 on origin/dev); depends on TASK-3566 (was TASK-3525). The ADR for the mechanism is ADR-362 (was ADR-357, also a clash). it.json synced with origin/dev 0e4777c24: added settings.board_banner_lolin_nopic, settings.hint.boardmode, values.enum_board_classic_mini/_classic_pro/_otgw32/_diyless; removed settings.hint.hardware_interface_override, values.enum_board_pic/_otdirect (removed on dev).

otgw-webui 2026-12-19, backlog cleanup: AC2 ticked with evidence from this session: node --test tests/webui/lang-menu.test.mjs 7 of 7 pass (Italiano entry and flag asserted) and tests/webui/i18n-lang.test.mjs 6 of 6 pass, run on tree b9c510176 (local lane, rebased on 4be94b44d). Open and why: AC1 the placeholder and tag equality with de.json is only covered per remote pack by i18n-remote-packs-3566 13 of 13, I have no standalone validator output for it. AC3 glossary column and it.json landed in the same commit f2b27e7da, so 'written before the pack' cannot be shown. AC4 is superseded by TASK-3566: it.json is a remote pack and is deliberately not staged (a test fails if a remote pack is staged). AC5 screenshot needs a Chrome slot, not taken.

Waiver AC4 (Robert, DM 1583842154885685258): "Klaar niet wachten." for "build.bat stages i18n/it.json.gz; evaluate.py --quick shows no new FAIL"

Waiver context 2026-12-19 (otgw-webui, relayed by the coordinator; the DM id is Robert's, read from the coordinator message): interpreted as: waive AC4, do not wait. Reading is ours. Risk that stays: none known. AC4 is superseded by TASK-3566, where it.json is a remote pack that build.py deliberately does not stage (a test fails when a remote pack is staged), and the web UI side is green (i18n-remote-packs-3566 13 of 13 on tree b9c510176). Follow-up: TASK-3566.

2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: AC5: screenshots shots/3565_it_{home,settings}_{1280,375}.png of the Italian UI against a fake device; the remote pack is answered from i18n/it.json of the tree, nothing was fetched from GitHub.

Waiver AC3 (Robert, interactive 09:33): "A. Volgorde vervalt (Recommended)" for "glossary.md has an Italian column, written before the pack (option A: the order lapses, the column itself counts)"

Source of the AC3 words: Robert's clicked label in the coordinator session on 2026-12-22 (question 5; question as DM 1584741899766341663). Risk that stays: a term in the pack can differ from the glossary. Follow-up: none. AC3 stays unticked.

2026-12-22 otgw-webui, AC1 evidence on i18n of aed94ad3e: parity script over i18n/it.json and de.json: 2065 keys each, 0 missing, 0 extra, 0 {{...}} placeholder mismatches, 0 HTML tag mismatches.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Italian language pack in the web UI. AC1: it.json and de.json have 2065 keys each, 0 missing or extra, 0 placeholder and 0 HTML tag mismatches (i18n of aed94ad3e). AC2: lang-menu 7/7 and i18n-lang 6/6 on tree b9c510176. AC3 waived by Robert, interactive 09:33, 'A. Volgorde vervalt (Recommended)': only the order is dropped, the Italian column itself counts and is there (i18n/glossary.md lines 40, 91 and 118, column Italiano (it)); risk: a term in the pack can differ from the glossary; follow-up none. AC4 waived by Robert, DM 1583842154885685258, 'Klaar niet wachten.'; superseded by TASK-3566. AC5: screenshots of the Italian UI against a fake device. Not verified: review by a native Italian speaker, no look on a real unit.
<!-- SECTION:FINAL_SUMMARY:END -->
