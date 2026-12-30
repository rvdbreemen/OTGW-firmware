---
id: TASK-3984
title: >-
  SAT self-tune: one-time reset of the heating curve slope after the low
  setpoint bug (2.0.3, decision A/B)
status: To Do
assignee: []
created_date: '2026-12-30 20:36'
updated_date: '2026-12-30T20:41:00Z'
labels:
  - sat
milestone: 2.0.3
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3948 (Claude-dev, 2026-12-30, read on 6f3481092, nothing run). TASK-3948 only stops counting the wrong hours (SATcontrol.ino:7845, limit SATcurveTune.h:94); it does not write the slope. A stored slope stays after the update (SATtypes.h:603); a unit stuck at 0.1 stays at 0.1; the 12-hour window with the wrong night hours carries over (SATcurveTune.h:54, satTuneParse()). 2.0.3 proposal: one time, at the first start of the new version, and only if the step list shows the self-tune changed the slope itself, go back to the value before those steps (2.0 for those who never set one; if not found, 2.0), clear the window, add a step to the list; a slope set by the user stays. Options for Robert/Sergeant D: (A) this proposal (advice) or (B) everyone with the self-tune on back to 2.0. Note: register numbers 24 and 70 say stored values stay without a one-time reset; an automatic reset deviates from that and is SAT behaviour, so a question to Sergeant D.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After the decision (A or B): on the first start of the new version the slope is reset once as decided, the window is cleared and the reset is in the step list; a user-set slope is kept under A.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 20:41 Robert decided (DM 1587933148057043060; his decision, not Sergeant D): 2.0.2 gets a one-time reset of the curve to the default 2.0 with the window emptied. Claude-dev makes a new production commit on top of release/2.x 6f3481092 (old commit is not rewritten); new build 2.0.2+, new 75-min soak, gh-pages v2.0.2 regenerated for the new SHA/app/fs after soak, release notes mention the reset.
<!-- SECTION:NOTES:END -->
