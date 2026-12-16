---
id: TASK-2949
title: >-
  Epic: MQTT burst pacing for 2.0.0: espMqttClient fork as source, segment bound
  in the library, one shared pacer (ADR-264, ADR-265, ADR-266)
status: In Progress
assignee:
  - release-hygiene
created_date: '2026-11-20T10:54:00Z'
updated_date: '2026-12-16T21:27:29Z'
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
<!-- SECTION:NOTES:END -->
