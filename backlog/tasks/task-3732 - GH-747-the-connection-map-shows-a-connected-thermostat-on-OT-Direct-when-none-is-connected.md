---
id: TASK-3732
title: >-
  GH-747: the connection map shows a connected thermostat on OT-Direct when none
  is connected
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T09:13:50Z'
updated_date: '2026-12-23T19:18:44Z'
field_updated_at:
  content: '2026-12-23T19:18:44.473Z'
  status: '2026-12-23T19:18:44.473Z'
labels:
  - github
  - rc2-blocker
milestone: 2.0.0
dependencies: []
ordinal: 3699000
workflow_history:
  - at: '2026-12-23T16:01:36Z'
    checked: {ac: [3]}
  - at: '2026-12-23T19:18:44Z'
    from: In Progress
    status: In Review
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GitHub https://github.com/rvdbreemen/OTGW-firmware/issues/747. On OT-Direct the connection map takes the thermostat link from health.otgwconnected, so it is green without a thermostat.
ADR-155 (Accepted) chose that source, so the repair needs an amendment of ADR-155 or a superseding ADR, and its text goes to Robert first.
Care: a disconnected thermostat in master mode must not count as a connection issue; the boiler link is out of scope.
Facts, repair and red tests: OTGW-field-data/_comms/webui_reading_746_747_2026-12-23.md (code read on origin/dev 09389545a; nothing run, no reproduction).
Robert, typed 2026-12-23 10:05: "Ja, je mag #746 ben #747 na rc1 oppakken, maar voor rc2 afronden."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert has seen and approved the text of the ADR-155 amendment (or superseding ADR) before the code lands
- [x] #2 A test on the real page code (data/v2.js) is red before the repair and green after: on OT-Direct with thermostatconnected false the thermostat is not ok in master mode (and not an issue) and is down in gateway mode; with true it is ok
- [x] #3 Screenshot of the connection map before and after, with synthetic data
- [x] #4 python evaluate.py --quick shows no new FAIL
- [x] #5 The OTGW Classic (PIC) connection map is unchanged
- [x] #6 A reply is posted in GitHub #747 once the repair is in a public beta
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-webui 2026-12-23, lane/webui-rc2, not pushed. AC1: Robert approved the ADR-155 amendment, interactive 14:42, verbatim: 'Ja, ADR 155 aanvulling is akkoord. Bouw #747'. Recorded as an accepted amendment in ADR-155; index regenerated, adr_governance lint 0 fail 0 warn. AC2: tests/webui/otd-thermostat-link-3732.test.mjs, 8 of 10 red on the old v2.js (the boiler and PIC cases are guards), 10 of 10 green after; one case per table row. AC4: evaluate.py --quick ✓ Passed: 111 ✗ Failed: 0 . AC5: PIC case in the same test. AC3 screenshots wait for the Chrome run. Bench check still needed (not tested): on OT-Direct in gateway mode with a real or replayed thermostat that stays quiet longer than 30 s, note whether the map turns red between frames, how often, and that it turns green again at the next frame.

AC3: screenshots with synthetic data (OT-Direct, thermostatconnected false), before and after: master mode 1280 px en and 375 px nl, gateway mode 375 px en, in OTGW-field-data/_builds/artifacts-772-8eac85405/shots/3732-*.png. Before: green, seen 95s ago, in both modes. After: grey, not connected in master mode; red, no link in gateway mode. The one connection issue that stays in master mode is the live link: the test server has no WebSocket.

Bench, otgw-bench-tester 2026-12-23: PASS on .76, beta.772. Master mode without a thermostat grey, Not connected, no issue counted; gateway mode without a thermostat red; green with a frame replay as thermostat, red 35 s after the replay stopped, green 14 s after it started again. No real thermostat on the bus. Evidence: ledger 2.0.0-beta.772+8eac854.

AC6: reply posted 2026-12-23 with the public beta.774, read back: https://github.com/rvdbreemen/OTGW-firmware/issues/747#issuecomment-8005461967.

In Review, not Done: two small display fixes from the UX review (the Dutch text for an absent thermostat and the round legend icon) are in beta.776, which is not on dev yet. All six criteria have their evidence. The GitHub issue stays open until the reporter answers.
<!-- SECTION:NOTES:END -->
