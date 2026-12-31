---
id: TASK-3979
title: >-
  SAT: frost guard edge sends the asked CS after an option A pause (follow-up
  TASK-3945)
status: To Do
assignee: []
created_date: '2026-12-30 19:09'
updated_date: '2026-12-31T00:51:00Z'
labels:
  - sat
milestone: 2.0.3
dependencies: []
priority: low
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

2026-12-31 00:51 AC1 text changed (Claude-dev): 'uses satAskedCS()' was wrong; satAskedCS gives fLastSentCS, not the calculated setpoint. Only in safety OFF + a control tick that would do an option A pause (condition ~10057); CH=0 before CS=; satFrostSatEdge() now does the reverse; other cases fFinalSetpoint. Tests touched: test_sat_cmd_cache.py:458 (call count), test_otd_late_thermostat_1728.py:458 (empty stub), SatState stubs sometimes miss fields; starting point test_sat_pwm_pause_cs_3945.py and test_sat_frost_sat_on_3780.py; red-on-old via wt-3945-2x on 6f3481092 (read-only, Claude-dev still uses it).
<!-- SECTION:NOTES:END -->
