---
id: TASK-3239
title: 'SAT self-tune ADR-319 unit 4: bench and multi-day field check'
status: To Do
assignee: []
created_date: '2026-12-03T22:35:38Z'
labels:
  - sat
  - self-tune
  - adr-319
  - bench
milestone: 2.0.0
dependencies:
  - TASK-3238
ordinal: 1237000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 4 of 4, milestone 2.0.0. Bench by otgw-bench-tester (only it flashes): the v3 to v4 file migration on a unit with a stored window, restore after a reboot, and a boot without NTP (legacy path). Field: a capture of at least 5 days (self-tune on, one heating house) next to the 7-day advice, showing a sized step and the next 12 counted hours (thermal-lag risk, register entry 168).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Bench: the v3 file is dropped, v4 is written after the next decision and restored after a reboot (bench line in the build ledger)
- [ ] #2 Bench: a boot without NTP logs no_clock_legacy and steps 0.05 only
- [ ] #3 Field: a capture of at least 5 days with at least one sized step and the next 12 counted hours analysed; double steps (a second step in the same direction within 24 counted hours) counted and reported
<!-- AC:END -->
