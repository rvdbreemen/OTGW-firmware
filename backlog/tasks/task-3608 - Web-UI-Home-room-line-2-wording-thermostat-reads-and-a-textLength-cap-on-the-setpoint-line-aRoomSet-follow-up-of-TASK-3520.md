---
id: TASK-3608
title: >-
  Web UI: Home room line 2 wording (thermostat reads) and a textLength cap on
  the setpoint line aRoomSet (follow-up of TASK-3520)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T10:07:46Z'
updated_date: '2026-12-22T05:27:48Z'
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
<!-- SECTION:NOTES:END -->
