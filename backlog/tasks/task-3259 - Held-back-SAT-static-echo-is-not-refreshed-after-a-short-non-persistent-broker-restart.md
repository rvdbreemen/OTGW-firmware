---
id: TASK-3259
title: >-
  Held-back SAT static echo is not refreshed after a short non-persistent broker
  restart
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-04T17:35:00Z'
updated_date: '2026-12-07T05:40:43Z'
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
- [ ] #2 If the reconnect echo is chosen: a host test red on the current code, green on the fix, and a bench read
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 06:5x (otgw-dev). AC1 decision recorded: one echo per MQTT reconnect while SAT is held back (Robert, interactive 2026-12-06 23:40, relayed by the coordinator; architect review 06:32 of the plan, report OTGW-field-data/_comms/review_task3259_plan_2026-12-07.md: no ADR, bugfix inside ADR-174, paced under ADR-265). Changes made to the plan by the review: (B1) a reconnect inside the 60 s spacing is kept pending and served when the spacing is over, never dropped; (A2) the connect branch (MQTTstuff.ino, offline <= threshold) calls satNoteMqttReconnect() (only when iLastConnectedMs > 0), SAT answers in satGatedEchoStep() with the existing satRepublishCoreState() (zeroes the core shadows and bumps g_satShadowEpoch) and then the existing static-only pass; checked in the code: the core topics (sat/enabled, active, mode, control_mode, preset, room_source, fault flags) are published by satPublishCoreState() on EVERY satControlLoop pass (SATcontrol.ino, right after satControlLoopRun, before the held-back gates), so they go out while SAT is held back too. (C1) SCOPE NOTE: the same short broker restart also loses ALL OT retained topics and the HA discovery configs; a general fix (republish on every reconnect or detect a broker restart) changes the ADR-100/ADR-174 contract, needs an ADR and is NOT this task. Also not covered here: a unit with SAT switched OFF keeps losing its core topics (retained enabled/mode) in a short broker restart; only the held-back case is handled. Bench note: run with mqttPaceSatEnabled() as it ships. RED on old code (tests/test_sat_static_echo_3129.py, 3259_red.txt): 3 new tests fail: test_reconnect_gives_one_more_echo_when_held_back (1 != 2), test_no_reconnect_storm_and_the_last_reconnect_is_served (0 echoes), SourceGuards (the connect branch has no call); the control test (a controlling unit gets no extra pass) is green on old and new. GREEN on the fix (3259_green.txt): Ran 9 tests OK, incl. a mutant check that a guard which DROPS a reconnect inside the spacing loses the last echo and is seen by the test; evaluate --quick Passed 105 Failed 0 (the three ADR-088 gates run and print no finding); neighbours test_sat_ot_loss 24, test_sat_restart_quiet 21, test_sat_diag_events 18 OK. Also fixed in the harness: sat_loop_stubs.h had no sendApiBusyLowHeap (SATcontrol.ino calls it since TASK-3277), so every sat_loop test failed to compile on the combined lane; stub added in its own commit. NOT verified: the stub recorder prints every publish call (shadows are not modelled), so the host test proves WHEN the pass runs, not that the broker receives the topics; that is AC2's bench (broker restarted without persistence in < 5 min, retained sat/* back within 2 min, outbox/heap log, no WS drop, on a no-PSRAM and a PSRAM unit). AC2 stays open.
<!-- SECTION:NOTES:END -->
