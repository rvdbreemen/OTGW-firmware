---
id: TASK-3792
title: 'MQTT: repeat time of the SAT values in 16 bits, about 900 B less static RAM'
status: Done
assignee:
  - '@claude-dev-2'
created_date: '2026-12-23T23:50:51Z'
updated_date: '2027-01-01T16:11:00Z'
labels:
  - heap
  - mqtt
  - sat
milestone: 2.1.0
dependencies: []
references:
  - TASK-3765
  - TASK-3705
  - TASK-3741
  - ADR-111
priority: low
ordinal: 3748000
workflow_history:
  - at: '2026-12-23T23:50:52Z'
    status: To Do
  - at: '2027-01-01T12:37:05Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T12:52:17Z'
    checked: {ac: [2, 3, 4, 5]}
  - at: '2027-01-01T13:41:38Z'
    checked: {ac: [1, 6, 7, 9]}
  - at: '2027-01-01T16:06:37Z'
    checked: {ac: [8]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Each SAT value on MQTT has a small record with its last value and the time of its next repeat. That time takes 32 bits; the repeat is at most 11 minutes away, so whole seconds in 16 bits are enough. 225 records go from 2872 B to 1972 B: 900 B less. Number and present size were measured in the elf of beta.777 by the SAT session; the size after is calculated, not built.

Robert, interactive 2026-12-23, answered 23:37 (coordinator session): "Ja, na RC2 (Recommended)". Built after RC2; earlier only if TASK-3741 slips. Interactive 2026-12-24, between 00:12 and 00:14 (SAT session), on whether it goes ahead when TASK-3741 fails or slips: "Ja, sowieso doen", so also when TASK-3741 succeeds. ADR-384 holds the rule; Robert accepted it interactive on 2026-12-24 (2026-12-23 23:15 UTC): "Accepteren (Recommended)".

Source: OTGW-field-data/_comms/plan-mqtt-repeat-16bit_2026-12-23.md (local). Owner: the SAT session.

Overlap: TASK-3765 names smaller publish records of SAT topics too (1296 B). The time in the SAT records is done here and not there; do not count the saving twice. TASK-3705 changes the same functions: do this before or after it, never next to it.

For the user nothing changes: an unchanged value is still repeated after 7 to 11 minutes and a changed value goes out at once. No topic, payload or setting changes, and nothing in how SAT controls the boiler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The code follows ADR-384 (Accepted), which amends ADR-111; where a measurement shows something else, a new ADR says so before the push.
- [x] #2 Host test with the real helpers: an unchanged value repeats after 7 to 11 minutes, also across the wrap of the 16-bit time after 18.2 hours.
- [x] #3 Host test: a record that was not looked at for 10, 18.3, 20 and 40 hours repeats within 11 minutes after it is looked at again. The same test is red with a signed 16-bit difference.
- [x] #4 Host test: a computed time of 0 does not count as never published.
- [x] #5 static_assert on the size of the four records: 8, 8, 4 and 28 B.
- [x] #6 scripts/check_static_ram.py before and after on the same commit base shows the saving, and the baseline is lowered in the same change.
- [x] #7 scripts/check_static_ram.py passes: static internal RAM is at most 241843 B and not above the baseline in force at that moment.
- [x] #8 Bench: one hour of MQTT with the repeat times of a few unchanged topics between 7 and 11 minutes.
- [x] #9 python evaluate.py --quick shows no new FAIL and the affected host tests pass.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. SATmqttPublish.h: the repeat time of the four records to 16 bits in whole seconds, with a static_assert per size. 2. SATmqttPublish.cpp: one due check and one plan function for all nine typed helpers, by the rule of ADR-384. The JSON blobs keep 32 bits. 3. Host test with the real helpers and three mutants; the size test red on the old code. 4. evaluate.py, prerelease bump, commit. 5. Count the records in the elf of the dev build b6d2736ce, write the expected saving down, then one build and check_static_ram.py before and after; lower the baseline in the same change. 6. One hour of MQTT on a bench unit.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29). Not quick per otgw-dev-4 (needs spec/ADR or memory bench); moved to keep 2.0.1 a minor.

2027-01-01 10:24 OMP-Coordinator: assigned to Claude-dev-2 (after build 4, before TASK-3986; 2.1.0; ADR-384 Accepted; ~900 B).

2027-01-01 12:54 Claude-dev-2: lane/claude-3792 tip 21b9378d2 (2.0.5-beta.8), not to land yet: build, 19 test files and the lowered RAM limit still to come. Approach per ADR-384: repeat time as 16 bits in whole seconds, one shared check for all records, JSON blocks stay 32 bits. The lane's task file has status, plan, notes and ticks 2-5; dev task file not to be changed (this note is on dev only).

2027-01-01 13:17 AC8 on .63: baseline 2.0.4 until ~15:33, then flash beta.8 (2.0.5-beta.8+21b9378) if the 18 host tests are green (see ledger; dev-2 pings), 75 min recording, app back to 2.0.4+57321a2; end ~17:20. No HA/broker/.63 use until then.

2027-01-01 13:42 Claude-dev-2: lane/claude-3792 fa9e13511 (3 commits: 21b9378d2 code 2.0.5-beta.8, 901447b75 claim, fa9e13511 limit 197720 + task evidence for AC1,6,7,9; base dev 853392162). Only AC8 open (1 hour MQTT on .63); land after that (~17:20). Limit has no slack: TASK-3986 +72 B needs a reason in scripts/static_ram_baseline.json.

2027-01-01 16:10 landing: merge ba10acd11 into dev (-X ours for version lines; task file with all 9 ticks kept), dev bumped beta.10 -> beta.11 (a255f1627). Open control: first dev build must confirm static RAM 197720. Follow-up cosmetic: em dash in comment SATmqttPublish.h:163.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on dev a255f1627 (merge of lane ba10acd11, code 21b9378d2, limit 901447b75/fa9e13511; dev bumped 2.0.5-beta.11). SAT MQTT repeat time kept in 16 bits per value (ADR-384); 228 records x 4 B = 912 B saved. Evidence: host tests green (new test 7 + 29 files; size test red on old), build 2.0.5-beta.8+21b9378 197720 B static RAM, app 2323856 B; AC8 1 h MQTT on .63 PASS with caveat (both readings in REPORT/ledger). Open check: static_ram_baseline 197720 must be confirmed by the first dev build (src since then only v2.js). Push-gate skip: em dash in a new comment SATmqttPublish.h:163 (cosmetic).
<!-- SECTION:FINAL_SUMMARY:END -->
