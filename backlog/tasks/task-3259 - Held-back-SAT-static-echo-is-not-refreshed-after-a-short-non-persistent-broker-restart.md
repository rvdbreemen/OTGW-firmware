---
id: TASK-3259
title: >-
  Held-back SAT static echo is not refreshed after a short non-persistent broker
  restart
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T17:35:00Z'
updated_date: '2026-12-10T19:32:50Z'
labels:
  - sat
  - mqtt
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1247000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Limit found in the TASK-3129 review (2026-12-04). While SAT is held back, the static sat/* settings echo runs only on a boot, a SAT setting change, a full republish request (broker offline for more than 5 minutes, or Home Assistant online, ADR-174 epoch) or its own retry. A broker that restarts WITHOUT persistence in 5 minutes or less loses the retained echo topics (about 47 seen on the bench) and they stay gone until one of those triggers (SATcontrol.ino satGatedEchoStep, MQTTstuff.ino MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS). A controlling unit is covered by the full pass every tick. Options: A accept and document; B one echo after every MQTT reconnect regardless of the offline time (a rearm in the reconnect path; small, own bump and bench). Not a blocker of TASK-3129.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Decision recorded: accept and document, or one echo per MQTT reconnect
- [x] #2 If the reconnect echo is chosen: a host test red on the current code, green on the fix, and a bench read
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (otgw-dev, 2026-12-07, not claimed yet: behind 3023 and 2916 per the coordinator; Robert 2026-12-06 23:40 chose one echo per MQTT reconnect while SAT is held back). Facts: satGatedEchoStep() (SATcontrol.ino:5929) publishes the static block once on boot, on satEchoRearm() (setting change) or when g_satShadowEpoch moves; MQTTstuff.ino:2080 bumps the epoch only through requestMQTTRepublishAll() when the broker was offline > MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS (5 min, :69); the shadows inside satPublishMQTT() keep an unchanged value quiet, so a plain rearm without an epoch bump would publish NOTHING after a short broker restart: the fix must bump g_satShadowEpoch (the same mechanism the 5 min path uses, SATcontrol.ino:5229 in the shadow-reset function). Design: in the reconnect branch 'offlineMs <= threshold' (MQTTstuff.ino ~2088) call a new satEchoRefreshAfterReconnect(): only while SAT is enabled and NOT active (state.sat.bActive false: a controlling unit already republishes in its tick), bump g_satShadowEpoch and _sat_echoRearm, with a minimum spacing SAT_ECHO_RECONNECT_MIN_MS (60 s) so a flapping broker cannot cause a reconnect storm. The pass itself stays the existing static-only pass, paced by mqttPaceAllows() (SATmqttPublish.cpp:81, ADR-265) and its own 500 ms retry; no new publisher, no new timer. ADR-088 gates named: check_status_publishers_wrap_burst (evaluate.py:2119; no publish(Master|Slave)Status*State function is added or changed), check_status_burst_cooldown_bound (:2015; STATUS_BURST_COOLDOWN_MS stays 2000 and < 3000), check_drip_consults_deferred (:2192; loopMQTTDiscovery()/isDripDeferred() untouched). Risk to check, not assume: the echo burst of about 47 topics right after CONNACK next to connStageStart() (TASK-1757 staged connect burst) and the discovery drip; the pace gate and the deferral must keep the sum under the outbox limit: measure on the bench (outbox depth, free heap, max block during the 60 s after a forced reconnect). Tests (host, real code, red first): (1) offline 60 s <= threshold, SAT enabled and not active: old code publishes 0 sat/* echo topics after the reconnect, new code publishes the static set once; (2) SAT active: nothing extra (the tick covers it); (3) NO RECONNECT STORM: 20 reconnects within 5 min with 5 s spacing give at most 5 echo passes (60 s spacing), and an offline > 5 min reconnect still takes the existing full path exactly once, never twice; (4) no change to the 5 min path. Bench (AC2): a no-PSRAM and a PSRAM unit, broker restarted without persistence in < 5 min, the retained sat/* echo topics are back within 2 min, heap/outbox log, no WS drop. Open decision for Robert: none (his 23:40 answer is B).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 06:5x (otgw-dev). AC1 decision recorded: one echo per MQTT reconnect while SAT is held back (Robert, interactive 2026-12-06 23:40, relayed by the coordinator; architect review 06:32 of the plan, report OTGW-field-data/_comms/review_task3259_plan_2026-12-07.md: no ADR, bugfix inside ADR-174, paced under ADR-265). Changes made to the plan by the review: (B1) a reconnect inside the 60 s spacing is kept pending and served when the spacing is over, never dropped; (A2) the connect branch (MQTTstuff.ino, offline <= threshold) calls satNoteMqttReconnect() (only when iLastConnectedMs > 0), SAT answers in satGatedEchoStep() with the existing satRepublishCoreState() (zeroes the core shadows and bumps g_satShadowEpoch) and then the existing static-only pass; checked in the code: the core topics (sat/enabled, active, mode, control_mode, preset, room_source, fault flags) are published by satPublishCoreState() on EVERY satControlLoop pass (SATcontrol.ino, right after satControlLoopRun, before the held-back gates), so they go out while SAT is held back too. (C1) SCOPE NOTE: the same short broker restart also loses ALL OT retained topics and the HA discovery configs; a general fix (republish on every reconnect or detect a broker restart) changes the ADR-100/ADR-174 contract, needs an ADR and is NOT this task. Also not covered here: a unit with SAT switched OFF keeps losing its core topics (retained enabled/mode) in a short broker restart; only the held-back case is handled. Bench note: run with mqttPaceSatEnabled() as it ships. RED on old code (tests/test_sat_static_echo_3129.py, 3259_red.txt): 3 new tests fail: test_reconnect_gives_one_more_echo_when_held_back (1 != 2), test_no_reconnect_storm_and_the_last_reconnect_is_served (0 echoes), SourceGuards (the connect branch has no call); the control test (a controlling unit gets no extra pass) is green on old and new. GREEN on the fix (3259_green.txt): Ran 9 tests OK, incl. a mutant check that a guard which DROPS a reconnect inside the spacing loses the last echo and is seen by the test; evaluate --quick Passed 105 Failed 0 (the three ADR-088 gates run and print no finding); neighbours test_sat_ot_loss 24, test_sat_restart_quiet 21, test_sat_diag_events 18 OK. Also fixed in the harness: sat_loop_stubs.h had no sendApiBusyLowHeap (SATcontrol.ino calls it since TASK-3277), so every sat_loop test failed to compile on the combined lane; stub added in its own commit. NOT verified: the stub recorder prints every publish call (shadows are not modelled), so the host test proves WHEN the pass runs, not that the broker receives the topics; that is AC2's bench (broker restarted without persistence in < 5 min, retained sat/* back within 2 min, outbox/heap log, no WS drop, on a no-PSRAM and a PSRAM unit). AC2 stays open.

2026-12-07 11:3x (otgw-dev), AC2 evidence, coordinator wording 11:23: INTENDED CASE SEEN ON ONE UNIT (.63 Classic, PSRAM, SAT enabled, sat/status active=false at every sample = held back; beta.574+46af8c8; bench-tester run 11:12-11:19, evidence OTGW-field-data/bench-63/2026-12-07_3259_574_46af8c8/restart_log.txt, ledger _builds/2.0.0-beta.574+46af8c8.md 11:19): throwaway broker without persistence stopped 11:14:10 for 42 s and restarted empty 11:14:52 (inside the 5 min of the AC): sat and core topics back at baseline level after about 100 s (74 sat, 95 OTGW vs baseline 70/91), no reboot (bootcount 22), no WS drop (1 open, 0 closes, 0 errors); new heap lows (hd_min_free_heap 12472 -> 12212, hd_min_max_block 8692 -> 7668) NOT attributable to 3259: they appear at +14 s with sat = 0 (connect, OT retained topics, discovery drip) and 7668 is also an idle value of this unit; HA discovery topics 15 -> 30 after 200 s (existing paced drip, TASK-3315). Not measured: the outbox counter, final discovery size. n=1. AC2 stays unticked for the bench-tester to tick; text of the AC: 'a host test red on the current code, green on the fix, and a bench read'.

2026-12-10 backlog audit: AC2 ticked on the evidence in the 2026-12-07 11:3x note: bench-tester run 11:12-11:19 on .63 (beta.574+46af8c8), intended case seen on one unit, evidence OTGW-field-data/bench-63/2026-12-07_3259_574_46af8c8/restart_log.txt, ledger line _builds/2.0.0-beta.574+46af8c8.md 11:19. Code on origin/dev (5faae14aa), first in beta.574.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 decision recorded (one echo per MQTT reconnect while SAT is held back, Robert interactive 2026-12-06 23:40). AC2 ticked on the host test (red on the old code, green on the fix) and the bench read on .63 in beta.574. Risk that stays: the intended case was seen on one unit only. Code on dev, first in v2.0.0-beta.574. SAT behaviour untouched by this audit, status only.
<!-- SECTION:FINAL_SUMMARY:END -->
