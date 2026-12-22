---
id: TASK-3239
title: 'SAT self-tune ADR-319 unit 4: bench and multi-day field check'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T22:35:38Z'
updated_date: '2026-12-22T18:05:55Z'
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
- [ ] #3 Field: a capture of at least 5 days with at least one sized step and the next 12 counted hours analysed; double steps (a second step in the same direction within 24 counted hours) counted and reported Read by the testers from remote telemetry and capture of their units, no bench run: TASK-3482 field row F4 (Robert, interactive 21:55).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 2026-12-16, interactive 21:55: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry. Dus stop daarmee in AC's. Verder kort de ACs in naar 60min, en kijk wat er al gedaan is." AC3 (5 day capture) is read from remote telemetry and testers captures, never a bench run: TASK-3482 row F4. The description sentence on the 5 day capture says the same.

2026-12-22, for TASK-3483 AC15: the 7-day advice was removed in 2.0.0 (TASK-3483, ADR-352). Read the description and AC3 without the comparison next to the 7-day advice. The field capture is judged on the self-tune itself: the sized step, the next 12 counted hours and the double steps.
<!-- SECTION:NOTES:END -->
