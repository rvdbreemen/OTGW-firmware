---
id: TASK-3500
title: >-
  TASK-3429 follow-up: the bench did not show the TLS refusal on .63
  (tls_refused 0, internal arm no_reserve_block): why the reserve cannot be met
  and how to provoke the refusal
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-17T07:07:54Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1406000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3429 AC5 (bench on .63, build 2.0.0-beta.641+71541dd, evidence OTGW-field-data/bench-63/b641_71541dd/psramhold/). Plan only. Facts from the bench: the PSRAM arm worked (leave=8192, largest PSRAM block 262132 down to 3380 and back after release, uploads failed during the hold and recovered about 3 min after release, no restart), but remote_telemetry tls_refused stayed 0, and the caps=internal arm answered no_reserve_block: the largest internal block was 16372 B, 12 B under REST_HOLD_INT_RESERVE (16384 B, restAPI.ino:2398; the check is restAPI.ino:2437). So the TASK-3001 AC3 refusal path has not been shown on a unit.
Question 1: why does the internal arm need a reserve larger than the free largest block on .63? The reserve is the block that stays free so one REST request fits while held (comment at restAPI.ino:2398). On .63 the free internal heap is about 25 KB with a largest block of 16372 (health: heap 25028, maxblock 16372), so a fixed 16384 can never be met there. Options to weigh in the task: a reserve that is relative to the largest block, or lower, with the floor of 4096 (REST_BUSY_MIN_MAXBLOCK, restAPI.ino:287) that REST needs to answer at all.
Question 2: how can the TLS refusal be provoked? Reading of the code, not measured: remoteTelemetryTlsCalloc (RemoteTelemetryDevice.h:105-117) takes every block from PSRAM first (:109, ADR-313), and only when PSRAM returns null does it ask rtel::tlsInternalOk (RemoteTelemetryPolicy.h:87-89, BIG 4096 and FLOOR 8192 at :85-86). A block of 4096 B or more is refused only when internal free minus the block is under 8192 B. With about 25 KB internal free, a block up to about 16.8 KB still passes, so a PSRAM hold alone makes the allocator fall back to internal RAM and the connection can still succeed or fail for other reasons; the refusal needs the internal pool held as well (internal free below block plus 8192). Check this against the real TLS block sizes (esp-tls record buffers, parsed chain) with a counter or a debug line before choosing the bench recipe, and cite what was measured.
Deliverable: a short plan with the chosen reserve rule, the bench recipe (hold PSRAM and internal together, leave values, expected tls_refused rise) and what would change the decision. No src change in this task until the plan is agreed.
<!-- SECTION:DESCRIPTION:END -->
