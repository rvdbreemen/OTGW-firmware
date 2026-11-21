---
id: TASK-3001
title: >-
  Remote telemetry TLS allocator: refuse a large internal-RAM fallback below a
  floor instead of spilling
status: To Do
assignee: []
created_date: '2026-11-21T12:27:00Z'
updated_date: '2026-11-21T12:32:00Z'
labels:
  - remote-telemetry
dependencies: []
priority: medium
ordinal: 1125000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2937 (bench f1f9bf5, 2026-11-21): remoteTelemetryTlsCalloc (RemoteTelemetryDevice.h) tries PSRAM and then falls back to internal RAM for every block. With PSRAM full, TLS buffers spilled into internal RAM and the internal minimum free fell to 2664 B (below ADR-030 CRITICAL 3072). The allocator also serves the WiFi supplicant's crypto, so a refusal must be limited (e.g. blocks >= 4 KB, internal free after the allocation below 8192 B) so WPA keeps working; the upload then fails and retries later.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A block of 4 KB or more is refused when the internal free heap after it would drop below the floor; smaller blocks keep the fallback
- [ ] #2 A host test drives the real allocator with PSRAM exhausted and shows the refusal, red on the code before
- [ ] #3 Bench on .63: with PSRAM forced short the upload fails and retries, WiFi stays connected, internal min_free stays above 3072
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21 coordinator: precondition for remote telemetry (TASK-2937) in any PUBLIC beta.
<!-- SECTION:NOTES:END -->
