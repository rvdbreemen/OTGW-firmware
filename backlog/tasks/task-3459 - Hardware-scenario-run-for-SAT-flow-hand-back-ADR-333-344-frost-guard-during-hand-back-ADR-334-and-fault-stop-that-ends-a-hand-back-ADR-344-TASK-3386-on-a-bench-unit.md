---
id: TASK-3459
title: >-
  Hardware scenario run for SAT flow hand-back (ADR-333/344), frost guard during
  hand-back (ADR-334) and fault stop that ends a hand-back (ADR-344, TASK-3386)
  on a bench unit
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T11:44:30Z'
updated_date: '2026-12-22T17:52:50Z'
labels:
  - sat
  - bench
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1378000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of the 2.0.0 beta that carries TASK-3036 (flow temperature hand-back, ADR-333), TASK-3312 (outside temperature hand-back from PWM pauses PWM, ADR-338), TASK-3336 (frost guard during a hand-back, ADR-334) and TASK-3386 (a boiler fault during a hand-back ends it, ADR-344). Robert waived the hardware scenario runs for that beta (DM 1582723689647046702, quoted verbatim by the bench-tester in the build ledger). The behaviours are proven only by host tests so far, not on hardware. This task runs them on a bench unit with real data. References: TASK-3036, TASK-3312, TASK-3336, TASK-3386 and the waiver above. ADR-347 PWM pause is not in beta.635, check it here once built. No code in this task: a bug found becomes its own task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Scenario plan written and agreed with Robert for each run before it starts (one run per behaviour: invalid or stale flow temperature, fault bit set during a hand-back, outside temperature source missing during PWM)
- [ ] #2 Run on a bench unit with real data and a capture per run (telnet log and MQTT or REST read-back), unit and build githash named in the notes
- [ ] #3 Flow hand-back (ADR-333) seen: SAT hands control back when ID25 is Data-Invalid or older than 60 s and resumes in the mode it had; or a bug is filed
- [ ] #4 Frost guard during a hand-back (ADR-334) seen: it acts when no thermostat is on the bus; or a bug is filed
- [ ] #5 Fault stop that ends a hand-back (ADR-344, TASK-3386) seen: a fault during a hand-back ends it, the fault stop takes over (CS=10, CH=0) and the hand-back returns when the bit clears; or a bug is filed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16 otgw-dev: ADR-347 PWM pause is not in beta.635, check it here once built. The fault stop at SATcontrol.ino:8818-8831 (39dd86b78) sends CS=10 and CH=0 only; it does not call satPwmPauseOnHeaterOff() and sends no configured maximum modulation. Only ADR-344 is built (TASK-3386).
<!-- SECTION:NOTES:END -->
