---
id: TASK-3489
title: >-
  Web UI: while hot water is active and msgID 26 was never seen, the DHW box
  shows the flow temperature, labelled as flow without a DHW sensor
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T21:27:31Z'
updated_date: '2026-12-27T08:02:35Z'
field_updated_at:
  content: '2026-12-27T08:02:35.035Z'
  status: '2026-12-27T08:02:35.034Z'
labels:
  - ux
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1381000
workflow_history:
  - at: '2026-12-24T14:31:24Z'
    checked: {ac: [6]}
  - at: '2026-12-25T13:29:08Z'
    checked: {ac: [2, 3, 8, 9, 10]}
  - at: '2026-12-27T08:00:44Z'
    checked: {ac: [1]}
  - at: '2026-12-27T08:02:35Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (2026-12-16, interactive, option B in 2.0.0): in a tester capture the boiler sent no msgID 26 at all, the flow (msgID 25) was 60 to 71 degrees during a hot water run, and the UI showed 'DHW --' because v2.js applyFrame sets model.dhw only from msgID 26 (v2.js:2769). Display rule: when the DHW-active status bit (model.dhw_on, v2.js:2737) is set and msgID 26 has never been seen on this bus, the DHW box shows the flow temperature with a visible label such as 'flow, no DHW sensor'. Never shown as if it were a DHW sensor reading. msgID 26 wins as soon as it is seen. DHW not active: the old dash. Web UI only: no firmware, MQTT or REST change; model.dhw stays untouched (the fallback is computed at display time, never stored, never sent to the graph or history). DHW display spots found: aDhw chip (v2.js:3477, 3541), LCD (3504), bDhw tile (3587), value cell (3639).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 While model.dhw_on is set and msgID 26 was never seen on this bus, the DHW box shows the flow temperature with the visible label 'flow, no DHW sensor', translated in nl, de and el; the value is never presented as a DHW sensor reading
- [x] #2 msgID 26 wins as soon as it is seen (same 'seen' notion as the OT support grid, no invented timer); when DHW is not active the old dash shows; nothing is shown when flow is unknown
- [x] #3 model.dhw and the graph/history series stay untouched: the fallback exists only at display time, no change to MQTT or REST
- [x] #4 Red-then-green page test with synthetic frames on the old v2.js: hot water on, no ID26, flow 70 shows the labelled flow; ID26 present shows the real value; DHW off shows the dash
- [x] #5 Screenshots with synthetic data (labelled flow, real DHW value, dash), desktop and 375 px, and the neighbour page tests pass
- [x] #6 Bench on .76 through the bench-tester in the LittleFS-only candidate batch
- [x] #7 No display path reads model.dhw directly any more except through the one helper (grep or test check); the graph and history keep model.dhw
- [x] #8 The 'seen' predicate for msgID 26 is written once and shared by the OT support grid cell state and the DHW helper, so the DHW box and the grid cannot disagree (a unit whose grid says Not seen for 26 shows the labelled flow)
- [x] #9 persisted support map (otSup) is loaded once at start through the single-flight queue within rest_max_inflight (2 when none is reported), no extra parallel call at page load, no retry loop; until it has loaded, or when the GET fails, the helper shows the old dash and never the label
- [x] #10 Page test adds: otSup not yet loaded shows the dash; otSup says seen shows the real value or the dash, never the flow; otSup says never seen plus DHW on plus flow shows the label
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One helper dhwShown() in v2.js returns {text, flowFallback}: the old dash when the DHW-active bit is off, when flow is unknown, when the persisted support map has not loaded or its GET failed, or when msgID 26 was seen; the real value when model.dhw is set; the labelled flow only when the DHW bit is on, the support map has loaded, msgID 26 was never seen and flow is a number. The seen predicate is extracted from supState() into one function used by the grid and the helper. The five display places (aDhw chip in two spots, LCD line, bDhw tile, value cell) call the helper; the graph and history keep model.dhw. otSup is fetched once at start through the existing single-flight path. Label text in English plus nl, de, el packs. Test: location of frames synthetic (hot water on, no ID26, flow 70; ID26 present; DHW off; otSup not loaded; otSup seen; otSup never seen) red on old v2.js, green on the fix, plus a grep-style check that no display path reads model.dhw directly. Committed after 3484 and 3488 so each commit stays one task; same LittleFS candidate.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-18 handoff (otgw-webui): code and test written locally in wt-ba-gruijter, NOT committed: v2.js (dhwView, dhwText, dhwChipCaption, supIsSeen, otSupLoaded, fetchOtSupport 2.6 s after start, 5 display places), i18n nl/de/el (lcd_dhw_flow, dhw_flow_label, dhw_flow_chip), tests/webui/dhw-flow-fallback-3489.test.mjs.

