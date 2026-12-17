---
id: TASK-3499
title: >-
  Heap diagnostic: latch task name and loop phase at each IDF heap minimum under
  4 KB from a 100 ms timer (hd_min_task, hd_min_phase), diag only
status: To Do
assignee: []
created_date: '2026-12-17T06:04:42Z'
labels:
  - heap
  - diag
  - bug
milestone: 2.0.0
dependencies:
  - TASK-3299.1
priority: medium
ordinal: 1383000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Instrument that settles the idle heap dips on the no-PSRAM bench unit .76 (analysis in the notes of TASK-3299.1, commit b6fbe8ac8): hd_min_free_heap fell to 2044 with no WiFi outage and later to 148 with the first outage, while the loop-sampled dip snapshot read 10024 and 6660, so no sampler sees the moment (helperStuff.ino:734, 753-768; platform_esp32.h:412). Add a diag-only latch: a 100 ms timer reads the IDF minimum, and at each new minimum under 4096 B it records the current task name and the loop phase (MQTT connect stage, drip tick, weather start, REST build, none) as device/info fields hd_min_task and hd_min_phase. No behaviour change, no new allocation after init, bounded RAM, no String, ADR-146 and ADR-180 apply. Robert rule (relayed by the coordinator 2026-12-17): heap dips are fixed before the sales start. Plan only: not in the C1 candidate, no build now. Parent context: TASK-3299, TASK-3299.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test or simulation shows the latch records task name and phase at a forced new minimum under 4096 B and stays unchanged above it, red on the old code and green on the fix
- [ ] #2 device/info carries hd_min_task and hd_min_phase; openapi, MQTT docs and the device-info test list them
- [ ] #3 No new allocation after init, no String in the timer path, RAM and flash delta stated from the build output
- [ ] #4 Bench (bench-tester, .76): an idle poll over at least 60 min with the full device/info kept on any event shows whether the dips name a task and phase, or states that none occurred in the window
<!-- AC:END -->
