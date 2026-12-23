---
id: TASK-3608
title: >-
  Web UI: Home room line 2 wording (thermostat reads) and a textLength cap on
  the setpoint line aRoomSet (follow-up of TASK-3520)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T10:07:46Z'
updated_date: '2026-12-23T07:25:57Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3600000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review OTGW-field-data/_comms/ux/ux_review_3520_home_room_lines_2026-12-20.md, findings 1 and 2. Robert OK for the wording via the coordinator (DM 1584150075397898411, ja): nl 'thermostaat meet 20.9° · via BLE-sensor', en 'thermostat reads 20.9° · via BLE sensor', value and source placeholders kept. Only line 2 (home.room_thermostat_sub) changes; line 1 stays. aRoomSet gets the same textLength cap as aRoomSub.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 home.room_thermostat_sub reads 'thermostaat meet {{temp}} · via {{source}}' in nl and 'thermostat reads {{temp}} · via {{source}}' in en; de, el and it follow the same key with the designer's strings; line 1 and home.room_thermostat_none unchanged
- [x] #2 aRoomSet gets a textLength cap with lengthAdjust spacingAndGlyphs when its text is wider than the schematic edge, like aRoomSub; test: with a font about 8 percent wider the line still ends at or before x=800
- [x] #3 Page test red on the old code and green on the fix, neighbour i18n tests green, screenshots nl and en desktop and 375 px with synthetic data; Not verified items named
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: room-line-cap-3608 green 10/10, red on 88a4748df~1 (4 pass, 6 fail on assertions); i18n neighbours green; only room_thermostat_sub changed in the packs and v2.js. Screenshots shots/3608_before_* and 3608_after_* (nl, en, 1280 and 375, synthetic). Not verified: a real BLE sensor on a unit, other browsers and fonts than headless Chrome on Windows.

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.

2026-12-23: stays In Review on the coordinator's order. The code and its own test hold, but tests/webui/room-label-sat-source.test.mjs on dev still expects the old wording and is red; the test-only repair is 1488e5eb2 on lane/test-fixes-751, not pushed. Close after that push.

2026-12-23 (otgw-heap): tests/webui/room-label-sat-source.test.mjs still expected the old line 2 ('thermostat 19.8° · via MQTT/REST sensor') after 88a4748df, so it failed: red 3 of 3 runs on 156685171, green (6 of 6 tests) with the expected text 'thermostat reads 19.8° · via MQTT/REST sensor', the wording of AC1. Same strict comparison, only the expected text changed. No change to the web page.

2026-12-23 otgw-docs: the test repair is on dev (a2858c700). Rerun on 265f7aabe's base c0fa2d078: tests/webui/room-label-sat-source.test.mjs 6 of 6 pass, exit 0. All three criteria were already met, so the task is Done.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: home.room_thermostat_sub reads as specified in nl and en, de, el and it follow the key (88a4748df, in beta.750).
AC2 and AC3: room-line-cap-3608 rerun today, all 10 subtests passed (my own time limit ended the process after them); red on the old code (4 pass, 6 fail); i18n neighbours green; screenshots before and after, nl and en, desktop and 375 px, synthetic data.
Not verified: a real BLE sensor on a unit; other browsers and fonts than headless Chrome on Windows.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
