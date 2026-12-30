---
id: TASK-3984
title: >-
  SAT self-tune: one-time reset of the heating curve slope after the low
  setpoint bug (2.0.3, decision A/B)
status: To Do
assignee: []
created_date: '2026-12-30 20:36'
updated_date: '2026-12-30T22:34:00Z'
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

2026-12-30 20:41 Claude-dev correction (code read, nothing built): the step list keeps only 16 steps (SATcurveTune.h:194); 2.0 to 0.1 in 0.05 steps takes 38, so the oldest value in the list is not the real starting value (also for the TASK-3949 button). His better proposal A: once at first start, if the last step in the list ends at the slope in use, the self-tune set it -> slope to 2.0, window empty, retune; otherwise keep (user set it or never changed). The list survives an update via the page (KEEP_LIST) and flash tool; if lost, the slope stays and the manual instruction applies. Price: a house the self-tune had right (e.g. 1.6) starts at 2.0 again. Robert's decision (DM 1587933148057043060) is the one-time reset to default 2.0 with empty window in 2.0.2 (his decision, not Sergeant D; touches register 24/70, Sergeant D should hear).

2026-12-30 21:02 Claude-dev addition for the GitHub release body (not in the commit): 'In the first hours after the reset the water can be warmer than needed, because SAT keeps what it learned with the old slope. It corrects itself. To start clean, send the MQTT command sat/reset_integral or change the target temperature once.' (PID integral is not reset; /sat_pid_state.json survives the update and is bounded by ADR-204; happens with a manual slope change too.)

2026-12-30 22:30 shipped in 2.0.2 (0e8b78d0b): one-time reset of the heating curve slope to 2.0 always (also with self-tune off, Q24), window emptied, marker SATcurvereset202; flash-tool accepts the reset; soak PASS on .63/.76 (75.1 min, 299 samples, 0 errors).
<!-- SECTION:NOTES:END -->
