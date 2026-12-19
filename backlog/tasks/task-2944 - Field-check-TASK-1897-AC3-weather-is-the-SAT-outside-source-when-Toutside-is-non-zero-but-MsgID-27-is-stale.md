---
id: TASK-2944
title: >-
  Field check TASK-1897 AC3: weather is the SAT outside source when Toutside is
  non-zero but MsgID 27 is stale
status: Done
assignee: []
created_date: '2026-11-20T01:29:00Z'
updated_date: '2026-12-17T09:39:36Z'
labels:
  - sat
  - field
milestone: 2.1.0
dependencies: []
ordinal: 1075000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-1897 AC3 (host-proven by tests/test_weather_worker_handoff.py C6, red on the old gate; AC2 confirmed by the reporter; not benchable on .61, loopback never asks MsgID 27). Needs a unit where the boiler's MsgID 27 stops for over 1 h while Toutside stays non-zero. Waived for 2.0.0 by Robert, Discord DM 1573146152524587149 ('A', reply to the coordinator's question 1573145337458065529): close the 2.0.0 task with a field waiver and one 2.1.0 follow-up per field AC.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With Toutside non-zero but no MsgID 27 stamp younger than 1 h (sensor gone, or before the first stamp), /api/v2/sat/weather valid=true after the first fetch and the SAT outside source is the weather (osrc=W) (field or bench capture)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: tests/test_weather_worker_handoff.py exists; V: test file exists on origin/dev; task file titled Field-check, ACs unticked, waiver DM 1573146152524587149. Reason for In Review: Host-proven code merged; AC needs a unit with stale MsgID 27. Remaining: Capture with osrc=W. Per Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom."

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Code in beta.237/382 (200+ betas of field use); real-code host test with recorded red/green; the only AC is a field/bench observation waived for 2.0.0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 2c6723f6d, first published beta v2.0.0-beta.382. Host tests run this session by the otgw-architect analysis: tests/test_weather_worker_handoff.py: Ran 16 tests in 19.542s / OK (red on old: recorded: commit 914c2d5e7 message 'Host test C6 ... red on the old gate, green on the fix'. My own old-code run (SATweather.ino at 914c2d5e7^) failed); tests/test_sat_outside_order.py: Ran 8 tests in 14.882s / OK (red on old: not shown (supporting test; real satResolveOutsideTemp block compiled)). Open ACs: AC1 ticked (host/doc, evidence below). NOT shown: Caveat: the weather test stubs satOtOutsideFresh(); the real helper is compiled only by test_sat_outside_order. No osrc=W end-to-end capture exists. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