Evidence so far (tree 5a0c8958b plus the uncommitted diff): green run 10 of 10 pass, rc=0, chrome.exe 0 to 0 (log lane-green-dhw-flow-fallback-3489.log in OTGW-field-data/webui-lane-2026-12-16/logs). Red run on the old data copy from abcfb3783: 10 tests, 4 pass (F2 F3 F4 F5 dash cases) and 6 fail (F1, F6 nl/de/el, G1, G2), rc=1. A first green run had 9 of 10 (G1 failed because the test sliced CRLF source wrongly and counted comments); G1 was fixed and the green run repeated, so the first run is void for G1 only.

Open: neighbour page tests (ot-support-cell-ids-3488, room-tile-sat-target, no-sample-values, i18n-lang, i18n-no-hardcoded; the first attempt was stopped by the CPU gate at 99 percent, nothing ran), screenshots (labelled flow, real value, dash; desktop and 375 px), evaluate.py --quick, bench on .76 through the bench-tester. Then commit (bin/bump-prerelease.sh, task file staged) and ask the coordinator for a push slot. No Chrome run without his slot rule: CPU under 90, free RAM 4.5 GB or more, commit under 75, no build, lock free.

Designer review 2026-12-19 (otgw-ux-designer, spec file OTGW-field-data/_comms/ux/ux_specs_3492_3533_3489_2026-12-19.md): label becomes 'boiler flow (no DHW sensor)', LCD line 'Boiler flow {{temp}} degrees', value cell caption 'DHW: boiler flow (no DHW sensor)' (no nested brackets), mobile strip chip label 'Boiler flow' with title and aria-label 'Boiler flow 70 degrees, no DHW sensor', tile state line wraps to a second line, no new chip colour (no existing derived chip style found). Open: measured widths of the schematic chip caption and nl/de/el/it strings at 375 px, to be sent to the designer from the Chrome run.

2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: dhw-flow-fallback-3489 green 10/10, red on 1c0803bc4~1 (4 pass, 6 fail). Screenshots shots/3489_{labelled-flow,real-value,dash}_{1280,375}.png (synthetic). AC1 open: the wording 'boiler flow (no DHW sensor)' is the ux designer's (2026-12-19), Robert has not approved it yet. Defect seen: the short caption in the schematic DHW box is 96 SVG units wide in a 92 unit box in en, nl, de and el (3489-caption-width.log), so it sticks out on both sides; not fixed, B2 is unchanged.

2026-12-22 otgw-webui, fix on lane/b2-ui-fix (35c76280a), not in beta.723: the DHW caption cap is 88 units in the 92 unit box (was 96, wider than the box). dhw-caption-fit-3489 red 5/5 on the 35c76280a data, green 5/5 (en, nl, de, el, it). Natural widths 105 to 176 units are squeezed to 88; the Greek text is squeezed to half its width. The proposed long label measures 158 (en) to 228 (el) units and does not fit that box; it is not drawn there.

2026-12-22 otgw-webui, second commit on lane/b2-ui-fix after the second read (otgw-dev): the caption cap is 80 (the rounded box is 84 wide at the text baseline and a phone draws up to 3 units more than textLength), the boiler display line is capped at 116 in a screen of 124 (it overflowed in all five languages, up to 176), and the Greek caption is the designer's shorter 'ΠΡΟΣΑΓ., ΧΩΡΙΣ ΑΙΣΘ.' (no native Greek check). dhw-caption-fit-3489 now measures at 320, 375 and 1280 px: 35/35 green, on the data of 095fe2515 see fix/3489-v3-red-on-095fe2515-data.log.

2026-12-22 otgw-webui: the designer's shorter captions are in (nl 'AANV., GEEN SENS.', de 'VORL., KEIN SENSOR', it 'MAND., SENZA SENS.'; no native check for de or it) and the cap is 78 (at 80 nl and de reached 0.1 unit past the left edge at 320 px). Natural width at 1280 px and drawn share at cap 78: en 105 (74%), nl 110 (71%), de 116 (67%), el 124 (63%), it 119 (66%). dhw-caption-fit-3489 35/35 at 320, 375 and 1280 px.

Waiver AC1 (Robert, interactive 09:41): "A. Nieuwe tekst houden (Recommended)" for "visible label 'flow, no DHW sensor' (option A: 'boiler flow (no DHW sensor)' in the wide views, 'FLOW, NO SENSOR' in the small box, same meaning in every language)"

