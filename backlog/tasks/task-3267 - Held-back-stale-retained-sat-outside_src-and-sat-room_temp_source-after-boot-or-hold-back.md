---
id: TASK-3267
title: >-
  Held-back stale retained sat/outside_src and sat/room_temp_source after boot
  or hold-back
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-04T21:23:00Z'
updated_date: '2026-12-04T23:07:00Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 00:1x otgw-poc-dev, from the TASK-3254 bench run on .63 (545+3cb1f0e, evidence folder OTGW-field-data/bench-63/2026-12-04_task3254_3cb1f0e/, raw files retained_6min.log, retained_final.log, boot2_sat_mqtt.log, telnet_63.log). FACT 1: telnet_63.log (starts 21:36:36, covers the boot at 21:39:07) holds ONE send of sat/outside_src, line 7705 at 21:57:38.845 (simulation switched on), and ONE send of sat/room_temp_source; sibling sat/outside_temp_missing was sent at 21:40:31, 21:50:56, 21:57:38, 22:00:41. FACT 2: the retained 'sensor' seen in the broker snapshots 21:40:03 to 21:56:21 is therefore a leftover on the broker from before the reboot; this boot did not publish it. CORRECTION: the bench note b28ec2ad0 in TASK-3254 reads as if the boot may have published that value; it did not (n=1, one unit). FACT 3: for the 21:57:38 stimulus (SAT simulation on) 'sensor' is the correct value: satOutsideSourceName() maps S, E, O to sensor, W to weather, R and N to none (SATcontrol.ino:3029-3036; resolver order :2999-3016). NOT KNOWN: which resolver letter applied at 21:40-21:56 (no letter in the log), and why the first publish after boot did not happen. SATShadowS has a valid flag (SATmqttPublish.h:189-194) so a first call should publish; the shadow being equal is therefore not the likely cause, a gate or refusal in the string helper path is, UNTESTED. Discriminating no-flash step for the next bench run on .76: make the resolved source differ from the leftover (simulation off, no external outdoor, weather off, OT link down: expect none), reboot, read retained after 2 minutes; leftover stays and no outside_src send in the telnet log = first publish missing; flips to none = this note is wrong. Both outcomes go into the build ledger line.
<!-- SECTION:NOTES:END -->
