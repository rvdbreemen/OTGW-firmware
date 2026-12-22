---
id: TASK-3366
title: >-
  Field validation: SAT follow-thermostat adopts the thermostat setpoint at
  switch-on (needs a real thermostat, optional debug T-frame hook)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T11:44:53Z'
updated_date: '2026-12-22T17:47:18Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1311000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3340 AC5 (waived by the maintainer, see TASK-3340 Final Summary). The adopt-at-switch-on behaviour (entries 611, 612, 614, 616, 617) is covered by host tests through the real functions, but the setter to helper link and the processOT hook are only source-grepped, and no thermostat T-frame (MsgID 16 Write-Data) has ever reached a bench unit: .63 and .76 have no thermostat and no tool injects such a frame (replay lines are excluded on purpose, TASK-1901). Needed: a tester with a real thermostat (or an optional small debug hook that sends a T-frame through processOT) confirms: follow switched on adopts the thermostat setpoint at once, SAT switched on with follow on adopts, a reboot with both on keeps the stored target, two equal readings are needed for later changes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A tester or bench run with a real thermostat T-frame shows the SAT target equal to the thermostat setpoint within seconds after follow is switched on, with the SATFOLLOW line in telnet
- [ ] #2 A reboot with follow and SAT on keeps the stored target and only records the first reading; a later change needs two equal readings
<!-- AC:END -->
