---
id: TASK-3254
title: >-
  sat/status and MQTT: outside_src (sensor / weather / none), read-only display
  field
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T14:09:00Z'
updated_date: '2026-12-17T09:47:08Z'
labels:
  - should-have
milestone: 2.0.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The web UI must credit Open-Meteo on the SAT outside tile only when its value came from the weather fetch (ADR-318, TASK-3249). The firmware knows the source (_sat_outsideSrc: S simulation, E external push, O OT-bus MsgID 27, W weather, R restored, N none; SATcontrol.ino:2977, precedence sensor before weather) but emits only outside_temp. Add a read-only display field, same pattern as room_temp_source (TASK-3015). Coordinator decision 2026-12-04 15:07: option A, exact field, no guessing in the UI. No change to control behaviour. The web side (TASK-3249) ships together with this field, not before; an absent field means unknown, no credit. Mapping proposal: weather for W, sensor for O and E, none for N; the developer decides S and R and documents it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 outside_src value comes from _sat_outsideSrc (SATcontrol.ino:2977), values sensor / weather / none, S and R mapping documented
- [x] #2 REST /api/v2/sat/status carries outside_src next to outside_temp
- [x] #3 Flat per-value retained MQTT topic sat/outside_src, like sat/room_temp_source (ADR-101)
- [x] #4 docs/api README.md (REST) and MQTT.md updated; say whether the static-echo block of TASK-3129 must list the new field
- [x] #5 Host test red on old code, green on the fix; NO change to control behaviour
- [x] #6 Bench: field shows weather on a unit without MsgID 27 and sensor on a unit with it (bench-tester)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 otgw-poc-dev, code done in wt-3254 (branch lane/task-3254 off origin/dev 9004d98ff), NOT committed yet (the banner bump waits for the push slot: 540-542 are taken by 3255 and the web bundle). Design: satOutsideSourceName() (SATcontrol.ino after satResolveOutsideTemp) maps the resolver letter: S simulation, E external push, O OpenTherm MsgID 27 -> sensor; W -> weather; R restored from flash and N -> none (the origin of a restored value is not kept, so nothing is credited to the weather service for it). REST: outside_src next to outside_temp in /api/v2/sat/status, taken right after the resolve in the snapshot (like roomSrc). MQTT: retained sat/outside_src in the run-time region of satPublishMQTT, so NOT in the TASK-3129 static echo (AC4 question answered: the echo block does not list it; tests/test_sat_static_echo_3129.py RUNTIME list now includes it, so a leak goes red). Limit: while SAT is held back or the source is lost the run-time topic keeps its last retained value, like sat/outside_temp; the live source is the REST field. Evidence: tests/test_sat_outside_src_3254.py 6 tests, red on the old code (5 failures + 1 error), green with the fix (6 OK); neighbours OK: static_echo_3129 4, sat_mqtt_state 32, sat_mqtt_contract_1485 15, sat_loop_integration 26, ha_climate_sat_follow 29; evaluate.py --quick 103 passed, 0 warnings, 0 failed. Docs: docs/api/MQTT.md, README.md, openapi.yaml. NOT verified: real broker, the REST snapshot at run time (source check only), bench (AC6: weather on a unit without MsgID 27, sensor with it). Patch saved: TEMP/task3254.patch.

2026-12-04 19:4x bench read (bench-tester on .63, ledger _builds/2.0.0-beta.543.md, build bb7efb1): REST outside_src none / weather (6.7 after the 5-min gate) / sensor (POST externaloutdoor 9.0) PASS; retained sat/outside_src retain=1 seen (simulation, sensor), NOT among the 84 live topics of the held-back static echo. NOT shown on the bench: a source change followed on the topic, stale fallback, real MsgID 27 frame, restore-after-restart (R reports none; covered only by the host mapping test). Observation: after leaving the simulation the retained topic kept 'sensor' while REST said none; the run-time topic is refreshed only while SAT runs its control loop (same as sat/outside_temp). The REST field is the live value; MQTT.md says so, one more sentence goes into the next docs commit after the push (a docs commit before it would change the benched githash). ACs 1-5 ticked by me with the evidence in the notes above (host test 6 red -> 6 green, neighbours OK, docs); AC6 is the bench-tester's.

bench-tester .63 543: none/weather/sensor rows PASS; retained sat/outside_src retain=1 PASS; absent from static echo PASS. NOT shown: value follows a source change (sim dominates, and a POST during sim answered 503 once), sensor aging out to weather, real MsgID 27 frame, value restored after restart.

