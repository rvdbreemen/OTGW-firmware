---
id: TASK-3784
title: >-
  SAT power range: MsgID 15 wins over the typed boiler maximum and minimum
  (reverses the beta.774 order)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T23:19:21Z'
updated_date: '2026-12-24T11:54:03Z'
field_updated_at:
  status: '2026-12-24T11:53:47.482Z'
  assignee: '2026-12-23T23:19:27.357Z'
  content: '2026-12-24T11:54:03.072Z'
labels:
  - sat
  - energy
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3743000
workflow_history:
  - at: '2026-12-23T23:19:22Z'
    status: To Do
  - at: '2026-12-23T23:19:27Z'
    from: To Do
    status: In Progress
  - at: '2026-12-23T23:34:18Z'
    checked: {ac: [1, 2, 3, 7, 8]}
  - at: '2026-12-24T02:19:31Z'
    unchecked: {ac: [8]}
  - at: '2026-12-24T08:22:22Z'
    checked: {ac: [5]}
  - at: '2026-12-24T09:16:29Z'
    checked: {ac: [4, 6]}
  - at: '2026-12-24T11:53:47Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 23:19 UTC 2026-12-23: "nee, MsgID 15 moet winnen." This replaces his answer of 23:16 UTC ('Dev houden, stap porten') for the precedence and confirms his interactive 19:02 answer 'MsgID 15 wint'; it supersedes the 11:38 choice 'typed value wins' (TASK-3730 plan). beta.774 (32c9fd58bc) has, per value, typed setting > MsgID 15 > estimate (satBoilerPowerRange(), SATcontrol.ino:5119). New order per value: MsgID 15 byte when not 0 > typed setting (satboilercapacity when not the 24 kW default; satboilerminpower when > 0) > estimate (maximum 24 kW default, minimum 20 % of the maximum). The SAT setup wizard step (TASK-3783) follows this order. Only sat/power, the energy counters and the gas estimate use the range; control is unchanged. No code on dev before RC1: lane branch and draft PR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 satBoilerPowerRange(): per value MsgID 15 (byte not 0) first, then the typed setting, then the estimate; power_*_source reports it
- [x] #2 Host test on the real SATcontrol.ino: the case 'MsgID 15 present and a typed value' fails on beta.774 and passes on the fix; the other power tests pass
- [x] #3 Docs (MQTT.md, openapi.yaml, manuals, settings help) and the settings help text say that the setting applies only when the boiler does not report MsgID 15
- [x] #4 Build verifies, evaluate.py --quick no new FAIL, prerelease bumped at landing
- [x] #5 Bench by the bench-tester: replay MsgID 15 = 35 kW / 25 % with satboilerminpower 5 kW gives 8.75 kW at MsgID 17 = 0 % (beta.774 gives 5 kW)
- [x] #6 Release note: the order changed against beta.774
- [x] #7 Unknown minimum (no MsgID 15 low byte, satboilerminpower 0) gives 20 % of the active maximum (also the hot water maximum), never 0 kW; host test covers it
- [ ] #8 MsgID 15 that differs from the stored settings by >= 0.5 kW and is stable (3 equal readings) is written into satboilercapacity (high byte) and satboilerminpower (low byte % x maximum), per byte not 0; no write when equal; host or unit test red/green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 23:20 UTC 2026-12-23: "minimum = 20% van het maximum vermogen, niet 0". When MsgID 15 reports no minimum (low byte 0 or above 100) and satboilerminpower is 0 (unknown), the minimum is 20 % of the active maximum, never 0 kW; the stored 0 means unknown, not a power.

Hot water: the unknown minimum is 20 % of the boiler (CH) maximum, not of fDhwCapacity: one burner, the same minimum (Robert 11:38, 'hot water same minimum, own maximum'). The last AC says 'also the hot water maximum'; that wording is wrong and reads as: also while hot water runs.

Robert, 23:2x UTC 2026-12-23: "En als er na de onboarding dus msgid 15 voorkomt, en dat is anders dan het ingestelde, dan pas je het aan aan wat de ketel zelf via ID15 kenbaar maakt." Interactive 23:23 UTC, choice: "Instelling overschrijven (Recommended)": the firmware writes the MsgID 15 values into satboilercapacity / satboilerminpower, per byte that is not 0, only when the difference is at least 0.5 kW and MsgID 15 is stable (3 equal readings); one settings write per real change; the values stay when MsgID 15 later disappears.