Source of the AC1 words: Robert's clicked label in the coordinator session on 2026-12-22 (question 23; question as DM 1584792425069805739). Risk that stays: none named. Follow-up: none. AC1 stays unticked; the other open criteria are not covered by this waiver.

Full text of the waived AC1: While model.dhw_on is set and msgID 26 was never seen on this bus, the DHW box shows the flow temperature with the visible label 'flow, no DHW sensor', translated in nl, de and el; the value is never presented as a DHW sensor reading. Only the label wording is waived, not the rest of the sentence.

2026-12-24 otgw-docs: AC6 is met. otgw-bench-tester, OTGW32 without PSRAM, 2.0.0-beta.835+eab8669 (RC2), 15:23 to 15:26; a replay took the place of the boiler, so not a real boiler. Without MsgID 26 the page shows 70 degrees with the flow label in all three views and cell 26 of the support table says not seen; with MsgID 26 = 55.0 all three views show 55 degrees as plain hot water. No page errors, no crash log, settings equal. Evidence: OTGW-field-data/bench-76/rc2_3489/run.out and the step3 and step5 pictures. Seen besides: with the page open, cell 26 turns to seen, although the lines come from a replay.

2026-12-25 otgw-docs, evidence opened and read back. tests/webui/dhw-flow-fallback-3489.test.mjs, 15 of 15 in the full test run on 240132f1c, the code of 2.0.0-beta.883 (OTGW-field-data/_evidence/cand-883/result.txt).
#2: F4 (a real value wins), F5 (hot water off: dash), F7 (flow unknown: dash).
#3: G1 shows that only the setter of MsgID 26 and dhwView() use model.dhw; dhwView() is called only where the Home page draws. The five commits of this task change only v2.js and the version stamps, so MQTT and REST did not change.
#8: supIsSeen() is written once and used by the grid and by dhwView(); F10 compares the grid cell with the DHW box for seen and never seen.
#9: G2 (one GET after the start) and F9 (no second GET in 12 s after a failure). The call uses fetch(), which v2.js line 82 sends through the queue with the limit that the gateway reports. F2 and F8: dash when the GET failed or has not answered.
#10: F8 (not loaded), F3 (seen), F1 (never seen, hot water on, flow known).

Robert, interactive in the coordinator session, 2026-12-27, 08:57, asked which criterion texts may follow what the code does: "3489 en 3890". The option said for this task: tick #1, except the label text that he dropped earlier. #1 ticked with that; the label wording is covered by the waiver of 2026-12-22 above. The rest of the sentence: tests/webui/dhw-flow-fallback-3489.test.mjs, F1 (hot water on, MsgID 26 never seen, flow 70: the flow with the label in every view, the aria text included, so it is not shown as a sensor value) and F6 (the label in nl, de and el), 15 of 15 on 240132f1c (OTGW-field-data/_evidence/cand-883/result.txt).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
While hot water runs and the boiler never sent MsgID 26, the DHW box of the web page shows the flow temperature, labelled as boiler flow without a DHW sensor, in place of a dash. Web page only: no change to firmware, MQTT or REST.

Evidence per criterion. The page test is tests/webui/dhw-flow-fallback-3489.test.mjs, 15 of 15 on the code of RC4 (5a677a4bd, OTGW-field-data/_evidence/rc4-1017/result.txt).
#1: F1 (the flow with the label in every view) and F6 (nl, de, el). The label text itself is not that of the criterion. Robert let that go: "A. Nieuwe tekst houden (Recommended)" (interactive 09:41, 2026-12-22), and on 2026-12-27, 08:57, he approved ticking #1 except the label text: "3489 en 3890".
#2: F4, F5 and F7. #3: G1, and the commits change only the web files. #4: red on the page before the change (4 pass, 6 fail), green after it.
#5: screenshots with synthetic data at 1280 and 375 px, OTGW-field-data/_comms/b2-bench/webui/shots; tests/webui/dhw-caption-fit-3489.test.mjs, 35 of 35 at 320, 375 and 1280 px.
#6: bench on an OTGW32 with 2.0.0-beta.835+eab8669 (RC2), OTGW-field-data/bench-76/rc2_3489.
#7: G1. #8: F10. #9: G2, F9, F2 and F8. #10: F8, F3 and F1.

Limits. The bench run was a replay on an OTGW32, not a real boiler. The German, Italian and Greek captions were not checked by a native speaker. No screen reader was used; the test checks the aria text.

Public since 2.0.0-beta.732; CHANGELOG has the line. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
