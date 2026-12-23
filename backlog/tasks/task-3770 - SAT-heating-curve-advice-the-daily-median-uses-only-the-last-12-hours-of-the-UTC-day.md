---
id: TASK-3770
title: >-
  SAT heating curve advice: the daily median uses only the last 12 hours of the
  UTC day
status: To Do
assignee: []
created_date: '2026-12-23T16:10:57Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies:
  - TASK-3754
priority: low
ordinal: 3729000
workflow_history:
  - at: '2026-12-23T16:14:58Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The daily heating curve advice stores one sample of the room error per control tick (satHCRAddSample(), called at SATcontrol.ino:9153, SATcycles.ino:1635). The tick is 30 s by default (SATtypes.h:565) and the ring holds 1440 samples, so it holds 12 hours. At the change of the UTC day the median of the ring is stored as the value of that day (SATcycles.ino:1660-1664). With the default interval that median covers 12:00 to 24:00 UTC only; the night and the morning are left out. The spec asks for the samples of the whole day (docs/sat/firmware-sat-spec.md:1411), and the comment at SATcycles.ino:1633 says about every 15 minutes. With another interval the window changes with it: 10 s gives 4 hours, 300 s gives the whole day. The result is only the advice sat/heating_curve_recommendation; it does not steer the boiler. Not a blocker for RC2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real satHCRAddSample() shows that the samples of the first half of a UTC day do not count at the default interval; it fails on the old code and passes on the fix
- [ ] #2 The daily median covers the whole UTC day at control intervals of 10, 30 and 300 seconds, within the memory that TASK-3754 leaves
- [ ] #3 Saving and restoring the samples over a restart fits the new sample rate (today at most 96 samples are saved, SATcycles.ino:1551)
- [ ] #4 Spec, code comments and CHANGELOG say what the code does; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, relayed by the coordinator, by dialog before 16:57 on 2026-12-23: "Ja, taak in 2.0.0 (Recommended)". Fix after TASK-3754, which changes the storage of the same ring. A first idea, to be checked: take a sample once a minute instead of every tick, so 1440 samples are one day.
<!-- SECTION:NOTES:END -->
