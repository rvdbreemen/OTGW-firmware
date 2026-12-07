---
id: TASK-3298
title: >-
  SAT a raised heating-failure flag is cleared during a tolerance-band pause,
  entry 510 says it stays until the next 15 min result
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-07T04:13:26Z'
updated_date: '2026-12-07T05:18:30Z'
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
- [x] #1 Host test on the real satDiagEventsStep (compiled from SATcontrol.ino, not a re-implementation): a flag raised before a band pause stays set while bandOff is true and atMax drops; red on origin/dev 7b6dac528, green on the fix
- [x] #2 Outside a band pause the existing clear on !atMax or !roomValid is unchanged (test), and no new flag is raised inside a pause (test); the 15 min window behaviour of entries 501/506/509 is unchanged (existing tests pass unchanged)
- [x] #3 No behaviour change other than the flag: no change to CS, CH, MM, PWM or the band (diff touches only the satDiagEventsStep order/condition and its comment); the comment cites entry 510 and file:line
- [ ] #4 python evaluate.py --quick no new FAIL, prerelease bump, esp32-combo build; bench not required (diagnostic flag only) unless the bench-tester asks
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 06:0x (otgw-dev), RED/GREEN on the real satDiagEventsStep (tests/test_sat_diag_events.py cuts it from SATcontrol.ino between the satDiagEvents markers). Old code (3bcd8af23 SATcontrol.ino): 'Ran 18 tests, FAILED (failures=1)': test_a_flagged_failure_survives_the_pid_dropping_below_the_maximum_inside_a_band_pause_3298, AssertionError '0' != '1' (case hf_holddrop: flag raised at tick 30, band pause ticks 35-44 with atMax false, mid=0 = the flag was cleared inside the pause); evidence OTGW-field-data/_comms/3298_red.txt. Fix: the clear branch '!in.atMax || !in.roomValid' now clears only when !in.bandOff (SATcontrol.ino:8305), the window reset stays; comment cites entry 510 and ti.diagEvent :8965 (entry-358 exclusion). Green: 'Ran 18 tests ... OK', hf_holddrop mid=1 and, after the pause with the request still below the maximum, the ordinary clear with reason below_max (active=0); the control test hf_dropnb (no pause, cleared at once) is green on old and new code = no behaviour change outside a pause; evidence 3298_green.txt. Other tests that touch the flag, all OK: test_ha_climate_sat_follow 29, test_ha_sat_sim_availability 6, test_sat_ch_enable_band_required 4, test_sat_cold_cut_min_burn 12, test_sat_curve_selftune 139 (1 skipped), test_sat_health_discovery 6, test_sat_ot_loss 24, test_sat_restart_quiet 21. evaluate --quick: Failed 0 (Passed 104; the earlier 3285 run showed 105, I did not chase the one-check difference, it is not a FAIL). Not verified: no bench (host test only); how often the clear happens in real pauses (architect: not measured). No register conflict: entry 510 is the rule, no entry asks for the clear.

2026-12-07 06:2x (otgw-dev): AC1-AC3 ticked with the evidence above (notes of 06:0x): red = tests/test_sat_diag_events.py on the old SATcontrol.ino (3bcd8af23, the satDiagEventsStep text is the same as at 7b6dac528 named in AC1: the function was not touched between them) 'Ran 18 FAILED (failures=1)' case hf_holddrop mid=0; green = same file on the fix 'Ran 18 OK', hf_holddrop mid=1. AC2: hf_dropnb (no pause, cleared at once, reason below_max) and the after-pause clear are green on old AND new code; no new flag inside a pause = existing test_a_band_pause_cooling_is_not_a_heating_failure_q428a (hf_band) green; windows of entries 501/506/509 = the existing tests in the file, unchanged and green. AC3: diff of the fix = one condition (&& !in.bandOff) plus a comment citing entry 510 and ti.diagEvent, nothing about CS/CH/MM/PWM/band. AC4 stays open until the combined build and bench (coordinator 06:04: bench required, one image with the lowheap lane, bump at the free number). Combined lane: lane/task-lowheap-count in wt-lowheap, 14 commits on origin/dev fa7e4d5fe.
<!-- SECTION:NOTES:END -->