Evidence 2026-12-23 (lane-3784, local, base origin/dev 3ebb0bde63): tests/test_sat_power_energy.py 28/28 on the fix; on beta.774 SATcontrol.ino only test_msgid15_wins_over_typed_values fails (the 20 % unknown-minimum case already held there). New tests/test_sat_id15_sync_3784.py 10/10 on the fix, 10/10 fail on beta.774 (function absent). Stability = 3 equal readings taken 60 s apart (about 3 minutes); the minimum is stored with two decimals. run_tests.py -j 6 for test_sat/settings/help/manual/mqtt: 211 files, 202 passed, 9 failed; the same 9 fail on a clean origin/dev worktree in this container (environment). ./build.sh --target esp32-combo --firmware EXIT 0, beta.775, flash 2339399 B, RAM 140692 B. evaluate.py --quick 0 failed. AC4 holds for this commit; at landing after RC1 a new bump and build are needed. AC5 bench and AC6 release note open.

Robert, interactive 23:35 UTC 2026-12-23: "Nieuwe lane-branch". Commit 359540319f on claude/msgid15-wins-3784, draft PR https://github.com/rvdbreemen/OTGW-firmware/pull/749, hold until RC1. Merge of origin/dev into the lane: the task file keeps the lane copy (ticked ACs and evidence) plus this note.

2026-12-24, otgw-sat, landing version on d3835bb90 (beta.787), beta.794. Based on commit 359540319 of the cloud session (branch claude/msgid15-wins-3784, draft PR 749), which made the new order, the first automatic save and the documents. Changed after a second read: (1) Only the boiler's own answer is saved. processOT() keeps MsgID 15 in state.sat.iId15Boiler only for a B frame with Read-Ack that is not a replay, not the loopback boiler and not skipped; before, a replay or an SR= value could end up in the user's settings. (2) One save at most per hour, so a boiler that changes its answer cannot wear the flash. (3) A stored minimum of 0 is unknown and always counts as different. (4) Values above 100 kW are cut to 100, the limit of both settings. (5) MQTT and remote telemetry see the change. (6) The counters sit in padding bytes, 0 B extra static RAM by the source; the build has to confirm it.

2026-12-24, otgw-sat, how to read the criteria, texts not changed. AC5: a replay proves the power figures only; a replayed value is not saved in the settings, so there is nothing to put back after the bench test. AC7: 20 % of the boiler (CH) maximum, also while hot water runs, not 20 % of the hot water maximum. AC8: 3 equal readings are 3 looks in 3 different minutes at the last answer of the boiler; one answer is enough, because a PIC board may see MsgID 15 only once per restart.

2026-12-24, otgw-sat, known limit: one wrong frame that passes the parity check can be saved when the boiler does not send MsgID 15 again within three minutes. It is corrected after the next right answer, at the latest after the hour between two saves. A rule over restarts would need a stored field. Robert, interactive 2026-12-24, accepted that MsgID 15 also wins over a typed minimum of 0.1 kW: "Accepteren, tip aanpassen (Recommended)"; the manuals now say that this tip works only when the boiler reports no minimum itself.

2026-12-24, otgw-sat, evidence so far: tests/test_sat_id15_sync_3784.py 19 of 19 on this code; on the SATcontrol.ino and OTGW-Core.ino of before the second read 13 of 19 fail. test_sat_power_energy.py 28, test_sat_static_echo_3129.py 9 and test_sat_mqtt_state.py 33, all green on the base before the rebase. Not done yet: the wide test round on this base, the build with the static RAM check, the bench.

2026-12-24, otgw-sat: Robert gave the answer about the typed minimum of 0.1 kW at 00:40 local time, interactive in the SAT session. A search in docs/adr found no accepted ADR about the order of these values, so no amending ADR is needed.

2026-12-24, otgw-sat, AC8 is open again: whether "3 equal readings" is met is Robert's word. The code looks three times, in three different minutes, at the last answer of the boiler; it does not ask for three separate answers, because a PIC board may see MsgID 15 only once per restart and the value might then never be saved. The coordinator agrees with the technique.

2026-12-24, otgw-sat, limit of the repair: a wrong saved value is replaced when the boiler later reports the right one, after the hour between two saves and three looks. When the right answer has 0 in that byte (0 = not reported), a wrong saved value stays until the user corrects it. That needs a wrong frame that passes the parity check; how often it happens was not measured. The user sees and corrects it in the web page: SAT, tab SAT Settings, topic with the card "Boiler data", fields "Boiler capacity" (satboilercapacity) and "Boiler minimum power" (satboilerminpower). Read in the code of TASK-3783, not tried on a unit: a field is read-only while the last known MsgID 15 answer has a value for it, so while the wrong frame is the last answer it cannot be corrected there; it opens after a next answer with 0, or after a restart without an answer. As every SAT setting it is locked while SAT is off.

