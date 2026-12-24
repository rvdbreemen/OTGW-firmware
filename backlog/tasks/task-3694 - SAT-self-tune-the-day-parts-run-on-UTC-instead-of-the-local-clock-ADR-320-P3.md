---
id: TASK-3694
title: >-
  SAT self-tune: the day-parts run on UTC instead of the local clock (ADR-320
  P3)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-22T02:39:33Z'
updated_date: '2026-12-24T01:23:44Z'
field_updated_at:
  content: '2026-12-24T01:23:44.898Z'
  status: '2026-12-24T01:23:44.898Z'
labels:
  - bug
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3675000
workflow_history:
  - at: '2026-12-23T20:50:49Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-24T01:23:44Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-320 P3 takes the day-part of a tuner hour from the local clock at the hour's midpoint. The code reads UTC: satTuneLocalHourOfStart() uses localtime_r() (SATcontrol.ino:8031, :8034), the clock is set with configTime(0, 0) (networkStuff.ino:1413) and no time zone is set anywhere in src. In the Netherlands every day-part starts 1 hour late in winter and 2 hours late in summer. Field proof (remote telemetry of four units, 8 to 17 December 2026): 64 logged window lines rebuild only with UTC, none only with Central European Time (3 fit both, 157 fit neither because hours are missing). Evidence: OTGW-field-data/remote-telemetry/_ac2-3575-2026-12-22 (verify_clock.py, tune logs). The other two localtime_r() calls, traced: satSimOutdoorTemp() (:6857) has the same defect, in SAT simulation only (the coldest hour of the simulated day shifts); satTuneNowEpoch() (:7725) only checks the year and returns Unix time, so it has no defect. Task context: all three run on the loop task, below satControlLoopRun() (:8711, called from satControlLoop() in loop()), so AceTime, which is not thread safe (RemoteTelemetryDevice.h:927), can be used there as helperStuff.ino:1084 does. Release: scope question to Robert through the coordinator, no milestone yet.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 satTuneLocalHourOfStart() returns the hour in the configured time zone (settings.ntp.sTimezone), shown by a host test with a winter and a summer instant for Europe/Amsterdam that fails on the old code
- [x] #2 The host test covers the hour of a daylight saving change, and an unset clock still gives no day-part
- [x] #3 satSimOutdoorTemp() uses the same local hour
- [x] #4 The conversion runs on the loop task only, shown by the call graph and git grep
- [x] #5 What happens to a stored window whose day-parts were written in UTC is decided and written in the notes
- [ ] #6 Field: the logged day-part medians of a unit on a public beta with the fix rebuild with local time
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC4 (2026-12-23): the conversion runs on the loop task only. Call graph (scripts/graph.py affected) and git grep agree: loop() (OTGW-firmware.ino:1425) > satControlLoop() > satControlLoopRun() (its only caller) > satCurveTuneService() > satTuneRollHour() > satTuneLocalHourOfStart(), and satControlLoopRun() > satUpdateSimulation() > satSimOutdoorTemp(). Both go through the new satLocalClock(); it has no other caller.

AC5 decision (2026-12-23): a stored window with UTC day-parts is kept. The window holds at most 12 one-hour blocks, so the old day-parts are gone after at most 12 counted hours. Until then an hour near a boundary can sit in the neighbouring part, which is what every hour does today. Dropping the file would cost the same 12 hours of tuning for every user.

Evidence for AC1, AC2 and AC3 (2026-12-23, commit fa4bd9dc7, beta.777): tests/test_sat_local_hour_3694.py, 11 of 11 green; with SATcontrol.ino of beta.774 it gives 8 failures and 1 skip. AC1: winter 05:30 UTC gives 6, summer 04:30 UTC gives 6 (old code 5 and 4). AC2: both clock changes, and no clock or a clock before 2020 gives no day part. AC3: the simulated temperature is coldest at 05:00 local (old code 3.0 instead of 2.0 in winter). AceTime is a small model in these tests; the real library is checked on the bench. Around the change 195 tests in 5 files, 0 failed, 1 skipped. Static RAM 241835 B, limit 241843 B. AC6 stays open: it needs a public beta and a unit that reports the day parts.

Milestone 2.0.0, decided by Robert on 2026-12-22, 09:38, on question 14 (TASK-3694, milestone 2.0.0): "A. Ja, in 2.0.0 (Recommended)". Source: OTGW-field-data/_comms/robert_dm_answers_2026-12-22.md. This replaces the words "no milestone yet" in the description.

2026-12-24, otgw-sat: the code is on dev since 01:27 (7ee64ced9, contains fa4bd9dc7, beta.777) and posted as an alpha in #alpha-testing, message 1585454266359877799. Bench by the bench-tester: the SAT simulation follows the local time zone in beta.777 and followed UTC in beta.774, on both bench units. Endurance test on the OTGW Classic with S3 module, 00:24 to 01:25: 122 of 122 requests, no restart, crash log empty. An earlier hour missed 1 of 121, cause not proven, and does not count as a pass. Not tested on the bench: the day parts of the self-tune itself. AC6 needs a public beta with this fix and logged day-part medians that were read back; until then the task stays In Review.
<!-- SECTION:NOTES:END -->
