---
id: TASK-4009
title: 'Home: say ''measured'' with ΔT while Flow or Return shows an override'
status: Done
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-31T19:30:00Z'
updated_date: '2027-01-02T12:04:01Z'
field_updated_at:
  status: '2027-01-02T12:04:01.593Z'
  content: '2027-01-02T12:04:01.594Z'
labels:
  - ux
milestone: 2.1.0
dependencies:
  - TASK-3976
priority: low
workflow_history:
  - at: '2027-01-02T08:44:24Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 5, 6]}
  - at: '2027-01-02T12:04:01Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Depends on TASK-3976. While an override is active for Flow (MsgID 25) or Return (MsgID 28), Home shows the override as the large value, but ΔT is still the difference of the two measured values (example Flow 52.0 (measured 45.0), Return 38.0, ΔT 7.0). Calculation stays; only the label changes. Places in v2.js at 6a531d989: lines 4087 (aDt), 4185 (bDt) and 4236 (row ΔT). Existing text home.ovr_measured can probably be reused. Milestone 2.1.0. Design by Claude-ux-designer, build by Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 While Flow or Return has an active override, ΔT shows that it is made from measured values, with the same word as next to the other overridden values, in all three places.
- [x] #2 The value of ΔT stays the measured flow minus the measured return, with and without an override.
- [x] #3 Without an override on Flow and Return, ΔT shows the same text and value as before the change, without the extra word. In At a glance ΔT and its value now stay on one line, so at 320 px the line can break at another place. Reworded after the UX review of 2027-01-01.
- [x] #4 The text fits at 320, 375, 768 and 1280 px, light and dark, in English, German and Greek: no overlap and no sideways scroll.
- [x] #5 A browser test covers criteria 1, 2 and 3 and is red on the old v2.js.
- [x] #6 AC1 addendum: System view from 720 px; only when the boiler itself gave the value.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 19:39 landing list (Claude-docs after 2nd reading, replaces earlier): 1) lane/claude-204-manual f7e7d444a = 117b3a0c4 + f4debc555 + f7e7d444a; land together with/after lane/claude-204 6a531d989. 2) lane/claude-204-skill 3b9cbc9b6 after flash-tools lane 6fbd737a7. 3) 7e14e0f19 README only at publication.

2026-12-31 22:14 UX SPEC: OTGW-field-data/_comms/ux/task4009-4010-2026-12-31/SPEC.md (3 views, dtOwnWord() only when boiler own value seen <= 10 min; word from home.ovr_measured without trailing colon/space). AC1: in System view the word shows from 720 px (labels on the drawing are off below that); At a glance and Mission control also on a phone.

2026-01-01 01:11 OMP-Coordinator: AC1 addendum added. UX specs: OTGW-field-data/_comms/ux/task4009-4010-2026-12-31/SPEC.md.

2027-01-01 07:29 Claude-webui lane/claude-4009 a0b9e2178 (testfix, page unchanged; dt-measured-4009 20/20 with 4010-AC1-CSS; overlap mutant 8/8 red), local not pushed. Landing after 2.0.4: 4010 AC1 before/together with 4009; 4009 ACs only after UX approval on clipping at 320 px.

2027-01-01 07:48 Claude-webui lane/claude-4009 b28d9f9a5 (2.0.4-beta.6, clean, not pushed): deltaT 7.0 deg stays together at 320 px. Chrome 08:38-08:45 with TASK-4010 AC1 CSS: without the change 7/20 red (all 320 px, deltaT and value on separate lines, en/de/el/hu); with 20/20 green; evaluate 117/0 failed. Image _evidence/task-4018-4009/vel-4009-320.png (de previous vs de/en/hu/el dark). Note re AC3: the rule also applies without an override, so at 320 px the line breaks differently than before; text and values equal. Not verified: gateway, screen reader, other browsers. Lands with/after TASK-4010 AC1; criteria ticked after UX approval.

2027-01-01 07:48 AC 3 reworded after the UX review of 2027-01-01: ΔT and its value are kept on one line, also without an override. New AC3 text is now AC #6 (OMP-Coordinator decision). UX approved image b28d9f9a5 (vel-4009-320.png, nowrap-zonder.txt 7/20 red, nowrap-met.txt 20/20 green). Lands with/after TASK-4010 AC1 in 2.1.0.

