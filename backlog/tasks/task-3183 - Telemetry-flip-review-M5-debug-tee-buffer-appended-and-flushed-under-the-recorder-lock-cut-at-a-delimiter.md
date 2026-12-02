---
id: TASK-3183
title: >-
  Telemetry flip review M5: debug tee buffer appended and flushed under the
  recorder lock, cut at a delimiter
status: To Do
assignee: []
created_date: '2026-12-02T07:57:00Z'
labels:
  - remote-telemetry
  - flip-review
milestone: 2.0.0
dependencies: []
ordinal: 1211000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review 2026-12-02 M5. Fixed in 01afa6536. Evidence: tests/test_remote_telemetry_tee.py (2 OK, mutant red).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real TeeLine + scrub: SSID/IP split over the 256-byte border never reaches the record in parts; red on the old flush-at-last-byte
<!-- AC:END -->