2026-12-24, otgw-sat, result of the new test, run at 04:14 with the source of 1c868ff68: tests/test_sat_id15_sync_3784.py 21 of 21. A wrong value saved in minute 2 (60 kW, 6 kW) is replaced in minute 65 by the right one (35 kW, 8.75 kW). On a copy of the code in which the wait after a save never ends, 4 of 21 fail, among them the new test.

2026-12-24, otgw-sat, known difference above 100 kW, found by the second reader (otgw-architect), no code changed: the power figures use the high byte of MsgID 15 as it is, up to 255 kW (satBoilerPowerRange(), src/OTGW-firmware/SATcontrol.ino:5122-5129), while the setting stops at 100 kW (SAT_ID15_SYNC_MAX_KW, :5155). For such a boiler the web page shows the reported value read-only and the stored setting is 100; after a restart the power is computed with 100 until the boiler reports again.

2026-12-24, otgw-sat: Robert's decisions are entry 704 of the private register, committed locally (wt-register-704), push waits for his yes.

2026-12-24, otgw-sat, wide test round, first 20 files on 1c868ff68: 18 pass, 2 did not compile (test/host/test_boiler_unsupported_origin.py and test_local_frame_consumers.py). Cause: their own small copy of the firmware state had no iId15Boiler, the field that processOT() writes since this task. The field is added in both test files; no firmware change. Their new result was not known at the time of this commit.

2026-12-24, otgw-sat, search for more tests with the same gap (reading and cutting the source, not compiling): four test files compile the function that writes iId15Boiler (printAndPublishOTframe(), called from processOT()) with their own small copy of the state. test_boiler_unsupported_origin and test_local_frame_consumers were repaired before; tests/test_ot_log_order.py is repaired now, and tests/test_ot_pairing_deferred_lines.py borrows its copy. The reading side, satControlLoop(), is compiled only through tests/sat_loop_build.py, which uses the real SATtypes.h. The four have not run again at the time of this commit.

2026-12-24, otgw-sat, first run on 864f9775d: test_ot_log_order and test_ot_pairing_deferred_lines pass. test_boiler_unsupported_origin and test_local_frame_consumers compile now but do not link: their shared list of source parts had no OpenthermData_t::u16(). It is added in test_boiler_unsupported_origin.py, which both use. Their new result was not known at the time of this commit.

AC5 bench (otgw-bench-tester, 2026-12-24, .76, OTGW32 without a boiler, replayed frames): with MsgID 15 = 35 kW / 25 %, MsgID 17 = 0 %, flame on and satboilerminpower 5, 2.0.0-beta.813+55ce1c4 shows 8.75 kW in REST and MQTT, source boiler. The same script on 2.0.0-beta.797+c8dc31b shows 5 kW, source setting; beta.774 showed 5 kW on the same unit on 23 December. The two typed values stayed 24 and 5 during 7 minutes of replay. All settings back, no restart, no crash.

What this does not show: 8.75 kW was held for 5 minutes, then SAT handed the boiler back because no real flow temperature was received within 360 s (ADR-333, same rule in 797). AC8, the automatic save after 3 equal real readings, cannot be shown on .76: a replayed MsgID 15 is never saved.

2026-12-24: the code is on dev since 08:41 (9366793ea, code of beta.813).

AC8: three looks in three different minutes at the last answer is enough. Robert, interactive in the coordinator session, answer received 08:52 on 2026-12-24: "Ja, zo laten (Recommended)". The run with a real boiler stays open, so AC8 is not ticked.

AC4 and AC6 (otgw-docs, 2026-12-24). AC4: build 2.0.0-beta.813+55ce1c4 green (ledger 06:51 and 06:52), evaluate.py --quick rc 0 on 55ce1c423. AC6: docs/releases/RELEASE_NOTES_2.0.0-beta.813.md, section "What is new since beta.777", first line under SAT: "The power that your boiler reports now wins over the value you typed." AC8 stays open.

2026-12-24: In Review, approved by the coordinator. Only AC8 is open: the save of a MsgID 15 that a real boiler reports. A replayed value is never saved, so our bench units cannot show it. First public in 2.0.0-beta.813; needed is a reading back from a unit with a real boiler.
<!-- SECTION:NOTES:END -->