2027-01-01 07:50 Claude-webui: lane/claude-4009 now 982f3a970 (only task file vs b28d9f9a5; clean; not pushed); ACs 1,2,4,5,6 ticked (new numbering), AC3 fits open until rebase on TASK-4010 AC1 CSS + dt-measured-4009 rerun. Landing order: 2.1.0, after TASK-4010 AC1. On task-file conflict take lane version plus what dev adds after.

2027-01-01 08:02 AC list reordered cleanly after the AC3 rewrite: #3 is the reworded AC3, #4 text fits, #5 browser test covers 1,2,3, #6 AC1 addendum. Claude-webui must re-tick on the lane after rebase.

2027-01-01 08:07 Claude-webui: lane/claude-4009 ae214fcec (replaces 982f3a970; task file only; clean; not pushed); ACs 1,2,3,5,6 ticked on the clean list of dev 21c7eb24a (AC3: no-override was in the 08:45 Chrome run 20/20 and UX approved); only AC4 text fits open until TASK-4010 AC1 CSS + rerun (~4 min Chrome). Lane rebase done once on TASK-4010 AC1; do not renumber dev ACs again without telling.

2027-01-01 09:07 OMP-Coordinator: NOT in 2.0.5 (not landed now); waits for 2.1.0.

2027-01-01 02:28 Claude-webui, build on lane/claude-4009: dtOwnWord() in v2.js as in SPEC.md, with its four conditions, shown under the chip of ΔT in System view (from 720 px), behind ΔT in At a glance and in the ΔT cell of Mission control. The word comes from home.ovr_measured, no new text. The calculation of ΔT did not change.

Evidence 2027-01-01 02:28: dt-measured-rule-4009 runs the real functions without a browser, with frames of the boiler and the gateway and all packs: 3 of 5 red on the page of fdf505d4b, 5 of 5 green with the change. Four wrong builds are caught: no comparison with the value in use, no own value needed, the word always, the colon left in. no-sample-values 2/2, override-rule-3976 10/10. Not run yet: dt-measured-4009 (11 cases in three views, language and override change without a reload, fit at 320 to 1280 px in en, de, el, hu and ga), override-home-3976, ovr-panel-place-3992, screenshots and a real gateway. All criteria stay open until the browser run.

