---
id: TASK-3299
title: >-
  No-PSRAM unit (.76): WiFi group-key rekey drops about every 5 min and
  ping/REST loss under 4 web-UI instances, heap min block 1.0-2 kB (TASK-3285
  bench, beta.563)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-07T04:40:55Z'
updated_date: '2026-12-07T12:19:36Z'
labels:
  - bug
  - heap
  - wifi
  - bench
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1271000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the TASK-3285 bench (OTGW-field-data/bench-76/2026-12-07_563_e5ad048/), .76 loopback OT-Direct, no PSRAM, build beta.563+e5ad048, load = 1 page + 3 iframes (4 UI instances, heavier than normal use of 1 to 2). Facts: no restart, hd_max_loop_gap_ms 448 (loop never hung), hd_min_free_heap 484, hd_min_max_block 980; REST snapshots failed 04:58:22, 05:03:32, 05:08:42; telnet capture reconnected only 04:58:51, 05:03:42, 05:08:41, 05:13:41; the banner at each reconnect shows WiFi outages 1..4, each down 2 s, reason 6 NOT_AUTHED once then 16 GROUP_KEY_UPDATE_TIMEOUT x3, not self-caused; first loss of contact 04:54:46 came 4 min before the first drop; recovery about 1 min after the load stopped. Not separated: heap starvation vs lwIP/AsyncTCP pcb or tx-buffer exhaustion vs the load itself as cause of the missed AP group-key rekey (the idle baseline before the load was 3 min, shorter than the 5-min rekey rhythm). Related: TASK-2026 (Done, same class on .61), TASK-2916 (WiFi supervisor), TASK-3285 (the patch, AC3 open with the agreed text), TASK-3276 (low-heap refusal counters).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Idle baseline on .76 without load for at least 12 min (more than two 5-min rekey periods): WiFi outages and drop reasons read from the telnet banner at start and end, per-minute heap from the telnet prefix; says whether the reason-16 drops are load-caused
- [ ] #2 Control run on beta.561 with the same 4-UI load and the same 30 min, n=1 each: restart count, outages and reasons, per-minute heap, minutes unreachable; spread named (n=1, only a large difference counts)
- [ ] #3 Limiter named from counters or a profile taken during the run (heap vs pcb/tx buffers vs rekey handling), with what was ruled out: bench artefact, telnet flags, WiFi signal
- [ ] #4 A fix or a decision, per the finding, with a red/green proof on the same reproduction; or a recorded decision that this load is out of scope for no-PSRAM units
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 05:4x (otgw-dev). CORRECTION of the first wording (coordinator 06:30, from the bench-tester's re-read): the title/description said 'unreachable for about 19 of 24 min'; that is too firm. Three of the REST failures (04:58:22, 05:03:32, 05:08:42) fall within seconds of the 2 s outages themselves; only the ping loss 05:08-05:13 is not explained by the drops. Wording to use: 'ping loss 05:08-05:13, REST failures partly within 2 s outages'. AC1 DONE (idle baseline, bench-tester, .76 beta.563+e5ad048, n=1, 05:19:32-05:36:27 = 17 min, ledger 05:41): 17 REST reads 200, ping 204 OK / 0 lost, bootcount 1456, wifi_outages stayed 4 (no new drop), RSSI -67/-68, idle free heap 30-36 kB, max block 15-20 kB, rekey points 05:18/23/28/33 clean. Fact: no reason-16 drop at idle. From the load run banners: drops 04:58:47 (reason 6), 05:03:38, 05:08:38, 05:13:38 (reason 16, 2 s down, AP channel 1): a 5-min rhythm from 5 min after load start to 2.5 min after load stop, then 23 min nothing. Inference (NOT established, n=1, one AP): the rekey is lost only under heap starvation from the UI load. Next: AC2, the beta.561 control run with the same 4-UI load, n=1, on the coordinator's word via the bench-tester.

2026-12-07 13:2x (otgw-dev), ORDER OF WORK DECIDED (coordinator 13:19, following my recommendation): AC3 before AC2. AC2 (561 control run, about 60-75 min bench-tester time, two flash cycles, .76 blocked) stays OPEN, no waiver, and is run only if the counters of ONE extra run on the current build (AC3: heap vs pcb/tx buffers vs rekey handling, with bench artefact / telnet flags / WiFi signal ruled out) show something that changed since 561. Reason: the 561 run alone answers 'new or old', not 'why', n=1 each, so only a large difference would count; the counters during the run name the limiter and may make the 561 run unnecessary. Not checked yet: that the beta.561 binary still exists for the bench-tester. If the outcome is 'this load is out of scope for no-PSRAM units', AC4 becomes a recorded decision that is Robert's: it goes on the morning list via the coordinator. Scheduling: through the coordinator when .76 is free (bench-tester is busy ticking 3107).
<!-- SECTION:NOTES:END -->
