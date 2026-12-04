---
id: TASK-3129
title: >-
  SAT settings state echo (sat/* static block incl. weather_lat/lon, zone_count)
  is never published while SAT is held back by the boot, OT-link or
  outside-temperature gate
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T18:36:00Z'
updated_date: '2026-12-04T19:38:00Z'
labels:
  - bug
  - sat
  - mqtt
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1180000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on the B2 bench 2026-11-27 (TASK-3016/3102 echo check). satPublishMQTT() (SATcontrol.ino:5644), which holds the whole static sat/* settings block (valve_offset, min_pressure, presets, weather_lat/lon, zone_count), is only called from the control tick (:8494, :8577, :8607, :8623, :8988) and the retry (:8351). The tick returns before DUE(timerSATControl) (:8439) on three gates: satBootSilenceStep (60 s after boot), satOtLinkStep (no boiler reply for 30 s) and satRestartStep (no outside temperature younger than 1 h, :4838-4849). While a gate holds, state.sat.bActive stays false and no static topic is published. Old behaviour (block since 650aba821, 2026-04-07), not a B2 regression. Evidence: .63 800 s subscribe on # (2562 msgs, 600 topics) has zero sat/weather_lat, weather_lon, zone_count; telnet captures beta.401..458 show 0 static-block lines and 0 sat/setpoint, pid_output, error, target; .63 ot_link_lost=true (111x) with outside ok; .76 enabled=true, ot_link_lost=false, active=false, outside_temp_missing=true (8x), no weather or external temp source; .63 with simulation on shows 136 sat/ topics live. Smallest fix idea: a 30 s timer at SATcontrol.ino:8351 that calls satPublishMQTT() while satIsEnabled() and not bActive. Risk: publishes SAT state while the boiler is handed back. Open design question for Robert and otgw-poc: is a settings echo wanted while SAT is handed back (not control behaviour, so no Sergeant D question).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test in the tests/sat_loop_build.py harness (stale outside temperature, SAT on, 120 s of loop) sees at least one sat/zone_count publish; red on the current code (0), green on the fix
- [x] #2 A unit with SAT enabled but no boiler reply or no outside temperature publishes the static sat/* block within 60 s after the boot silence ends (bench evidence on .63 and .76)
- [x] #3 The echo while handed back is decided (publish or document) and docs/api/MQTT.md states when the sat/* state topics appear
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Red test first: tests/test_sat_static_echo_3129.py on the real SATcontrol.ino via the sat_loop harness (tests/sat_loop_build.py), with the publish stubs patched in memory to record topic names and MQTT marked up. Scenarios: outside temperature stale, boiler link down, healthy control as the good case (zone_count must appear), 120 s after the 60 s boot silence. Red on current code for the two gated cases, green for the healthy one.
2. Fix (publish only): in satControlLoopRun, next to the publish retry (SATcontrol.ino ~8387), a 30 s timer calls satPublishMQTT() while SAT is enabled and not active. satPublishMQTT() sends no boiler command and writes no state (grep checked: no addCommandToQueue, no state/settings write in 5311-5943), so it cannot change what SAT sends. Its dynamic topics already guard on bActive.
3. Decision AC3: publish the echo while handed back; docs/api/MQTT.md states when sat/* state topics appear.
4. python evaluate.py --quick, prerelease bump, commit, ask coordinator for the esp32-combo slot, bench .63/.76 via bench-tester.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Bench-tester 13:58 (AC2 ticked for .76 only, .63 not flashed: R3b run): 538+64492ac on .76 publishes the static sat/* block 7-9 s after the boot silence ends, once (0 repeats in 11 min), one more per SAT setting change, sat/active stays false. Baseline 5321237: 0 of those topics in 10 min. Heap hd_min_free_heap fix mean 26989 vs baseline 26668 (spread 12.7 KB); hd_min_max_block 24564/24564/21492 vs 31732x3 (lower); hd_pace_sat_no ~1550 vs 0 per boot. Short MQTT reconnect (3.7 s) republishes nothing by design; ADR-174 epoch republish re-emits static topics (seen at 13:46:12, trigger unknown). Evidence OTGW-field-data/bench-76/2026-12-04_task3129_538_64492ac/, ledger _builds/2.0.0-beta.538.md.

Bench-tester 14:36: SAT controlling on .76 (synthetic boiler, outdoor/room pushed per boot): hd_min_max_block 31732/31732/29684, min_free 28908/30760/32544, pace_no ~1775 per boot. Held-back fix boots earlier: max_block 24564/24564/21492. So the 21-24 KB max block is seen only when SAT is held back; controlling stays near 31 KB. Evidence OTGW-field-data/bench-76/2026-12-04_task3129_538_64492ac/ctl/.

Dev 14:4x: held-back one-shot lowers hd_min_max_block on .76 (24564/24564/21492 vs 31732 baseline held-back; a controlling unit 31732/31732/29684 on the same 64492ac build, bench-tester 14:40). Host trace: SAT publishes the same 150 topics at the same moments held-back and healthy, so SAT code order does not explain it. Open: H1 the one-shot lands inside the connect pace window and discovery drip (controlling run publishes later, after the bench push); H2 lwIP TX memory the pacer does not see (pacer only sees the outbox, <= 6 packets). Bench reads on the existing build decide: tcpring 1 Hz ring, hd_dip_mqtt_*, hd_pace_conn_*/drip_*. No push until the verdict.

Variants prepared on paper (not built). A stagger: satGatedEchoStep() waits until mqttConnectPaceHold() is false and 30 s after the boot silence; helps only under H1; AC2 (60 s) still holds. B chunk: a per-pass publish budget N (about 8) in SATmqttPublish.cpp satOutboxFull(), set only while the one-shot echo is pending (flag also used by the 500 ms retry in satControlLoopRun, otherwise the retry pass is unbounded); counts only real publishes because satOutboxFull() is called after the change check; helps under H2 by cutting bytes in flight per pass at the price of ~16 passes (8 s) instead of ~11 s. Host test for either: same harness, assert the first-publish times (stagger) or at most N distinct new topics per 500 ms (chunk).

Bench-tester 14:50 H1/H2 read (n=1 per condition, see ledger _builds/2.0.0-beta.538.md): held-back maxBlock dip 24560 at +46 s (before the one-shot at +81 s, tx80 0, active PCB 2); controlling ring min 28656, API min 22516 outside the ring; pace_conn/drip counters 0 both; T dump may cost heap (min_free 2120 in the held-back boot, unverified). No verdict. Evidence ...bench-76/2026-12-04_task3129_538_64492ac/h12/.

2026-12-04 landed: origin/dev 1bcbe5175 (src be89ed82a beta.539, docs 1bcbe5175), one push, git cherry empty. Static-only echo: while SAT is held back only the retained settings echo goes out, once after the boot silence, again after a SAT setting change or a full republish request; no timer. AC1: tests/test_sat_static_echo_3129.py, 4 tests; red on the first version 64492ac (3 of 4 fail: run-time topics leak), green on the fix (4 of 4 OK, also after the rebase). Neighbour tests one file at a time all OK (sat_loop_integration 26, sat_mqtt_state 32, sat_mqtt_contract_1485 15, sat_mqtt_fallback 8, sat_published_curve 5, weather_location_mqtt_3016 8, zone_topics_3102 9, ha_climate_sat_follow 29, ha_sat_sim_availability 6, sat_consumption 10); evaluate.py --quick 111 checks, 0 failed.

Bench (bench-tester, ledger OTGW-field-data/_builds/2.0.0-beta.539.md), .76 only, .63 not flashed (so AC2 as written, .63 and .76, is met for .76 only). Build 1bcbe51: githash PASS, flash_otgw PWM flag PASS, static echo PASS (47 retained sat/* topics on the broker; the 12 more topics the subscriber saw are the empty retained clears of the retired SAT entities, MQTTHaDiscovery.cpp:3950-3961, not the echo; payload length 0 being confirmed), no run-time topic. Reconnect: broker down 141 s, unit republished only the 12 core-state topics (ungated core publisher, SATcontrol.ino:5199-5233), as designed. A/B heap, n=5 per build on .76, held-back min_max_block A (baseline b75b7225d) 25588/28660/23540/26612/25588 vs B 28660/27636/22516/26612/23540: B higher 1, lower 3, equal 1, median diff 1 KB inside the ~6 KB spread: no effect shown beyond noise. Limits: n=5, 1 Hz ring, no controlling A baseline (controlling B n=3 only), pacer refusals pace_sat_no 209-213 on B vs 1-4 on A, the 7-10 KB lower max block seen earlier is not reproduced. Baseline dip min_free_heap 1852 B: TASK-3257. Limit: broker restart without persistence in 5 minutes or less loses the retained echo until the next trigger: TASK-3259. Pending-retry flag across the static pass: TASK-3256.

BLOCKING (coordinator 18:41 clock): AC2 for .63 is open, no waiver. .63 is flashed with the next beta candidate that contains TASK-3129; the bench-tester reads the same checks there (githash, static echo after a held-back boot, heap numbers) and ticks AC2 for .63 in that ledger. Final Summary only after that; the A/B part is in the notes above.

bench-tester: .63 beta.543+bb7efb1 held-back boot, live subscriber: 77 distinct static sat/* topics from +73 s, none missing vs .76 list in kind; pace series 60 min: no regression vs 537 (poc-dev); refusal counter drip_no ~1/s, rate source unexplained. Evidence bench-63/2026-12-04_task3254_bb7efb1/, _builds/2.0.0-beta.543.md

2026-12-04 20:4x poc-dev, TASK-3129 AC2 .63 (bench-tester text above is verbatim, relayed by the coordinator 20:40; count corrected by him: 83 live lines, 77 distinct static topics post-boot, the earlier 84 included 9 lines of the old boot). pace_sat_no = refusal counter, rate source unexplained (36598 refusals in 30 s exceeds the 500 ms retry arithmetic); burst 1.6x beta.537 (52.4k vs 33.0k); tail not higher; block under 17408 pre-existing on .63 since 537 (min_max_block 7668 at +60 min on both). Echo done about 90 s after boot on this PSRAM held-back unit (first topic +73 s): the user-visible effect is that the retained sat/* settings appear 1 to 2 minutes after a boot; acceptable, static values, nothing controls on them. Not verified: the cause of the refusal rate; n=1 per build.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Final Summary (poc-dev, 2026-12-04, coordinator OK 20:44). AC1: tests/test_sat_static_echo_3129.py (real SATcontrol.ino via the sat_loop harness), 4 tests, red on the code before the fix (no sat/zone_count publish), green with it (src be89ed82a, beta.539 on origin/dev 1bcbe5175). AC2: bench-tester, held-back boot, live subscriber: .76 beta.539 first 47 retained static topics (the 59 lines counted 12 retired-entity clears); .63 beta.543+bb7efb1 77 distinct static sat/* topics from +73 s, echo complete after about 90 s, none missing vs .76 in kind. Heap A/B on .76 baseline 537 vs 539: n=5, spread about 6 KB, median difference 1 KB, no controlling A (limits stated in the notes). .63 pace series 60 min: no regression vs 537 (min_max_block 7668 at +60 min on both, min_free -1.1 KB, tail not higher, no reboot). Ledgers: OTGW-field-data/_builds/2.0.0-beta.539.md and 2.0.0-beta.543.md, bench-63/2026-12-04_task3254_bb7efb1/. AC3: decided to publish the echo while held back; docs/api/MQTT.md states when the sat/* state topics appear (once after the boot silence, after a SAT setting change, after a full republish; run-time topics after the first control tick; no echo while safety-tripped). Label: pace_sat_no = refusal counter, rate source unexplained (36598 refusals in 30 s exceeds the 500 ms retry arithmetic); burst 1.6x beta.537 (52.4k vs 33.0k); tail not higher; block under 17408 pre-existing on .63 since 537. NOT verified: the PWM-flag check on .63; the real broker, outbox and pacer behaviour beyond the bench series; the cause of the refusal rate; n=1 per build on .63. Known limits with follow-ups: after a short non-persistent broker restart (5 minutes or less) that loses retained data the held-back unit does not republish until its next trigger: TASK-3259; the retry flag lost across the static-only pass: TASK-3256; rare min_free_heap dip below 3 KB on baseline, cause unknown: TASK-3257.
<!-- SECTION:FINAL_SUMMARY:END -->
