---
id: TASK-3920
title: >-
  OTGW32: OpenTherm messages are sent too late while many files are written to
  the gateway
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2026-12-27T20:24:36Z'
updated_date: '2026-12-31T22:05:57Z'
field_updated_at:
  status: '2026-12-31T21:33:11.483Z'
  content: '2026-12-31T22:05:57.866Z'
labels:
  - ot-direct
  - bug
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 3876000
workflow_history:
  - at: '2026-12-27T20:24:42Z'
    status: To Do
  - at: '2026-12-31T21:33:11Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
While files are written to an OTGW32 one after another, the gap between two OpenTherm messages is now and then longer than the 1.15 s of the OpenTherm specification; normal is about 1 s. In 10 minutes of uploads this happened 83 to 102 times, with a longest gap of 1.6 to 1.9 s, and 2.4 s in an earlier run. It is not new: RC4 (2.0.0-beta.1017) has it too. It was seen on the bench only, without a boiler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The cause of the late messages is shown with a measurement on an OTGW32: what holds up the sending, and for how long
- [ ] #2 After the fix, 10 minutes of uploads one after another on an OTGW32 give no gap over 1.15 s between two OpenTherm messages; the same test on the old code gives them
- [ ] #3 All uploaded files are good, the gateway does not restart, and the free memory at rest is not lower than before the fix
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-27T20:22:57Z: "Taak voor 2.0.1 (Recommended)"; stable does not wait for it. The criteria were written by otgw-docs.

Measurement on an OTGW32 without PSRAM, 2026-12-27, 10 minutes of uploads of 60 kB per run, each after 2 minutes without uploads. Gaps over 1.15 s / uploads / per 100 uploads / longest gap: beta.1017+322dde9 83 / 557 / 14.9 / 1.66 s (one run); beta.1043+4feebba (without TASK-3906) 98 / 502 / 19.5 / 1.62 s and 96 / 485 / 19.8 / 1.69 s; beta.1042+754da91 (with TASK-3906) 96 / 436 / 22.0 / 1.76 s and 102 / 435 / 23.4 / 1.85 s. No gap in the 2 minutes without uploads, in all five runs. All files good, no restart. Evidence: OTGW-field-data/bench-unit2/ram/rc5/ctrl.json and ctrl.out.

What the figures do not show: that TASK-3906 adds to it (both runs with it are higher, but within three times the spread, so a small effect is not ruled out), and that RC5 equals RC4 (RC5 is higher in every run, RC4 has one run). The computer was busy with other tests, so the number of uploads says nothing certain about speed. In a 15 minute soak without uploads one late message was counted. Related: ADR-354 (Proposed), a task of its own for the OpenTherm engine; whether that is the answer is not decided.

2026-12-27, 21:28: RC5 becomes beta.1043+4feebba, without TASK-3906. So the figures of beta.1043 above are those of RC5: 98 and 96 gaps in 10 minutes.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.

2026-12-31 20:52 Robert Q45=A (DM 1588298559621693523, 21:51): measure first - TASK-3920 finds the cause; ADR-354 comes back only if the main loop is the cause and gaps >1.15 s remain. This changes his choice of 20-12 for 2.1.0; this task is probably not in the first 2.1.0 beta. Separate links question ADR-242/376 still open; architect processes.

Correction by otgw-architect to the note of 2026-12-31 20:52 UTC: the work that is probably not in the first 2.1.0 beta is the task of its own for the OpenTherm engine (ADR-354, TASK-3619), not this task. This task comes first. That is what question Q45 said (Discord message 1588278089530482720).

What AC1 has to show for Q45: the longest loop gap and the longest OpenTherm gap in the same run, which shows whether the loop is held up. If it is, also the call that holds it, and whether that call waits for the file system lock or for the flash chip. After that the upload test is repeated with a boiler simulator and a thermostat simulator: longest gap, number of gaps over 1.15 s, relay time.

Claude-dev-2, 2026-12-31: findings from logs that already existed (four builds, beta.1039 to beta.1044, each 10 minutes of uploads and one settings save per 30 s, no boiler). Uploads, loop stalls and OpenTherm messages are on one clock there. The main loop is held up: 87 to 92 % of the stall time lies inside an upload, while uploads fill 48 to 51 % of the time. Late messages per run 106 to 149, longest gap 2.12 to 2.39 s; 65 to 111 of them have a logged loop stall above 200 ms, 33 to 41 have none.

The settings save is one named call that is long enough by itself: writeSettings() on the loop takes 241 ms without an upload (median of 51, 107 to 616 ms) and 794 ms during one (median of 50, 166 to 1334 ms). All 48 stalls of 500 ms or more in the timers step contain such a save. The uploads themselves give 128 to 195 stalls per run in many unrelated steps, median about 250 ms, so there it is not one slow call of the loop. In the runs without saves the late messages are there too (83 to 102 per run).

Not known yet, so AC1 is open: whether an upload holds the loop by its higher task priority, by the lock of the file system, or because every flash erase and write stops both cores. In the last case a task of its own (ADR-354) cannot always be in time. The measurement plan with the decision rule, written before the measurement: OTGW-field-data/_comms/task-3920-measurement-plan-20261231.md, reviewed by OMP-dev and Claude-dev2. Evidence: OTGW-field-data/_evidence/task-3920/. The relay time needs a boiler and a thermostat; the bench has neither, and that question is with Robert (Q51).
<!-- SECTION:NOTES:END -->
