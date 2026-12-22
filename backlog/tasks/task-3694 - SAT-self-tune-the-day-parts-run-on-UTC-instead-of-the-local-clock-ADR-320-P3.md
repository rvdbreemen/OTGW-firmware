---
id: TASK-3694
title: >-
  SAT self-tune: the day-parts run on UTC instead of the local clock (ADR-320
  P3)
status: To Do
assignee: []
created_date: '2026-12-22T02:39:33Z'
labels:
  - bug
  - sat
dependencies: []
priority: high
ordinal: 3675000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-320 P3 takes the day-part of a tuner hour from the local clock at the hour's midpoint. The code reads UTC: satTuneLocalHourOfStart() uses localtime_r() (SATcontrol.ino:8031, :8034), the clock is set with configTime(0, 0) (networkStuff.ino:1413) and no time zone is set anywhere in src. In the Netherlands every day-part starts 1 hour late in winter and 2 hours late in summer. Field proof (remote telemetry of four units, 8 to 17 December 2026): 64 logged window lines rebuild only with UTC, none only with Central European Time (3 fit both, 157 fit neither because hours are missing). Evidence: OTGW-field-data/remote-telemetry/_ac2-3575-2026-12-22 (verify_clock.py, tune logs). The other two localtime_r() calls, traced: satSimOutdoorTemp() (:6857) has the same defect, in SAT simulation only (the coldest hour of the simulated day shifts); satTuneNowEpoch() (:7725) only checks the year and returns Unix time, so it has no defect. Task context: all three run on the loop task, below satControlLoopRun() (:8711, called from satControlLoop() in loop()), so AceTime, which is not thread safe (RemoteTelemetryDevice.h:927), can be used there as helperStuff.ino:1084 does. Release: scope question to Robert through the coordinator, no milestone yet.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 satTuneLocalHourOfStart() returns the hour in the configured time zone (settings.ntp.sTimezone), shown by a host test with a winter and a summer instant for Europe/Amsterdam that fails on the old code
- [ ] #2 The host test covers the hour of a daylight saving change, and an unset clock still gives no day-part
- [ ] #3 satSimOutdoorTemp() uses the same local hour
- [ ] #4 The conversion runs on the loop task only, shown by the call graph and git grep
- [ ] #5 What happens to a stored window whose day-parts were written in UTC is decided and written in the notes
- [ ] #6 Field: the logged day-part medians of a unit on a public beta with the fix rebuild with local time
<!-- AC:END -->
