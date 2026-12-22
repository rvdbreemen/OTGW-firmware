---
id: TASK-3719
title: >-
  DIYLESS: find why a software restart leaves the board unresponsive (follow-up
  of TASK-3650 AC1)
status: To Do
assignee: []
created_date: '2026-12-22T18:23:34Z'
updated_date: '2026-12-22T19:06:25Z'
labels: []
milestone: 2.0.1
dependencies: []
ordinal: 3686000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3650 AC1, waived there by Robert on 2026-12-22 (interactive 19:20). The cause of GitHub #738 is not known. TASK-3709 (beta.743) only stops the gateway from restarting by itself on this board; a crash, a watchdog reset or the reset button can still leave it unresponsive. Also named here as the open safeboot hand-over gap of TASK-3650 AC4: the step to beta.743 from an older build can still be done over the web. Waits for the reporter log asked on GitHub #738.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause of the stalled software restart on a DIYLESS board found and written down with file:line, separating facts from hypotheses
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.0.1: Robert, typed at 20:05 on 2026-12-22, relayed by the coordinator, verbatim: "3. Ja taak 3719 naar 2.0.1".
<!-- SECTION:NOTES:END -->