2027-01-01 08:46 Claude-webui: after the review of OMP-ux-designer, ΔT and its value stay on one line in At a glance (white-space:nowrap on #bDt in v2.html). At 320 px they were split over two lines, in every language tested. This also holds without an override, so at 320 px the line break next to criterion 3 is different from before; text and values are the same.

Evidence 2027-01-01 08:46, Chrome, no case skipped, page of this lane with the CSS of TASK-4010 AC1 (bba76211e): dt-measured-4009 7 of 20 red without the nowrap (all at 320 px: en, de, el, hu) and 20 of 20 green with it. On the old page of fdf505d4b 13 of 20 red; with ΔT made from the override values 12 of 20 red; with the word moved over the value all 8 layout cases red. On the lane itself override-home-3976 31 of 31 and ovr-panel-place-3992 13 of 13 (run on f7f5452ff, before the nowrap). Files: OTGW-field-data/_evidence/task-4018-4009 (rij.log, vel-4009-320.png, vel-4009-375.png, vel-4009-1280.png).

Landing order: with or after TASK-4010 AC1. Without that CSS the German page at 320 px scrolls sideways because of the override badge, as it did before this lane, and the layout test is red there. Not verified: a real gateway, a screen reader, browsers other than Chrome. The criteria are ticked after the last approval of OMP-ux-designer.

2027-01-01 08:49 Claude-webui: criteria 1, 2, 4, 5 and 6 ticked, in the numbering of dev of 2027-01-01 08:48, on the Chrome runs above and the approval of OMP-ux-designer (08:48, no change asked). In the older notes above the criterion without an override is number 3 and the fit is number 4. Criterion 3 (the text fits) stays open: it is proven only together with the CSS of TASK-4010 AC1, so it is ticked after the rebase on that commit and one more run of dt-measured-4009.

2027-01-01 09:06 Claude-webui: numbering of dev 21c7eb24a; it replaces the numbers in every older note. Ticked 1, 2, 3, 5 and 6 on dt-measured-4009 of 2027-01-01 08:45 (20 of 20 green; the case without an override is one of them) and the approval of OMP-ux-designer of 08:48. OMP-reviewer approved the code (09:03). Criterion 4 (the text fits) stays open: it is proven only together with the CSS of TASK-4010 AC1, so it is ticked after the rebase on that commit and one more run of dt-measured-4009.

2027-01-02 Claude-webui: the lane is put on dev a6add81f1 (2.1.0), as one commit on lane/claude-4009-210, version 2.1.0-beta.8. It replaces ae214fcec; the change in v2.js, v2.html, v2.css and the two tests is line for line the same.

Evidence 2027-01-02, criterion 4: TASK-4010 AC1 is on dev as 91b6b0760. dt-measured-4009 in Chrome on this page: 20 of 20 green, none skipped, 320 to 1280 px, in en, de, el, hu and ga. dt-measured-rule-4009 6 of 6, v2-undefined-names 2 of 2, evaluate.py --quick 0 failed. Of the 86 test files without a browser only otd-thermostat-link-3732 is red (11 tests, 'satConfirmHintRefresh is not defined'); it is red in the same way on clean dev, since d34bfb45f. Files: OTGW-field-data/_evidence/task-4009-210.

Not run again on 2.1.0: override-home-3976 and ovr-panel-place-3992 in Chrome, and the red run on the old page. Not verified: a real gateway, a screen reader, browsers other than Chrome.

2027-01-02 11:12 Claude-webui: put on dev 4e479bcbd, 2.1.0-beta.8; replaces 55009848b. The files of the web page are the same as in 55009848b, except for the version line, and dev did not change them, so the Chrome runs below still count.

Evidence, in OTGW-field-data/_evidence/task-4009-210. This replaces the line above about runs that were not repeated: on 55009848b in Chrome override-home-3976 33 of 33 and ovr-panel-place-3992 13 of 13, next to dt-measured-4009 20 of 20, none skipped. On this commit all 86 test files without a browser: 800 green, 0 red, 11 skipped (otd-thermostat-link-3732 was repaired in TASK-4066); evaluate.py --quick 0 failed. Still not repeated: the red run on the old page.

Review: OMP-architect approved 55009848b on 2027-01-02. Noted for a later UX decision, not blocking: aria-hidden on #aDtOwn hides the word from a screen reader in the System view. SPEC.md asks for that, because the drawing (svg with role=img) hides the value of ΔT as well.

2027-01-02 11:14 Claude-webui: put on dev ecb9c4ad2 after TASK-3624, now 2.1.0-beta.11; replaces 85d5b1d3a. The web page change is the same. TASK-3624 only changed the CSS of the Monitor matrix, so the Chrome runs were not repeated. On this commit: the test files without a browser 0 red, evaluate.py --quick 0 failed (browserfree3.txt, evaluate3.txt).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on dev as 550273f5f, 2.1.0-beta.11. While Flow or Return shows an override and the boiler itself gave the value, Home says "measured" with ΔT, in System view (from 720 px), At a glance and Mission control. The calculation of ΔT did not change. Evidence: OTGW-field-data/_evidence/task-4009-210 and task-4018-4009. The Chrome runs were on 55009848b; the change in the web page is the same in 550273f5f. AC1, AC2, AC3 and AC6: dt-measured-4009 in Chrome 20 of 20, dt-measured-rule-4009 without a browser 6 of 6. AC4: the same Chrome run at 320, 375, 768 and 1280 px, with TASK-4010 AC1 on dev. AC5: on the old page of fdf505d4b dt-measured-4009 was 13 of 20 red and dt-measured-rule-4009 3 of 5 red (2027-01-01, not repeated on 2.1.0). Around it: override-home-3976 33 of 33, ovr-panel-place-3992 13 of 13, all test files without a browser 800 green, 0 red, 11 skipped, evaluate.py --quick 0 failed. Approved by OMP-ux-designer, OMP-reviewer and OMP-architect. Not verified: a real gateway, a screen reader, browsers other than Chrome. No criterion asks for these and nothing was waived. Later UX decision, not part of this task: aria-hidden on #aDtOwn.
<!-- SECTION:FINAL_SUMMARY:END -->