2026-12-04 22:0x, rebench of 545+3cb1f0e on .63 (bench-tester, ledger _builds/2.0.0-beta.545.md, evidence OTGW-field-data/bench-63/2026-12-04_task3254_3cb1f0e/): PASS none -> weather (after the 5 min gate) -> sensor via POST externaloutdoor; PASS 3260 pause-save line not regressed; PASS 15 min health (bootcount constant, crashlog empty). AC2 stays partly: retained sat/outside_src retain=1 = sensor is shown on the broker; 'absent from the held-back static echo' is by code only (SATcontrol.ino:5567-5573, rt region), the broker cannot tell the two apart.

NAMED LIMITATION (n=1, bench-tester finding, accepted by the coordinator 2026-12-04 22:03 as a push-now limitation): after the 21:39 boot of .63 REST /api/v2/sat/status went none -> weather but the retained broker value stayed sensor (from the earlier POST) for 6+ min, no outside_src publish line, SAT active=false. Code reading (SATcontrol.ino at 3cb1f0e): satPublishMQTT() returns without mqtt connected or SAT enabled (5379-5380); the topic is in the rt region (5567-5573) so the held-back echo (satGatedEchoStep 6032-6043, static-only) never carries it; the control loop reaches the rt publish only after boot silence 60 s (8505), OT link (8508), restart step (8511), the timerSATControl tick (8577) and bActive=true (8580); the shadow is BSS so the first rt pass publishes at once (SATmqttPublish.cpp:159-173); the value is fresh at publish time because satGetOutsideTemp() (5568) resolves right before. So a retained copy lags in the start-up window and whenever SAT is held back again (OT link lost, trip, SAT off); a controlling unit publishes a source change on its next tick. Consumer view: display-only field, MQTT consumers only (REST is live), same pattern as retained sat/room_temp_source (TASK-3015, same region; read from code, that topic was not tested). Why SAT stayed inactive for 6+ min on .63 is not established. Not verified: no host test models a retained value from a previous boot. Documented in docs/api/MQTT.md (sat/outside_src row).

2026-12-05 00:08 otgw-bench-tester, OPEN FOLLOW-UP from the 545+3cb1f0e rebench on .63 (n=1, cause NOT established). FACT: after the reboot at 21:39:07 the retained topic OTGW/value/otgw-AC276ECE45D8/sat/outside_src carried the value 'sensor' with retain=1 in every retained snapshot taken (21:40:03, 21:45:59, 21:46:25, 21:48:10, 21:56:21, 21:59:25), and the live message at 21:57:38 was 'sensor' too. Raw files: OTGW-field-data/bench-63/2026-12-04_task3254_3cb1f0e/ retained_6min.log, retained_now_sat.log, retained_final.log, boot2_sat_mqtt.log, follow_src.log, live_after_echo.log, telnet_63.log, pace_series_63.tsv (hd_pace_sat_live/hd_pace_sat_no columns). SOURCE READ: the publisher is src/OTGW-firmware/SATcontrol.ino:5567-5573, publishIfChangedS(F("sat/outside_src"), satOutsideSourceName(), s_outside_src, true), inside the rt region (rt = !_sat_publishStaticOnly, line 5373). Candidates, none tested: shadow s_outside_src initialised to the same value so the changed-only publish never fires; pacer refusals (hd_pace_sat_no); publisher gating by _sat_publishStaticOnly. NOT shown here: which source name the stimulus should have produced (that needs the code path of satOutsideSourceName(), poc-dev's call). Next step per coordinator 00:03: a second run on .76 after the next build settles it; no flash for this alone. Raw data stays local, not committed.

2026-12-05 otgw-docs: milestone set to 2.0.0 as should-have, NOT a stable blocker. Robert, interactive, after 09:08 (relayed by the coordinator), option chosen verbatim: "Ja, naar 2.0.0 als should-have (Recommended)".

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC6 (sensor on a unit with a real MsgID 27) was shown only via POST externaloutdoor on .63, a real MsgID 27 frame was NOT shown; no waiver quotes Robert on that gap; a stale retained topic after boot (n=1) is not explained (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): All 6 ACs ticked; reopened only for AC6 real MsgID 27 frame and an n=1 stale retained topic after boot; test_ot27_is_sensor runs real SATcontrol.ino with the OT 27 source, red 5F+1E on old, green 6/6; code in beta.558.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code bb411f001 (own firmware change; 0024b1517 is the TASK-3249 web consumer, same beta), first published beta v2.0.0-beta.558. Host tests run this session by the otgw-architect analysis: tests/test_sat_outside_src_3254.py: Ran 6 tests in 38.752s / OK (red on old: shown: parent bb411f001^ + test from fix commit: Ran 6 tests, FAILED (failures=5, errors=1)). Open ACs: none. NOT shown: Stale retained sat/outside_src after boot (n=1, cause not established) is a documented limitation in docs/api/MQTT.md and in TASK-3267 per notes; no host test models a retained value from a previous boot. Coordinator should confirm that limitation is accepted. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
