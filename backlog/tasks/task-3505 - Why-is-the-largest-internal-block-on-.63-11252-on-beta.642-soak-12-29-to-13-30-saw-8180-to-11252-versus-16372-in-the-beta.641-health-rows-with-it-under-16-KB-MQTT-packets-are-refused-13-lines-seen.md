---
id: TASK-3505
title: >-
  Why is the largest internal block on .63 11252 on beta.642 (soak 12:29 to
  13:30 saw 8180 to 11252) versus 16372 in the beta.641 health rows; with it
  under 16 KB MQTT packets are refused (13 lines seen)
status: To Do
assignee: []
created_date: '2026-12-17T13:29:17Z'
updated_date: '2026-12-22T12:06:18Z'
labels:
  - bench
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1410000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Facts only, no cause and no fix proposed. MEASURED beta.641+71541dd on .63 (OTGW-field-data/bench-63/b641_71541dd/psramhold/run.jsonl, 94 health rows): largest internal block 16372 in every row, free heap 24876 to 25036, min_free 15896. MEASURED beta.642 on .63 (bench-tester, 14:20 to 14:25, TASK-3500 step 0 capture bench-63/b642_074f947/task3500_step0/telnet63_raw.log, relayed by the coordinator, raw capture not opened by the architect): largest internal block 11252 before and after the PSRAM hold, min_free 15348 to 14724; the soak 12:29 to 13:30 on the same build saw 8180 to 11252. MEASURED: 13 telnet lines 'MQTT packet not queued (connected, maxblk=11252)' between 14:20:54 and 14:21:30 and none outside that window. CODE: PrintMQTTError prints that line when MQTT is connected and the client refused a packet (MQTTstuff.ino:1841); the comment at MQTTstuff.ino:1836-1838 says the library refuses a packet when the largest free block is under EMC_MIN_FREE_MEMORY (16 KB), the constant's definition was not opened. Not known: what holds the largest internal block down, whether it differs by build or by boot state, why the 13 lines fall only in that window. Found while reading TASK-3500 step 0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A real-unit measurement on .63 states the largest internal block and the free internal heap at idle on beta.641 and beta.642 (same unit, same settings, 3 reads each, 60 minutes at most), with the reads and their times in the notes
- [ ] #2 Notes say, from that measurement or from a heap_caps dump of internal RAM, which allocations sit in the internal heap on .63 beta.642 and which ones differ from beta.641; CODE and MEASURED labelled, no fix proposed
- [ ] #3 Notes state whether the MQTT client refuses packets while the largest block is under its limit on .63 beta.642, with the limit constant opened and cited as file:line
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Read-only investigation first: bench-tester reads health and a heap_caps breakdown on .63 on both builds; architect reads the result against the code and writes the facts in the notes; any fix becomes its own task after Robert or the coordinator decides.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17 14:3x otgw-architect, FACT from otgw-dev, relayed by the coordinator (otgw-dev ran git diff 71541dd41 0811b1800 -- src/; I did not): the non-banner changes are only in SATcontrol.ino (41 lines: one file-scope static float _sat_carryUnfloored, 4 B in .bss, one function satPreFlameCarryFloor(), three pre-flame branches call it) plus the version.h banner; no new allocation, no change in setup() or boot order, in MQTT, ring or telemetry code; build tables show IRAM text +0 and a few hundred bytes of flash. So the source diff alone does not explain 16372 (b641 rows) to under 16384 in all 62 soak rows (b642). Labelled: relayed fact, not checked by me.

OPEN, not checked (listed as open on purpose): (1) what state the b641 rows were measured in: fresh boot or not, minutes after boot, telemetry on or off, whether the SAT simulation ran; (2) the b642 soak 12:29 to 13:30 ran with the SAT simulation and the floor path per tick, the b641 psramhold run did not (as far as the notes show); (3) no differential measurement exists: same unit, same state, both builds, largest internal block at fixed minutes after boot. Proposed measurement for later (the bench-tester decides time and unit state, not now): that differential, same unit and settings, both builds, largest internal block and free heap at fixed minutes after boot (for example 2, 10, 30, 60), 3 repeats each; the TASK-3499 latch phase byte only names a phase if a new minimum falls. No cause, no fix in this task.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
