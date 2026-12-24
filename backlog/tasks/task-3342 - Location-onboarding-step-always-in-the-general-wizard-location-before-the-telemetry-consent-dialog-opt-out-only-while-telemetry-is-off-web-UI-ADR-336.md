---
id: TASK-3342
title: >-
  Location onboarding step always in the general wizard, location before the
  telemetry consent dialog, opt-out only while telemetry is off (web UI;
  ADR-336)
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-09T23:12:09Z'
updated_date: '2026-12-24T12:44:06Z'
field_updated_at:
  status: '2026-12-24T12:43:12.602Z'
  content: '2026-12-24T12:44:06.411Z'
labels:
  - webui
  - remote-telemetry
milestone: 2.0.0
dependencies:
  - TASK-3341
references:
  - >-
    docs/adr/ADR-336-the-location-becomes-a-general-setting-asked-in-onboarding-and-required-for-remote-telemetry-with-unchanged-telemetry-wire-names-amends-adr-318-and-adr-299.md
priority: high
ordinal: 1302000
workflow_history:
  - at: '2026-12-24T00:01:41Z'
    checked: {ac: [5]}
  - at: '2026-12-24T01:28:46Z'
    checked: {ac: [3, 7]}
  - at: '2026-12-24T08:21:55Z'
    checked: {ac: [2, 4, 6]}
  - at: '2026-12-24T12:43:12Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Web UI part of ADR-336 (Proposed). Robert 2026-12-09: the location is a general setting, always part of onboarding, independent of SAT, and required when remote telemetry is switched on (choice B1: 'Opt-out blijft, behalve met telemetrie'). Copy and the step design come first from otgw-ux-designer, before any code. Depends on the firmware task TASK-3341 for the new keys. Robert 2026-12-09 (CLI, relayed verbatim by the coordinator): 'Als de locatie van een unit aangepast wordt, moet dit altijd doorgegeven worden aan remote telemetry als dat aanstaat.'
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The copy and the step are designed by otgw-ux-designer first; the agreed copy is quoted in the task notes before the first code commit
- [x] #2 A unit that runs telemetry without a location gets the location dialog at the next web UI visit, and telemetry keeps running meanwhile
- [x] #3 The web UI posts locationlat/locationlon; the old keys returned by REST GET are in SET_HIDE_ROW, so no row shows twice; opt-out shows the location as not set
- [x] #4 Every new string goes through the language packs; the web UI tests run one file at a time and are green; screenshots before and after at 375 px and on desktop with synthetic coordinates; python evaluate.py --quick shows no new FAIL
- [x] #5 Bench by otgw-bench-tester: the wizard step, the telemetry switch-on order and the opt-out rule on a real unit; with telemetry on, a location set in the wizard shows in the device record within 120 s; ledger line
- [x] #6 The general wizard always shows a location step (confirm or change), with SAT on or off; the location gets its own card in Settings category system (no new rail item), outside the SAT lock (satChangeLoc leaves SAT_LOCK_IDS); SAT Weather keeps its toggle and the Set up a source path and gets an Open in Settings pointer row through selectSettingsCat/consumeReveal; the card ships before the SAT page drops its Location row (ADR-336 Decision 4, otgw-ux-designer PROPOSAL.md section 13)
- [x] #7 Switching remote telemetry on shows the location dialog before the ADR-299 consent dialog; without a location telemetry stays off and the consent dialog is not shown; cancelling the location dialog means 'not now' (no final ADR-299 No; architect's reading, open question to Robert in ADR-336, follow his answer); 'Do not use a location' is not offered while telemetry is on
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Copy decisions from the architect and the ux-designer, relayed by the coordinator (2026-12-10 00:30), source OTGW-field-data/ux-satnav-2026-12-09/COPY-location-ux.md. (1) Drop the purpose sentence 'dashboard places each gateway on a map' from the copy: neither Robert nor ADR-302 names a purpose, so loc.treq_why is not written; if Robert supplies a sentence it is added.

(2) Keep '0.1 degree (about 11 km)' (ADR-302:122) and make loc.row_hint_set say the same as loc.tel (COPY section 3.4 and 5.3). The new strings of the copy use only 'about 11 km'. The wording of loc.tel and loc.row_hint_set was not compared string by string in this note; do that when the keys are edited.

