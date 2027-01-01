---
id: TASK-4009
title: 'Home: say ''measured'' with ΔT while Flow or Return shows an override'
status: To Do
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-31 19:30'
updated_date: '2027-01-01T09:09:00Z'
labels:
  - ux
milestone: 2.1.0
dependencies:
  - TASK-3976
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Depends on TASK-3976. While an override is active for Flow (MsgID 25) or Return (MsgID 28), Home shows the override as the large value, but ΔT is still the difference of the two measured values (example Flow 52.0 (measured 45.0), Return 38.0, ΔT 7.0). Calculation stays; only the label changes. Places in v2.js at 6a531d989: lines 4087 (aDt), 4185 (bDt) and 4236 (row ΔT). Existing text home.ovr_measured can probably be reused. Milestone 2.1.0. Design by Claude-ux-designer, build by Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 While Flow or Return has an active override, ΔT shows that it is made from measured values, with the same word as next to the other overridden values, in all three places.
- [ ] #2 The value of ΔT stays the measured flow minus the measured return, with and without an override.
- [ ] #3 Without an override on Flow and Return, ΔT shows the same text and value as before the change, without the extra word. In At a glance ΔT and its value now stay on one line, so at 320 px the line can break at another place. Reworded after the UX review of 2027-01-01.
- [ ] #4 The text fits at 320, 375, 768 and 1280 px, light and dark, in English, German and Greek: no overlap and no sideways scroll.
- [ ] #5 A browser test covers criteria 1, 2 and 3 and is red on the old v2.js.
- [ ] #6 AC1 addendum: System view from 720 px; only when the boiler itself gave the value.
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
<!-- SECTION:NOTES:END -->
