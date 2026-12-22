---
id: TASK-3428
title: >-
  Local recording: a manual start is refused on a 2 MB PSRAM board once other
  users hold PSRAM (the 1.5 MiB ring is allocated once, at the first start)
status: To Do
assignee: []
created_date: '2026-12-12T01:27:14Z'
updated_date: '2026-12-22T12:03:13Z'
labels:
  - remote-telemetry
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1362000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding from the TASK-3423 AC6 bench preparation (otgw-bench-tester, 2026-12-12, bench .63, 2 MB PSRAM): a POST to /api/v2/diag/recording/start is refused, reason 'allocation failed', with psram_free 1,380,504 B against a ring of 1,572,864 B (192,360 B short). Code (read by otgw-poc-dev at origin/dev 9c195cb48, nothing run on a unit): the ring is one PSRAM block, constant REMOTE_TELEMETRY_RING_PSRAM = 1536 KiB at RemoteTelemetryDevice.h line 1271, allocated once and never freed by platformPsramAllocOnce in remoteTelemetryLocalStart (line 1410, allocation line 1421, refusal DIAG_REFUSED_ALLOC at line 1424, text at localRecording.h lines 33 and 42). There is no setting for the ring size and no heap fallback: without PSRAM the start is refused outright (line 1415, TASK-3350). The upload does not use this ring; it has its own send queue, sized in remoteTelemetryInitCore from the largest free PSRAM block minus a 160 KB spare (lines 1300 to 1318, constant at line 279). A start at boot has the best chance: recordingBootResume (localRecording.ino line 35, called at OTGW-firmware.ino line 592) allocates the ring when DiagRecordingOn is set. A later manual start fails once TLS, BLE and other buffers have taken PSRAM; what holds the roughly 716 KB on .63 is not measured. TASK-3031 (Done) fixed the order for the first start (ring before the queue); this task is the case after that. Related: TASK-3217 (To Do) drops the separate send queue and makes the ring the upload buffer; the question changes shape if it lands, so decide together. Two options named, no work started: A) reserve the ring early whenever DiagRecordingOn is set or the unit has PSRAM for it, before the other users; B) size the ring to what is free at the start, with a floor below which the start is still refused. Decision and priority are Robert's.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduction on a 2 MB PSRAM board (.63 class): the refused start is reproduced on a running unit with psram_free, the largest free block and the refusal reason quoted, and the same start right after a reboot is quoted next to it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
