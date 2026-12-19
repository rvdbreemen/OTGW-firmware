---
id: TASK-3520
title: >-
  Web UI: the thermostat setpoint line under the room readout on the Home
  schematic is cut off at the right edge
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T23:00:56Z'
updated_date: '2026-12-19T13:23:41Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1443000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester report in #beta-testing (2026-12-17, OTGW32, screenshot in OTGW-field-data/_comms): on Home > System view the line #aRoomSet shows 'set 20.5° (thermostat 2' and the rest is clipped. Cause: v2.html:105 viewBox 0 0 800 470, group translate(580,122), aRoomSet at x=100 leaves 120 user units; the thermostat form is 148 (en), 202 (nl), 155 (de), 173 (el) units at 11px (216 for nl with the injected mark), measured in Chrome, independent of the card width. Fix: own row under the value at x=0 with the full 220 units, aRoomSub moved down. No label change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The thermostat form of #aRoomSet fits inside the viewBox in en, nl, de and el, with and without the injected mark
- [x] #2 #aRoomSet does not overlap #aRoomSub
- [x] #3 The host test is red on the current v2.html and green on the fix
- [x] #4 Screenshots before and after with synthetic data
- [x] #5 The Home page is otherwise unchanged, and #aOut and aRoomSub were checked for the same overflow in nl
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Markup only in v2.html (Home schematic, room group): aRoomSet moves from x=100 beside the value to its own row under the ROOM tag at x=0, y=46, with the full 220 units to the viewBox edge; aRoomSub moves from y=46 to y=62. No label, pack or JS change (v2.js still writes both ids, aRoomSub keeps its own textLength cap of 215). Measured in Chrome before the change: the thermostat form is 148 (en), 202 (nl), 155 (de), 173 (el) units, 216 for nl with the injected mark; 120 were available beside the value. Widest case on the new row: 216 of 220 (nl with mark), accepted by the coordinator. Check outside chip (aOut, tag) for nl and aRoomSub for the same overflow. Test tests/webui/room-set-fits-schematic.test.mjs: SAT active, setpoint 20.5, en/nl/de/el with and without the mark, bbox right edge inside 800 and no overlap with aRoomSub; red on the current v2.html through OTGW_DATA_DIR, green on the fix. Screenshots before and after with synthetic data. Neighbours: room-tile-sat-target, tab-strip-no-vscroll, sat-push-refused-hint, no-sample-values. No build, no flash: the coordinator schedules the build and the bench-tester filesystem check.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-17, tree wt-ba-gruijter. Measured first (Chrome, getBBox, Inter 11px): the thermostat form of #aRoomSet is 148 (en), 202 (nl), 155 (de), 173 (el) user units, 216 for nl with the injected mark, against 120 available beside the value; independent of the card width (max 1.4 units difference over 1379, 900 and 420 px).

AC3 red then green, test tests/webui/room-set-fits-schematic.test.mjs, runner stage per file, one node --test each. Red tree: copy of data/ from abcfb3783 via OTGW_DATA_DIR (old v2.html, aRoomSet x=100 y=13): rc=1, 8 tests, 4 pass 4 fail; the 4 failures are R1 thermostat form right edge in viewBox units vs 800: en 828.3, nl 882.3, de 834.9, el 852.8. Green on the fix tree: rc=0, 8 of 8 (R1 fit, R2 no overlap with aRoomSub, R3 outside value and tag; en nl de el, with and without the mark). An earlier pair (8 of 8 fail on both trees) is VOID, the test measured the screen scale instead of viewBox units; it is not evidence.

AC5: R3 (outside value #aOut and its tag) passes in all four languages on the old and on the new tree, so no overflow there. Neighbour tests green after the change: room-tile-sat-target 1/1, tab-strip-no-vscroll 1/1, sat-push-refused-hint 1/1, no-sample-values 2/2, location-card-3346 7/7, location-dialog-3227 20/20, location-optout-save-3427 6/6, sat-location-links-3345 2/2, i18n-lang 6/6, i18n-no-hardcoded 3/3. python evaluate.py --quick: 114 checks, 0 failed, 0 warnings, health 100 percent. Logs in OTGW-field-data/webui-lane-2026-12-16 (logs/ and shots-2026-12-17/, aroomset-2026-12-17/).

AC4 screenshots with synthetic data (nl, SAT active, setpoint 20.5, SAT target 19.5): shots-2026-12-17/3517-home-nl-before.png shows 'ingesteld op 19.5° (the' clipped at the edge, 3517-home-nl-after.png shows the line complete on its own row with the thermostat room line below it. Margin note: the widest case is nl with the injected mark, 216 of 220 units; accepted by the coordinator, no label change. Not verified: real device rendering (font differences) and the tester's browser; filesystem check on a unit is scheduled by the coordinator, no build or flash by me.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Home schematic: the thermostat setpoint line #aRoomSet moved from beside the room value (120 units free) to its own row under the ROOM tag with the full 220 units, and #aRoomSub moved down. Evidence 2026-12-17: the thermostat form measured in Chrome at 148 (en), 202 (nl), 155 (de), 173 (el) and 216 (nl with injected mark) units. AC1 and AC2: tests/webui/room-set-fits-schematic.test.mjs 8 of 8 green on the fix. AC3: red on the old v2.html from abcfb3783 (8 tests, 4 failed, right edges en 828.3, nl 882.3, de 834.9, el 852.8 against 800), green on the fix. AC4: screenshots 3517-home-nl-before.png and 3517-home-nl-after.png with synthetic data in OTGW-field-data/webui-lane-2026-12-16/shots-2026-12-17. AC5: R3 passes on #aOut in all four languages on the old and the new tree; neighbour tests green (room-tile-sat-target, tab-strip-no-vscroll, sat-push-refused-hint, no-sample-values, location-card-3346, location-dialog-3227, location-optout-save-3427, sat-location-links-3345, i18n-lang, i18n-no-hardcoded); python evaluate.py --quick 114 checks, 0 failed. Not verified: real device rendering (fonts) and the tester's browser. The widest case is 216 of 220 units, accepted by the coordinator.
<!-- SECTION:FINAL_SUMMARY:END -->