(3) OPEN for Robert, nothing is changed: rtel.dlg_sent says 'If you entered a location for the weather feature ...', which is slightly inexact now that the location is required for telemetry. Option A (the architect's advice): leave it in 2.0.0 and reword it with the next consent version, together with the nl, de and el translations (ADR-302 Decision 9, ADR-309). Option B: reword it now, which means consent_ver 2 and everyone is asked again (ADR-302 Decision 1), and ADR-336 Must Not forbids raising consent_ver for this change, so B needs an amendment of ADR-336. The coordinator puts it on the morning list; this task touches no rtel.dlg_* key.

(4) ADR-309 keeps the telemetry consent text English in every language pack for the first telemetry beta: do not translate the rtel.* consent strings. The copy adds three new rtel.* keys (rtel.loc_hint, rtel.switch_loc_hint, rtel.loc_needed) with placeholder nl, de and el strings; whether these three count as consent text under ADR-309 was not stated in the message and is to be confirmed with the architect before the translate run.

(5) The copy file lists 25 new keys (loc.* 18, rtel.* 3, sat.loc_ptr_* 4) and five changed values (loc.confirm_body, loc.row_hint_set, tools.sat_geo_link, tools.sat_sun_ha_weather_loc, groups.location_weather); the nl, de and el strings in it are unreviewed placeholders that go through the translate_webui_otgw-firmware skill (sync) and a native read.

(4) CORRECTED by the architect (otgw-architect, 2026-12-10 00:38, read from the architect's message; the cited files were not re-opened in this note): ADR-309 does not apply to rtel.loc_hint, rtel.switch_loc_hint and rtel.loc_needed. ADR-309 Decision 2 (line 81) covers only the approved consent text, which is rtel.dlg_* plus the title. tests/webui/i18n-telemetry-consent-sync.test.mjs pins rtel.dlg_* to the English text byte for byte (:1-4, :31-35), lets only 'title', 'id_hint', 'consent_value_date' and 'reason_http' stay English (SAME_OK.all :41-42) and requires every other rtel key to be translated in nl, de and el (:47-52). Consequences for this task: the three keys need real nl, de and el translations (English placeholders fail that test; a temporary SAME_OK line with a reason is the undesirable fallback); none of them may sit inside the consent dialog or be named dlg_*, because text in the consent dialog belongs to the versioned consent text, would need consent_ver to rise and would ask every user again (ADR-302 D1; ADR-336 forbids that for this change). They belong in the location dialog, on the Settings card and at the telemetry switch. No ADR text changes. This replaces the open question at the end of note (4) above.

2026-12-10 otgw-architect: ADR-336 is Accepted (Robert, interactive 07:45 via the BlueFlame session, relayed by the coordinator). The open question of AC7 is answered: cancelling the location dialog on the way to switching telemetry on means "not now" (Robert, about 07:49: "A: Niet nu (Recommended)"): telemetry stays off, no final ADR-299 "No", and no extra web UI code (remotetelemetryasked is not written on cancel).

2026-12-10 13:17, from the coordinator, relaying otgw-ux-designer (copy file OTGW-field-data/ux-satnav-2026-12-09/COPY-location-ux.md, section 3.6 'A board without PSRAM' and section 5 point 8; Robert's rule of 2026-12-10, TASK-3369): on a board without PSRAM the location dialog, the saved message, the row hint and the Location card must contain NO text about telemetry. Omit loc.tel_title and the loc.tel footer, loc.saved_tel, loc.row_hint_set and loc.optout_tel_note; use the two new whole-string keys loc.card_desc_nopsram and loc.confirm_body_nopsram (EN, nl, de, el). The B1/B2/B3/C keys (loc.treq_*, rtel.loc_*, loc.tel_on_*) must never be reached without PSRAM. Use the health answer (rtel.psram, the same source as the Settings card) and show no telemetry text at all while it is not known yet. Test to write with the implementation: with psram false, no text of the dialog, the saved message, the row hint or the Location card contains 'telemetry'. Not urgent; it follows when this task is picked up.

Robert 2026-12-10, interactive 23:04: '3339 gating, 3338/3341/3342 niet'. This task is a Known issue for 2.0.0 stable, not a gate (class waivable, TASK-1740 plan table 2.4); it stays in the 2.0.0 milestone until Robert says otherwise.

otgw-webui 2026-12-19, backlog cleanup, reconcile with TASK-3484/3346/3227: by reading the code, AC3 (posts locationlat/locationlon, old keys not shown twice) is what TASK-3484 landed (v2.js TASK-3484 blocks, test location-keys-3484 K1/K2). AC6 (Location card in Settings, outside the SAT lock) is what TASK-3346 landed (test location-card-3346, setcard-location). AC7 order location dialog before consent: tests location-save-order-3427 and location-dialog-3227 are the candidates. I have NOT run these tests in this session (no Chrome slot), so no AC is ticked; after the slot run I tick AC3, AC6, AC7 with the run output or mark the remainder as the real gap. AC1 designer copy, AC2 telemetry keeps running, AC4 screenshots and AC5 bench are still open. Proposal: split the unfinished part into a new task once the slot run shows what is left.

2026-12-22 otgw-docs: manual corrected to the current build (ch05 EN and NL, docs/MANUAL.md): switching remote telemetry on does not ask for a location first, and the opt-out is offered also while telemetry is on and then erases the place. Checked in data/v2.js and settingStuff.ino on origin/dev. When AC6 and AC7 land, the same commit puts the manual text back (otgw-webui, per the coordinator).

2026-12-22 otgw-webui, AC1 copy. Designed copy: OTGW-field-data/ux-satnav-2026-12-09/COPY-location-ux.md sections 3.1 to 3.6 (EN, NL, DE, EL; NL, DE and EL not reviewed by a native reader); review M1 to M11: OTGW-field-data/_comms/ux/ux_review_3342_3525_2026-12-22.md. New EN keys beyond the copy file: loc.cancel 'Cancel'; loc.optout_failed 'Could not confirm that the location was removed. Check the location and try again.'; loc.save_unconfirmed 'Could not confirm what the gateway saved. Check the location and try again.'; loc.searching 'Searching for places…'. Italian texts are otgw-webui drafts, not reviewed.

2026-12-22 otgw-webui, page evidence on lane/ba-combined: node --test tests/webui/location-gate-3342.test.mjs 11 pass 0 fail; the same test on the web data of 480d07bcc 0 pass 11 fail. Screenshots at 375 px and 1280 px with synthetic coordinates: OTGW-field-data/_comms/ux/shots_3342_2026-12-22/. Manual paragraphs about the location flow restored to the text before 706e45b80. NOT verified: bench, native reading of the translations, UX designer recheck.

2026-12-22 otgw-webui, lane/ba-3342c (local): R1 and R2 done; web tests of the location and telemetry area green one file at a time (a11y 12, location gate 14, dialog 20, keys 6, optout save 6, save order 13, pointer layout 8, card 7, telemetry ui 11, optin 16, card phone 6, guide link 2, id hint 4, sat locked 6, row phone 1, onboarding SAT opt-in 9, i18n 6+3, no em dash 3). Known fact, not a defect (second read otgw-architect): 'location before remote telemetry' is enforced in the web UI only; the firmware accepts remotetelemetry On without a location (POST handler in restAPI.ino checks PSRAM and the consent text version). Whether the firmware must require a location is a scope question for Robert, asked only if a real case turns up. Not done: AC1 copy quote check, AC5 bench.

2026-12-22 otgw-webui: review fixes on lane/ba-3342c (Done screen shows the real state, focus returns after Not now/Keep/Change, a lost or mismatched location save is reported unconfirmed). Run so far: location-gate-3342 19/19, save-order 17/17, dialog-3227 20/20, card-3346 7/7, keys-3484 6/6, optout-save 6/6, pointer-layout 8/8; the other area files still to run.

2026-12-22 otgw-webui: ux diff-read of 60860a3d0 found that consent was possible before the settings arrived (location unknown counted as set; the firmware checks only the consent version). Fix: no header question until the location keys are there. Red on 60860a3d0: location-gate-3342 19/1, remote-telemetry-optin 16/1. Green on the fix: gate 20/20, optin 17/17, ui 11/11, dialog-3227, onboarding-sat-optin-3282, no-hardcoded. The other area files ran green on 60860a3d0 and were not rerun after this change.

Review fixes of 2026-12-23 are in beta.769 (804e631b2): F1 to F4 taken, checked by otgw-ux-designer by reading. F5 (Escape while the location is being saved) not taken, agreed with the coordinator: the save has no time limit, so ignoring Escape would lock the user in the dialog when the gateway hangs. Chrome: location-gate-3342 24/24 over two runs, 4 of 4 selected tests red on the code before the fixes (OTGW-field-data/_builds/artifacts-772-8eac85405/chrome/).

AC5 bench (otgw-bench-tester, 2026-12-23, .63 OTGW Classic with ESP32-S3, 2.0.0-beta.774+32c9fd5): the wizard step, the order when telemetry is switched on, Not now, and the opt-out rule all behave as the task describes; with telemetry on, a location set in the wizard was in the device record after about 3 s (limit 120 s). One measurement. Ledger 2.0.0-beta.774+32c9fd5, evidence OTGW-field-data/bench-location/.

2026-12-24, judged by otgw-webui.
Tick now:
- AC3 "The web UI posts locationlat/locationlon": location-keys-3484 6 of 6 (K1 no raw location row in the System card, K2 a saved place is written as locationlat then locationlon, for both key pairs) and location-card-3346 7 of 7 (after the opt-out the row shows no place but "Not used"; without a place "Not set"). Chrome run of the 776 lane on 83946c301, OTGW-field-data/_builds/artifacts-b2b/tests-776/summary.log. Remark: the raw rows are hidden through the settings map of the page, not through SET_HIDE_ROW as the criterion says; the behaviour is the one asked for.
- AC7 "Switching remote telemetry on shows the location dialog": location-gate-3342 24 of 24 (M1: location dialog first, no consent dialog, Not now posts nothing and telemetry stays off; M2: no opt-out while telemetry is on), same log. Bench on .63 and .76: ledgers 2.0.0-beta.772+8eac854 (17:14, 17:54) and 2.0.0-beta.774+32c9fd5 (20:47).
Not yet, a browser run after 03:15 decides:
- AC2 "A unit that runs telemetry without a location": the dialog at the next visit is tested; that nothing switches telemetry off meanwhile was not asserted. Assertion added, not run yet.
- AC4 "Every new string goes through the language packs": the language tests are green (telemetry consent 13, i18n-lang 6, no-hardcoded 3, no em dash 3, run today) and after-screenshots exist (_comms/ux/shots_3342_2026-12-22/). The "before" screenshots are missing; they are made in the same run.
- AC6 "The general wizard always shows a location step": tested with SAT on, not with SAT off. Test added, not run yet. The other parts are met.
Not met as written:
- AC1 "The copy and the step are designed by otgw-ux-designer first": the design came first (COPY-location-ux.md, 2026-12-09, named in the note of 2026-12-22, before the first code commit 804e631b2 of 2026-12-23 16:09). But the notes name the file and do not quote the copy, and I found no record of an agreement: the file itself says "EN is my proposal for Robert's OK". I compared the English table with the page on dev by script: 21 of 32 texts are the same, 7 differ and 4 were not found under their key. Six of the 7 differ only in the shorter path "Settings › Location" or button "Settings" (TASK-3346); the 7th (loc.card_title) may be a matching error of the script, not checked. A quote added now does not make "before the first code commit" true, so this needs Robert: accept the English texts as they are on the page and change or waive AC1.

Waiver AC1 (Robert, interactive 09:11 on 2026-12-24): "Ja, zo goed (Recommended)" for "The copy and the step are designed by otgw-ux-designer first; the agreed copy is quoted in the task notes before the first code commit". The English texts stay as they are on the page.

AC2, AC4 and AC6 (otgw-webui, 2026-12-24 04:54): location-gate-3342 25 of 25 in headless Chrome, with new checks: nothing is posted and telemetry stays on while the location dialog is shown (M10), and the wizard has the location step with SAT on and with SAT off (M5). Language tests green, 12 screenshots (6 before, 6 after, 375 px and 1280 px, no real location), evaluate.py --quick 112 passed, 0 failed on cd110d539. Evidence: OTGW-field-data/_builds/artifacts-b2b/tests-3342/.

Waiver AC1, completed (otgw-webui, 2026-12-24 12:55). Risk that stays: the designer's texts were written before the code (COPY-location-ux.md, 9 December), but the notes do not quote them and no agreement on them was recorded. The page differs from them in a few places, and nobody recorded a check of every text on the page against that file, so a small unintended difference in wording can remain. Follow-up task: none.

Waiver AC1 (Robert, interactive 09:11): "Ja, zo goed (Recommended)" for "The copy and the step are designed by otgw-ux-designer first; the agreed copy is quoted in the task notes before the first code commit"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The location step is always in the setup wizard, the location comes before the telemetry question, and the opt-out is offered only while telemetry is off. Public in 2.0.0-beta.835 (RC2).

AC2: tests/webui/location-gate-3342.test.mjs, M10: the dialog appears at the next visit, nothing is posted and telemetry stays on.
AC3: location-keys-3484 6 of 6 and location-card-3346 7 of 7.
AC4: language tests green, 12 screenshots (6 before, 6 after, 375 px and 1280 px, no real location), evaluate.py --quick 112 passed, 0 failed (OTGW-field-data/_builds/artifacts-b2b/tests-3342/).
AC5: bench on the Classic with ESP32-S3, ledger 2.0.0-beta.774+32c9fd5: wizard step, order, Not now and opt-out rule; the location was in the device record after about 3 s (limit 120 s).
AC6: M5 with SAT on and with SAT off, and location-card-3346.
AC7: M1 and M2, and the bench of ledgers 2.0.0-beta.772+8eac854 and 2.0.0-beta.774+32c9fd5.
location-gate-3342 is green on the RC2 commit eab86695c (_evidence/rc2-full/result.txt, 11:55), and that test file is on dev.

Waived, AC1 stays unticked: "The copy and the step are designed by otgw-ux-designer first; the agreed copy is quoted in the task notes before the first code commit"
Robert, interactive 09:11 on 2026-12-24: "Ja, zo goed (Recommended)". Risk that stays: the designer's texts were written before the code, but the notes do not quote them and no agreement on them was recorded; a small unintended difference in wording can remain. Follow-up task: none.
Four small points of the later review (keyboard focus, the switch after Yes, the board notice) are in TASK-3819.
<!-- SECTION:FINAL_SUMMARY:END -->
