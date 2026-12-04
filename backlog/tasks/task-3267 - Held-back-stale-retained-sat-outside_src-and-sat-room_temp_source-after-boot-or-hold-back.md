---
id: TASK-3267
title: >-
  Held-back stale retained sat/outside_src and sat/room_temp_source after boot
  or hold-back
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-04T21:23:00Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1252000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on the TASK-3254 bench (.63, 545+3cb1f0e, n=1): after a boot REST /api/v2/sat/status went none -> weather but the retained broker topic sat/outside_src kept the earlier value (sensor) for 6+ min, SAT active=false. Code facts (src/OTGW-firmware, 3254 tip): (1) satPublishMQTT() returns without mqtt connected or SAT enabled (SATcontrol.ino:5379-5380); (2) both retained topics sit in the rt region (5567-5573), so the held-back static echo (satGatedEchoStep 6032-6043, static-only) never carries them; (3) the control loop reaches the rt publish only after boot silence 60 s (8505), OT link (8508), restart step (8511), the timerSATControl tick (8577) and bActive=true (8580); (4) the shadows are BSS so the first rt pass publishes at once (SATmqttPublish.cpp:159-173) and later changes publish on the next tick; (5) satGetOutsideTemp() (5568) resolves right before the publish, so the value is fresh. Effect: a retained copy lags in the start-up window and whenever SAT is held back again (OT link lost, trip, SAT off); display-only, MQTT consumers only, REST is live. Why SAT stayed inactive for 6+ min on .63 is not established. Options: (A) publish once at boot from the echo step (resolve runs there; contradicts the TASK-3129 rule that the echo carries no loop-derived values, re-test the echo list); (B) clear the retained value when SAT is held back; (C) accept and keep the named limitation in docs/api/MQTT.md. No work started; the coordinator decides. Same pattern applies to retained sat/room_temp_source (TASK-3015), read from code, not tested.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A decision A, B or C is recorded with the maintainer's words
- [ ] #2 If A or B: a host test shows the stale retained value on the old code and the fresh one on the fix, and a bench run on a unit that boots with a different source than before
<!-- AC:END -->
