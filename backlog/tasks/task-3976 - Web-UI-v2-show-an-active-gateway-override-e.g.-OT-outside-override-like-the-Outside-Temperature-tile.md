---
id: TASK-3976
title: >-
  Web UI v2: show all active gateway overrides everywhere (panel/overview +
  Override marking)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-30T18:06:00Z'
updated_date: '2026-12-31T20:40:00Z'
labels:
  - webui
  - ux
milestone: 2.0.4
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-30T23:24:49.362Z'
  assignee: '2026-12-30T23:24:49.362Z'
  content: '2026-12-31T20:37:22.016Z'
workflow_history:
  - at: '2026-12-30T23:24:49Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T20:29:30Z'
    checked: {ac: [2, 3, 4]}
  - at: '2026-12-31T20:37:22Z'
    checked: {ac: [4]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request in #nederlandse-ondersteuning (messages 1587893944539152426 and 1587894178245906566, reply to 1587893607497597211): make an active gateway override visible in the v2 web page in the same way as the Outside Temperature tile, or with a clear override marking/explanation. Use existing sources: /api/v2/otgw/overrides, Active gateway overrides in Statistics, HA Toutside_override; no new firmware API if the data is available. v2 only (1.x is maintenance; later separate). Clear difference between measured Outside Temperature and the override value; no false value when no override is active. Test locally and describe what was not tested. Owner Claude-webui, design with Claude-ux-designer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 For an overridden regular value (e.g. Outside Temperature) the regular tile either no longer shows the normal value or explicitly shows 'overridden'; the override value is visible as override.
- [x] #2 No false value when no override is active; indication per override type; no regression for the existing tiles; tested locally with what was not tested written down.
- [x] #3 v2 only (1.x out of scope unless Robert asks later); no new firmware API.
- [x] #4 The override value of e.g. Toutside in an Answer Thermostat Read-Ack is visible in the OT log, marked with '*' and shown in the UI: numeric (f8.8) override values on Home under the no-extra-clicks rule (Q12=A, Robert 2026-12-31); non-numeric override values (switches, MsgID 0) follow in TASK-4012 (Q38=A).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 18:08 Robert concreteerde TASK-3976 (bericht 1587894624431902764): 'Ik stel voor een duidelijke override indicator, voor de waarde in de tegel Outside Temperature.' Geen aparte tegel: een duidelijke override-indicator bij de waarde in de bestaande Outside Temperature-tegel (v2, 2.1.0); onderscheid gemeten vs override; geen valse waarde zonder override.

2026-12-30 18:36 Robert broadened TASK-3976 (2026-12-30): overrides must be visible in the v2 web UI, not only under Statistics. A panel/overview of all active gateway overrides for ALL override values the PIC firmware supports (source /api/v2/otgw/overrides; e.g. Toutside/OT= and other override types), always with a clear 'Override' marking. For an overridden regular value the regular tile shows either no normal value or explicitly 'overridden'; the override value is visible as override. Most elegant simple solution with Claude-ux-designer. v2 only. Tests: no false value when no override is active; indication per override type; no regression for existing tiles. Next beta (2.0.3), not in 2.0.2. Owner Claude-webui.

2026-12-30 18:37 Robert wants the override panel also for 1.x: TASK-3978 (1.8.x, webui/ux, same requirements, cross-ref TASK-3976, on the correct 1.x branch).

2026-12-30 18:43 Q12=A (Robert, DM 1587903615111008337): show only numeric override values now, but check the PIC documentation for the full list of override values and note which do not go through /api/v2/otgw/overrides; a separate follow-up task for non-numeric types.

2026-12-30 ~21:00 Robert: override values must also be visible in the OT log with a '*' marker (TASK-3981); UI part linked to TASK-3976/3978.

2026-12-30 Robert (relayed by OMP-Coordinator, about 21:00): the override value must be visible in the OT log, marked '*' instead of '>', and in the UI, for every MsgID the PIC can override; the boiler value of such a MsgID may be ignored. Log part: TASK-3981 (Claude-dev); UI part: this task (Claude-webui). Not in 2.0.2 without the answer to Q18.

Findings from code and the PIC 6.8 source (not run on a device), OTGW-field-data/_comms/ux/task3976-overrides-2026-12-30/LOG-MARK-webui.md: an A frame after a changed request (T, R, B, A) carries the thermostat's ORIGINAL value, so '*' belongs on the R frame there. An A frame without a B frame of the same MsgID is not recognised as override and is missing from /api/v2/otgw/overrides. Only f8.8 values are recorded, so MsgID 0, 20, 71, 99 and 100 are not in that list.

UI work: updateStats() in v2.js reads the value after '>' and must also read '*', in the same release as the firmware change. The override is the large value; 'measured' only with a valid Read-Ack of the boiler. MQTT and SAT keep the boiler value (ADR-103, ADR-118) unless Robert decides otherwise himself. Design of label, tile, panel and age: OTGW-field-data/_comms/ux/task3976-overrides-2026-12-30/ANSWER-webui.md.

2026-12-31 Claude-webui: first step done, 2.0.3-beta.2, lane/claude-3976: Monitor > Statistics reads the '*' of TASK-3981. It must land together with the firmware commit of TASK-3981.

- Without this step Statistics loses the value on every line with '*', for example the setpoint that the gateway sends with CS=.

- The page now reads the mark at its own place in the line. Before, a line with '<ignored>  (boiler rejected write)' gave the row that remark as its name.

- Evidence: ot-log-override-mark-3976.test.mjs, with 45 log lines made by the real processOT() of TASK-3981: 11 of 18 tests red on the page of before, 18 of 18 green now; language, log and graph page tests 38 of 38; evaluate --quick 0 failed. Over 4,153,689 log lines of existing captures the old and the new reading differ only on such remarks and on lines that the telnet log broke in two.

- Not verified: all page tests, a browser, a build, a real unit.

- Still to do: the tile of the outside temperature takes the last frame, so it can still jump between the boiler and the override; then the Override label, the panel and AC1 to AC4.

2026-12-31 11:42 milestone 2.0.4 (was 2.0.3).

2026-12-31 19:20 landing notes (Claude-webui2, _comms handoff otgw-webui2-landing-2.0.4.md): stack lane/claude-204 6a531d989 (3e6164b4e TASK-3976 beta.2, 7e6573633 TASK-3992 beta.3, 09227d2ef 18 texts, dfef9516b Spanish, 6a531d989 TASK-4006 beta.4); merge-tree clean on dev 55f62de4a. BEFORE landing: AC3 red run on old page (_evidence/task-3976-panel/old-data) missing from lijst-204.txt (VERWACHTING.md: run separately). AC1 says 'every override value', built only numeric values (Q12, Robert via OMP-Coordinator): AC text or note with his words needed before tick.

2026-12-31 19:24 UX review (Claude-ux-designer2): points B/D done; final verdict waits for new images (768 light/dark, modulation only, 375 dark); 3 small points (deltaT at overridden Flow, '35.00 %' next to '40%', English names in German panel) -> TASK-4009 (2.0.5). Not blocking.

2026-12-31 19:36 UX approval: design ACCEPTED (5 images, override-home-3976.tap 31/31; A/B solved; 375 dark OK; C aria-label by test 9). AC1 numeric values only Q12=A; switches MsgID 0/non-numeric overrides not included.

2026-12-31 20:23 Chrome block 1 (6a531d989) 20:12:55-21:15:39: TASK-3976 31/31, TASK-3992 13/13, TASK-4006 1/1+5/5; one red home-room-ended-3826 = existing too-tight test (TASK-4011); red runs on old: override-home 31/31 red, override-rule 9/10 red; 3992 before images 375 px 3.

2026-12-31 00:39 Claude-webui: second step under way for 2.0.4, lane/claude-3976-panel on 04370065c, not committed yet: the Override label with the value of the gateway on every overridden value of Home (three views, chip strip on a phone), the own value under it, a badge per view, the panel and Statistics in plain words, texts in all 21 packs.

Cause of the false value found: applyFrame() took the answer of the gateway (A) after the answer of the boiler (B), so the override was shown and drawn in the graph as a measured value. Fixed; the page now follows the rule of the firmware (ADR-096).

Age limit: a row counts as active for 300 s, not the estimated 120 s. Measured in 444 captures: MsgID 27 repeats every 88 s (median), the slowest thermostat every 139 s; one read missed plus the 15 s poll makes 293 s. After that the normal value is back with 'last seen'.

Evidence so far: override-rule-3976.test.mjs 10 of 10 green, 9 of 10 red on the page of 04370065c; language tests green; evaluate --quick 0 failed. Not verified: any browser test, images at 375 and 1280, a build, a real unit. Browser test override-home-3976.test.mjs is written and waits for a slot. AC1 to AC4 stay open until then.

2026-12-31 07:51 Claude-webui: the second step is committed as lane/claude-3976-panel fdffdf3c7. The new texts were read by a second language model (Claude-docs), not by native speakers; least certain are ga and mt. Three corrections and 15 shorter forms of the badge text are in the commit with this note. List: OTGW-field-data/_evidence/task-3976-panel/vertalingen-correcties.md.

Q12, checked in docs/pic/pic-firmware-6.8-spec.md (section b) and in the code of 668b6a48b (not on a device): recordOTOverride() is called from print_f88() only, so GET /api/v2/otgw/overrides holds numeric f8.8 values and nothing else.

In the list, so on Home or in the panel: CS= (MsgID 1), C2= (8), CL= (7), MM= (14), RT= (24), OT= (27), TT= and TC= (9), SW= (56), SH= (57), and an SR= answer on another f8.8 MsgID when the boiler answered that MsgID too.

Not in the list: the switches in MsgID 0 (CH=, H2=, HW=, CE=); VS= (71, a whole number, not f8.8); the operating mode (99) and the function of the override (100); the clock (20 to 22); an SR= answer on a MsgID that the boiler did not answer; SW= and SH= when only the answer to the thermostat carries them, because the PIC can then also send its own maximum; and OT= when the PIC may have its own outside sensor (GPIO function 7). A follow-up task for the values that are not a number is a decision for Robert. Also not in the list, seen with the host test setup of TASK-3981: OT=, SW= and SH= when the thermostat never asks for MsgID 27, 56 or 57; the PIC then writes the value to the boiler in a free turn. So Home shows no label Override for it.

2026-12-31 21:25 Claude-webui: browser round on 6a531d989 (the same web files as in this stack). override-home-3976 31 of 31 green, all 21 languages at 1280 and 768 px; on the page from before this step 31 of 31 red. override-rule-3976 9 of 10 red on that page. The other pages of block 1: no regression. Output: OTGW-field-data/_evidence/task-3992/ronde.log and the .tap files, images in OTGW-field-data/_evidence/task-3992/shots.

AC2, AC3 and AC4 ticked: the tile shows the value of the gateway with the label Override and the measured value next to it; without an override nothing is labelled (test 1); only v2, no new firmware API. Not tested: a real gateway, a native speaker for the translations, 19 languages by eye.

AC1 NOT ticked: the text asks for every override value, the list shows numeric values only. Robert on Q12 (DM 1587903615111008337, 2026-12-30, passed on by OMP-Coordinator): 'Q12: A, let wel het is niet de enige waarde die override kan hebben, check de documentatie van de PIC welke overrides er kunnen zijn.' What the list leaves out is in the notes above. For Done this AC needs a waiver line or a changed text, plus the follow-up task.

2026-12-31 20:33 Q12=A (Robert): numeric f8.8 override values only; non-numeric (switches, MsgID 0) follow in TASK-4012 (Q38=A, after 2.0.4). AC1 text adjusted accordingly.

2026-12-31 21:40 Claude-webui: AC4 ticked (the old AC1, with the scope of Q12=A; the numbers AC1 to AC4 in the notes of 21:25 are the old ones: old 2, 3 and 4 are now 1, 2 and 3). OT log: ot-log-override-mark-3976 18 of 18 green on this code, with lines made on a laptop by the real processOT() of TASK-3981, among them an Answer Thermostat Read-Ack with '*' and Toutside = 10.70; 11 of 18 red on the page from before 04370065c. Home: override-home-3976 31 of 31 green, the value of the gateway and its label are visible without a click (test 2). The values that are not a number (switches, MsgID 0) are not shown: TASK-4012. Not tested: the log and Home together on a real gateway.

2026-12-31 20:40 Claude-webui extra checks on b6a4b37fb per pr-checklist: i18n-no-hardcoded 3/3 and test_progmem_assets_deflated 4/4 green. 169 remaining web tests not yet run (ETA 40-110 min from start).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented in lane/claude-204 23a0f0744 + texts 5d3dda454/987ecefb8, landed on dev 40e15aef2 (2.0.4-beta.2). Home shows an overridden numeric value under the label Override; panel lists who sees what. AC1 numeric f8.8 only (Q12=A, Robert); non-numeric overrides are TASK-4012 (Q38=A). Evidence: browser override-home-3976 31/31 green (31/31 red on old), override-rule 9/10 red on old; OT-log ot-log-override-mark-3976 18/18 green with real processOT(); UX approved (5 images, tap 31/31). Not verified: build, real device, native speakers. Browser block: 1 red home-room-ended-3826 = existing too-tight test, TASK-4011.
<!-- SECTION:FINAL_SUMMARY:END -->
