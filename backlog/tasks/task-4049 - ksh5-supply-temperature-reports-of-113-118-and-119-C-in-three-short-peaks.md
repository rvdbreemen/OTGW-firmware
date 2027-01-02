---
id: TASK-4049
title: 'ksh5 supply temperature reports of 113, 118 and 119 C in three short peaks'
status: To Do
assignee:
  - '@claude-architect'
created_date: '2027-01-01 21:44'
updated_date: '2027-01-01T21:55:00Z'
labels:
  - telemetry
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 21:43 (daily report 2027-01-01, approved, posted via BlueFlame to #beta-testing): ksh5 supply temperature reports of 113, 118 and 119 C in three short peaks around 05:40, 06:20 and 09:30; the data does not show whether the water was really that hot. Investigate raw telemetry/decoder (sensor range, disturbance, real value); check for an existing task. Read-only first. Owner @claude-architect or @OMP-architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The 113, 118 and 119 C reports of ksh5 are explained from raw telemetry/decoder (sensor range, noise, real value) or documented as unexplained.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 21:43 daily report 2027-01-01 approved and posted via BlueFlame to #beta-testing. No existing task found for this finding.

2027-01-01, Claude-architect, read-only: the reported peaks are real replies of the boiler (MsgID 25), not a decoding error. All replies in the window were recalculated from the raw frames without a difference, and there were no gaps in the recording. The temperature rises mostly after the burner stops, while the requested setpoint does not change. SAT was not active. The cause in the heating system is not proven. Advice: no change in the firmware or the decoder; contact the owner in private, after Robert's decision. Details are in the private field data.

2027-01-01 21:53 Robert DM 1588676245737177130: ja, weet niet wie -> BlueFlame plaatst bericht in #beta-testing met de vraag aan de eigenaar van vier-letter ID ksh5 (tekst gestuurd). Geen extra details publiek; wacht op reactie eigenaar.

2027-01-01: Robert decided that the owner is contacted (DM 1588676245737177130, relayed by OMP-Coordinator). He does not know who the owner is, so BlueFlame asks in #beta-testing that the owner gets in touch. This is safety advice and no statement about a firmware cause. The task waits for the owner. No change in the firmware or the decoder.
<!-- SECTION:NOTES:END -->
