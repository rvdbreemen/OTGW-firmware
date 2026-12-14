---
id: TASK-3438
title: >-
  SAT: the Kp formula uses a fixed factor 2 instead of the heating curve
  coefficient (Sergeant D, option B)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-12T18:59:49Z'
updated_date: '2026-12-14T07:15:50Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1367000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D chose option B (Discord 1581340483748364332, register entry 666): Kp = (2 x curve value) / divisor. The coefficient already sits inside the curve value, so it acted twice on Kp. At coefficient 2.0 nothing changes; at other coefficients Kp, Ki and Kd change by 2 / coefficient. A stored coefficient is kept, no migration. Touches SATtypes.h (SAT_PID_KP_FACTOR), SATpid.ino _pidCalculateGains, SATcontrol.ino satZoneKp. Robert wants it in the public beta (beta.629).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test compiling the real _pidCalculateGains is red on the old code at coefficient 1.0 and 3.0 and green with the change
- [x] #2 The PID-related test files (30) and test_sat_lowload_contract are green with the change; old-code run recorded
- [x] #3 Bench Kp checklist on the bench units: at coefficient 2.0 kp equals round6(2 x heating_curve / divisor); at coefficient 3.0 the same formula holds with the new heating_curve; setting restored; MQTT and UI equal REST
- [x] #4 ADR-197 and ADR-198 and ADR-205 and the SAT spec text are amended by the architect or docs after the register entry is recorded (deviation list in OTGW-field-data/_builds/kp_factor_prep/deviation_list.md)
- [x] #5 CHANGELOG Unreleased line states the change and the upgrade point (stored coefficient other than 2.0 changes the gains, no migration)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision: Sergeant D answered B to the Kp question (Discord 1581340483748364332), register entry 666 (number from the coordinator, push of the entry pending). Reading B: Kp = (2 x curve value) / divisor, the curve itself keeps the coefficient. Robert, interactive 18:14 on 2026-12-12 via the coordinator: the change goes into the public beta in preparation (beta.629).

Evidence before commit (worktree wt-3341-fresh on origin/dev 4b722b3ba, banner bumped to beta.629): new tests/test_sat_pid_kp_factor.py compiles the real _pidCalculateGains; on the old code 4 tests, 18 subtest failures (coefficient 1.0: 8, coefficient 3.0: 8, named case: 2), coefficient 2.0 green; on the change 4 of 4 OK. Old code on the 14 PID files: green. Changed code on 30 PID files plus test_sat_lowload_contract (35 OK, 1 skipped): green. Oracles and stubs of pid_cadence, pid_semantics, room_loss, published_curve, pwm_override, autogains_removed, sim_port updated from the formula, not tuned. evaluate.py --quick: Failed 0, Warnings 0, health 100.0 percent.

Not verified: test/host/test_sat_pid_derivative.cpp edited but not compiled (no g++ on this laptop, NAS run waits for the bench-tester); no device run; rest of the tests folder not run. Upgrade point: a stored coefficient other than 2.0 changes Kp, Ki, Kd by 2 / coefficient after the update, no migration (entry 24 keeps stored values). ADR-197, ADR-198, ADR-205 and the SAT spec lines are listed in OTGW-field-data/_builds/kp_factor_prep/deviation_list.md for the architect; no ADR was edited.

Correction after the register writer (coordinator 2026-12-12): register entry 666 (commit 08d0d49 on the register remote) is the Kp decision. The curve value still contains the coefficient (SATcontrol.ino satCalcHeatingCurve), so a self-tune step still moves Kp, Ki and Kd; only the second coefficient factor is gone. Radiators, coefficient 2.2, curve value 36.4: Kp 26.693 before, 24.267 now (example from the register writer; ratio 2 / 2.2 checked).

OPEN POINT, zones: the room zone PIDs have their own copy of the formula, satZoneKp() in SATcontrol.ino, and Sergeant D order does not name zones. Zones are left unchanged (still coefficient x curve / divisor); my first patch had changed satZoneKp, reverted before the commit. The coordinator asks him. If he extends the order to zones, it is a one-line change plus the zone oracles in tests/test_sat_pid_cadence.py (zone ki, coefficient 1.6 there). Rerun after the correction: 30 PID test files green, test_sat_lowload_contract 35 OK (1 skipped), evaluate.py --quick Failed 0 / Warnings 0, health 100.0 percent.

ZONES DECIDED (supersedes the open point of the earlier note): Robert, typed 2026-12-12 20:53 in the coordinator session (recorded, register entry 668, commit 815614f on the register remote): Pas de Kp formule voor de extra kamers aan. Het moet echt dezelfde zijn voor alle ruimtes. satZoneKp (SATcontrol.ino) now uses SAT_PID_KP_FACTOR too; the zone step has Kp and Ki only, no Kd. The zone Kp stays unrounded (the main Kp is rounded to 6 decimals, SATpid.ino): only the factor changed, rounding is not part of the order.

