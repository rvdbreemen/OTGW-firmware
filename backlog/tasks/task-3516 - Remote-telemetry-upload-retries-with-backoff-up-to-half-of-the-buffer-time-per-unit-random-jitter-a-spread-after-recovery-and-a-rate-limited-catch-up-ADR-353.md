---
id: TASK-3516
title: >-
  Remote telemetry upload: retries with backoff up to half of the buffer time,
  per-unit random jitter, a spread after recovery and a rate-limited catch-up
  (ADR-353)
status: To Do
assignee: []
created_date: '2026-12-17T21:00:40Z'
updated_date: '2026-12-17T21:01:32Z'
labels:
  - telemetry
  - enhancement
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1439000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request of 2026-12-17 (relayed by the coordinator, his words not seen by the author): robust upload, retries keep going with exponential backoff, jitter random per unit, units must not all upload at once after a server recovery, the cap may exceed 15 minutes up to 50 percent of the buffer in time, and a catching-up unit may send several records close together but rate-limits itself and leaves room for other units. Design and evidence: ADR-353 (Proposed, amends ADR-317 and ADR-299; Robert accepts after a second reader, implementation starts only then). Facts from the code at origin/dev 8b976ac65 and the daily report of 17 Dec are in the ADR. Findings to fix with it: (1) the backoff step resets to 0 at a login success (RemoteTelemetryDevice.h:1692), so a server whose login works but whose batch route fails never lets the wait grow; (2) the header comment of RemoteTelemetryPolicy.h:8-11 (5 min base, cap 24 h, 0 to 20 percent) is stale against the constants at :21-28; (3) the paused cap is still 60 minutes at dev while ADR-317 Part A says 15 (the 15 is on a lane commit 5d34836cf); (4) records close every 3 to 13 s in the field (median of the t0 gaps), not every 60 s, so the steady upload rate is 5 to 18 requests a minute per unit and the 30 a minute drain gap is only 1.6 to 6 times that; (5) the collection point limits per client IP: batches:create 30 per 60 s, auth 5 per 60 s (pb_migrations/1763100000_otgw_recorder.js:78-86), nothing across units.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 AC1 red/green host test of the schedule, pure functions in RemoteTelemetryPolicy.h compiled by a test like tests/test_remote_telemetry_policy.py: the cap rule capMs = clamp(ringBytes/2/bytesPerMs, 15 min, 240 min) for the measured per-unit classes (3.1 to 13.8 KB a minute, 20 byte entry header, ring 1536 KB, expected half-buffer 55 to 245 min), red on the current fixed 15 min cap, green on the change; the ladder reaches the cap (9 steps); the blocked, stopped and refresh cap stays 15 min (ADR-317 Part A); a skipped attempt for low heap stays 30 s with no step.
- [ ] #2 AC2 reset rule: the step goes back to 0 only when a record was accepted (200 or a known duplicate), not at a login success; host test with a server model whose login answers 200 and whose batch route fails: red on the current code (wait stays at 30 to 60 s), green on the change (wait climbs to the cap).
- [ ] #3 AC3 jitter: every wait comes from a per-unit generator seeded at boot from the factory MAC mixed with a hardware random value, never the telemetry id, not stored, not sent; host test: 100 simulated units get 100 different schedules, the same unit gets different schedules at two boots, equal jitter keeps every wait at 50 to 100 percent of its base.
- [ ] #4 AC4 spread after recovery: simulation of N=100 units with the same outage end (and the same-second failure of the field, 11 and 12 Dec) printing the maximum number of concurrent login starts in a 10 s window and the request rate per minute, before (current code) and after, in the task notes; the start offset of ADR-353 rule 6 is kept only if it is needed to stay under the ceiling, else dropped.
- [ ] #5 AC5 catch-up: token bucket host test with burst B and sustained rate R as parameters (proposal B=5, R=24 a minute, random per-unit factor 1.0 to 1.5 on the gap): the burst never exceeds B records, never exceeds R a minute on average, stops at the first failure and returns to the backoff ladder, stops when the heap gate refuses or a REST request waits; simulation N=100 units catching up after a long outage shows the server-side request rate under the ceiling C (open parameter for Robert, proposal 2.4 times the steady-state rate, about 40 a second at N=100) and the catch-up time per capture rate (backlog divided by R minus capture rate).
- [ ] #6 AC6 no change to what is lost: the ring rules (oldest evicted first, nothing thrown away while the ring has room), the refusal rule (three tries then lost and counted, TASK-3363) and the cursor handling are unchanged; the existing remote telemetry host tests stay green with the commands and counts in the notes.
- [ ] #7 AC7 unit-side cost counted from the code, not guessed: milliseconds per record (from the existing telnet line seq/HTTP/in N ms at RemoteTelemetryDevice.h:1277 on the bench), bytes per record on the wire (about 1.0 to 1.3 KB), one TLS connection reused for a burst against one per record today, heap at the TLS connect unchanged and still behind the heap gate, REST and loop not starved by a burst (yield between records).
- [ ] #8 AC8 what the collection point does with bursts is named as verified or not verified in the notes: per-IP limits read (30, 5, 120 per 60 s); not verified: Retry-After on a 429, fixed or sliding window, the request rate the NAS and the tunnel carry; the 502 and 400 of 11 Dec belong to the dashboard pull route, not to unit uploads; Robert decides the fleet ceiling C and the rate R.
- [ ] #9 AC9 bench and field: the bench-tester runs an outage on .63 (server unreachable for a set time, then back) through the coordinator and records retry waits, recovery and drain; field proof by remote telemetry after the beta (failure-to-recovery times and the spread of first uploads after a shared failure), as a field row, not a bench wait.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related, not duplicates: TASK-3217 (one ring, ADR-315), TASK-3363 (a queued record freed without a lost counter), TASK-3368 (a 400 from the login inside the upload), TASK-3324 (TLS session tickets), TASK-3325 (unit unreachable after hours, two network gaps). ADR-300 and ADR-330 apply to the burst: no REST starvation, no heap starvation.

Order of work: (1) Robert accepts ADR-353 (after an Opus second reader; the open parameters R, B, the fleet ceiling C, the cap ceiling and floor are his); (2) otgw-dev writes the failing host tests of AC1 to AC5 first, then the change; (3) bench on .63 only through the coordinator and the bench-tester. A 429 from the per-IP limit counts as an unreachable service (RemoteTelemetryPolicy.h:46-51) and climbs the ladder; two units behind one IP share the 30 a minute.

Not verified by the author: the original wording of Robert's request; why the records close every 3 to 13 s (the 60 s timer at RemoteTelemetryDevice.h:227 is one of several close triggers, :470 and :549 not read); whether the ESP32-S3 hardware RNG is only pseudo-random without the radio (ESP-IDF documentation, not opened); Retry-After on a PocketBase 429; the NAS capacity.
<!-- SECTION:NOTES:END -->
