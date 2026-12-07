---
id: TASK-3105
title: >-
  T2 regression: the MQTT pacer's liveness bound never re-arms outside
  satPublishMQTT(), SAT state topics stop publishing when the largest block
  stays under the pacer minimum (beta.450 on .63: 0 SAT publishes, live stuck at
  1)
status: In Review
assignee: []
created_date: '2026-11-26T11:42:00Z'
updated_date: '2026-12-07T08:47:23Z'
labels:
  - bug
  - mqtt
milestone: 2.0.0
dependencies: []
ordinal: 1167000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench-tester on .63, 2.0.0-beta.450+944e29d, SAT on: R1 (beta.438) published 7-18 SAT topics per 5 min, T2 published 1 in 25 min, set sat/target not echoed within 60-75 s, retained sat/climate_target stale. Cause: the liveness allowance and wait timer are re-armed only in satPublishDeferredClear() (SATmqttPublish.cpp, called only by satPublishMQTT(), SATcontrol.ino:5570), but the gate is also asked outside a pass (satPublishClimateBridge/satPublishCoreState every SAT loop SATcontrol.ino:8074-8075, BLE helpers SATble.ino:910-917, MQTTstuff.ino:3827-3836); after one forced publish every later ask was refused for good. The block 19444 < MQTT_PACE_MIN_BLOCK 20480 made the gate permanently closed on .63. Fix: liveness in time (one forced ask per 100 ms after a 5 s closed stretch, stretch ends after 1 s without refusal) and MQTT_PACE_MIN_BLOCK 16384 = EMC_MIN_FREE_MEMORY (espMqttClient Config.h:32, refusal Packets/Packet.cpp:315). Follow-up TASK-3103 keeps the per-pass ask cache and calibration.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real code red on 381797b7c, green on the fix: 20 changed values in a row, block under the pacer minimum, asked outside any pass, each published within 6 s, liveness counter counts the forced ones (modes: no pass, pass every 500 ms, pass every 30 s); the heartbeat publish survives a closed gate; mutant (allowance consumed once) fails the test
- [ ] #2 Full run_tests.py and evaluate --quick green on the fix commit
- [ ] #3 Bench on .63 (bench-tester): SAT-on echo of a set within 6 s, 10 of 10, zero silence over 5 min with a changing value, SAT topic traffic back at about the R1 rate (10-18 per 5 min) before the soak
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Follow-up list (coordinator 2026-11-26, all in TASK-3103 unless noted): (1) shadow update only after a successful send, with a host test of the retry path on the real helpers (publishIfChanged* sets the shadow before sendMQTTData returns, SATmqttPublish.cpp:113-117; sendMQTTData also returns false for MQTT off / publish not allowed / canPublishMQTT false); (2) ask mqttPaceAllows() once per loop pass and cache the answer (hd_pace_sat_no ~4000/s on .63 before this fix, heap walk per ask), measured cost before/after; (3) calibrate MQTT_PACE_MIN_BLOCK (now 17408 = 16384 + 1024 margin, not measured) and MQTT_PACE_MAX_OUTBOX against the steady largest block and outbox of .63 and .61; (4) bench check that drip, connect stage, override sweep and hourly stats, which share mqttPaceAllows() with their own 5 s liveness, do not all force together after a long closed gate (counters hd_pace_*_no/_live).

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): origin/dev:tests/test_mqtt_pacer.py:144-164 (T9: g_maxblk = MQTT_PACE_MIN_BLOCK - 1, modes 0 no pass, 1 pass every 500 ms, 2 pass every 30 s, plus slow askers 3/4, 20 changes, live counter printed), :260-266 (asserts changes==20, worst_ms<=6000 for t9_0..t9_2, live>=1), :177-181 and :276-278 (T9d heartbeat publishes>=4 under a closed gate), :379-382 (mutant 'consumedonce' must drop t9_0 or t9_1 below 20 changes). Red/green recorded in commit 628de05ea message: 'Red on 381797b7c (OTGW_SRC_REV): t9_0 changes=0 live=1, t9d publishes=0, t10 publishes=0; green on the fix (20 passed).' and "mutant 'allowance consumed once' fails". || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a full run_tests.py or evaluate.py --quick result for 628de05ea in: the commit message of 628de05ea (only 'green on the fix (20 passed)' for tests/test_mqtt_pacer.py), every version of the task file on origin/dev (3ebfed930, 57e2512e9, 628de05ea: no run_tests/evaluate/passed line), docs/releases/RELEASE_NOTES_2.0.0-beta.451.md on origin/dev (only 'Each firmware change has host tests on the real code and a build', no suite count), and OTGW-field-data/bench-63/2026-11-26_fix451. No recorded full-suite or evaluator result found. Risk that stays: The MIN_BLOCK change (20480 to 17408) and the new time-based liveness in SATmqttPublish.cpp could have broken another host test or an evaluate.py gate (for example the ADR-088 burst/cooldown gates) without a record; a regression elsewhere in the MQTT path would not be caught by the single pacer test file alone. Later dev builds have run the suite on top of this code, but no line ties a green full run to this commit. Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: OTGW-field-data/bench-63/2026-11-26_T2/satcheck/RESULT_fix.md:3-14 (build 2.0.0-beta.451+628de05 on .63, SAT on): line 7 'set -> state echo within 6 s | 0 of 10 | 10 of 10 (0.05 to 0.65 s ...)', line 8 'live SAT messages, 300 s idle, nothing changing | 0 | 17 (R1 beta.438 on .63: 10 to 18 per 5 min)', line 9 longest gap 105 s. Echo 10/10 and the R1 rate part are met. The 'zero silence over 5 min with a changing value' part is not: the 300 s window was 'nothing changing'. Also line 13: 'Fix at uptime 6 min: sat 0/0 ... maxfreeblock 26612', i.e. the largest block was above the new MQTT_PACE_MIN_BLOCK 17408, so the closed-gate liveness path the fix targets was not exercised on the bench. This i Risk that stays: On a unit whose largest free block stays under 17408 B (closed gate), a continuously changing SAT value could still see stretches without publishes; only the host test covers that path, the bench passed with the gate open (hd_pace_sat 0/0). The 17408 threshold itself is a margin, not a measurement. Proposed follow-up: TASK-3103

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC2 and AC3 are unticked and there is no AC-specific waiver; AC3 is only partly met (full suite and evaluate on current dev, or Robert's quoted waiver) (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 628de05ea on dev, tag v2.0.0-beta.451; commit text reports red on 381797b7c, green on fix Commits: 628de05ea. Earliest beta tag: v2.0.0-beta.451. Reason: Regression fixed and merged with red/green host test. AC3 bench is not tester field data; follow-ups live in TASK-3103. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: Bookkeeping: tick ACs, bench line for AC3 optional.
<!-- SECTION:FINAL_SUMMARY:END -->
