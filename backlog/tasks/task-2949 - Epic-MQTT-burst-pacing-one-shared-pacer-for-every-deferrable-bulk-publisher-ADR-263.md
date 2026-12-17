---
id: TASK-2949
title: >-
  Epic: MQTT burst pacing for 2.0.0: espMqttClient fork as source, segment bound
  in the library, one shared pacer (ADR-264, ADR-265, ADR-266)
status: Done
assignee:
  - release-hygiene
created_date: '2026-11-20T10:54:00Z'
updated_date: '2026-12-17T09:40:37Z'
labels:
  - mqtt
  - heap
  - architecture
  - epic
milestone: 2.0.0
dependencies:
  - TASK-2019
priority: medium
ordinal: 1078000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Architecture epic (otgw-architect, 2026-11-20); milestone 2.0.0 by Robert's decisions of 2026-11-20 (fork as dependency; everything in 2.0.0; stable moved to Sun 29 Nov). Mechanism (otgw-dev, beta.403 + source check): one MQTTclient.loop() writes the whole outbox (MqttClient.cpp:354); with TCP_NODELAY (ClientSync.cpp:34-36, :52-54) every packet is a segment of ~1.5 KB pbuf (TCP_OVERSIZE=MSS), at most TCP_SND_QUEUELEN 16 per pass: 20-24 KB transient. Order: .1 confirm + attribute the remaining 4-8 KB; .2 fork #191+TASK-1325 tag otgw.1; .4 switch the dependency (ADR-264); .3 fork Nagle switch + PUBLISH cap; .5 use in firmware + bench A/B (ADR-266); .6 mqttPaceAllows() + SAT gate; .7 drip; .8 connect stages; .9 override sweep + stats pacer; .10 evaluate gate (ADR-265); .11 upstream PR; .12 steady-state bench; .13 docs. Minimum for the stable: .1-.5 and .13 for what ships; .6-.10 cuttable step by step. Analysis: docs/plans/2026-11-20-mqtt-burst-pacing-analysis.md. The TASK-2019 trigger flags are the baseline that .6 removes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every subtask Done with its own evidence; no MQTTclient.queueSize()/mqttOutboxDepth() threshold remains outside mqttPaceAllows() (evaluate.py gate green)
- [ ] #2 Bench on .61: TASK-2019 takeover recipe and TASK-1757 W/C/B boots show no probe drop of 10 KB or more inside MQTTclient.loop() (at=13 from=12), old-vs-new numbers in the subtask
- [ ] #3 ADR-264 accepted (done 2026-11-20); ADR-265 and ADR-266 answered on all Open Questions and accepted by Robert, or rejected with the reason recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
lane release-hygiene started 2026-12-11, worktree wt-release-hygiene

Decision of 2026-12-16, interactive 21:30 in the coordinator's CLI (option picked by Robert; the option text is the coordinator's, so this is a decision and NOT a waiver sentence): 'Nu snijden'. Only TASK-2949.11 is finished (status In Review, its AC3 bench on .63 is still unticked, so it is not yet Done); TASK-2949.4 (fork tag source switch) and TASK-2949.5 (Nagle on the MQTT socket) move to milestone 2.1.0 (done by the architect, one edit each); the epic's own ACs 1 to 3 (every subtask Done, bench on .61, ADR-265 and ADR-266 answered and accepted) do not hold for 2.0.0. The epic closes after .11 is Done; closing with unticked ACs needs the done-gate format with Robert's own sentence, drafted in a message to the coordinator and not written here.

