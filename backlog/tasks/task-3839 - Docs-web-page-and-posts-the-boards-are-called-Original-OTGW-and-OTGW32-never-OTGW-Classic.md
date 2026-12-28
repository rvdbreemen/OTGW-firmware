---
id: TASK-3839
title: >-
  Docs, web page and posts: the boards are called Original OTGW and OTGW32,
  never OTGW Classic
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-24T23:45:17Z'
updated_date: '2026-12-28T21:32:52Z'
field_updated_at:
  status: '2026-12-28T21:32:52.165Z'
  content: '2026-12-28T21:32:52.165Z'
labels:
  - docs
  - webui
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3795000
workflow_history:
  - at: '2026-12-24T23:45:18Z'
    status: To Do
  - at: '2026-12-25T08:59:04Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T09:04:53Z'
    checked: {ac: [6]}
  - at: '2026-12-28T20:54:22Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-28T21:32:52Z'
    from: In Progress
    status: Done
    checked: {ac: [5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, typed in the coordinator session, 2026-12-25 00:38: "In de handleidingen en uitingen moet je altijd the Orginal OTGW en OTGW32 gebruiken. Nooit "OTGW Classic"."

The two boards are called "Original OTGW" and "OTGW32" everywhere a user reads, in Dutch too ("de Original OTGW"). Also no loose "a Classic".

Parts: manuals, README and other user documents, and the gate (otgw-docs); web page and firmware texts (otgw-webui); public posts (BlueFlame).

Stays as it is: ADRs, published release notes, code identifiers and setting values such as otgw-classic, esp32-classic and boardmode, and "the classic UI", which is the old web page. The file names of chapter 12 stay too, so that existing links keep working.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The English and Dutch manuals, docs/MANUAL.md and README.md call the boards Original OTGW and OTGW32; build_manual.py --check passes and no link or anchor is broken
- [x] #2 The texts of the web page in all languages and the firmware texts that a user reads use the same names, and the hardware definitions and API use the slug otgw-original; setting values other than hardware_type and the labels do not change
- [x] #3 A test goes red when a manual, the README, a web page text, the i18n pack, the firmware text, a hardware definition, the [Unreleased] part of the CHANGELOG or a new release note calls the board Classic or uses otgw-classic. It is shown red on the text before the change and green after it
- [x] #4 The manual quotes the choices of the setting Hardware board exactly as the web page shows them, in the same build
- [x] #5 New public posts use the names, and the texts that writers copy from (release skill, post templates) are changed
- [x] #6 The three rule files say Original OTGW
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-25 00:54, on the board name on the website and on old release pages: "Wel website, geen oude pagina's (Recommended)". The website changes too (otgw-ux-designer); release pages that are published stay as they are.

Robert, interactive in the coordinator session, 2026-12-25 02:02, on the name in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md: "Ja, vervangen (Recommended)". Only the product name "OTGW Classic" becomes "Original OTGW"; no rule changes and code names such as otgw-classic stay. The coordinator makes this change; the commit follows here.

#6: the coordinator changed the name in CLAUDE.md, AGENTS.md and .github/copilot-instructions.md in fca054c11 (on dev, 2026-12-25). Read back on dev: no "OTGW Classic" is left in the three files. The coordinator reports tests/test_adr_governance.py 21 passed.

2026-12-25 otgw-docs, for #5: the release skill is changed and the posts since the rule use the names (one post of 00:32 was corrected at 00:41). Still open: the drafts for the RC3 texts of 2026-12-24 say "OTGW Classic". #5 is ticked when the RC3 texts are out with the right names.

2.0.0 gate 2026-12-28 (otgw-docs): In Progress, AC #1 to #5 open (#6 ticked). Done so far: the release skill and the posts since the rule use Original OTGW and OTGW32, and the RC5 and 2.0.0 notes and CHANGELOG use the names. Remaining: manuals, docs/MANUAL.md and README (manual check), web page texts in five languages and firmware texts, the red/green test, the Hardware board choices in the manual, post templates. Class b (docs and test work, no firmware risk): otgw-docs for #1, #4, #5, otgw-webui for #2, otgw-dev for #3. Not a release blocker; finish in the window or move to 2.0.1. See OTGW-field-data/_comms/2.0.0_gate_decision_sheet_2026-12-28.md.

2026-12-28 21:45 Robert, CLI (no message id), for the 2.0.0 release: "De term 'otgw-classic' moet zijn 'otgw-original'" and "En ik wil het in de 2.0.0 release goed hebben. Daar mag 'Classic' of 'otgw-classic' niet meer voorkomen in API's of hardware definities." Confirmed both the API value and the visible name: "Ik bedoel biede." This overrides the earlier "API values do not change" of #2 for hardware_type: the slug is otgw-original. AC #2 text changed to match.

2026-12-28 ~21:47 Robert, DM (coordinator relay), wording: only current facts in the docs, manuals, API docs and tests; no story about a name change. The 2.0.0 release notes line (a textual correction after RC5) is written by the coordinator.

2026-12-28 otgw-dev (lane/task-3839-original, off origin/dev 89d1ac75a), done for #1 to #4: slug otgw-original in OTGW-firmware.h hardwareTypeName(), boards.h HW_TYPE_NAME and both Original OTGW rows of kBoardProfiles, webui/update.html hwOk; docs README, docs/MANUAL.md, docs/api/MQTT.md, docs/api/openapi.yaml, docs/hardware/PINOUT.md, manuals EN ch09/ch11/ch12 and NL h09/h11/h12; visible names in boards.h (Nodoshop OTGW Original (ESP32-S3), Nodoshop OTGW Original (LOLIN S3 Mini), ..., (LOLIN S3 Mini Pro)), settingsHelp.h, v2.js/v2.html, i18n de/el/it/nl, firmware debug lines in OTGW-firmware.ino and OLED.ino, manuals EN/NL and docs/MANUAL.md regenerated (build_manual.py --check: matches the chapters). Guard: tests/test_board_name_3839.py checks the slug, the hardware definitions, settingsHelp.h and the i18n packs; the WebPage expectedFailure is removed. Red on origin/dev 89d1ac75a with the new test (7 failures: 12 doc lines, hardware definitions, settings help, slug docs, board choices, 46 web values), green on the lane (13 tests OK). Other tests updated and green: test_board_cap_ot_tx_rmt.py 6 OK; test_diyless_review_fixes.py 18 OK; test_capture_discovery.py 34 OK; test_setting_gpio_range.py 5 OK; test_board_pin_reserved.py 5 OK; test_w5500_otdirect_only_on_otgw32.py 6 OK; test_board_profile_equivalence.py 1 OK; webui board-setting-3525 3 OK, credits-page 14 OK, update-orchestrator 71 OK (60 pass, 11 skipped), registration-3835 30 OK. Open here: #5 (posts and post templates, BlueFlame/otgw-docs); a client that compares hardware_type must accept otgw-original.

Waiver after Robert's interactive answer, 2026-12-28 22:30 (CLI), verbatim: "2 B". Q2 of the interactive batch 22:27 (option B: close tomorrow morning the bench and host evidence tasks, and waive the code items TASK-3299.2, TASK-3023, TASK-3116 AC3, TASK-2949.4 and .5, TASK-3839 AC5). Waived for 2.0.0: AC #5 only. Risk that stays: the texts that writers copy from (post templates) are not all changed; new public posts must keep using Original OTGW and OTGW32 by hand. Follow-up: 2.0.1. Resolution 2026-12-28: the rename commit 81f13c70e (lane/task-3839-original) rebased onto origin/dev c388eb8b3 brings the ticks of AC #1 to #4, the reworded AC #2 and AC #3 and the mandate notes; with AC #5 waived and ticked here all six ACs hold and the task is Done. The rename change is already in the 2.0.0 release (release/2.x 4391a1670).

Waiver AC5 (Robert, interactive 22:30): "2 B" for "New public posts use the names, and the texts that writers copy from (release skill, post templates) are changed"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The boards are called Original OTGW and OTGW32 everywhere a user reads; hardware_type and the hardware definitions use the slug otgw-original (TASK-3839, beta.1045; the rename change is already in the 2.0.0 release as release/2.x 4391a1670).

Evidence: manuals (EN and NL), docs/MANUAL.md, README, docs/api/MQTT.md, docs/api/openapi.yaml, docs/hardware/PINOUT.md, the firmware debug lines, boards.h, settingsHelp.h, v2.js/v2.html, webui/update.html and i18n de/el/it/nl updated (build_manual.py --check matches the chapters); tests/test_board_name_3839.py 13 OK, red on origin/dev 89d1ac75a with 7 failures; evaluate.py --quick 115 passed, 0 failed, 1 pre-existing warning; AC5 waived by Robert, interactive 2026-12-28 22:30, "2 B", follow-up 2.0.1 (public posts keep using Original OTGW and OTGW32 by hand).
<!-- SECTION:FINAL_SUMMARY:END -->