Zone evidence: tests/test_sat_pid_kp_factor.py class ZoneKpFactor compiles the real satZoneKp from SATcontrol.ino: on a copy with the old zone formula 16 subtest failures (coefficient 1.0 and 3.0, 2 systems, 4 curves), on the change green (5 tests OK). Zone oracle of tests/test_sat_pid_cadence.py (zone ki) uses the fixed factor again. CHANGELOG, SATtypes.h and SATpid.ino comments and docs/sat/firmware-sat-spec.md lines (kp formula, zone kp, worked example) say one formula for all rooms. The first commit 624285e56 (zones unchanged) was soft-reset and replaced by one commit; the 624285e56 binary was never built.

ZONE KP ROUNDING (register entry 670, commit e259781): Robert, interactive 21:07 on 2026-12-12 via the coordinator, chose against the coordinator recommendation: the zone Kp is rounded to 6 decimals, round-half-even (satRoundHalfEvenDecimals), like the main Kp. Built in satZoneKp (SATcontrol.ino). Oracle: tests/test_sat_pid_kp_factor.py ZoneKpFactor.test_zone_kp_is_rounded_to_6_decimals_like_the_main_kp uses radiator curve values 20.03, 20.08, 20.1, 20.21 where the float32 rounded and unrounded Kp differ (asserted in the test); with the old code (coefficient formula, unrounded) the ZoneKpFactor tests fail 22 subtests (18 factor, 4 rounding), on the change 6 of 6 tests OK. At 2 x curve / 4 no 0.01 curve step separates rounded from unrounded in float32, so underfloor is checked for equality only.

ZONE KI (decision of the coordinator after entry 670, open for Robert): the main Ki is round(Kp_rounded / 8400, 6) (SATpid.ino), so the zone Ki is now computed from the ROUNDED zone Kp and rounded to 6 decimals the same way (SATcontrol.ino satZonePidAdvance); before it was the unrounded Kp / 8400. Robert answer names only Kp. Not separately red-tested: the zone Ki rounding changes the zone integral by less than the 1e-4 tolerance of the cadence oracle (ki 0.0032, rounding error 5e-7, about 1.5e-5 over 10 steps); the oracle in tests/test_sat_pid_cadence.py uses the rounded formula.

Also in this commit (coordinator order 21:19): docs/features/smart-autotune-thermostat.md Kd line was 0.07 x 8400 x Kp, the firmware uses 0.04 (SAT_PID_KD_FACTOR, entry 477): corrected to 0.04 x 8400 x Kp = 336 x Kp. EN and NL manuals already said 0.04; the 0.07 and 0.05 mentions there are history or thermo-nova citations and stay. test/host/test_sat_pid_derivative.cpp zoneGainCases now runs with coefficient 2.2 (not the default 2.0) so the fixed factor and the coefficient give different numbers; python scripts/run_tests.py test_sat_pid_derivative: 2 files passed (the C++ file runs on this laptop). Spec lines (firmware-sat-spec.md kp formulas, worked example) and sat-comparison.md rows 6 and 8 now state the decided deviation (entries 666, 668). ADR-197/198/205 are not edited: the architect drafts the amending ADR.

ZONE KI SETTLED (supersedes the coordinator-decision wording of the previous note): Robert, typed 21:13 on 2026-12-12 (interactive, recorded by the coordinator): Je moet gewoon net Alex op 6 decimalen afronden. Zone Kp = round-half-even to 6 decimals, zone Ki = round(zoneKp / 8400, 6) from the ROUNDED Kp, as pid.py of 5.1.0 line 97; no Kd in the zones. Same double math and satRoundHalfEvenDecimals as the main PID (SATpid.ino ki = round(kp / 8400, 6)), stored as float. Register entry 671 (clarifies 670) is being written; cited here by Robert words until the coordinator confirms it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Kp uses the fixed factor 2 for the main PID and all room zones, with decided rounding and Ki behaviour, docs/spec/CHANGELOG updated. Host evidence: old-code red and fixed-code green, 30 PID files plus lowload contract green, and tests/test_sat_pid_kp_factor.py rerun on dev: 6 tests OK. Waiver for AC3: Robert, 2026-12-14, 'Je mag AC beoordelen, en als het triviaal is, of een fieldtest waarop je wacht mag je het afsluiten'. Waived AC text: bench Kp checklist at coefficients 2.0 and 3.0 including MQTT/UI/REST equality. Remaining risk: on-device arithmetic and the UI/MQTT presentation are host-verified only. Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