Decision of 2026-12-16, interactive 22:25 (relayed by the coordinator; typo kept, the sentence is his own, not the coordinator's example): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." Reading, labelled as the coordinator's interpretation: "voper" = "voer"; TASK-2949.11 gets its 15 min bench (retained PIC settings topics on .63, inside the C1 bench batch; its AC3 is NOT waived); the other ACs of this epic are waived and no proof will be attempted; TASK-2949.4 and TASK-2949.5 stay on milestone 2.1.0 as decided at interactive 21:30 (he says "afsluiten" for the rest of the epic, not for the subtasks). The epic closes after TASK-2949.11 is Done.

Waiver AC1 (Robert, interactive 22:25): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." for "Every subtask Done with its own evidence; no MQTTclient.queueSize()/mqttOutboxDepth() threshold remains outside mqttPaceAllows() (evaluate.py gate green)". Risk that stays: no proof that the shared pacer holds on .61 (probe drop of 10 KB or more inside MQTTclient.loop()), no evaluate.py gate result for the pacer thresholds as claimed here, ADR-265 and ADR-266 stay open and unaccepted. Follow-up: TASK-2949.4 and TASK-2949.5 (milestone 2.1.0).

Waiver AC2 (Robert, interactive 22:25): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." for "Bench on .61: TASK-2019 takeover recipe and TASK-1757 W/C/B boots show no probe drop of 10 KB or more inside MQTTclient.loop() (at=13 from=12), old-vs-new numbers in the subtask". Risk that stays: no proof that the shared pacer holds on .61 (probe drop of 10 KB or more inside MQTTclient.loop()), no evaluate.py gate result for the pacer thresholds as claimed here, ADR-265 and ADR-266 stay open and unaccepted. Follow-up: TASK-2949.4 and TASK-2949.5 (milestone 2.1.0).

Waiver AC3 (Robert, interactive 22:25): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." for "ADR-264 accepted (done 2026-11-20); ADR-265 and ADR-266 answered on all Open Questions and accepted by Robert, or rejected with the reason recorded". Risk that stays: no proof that the shared pacer holds on .61 (probe drop of 10 KB or more inside MQTTclient.loop()), no evaluate.py gate result for the pacer thresholds as claimed here, ADR-265 and ADR-266 stay open and unaccepted. Follow-up: TASK-2949.4 and TASK-2949.5 (milestone 2.1.0).

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): All three open ACs carry Robert's recorded waiver (2026-12-16 22:25); subtask code in beta.440-451 and the gate in beta.535; closing is the coordinator's call and only after TASK-2949.11 is Done.

Waiver AC1 (Robert, interactive 22:25): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." for "Every subtask Done with its own evidence; no MQTTclient.queueSize()/mqttOutboxDepth() threshold remains outside mqttPaceAllows() (evaluate.py gate green)"

Waiver AC2 (Robert, interactive 22:25): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." for "Bench on .61: TASK-2019 takeover recipe and TASK-1757 W/C/B boots show no probe drop of 10 KB or more inside MQTTclient.loop() (at=13 from=12), old-vs-new numbers in the subtask"

Waiver AC3 (Robert, interactive 22:25): "Waiver: voper een bench van 15min uit, en de rest mag je afsluiten, bewijs gaan we niet proberen te leveren." for "ADR-264 accepted (done 2026-11-20); ADR-265 and ADR-266 answered on all Open Questions and accepted by Robert, or rejected with the reason recorded"

Waiver AC2 (Robert, interactive 09:36): "ja, bench-waivers" for "Bench on .61: TASK-2019 takeover recipe and TASK-1757 W/C/B boots show no probe drop of 10 KB or more inside MQTTclient.loop() (at=13 from=12), old-vs-new numbers in the subtask"

2026-12-17 (otgw-architect): the three older waiver lines (22:25, trailing risk text) do not match the gate form; the lines above restate them in gate form with the same quote. Risk that stays is in the older lines and the Final Summary.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 3434072ef (firmware); 0c4fd28ea (evaluate.py gate), first published beta v2.0.0-beta.535. Host tests run this session by the otgw-architect analysis: tests/test_mqtt_pace_single_owner_2949_10.py: Ran 12 tests in 7.934s / OK (red on old: not shown (not checked)); tests/test_mqtt_pacer.py: Ran 20 tests in 174.311s / OK (red on old: not shown); tests/test_mqtt_pacer_conn.py: Ran 9 tests in 76.011s / OK (red on old: not shown); tests/test_mqtt_pacer_drip.py: Ran 9 tests in 110.075s / OK (red on old: not shown); tests/test_mqtt_pacer_tail.py: Ran 9 tests in 119.973s / OK (red on old: not shown); tests/test_mqtt_connect_staging.py: Ran 10 tests in 19.932s / OK (red on old: not shown). Open ACs: AC1 already carries Robert's waiver line; AC2 already carries Robert's waiver line; AC3 already carries Robert's waiver line. NOT shown: Waiver covers AC1 and AC3 as well as AC2 (three waiver lines in notes, not only AC2). Ticks stay unticked by waiver design. Close .11 first (epic notes say the epic closes only after it). Risk that stays: no proof the pacer holds on .61; ADR-265/266 open. Follow-ups TASK-2949.4 and TASK-2949.5 on 2.1.0. I did not re-verify the red state of the pacer tests and did not check whether each pacer test compiles the real so Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
