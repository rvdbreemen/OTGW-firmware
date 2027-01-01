---
id: TASK-3979
title: >-
  SAT: frost guard edge sends the asked CS after an option A pause (follow-up
  TASK-3945)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-30T19:09:00Z'
updated_date: '2027-01-01T09:00:00Z'
labels:
  - sat
milestone: none
dependencies: []
priority: low
field_updated_at:
  status: '2026-12-31T00:49:57.108Z'
  assignee: '2026-12-31T00:49:57.108Z'
  content: '2026-12-31T00:53:41.958Z'
workflow_history:
  - at: '2026-12-31T00:49:57Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up on TASK-3945 (Claude-dev, after the OMP-reviewer APPROVE on f30a40938, 2026-12-30). satFrostSatEdge() (SATcontrol.ino:3405) sends CS=10 when the frost guard ends in a band pause on a gateway where the setpoint did not arrive earlier; the next control tick restores it. Small risk: if the thermostat stops MsgID 1 exactly then, the boiler can stay at 10 degrees. After 2.0.2, no blocker.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 When the frost guard goes off during an option A pause, the edge sends CH=0 and then the calculated setpoint. When it goes on, and in a cold cutoff, the values stay as they are now. With a test that is red on f30a40938.
- [ ] #2 Tests for clearing the mark on a safety trip and for the rule 'SATCSND ... seen=1' every 60 s.
- [ ] #3 Comment by satAskedCS() that fFinalSetpoint > 0 means 'not returned'.
- [ ] #4 firmware-sat-spec.md says that cs= in SATTICK is SAT's own value.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 19:09 OMP-Coordinator: follow-up for the minor from the OMP-reviewer's TASK-3945 review: satFrostSatEdge uses fFinalSetpoint instead of satAskedCS() in bNoHeatAsked (SATcontrol.ino:3405-3411), plus the small doc/test nits: SATTICK cs= explanation in firmware-sat-spec; test gaps: safety-trip mark clearing, negative OT-Direct/PS=1/simulation, band pause + PWM OFF, 60 s seen=1; comment at satAskedCS. Not blocking for 2.0.2.

2026-12-31 01:49 picked up by Claude-dev-2 on the word of OMP-Coordinator (2026-12-31 01:46), lane/claude-3979. No SAT decision is open: ADR-433 (entry 708) already says what a pause sends on a marked gateway.

2026-12-31 01:53 AC1 changed on the word of OMP-Coordinator (2026-12-31 01:51), proposed by Claude-dev. The old text said that the edge uses satAskedCS(). That function gives the last CS= that went out: the 30 of the guard itself when it goes off, also in a cold cutoff, where the 10 must stay (ADR-433), and the calculated setpoint with CH=1 when the guard goes on, where 30 belongs (ADR-381). The calculated setpoint goes out only when the guard goes off and the control tick would now make an option A pause; CH=0 goes first. In all other cases the edge sends fFinalSetpoint, as now.

2027-01-01 08:58 NOT in the 2.0.5 stack: 13 test files not run, 14 cases missing, lane far behind.

2027-01-01 09:00 milestone removed from 2.0.5 (not in stack; tests/cases missing; stays for later).
<!-- SECTION:NOTES:END -->
