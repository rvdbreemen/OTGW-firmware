---
id: TASK-3871
title: >-
  SAT: remove the 45 C fallback after 2 hours of estimated room temperature, a
  branch that cannot be reached
status: To Do
assignee: []
created_date: '2026-12-25T21:17:35Z'
updated_date: '2026-12-25T23:05:07Z'
field_updated_at:
  content: '2026-12-25T23:05:07.110Z'
labels:
  - sat
  - heap
milestone: 2.0.0
dependencies:
  - TASK-3869
references:
  - TASK-3867
priority: high
ordinal: 3827000
workflow_history:
  - at: '2026-12-25T21:17:40Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The control loop of SAT has a branch that should send a fixed control setpoint of 45 C after 2 hours without a real room temperature (SATcontrol.ino:9346-9365 at 3e6b7e4b6). It cannot be reached. The branch needs a valid room temperature and a last valid room temperature of 2 hours old. In the same pass, a valid room temperature first sets that time to now (SATcontrol.ino:8482-8486). This follows from reading the code, by two readers; it was not run.

Robert, interactive in the coordinator session, 2026-12-25, about 22:10: "Ja, voor RC3" (remove the branch, before RC3).

What goes: the branch, and what only the branch uses. By a search on a8f540d41 these are SAT_THERMAL_SAFE_FLOW, SAT_THERMAL_MAX_EST_MS, satThermalSafeSetpoint() and _sat_thermalSafeActive with its readers. The estimate of the room temperature itself stays.

What does not change: how SAT controls the boiler. For the record: the fallback after 2 hours never worked, and after this task it is not in the code either. What SAT does without a room temperature is decided elsewhere and is not part of this task.

Order: after TASK-3869. For otgw-heap.

Points for the implementer (from a search, not run):
- Tests that name the branch or its helpers and need a look: test_sat_ceiling_paths, test_sat_cs_ceiling_1536, test_sat_max_tset, test_sat_overshoot_sustain, test_sat_pid_cadence, test_sat_previous_cs_clamp, test_sat_verdict_heating_off_3311, test_sat_curve_selftune (it counts at least 4 calls) and the tests that set _sat_thermalSafeActive.
- ADR-203, ADR-250, ADR-253, ADR-343, ADR-350 and ADR-381 mention the fallback. They are Accepted, so otgw-architect decides whether they need a note.
- docs/sat/firmware-sat-spec.md is being brought up to date in TASK-3867. Its text on this branch changes in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The branch at SATcontrol.ino:9346-9365 and everything that only this branch uses are gone; a search for the four names in src/ gives no hit
- [ ] #2 A test on the real code shows before the removal that the branch is not reached: with a valid room temperature its age is 0 in the same pass, and without one the branch is skipped, except for a room temperature of exactly -10.0 or 50.0 C
- [ ] #3 The commands that SAT sends are the same before and after, except for a room temperature of exactly -10.0 or 50.0 C: the existing SAT tests are green, and each test that changes is named in the notes with the reason
- [ ] #4 docs/sat/firmware-sat-spec.md no longer describes the fallback as part of the code, and its line references near the removed lines are right
- [ ] #5 otgw-architect has checked the ADRs that mention the fallback; the result is in the notes
- [ ] #6 Image size and static RAM are measured against the build before it, and evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25, judgement of otgw-architect for criterion 5 (message of 23:06). ADR-203 needs a note: its decision 1 names four paths that send commands, after this task there are three. ADR-250 needs a note: the exception for the fallback goes. ADR-253 and ADR-343 point to ADR-250 for it and need no note of their own. ADR-350 and ADR-381 need no note: they only say that their decision does not touch this path. No new ADR: the behaviour does not change. otgw-architect writes the two notes; they land together with the code of this task, not earlier. The architect did not check that the branch cannot be reached; that rests on the two readers and on criterion 2. Criterion 5 is ticked only when the notes are there.

2026-12-26 otgw-docs, criteria 2 and 3 changed. Robert, interactive in the coordinator session, 2026-12-25, about 23:49: "Ja, tak weg (Aanbevolen)", for adding "except for a room temperature of exactly -10.0 or 50.0 C".

This corrects the title and the description, which say that the branch cannot be reached. At exactly these two values it can. The control loop accepts a room temperature from -10.0 up to and including 50.0 C (satRoomTempValid(), SATcontrol.ino:2872-2875). The code that keeps the time of the last valid room temperature leaves out the two limits themselves (SATcontrol.ino:8482). With a reading that stays exactly on a limit for 2 hours the branch would therefore send 45 C. Read in the code on origin/dev 3da46a86e, not run. After the removal SAT then does what it does at any other room temperature.

The judgement of the ADRs above rests on "the behaviour does not change". otgw-architect is told about this exception.

2026-12-26, otgw-architect on this exception (message of 00:04): the judgement does not change. The decisions of ADR-203 and ADR-250 stay as they are and no new ADR is needed. One sentence in the note for ADR-203 was not exact about -10.0 and 50.0 C; the better text went to otgw-heap. The note for ADR-250 stays as it was.
<!-- SECTION:NOTES:END -->
