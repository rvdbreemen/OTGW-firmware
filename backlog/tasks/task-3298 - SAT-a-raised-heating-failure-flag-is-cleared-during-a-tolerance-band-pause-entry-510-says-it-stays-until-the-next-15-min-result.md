---
id: TASK-3298
title: >-
  SAT a raised heating-failure flag is cleared during a tolerance-band pause,
  entry 510 says it stays until the next 15 min result
status: To Do
assignee: []
created_date: '2026-12-07T04:13:26Z'
labels:
  - sat
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1272000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Second read of TASK-3181 claim 6 (otgw-architect 2026-12-07, two readers + judge, report OTGW-field-data/_comms/sat_claims_second_read_2026-12-07.md). Register entry 510 (with 501, 506, 509): an already raised heating-failure flag is kept through a tolerance-band pause until the next 15 minute window result; no new flag is raised in a pause. Code at origin/dev 7b6dac528: satDiagEventsStep clears state.sat.bHeatingFailure when !in.atMax || !in.roomValid (SATcontrol.ino:8299-8306) BEFORE the in.bandOff return (:8310), while the comment at :8307-8309 claims the 510 behaviour. In a pause the PID keeps running and atMax is recomputed every tick (:8335), satDiagEventsStep runs every tick (:8911), so a raised flag can be cleared in a pause; the early clear also lifts the entry-358 self-tune exclusion (:8961). Not found by TASK-3112 or TASK-3144 (they implemented 501/506). Code bug against a settled entry per ADR-292; no Sergeant D question needed (coordinator 2026-12-07 05:24).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real satDiagEventsStep (compiled from SATcontrol.ino, not a re-implementation): a flag raised before a band pause stays set while bandOff is true and atMax drops; red on origin/dev 7b6dac528, green on the fix
- [ ] #2 Outside a band pause the existing clear on !atMax or !roomValid is unchanged (test), and no new flag is raised inside a pause (test); the 15 min window behaviour of entries 501/506/509 is unchanged (existing tests pass unchanged)
- [ ] #3 No behaviour change other than the flag: no change to CS, CH, MM, PWM or the band (diff touches only the satDiagEventsStep order/condition and its comment); the comment cites entry 510 and file:line
- [ ] #4 python evaluate.py --quick no new FAIL, prerelease bump, esp32-combo build; bench not required (diagnostic flag only) unless the bench-tester asks
<!-- AC:END -->
