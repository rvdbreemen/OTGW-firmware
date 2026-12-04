---
id: TASK-3153
title: >-
  SAT: delta document alex-sat-5.1.0-delta.md, what Alexwijn SAT 5.1.0 (9c2fad9)
  does differently from the 7beaaf5 spec and what it has that we do not
status: Done
assignee:
  - '@architect'
created_date: '2026-11-28T12:05:00Z'
updated_date: '2026-12-04T23:37:00Z'
labels:
  - sat
  - docs
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1198000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order of 2026-11-28 12:47 (register entry 536, corrected by entry 537): compare with the latest SAT 5.x. The reference SAT-develop in the store is now tag 5.1.0 (9c2fad9, other-projects 206431dc, firmware origin/dev 002b88b75). Write docs/sat/alex-sat-5.1.0-delta.md: what 5.1.0 does differently from the 7beaaf5 spec (docs/sat/thermo-nova-spec.md), per spec section, PWM and mode switching first, plus what 5.1.0 has that our firmware does not (for example demand_control, fail_safe, watchdog). Input: OTGW-field-data/_comms/sat_5_1_0_vs_7beaaf5_pwm_rules_2026-11-28.md. Rule (ADR-292, entry 537): our implementation and Sergeant D's recorded decisions rank first; every claim cites SAT-develop/custom_components/sat/<file>:<line> at 9c2fad9; facts and readings are marked; 7beaaf5 citations stay valid with their hash. Related: Q-CMP1a (entry 535), which waits for this and for the SAT beta.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 PWM and mode-switching sections of the delta with file:line at 9c2fad9
- [x] #2 The other spec sections of the delta, one by one
- [x] #3 Cross-reference from docs/sat/thermo-nova-spec.md to the delta
- [x] #4 Facts and readings are marked; a second reader opened the cited lines before the delta is used publicly
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 (otgw-architect, coordinator 14:56): section 7 added to docs/sat/alex-sat-5.1.0-delta.md: 5.1.0 vs our firmware, 21 rows (PWM and mode switching 15, cold cutoff 2, missing inputs and frost 4), both sides cited and opened 2026-12-04 (ours at origin/dev 34482bdf3, 5.1.0 at 9c2fad9). Differences: 2 (reference of the switch), 4 (overshoot_protection option), 7 (saturation evidence and target-change rule), 9 (heater off, ADR-323), 11 (reset empties the hourly list), 12 (boiler floor reset, entry 524), 15 (restart, Q-PWMBOOT1a), 16-17 (cold setpoint, hysteresis; TASK-3253), 18-19 (missing inputs), 20 (frost scope), 21 (watchdog not found). Cross-reference added at the top of docs/sat/thermo-nova-spec.md (AC3). Status: draft, not second-read; AC4 open until a second reader opens both citations per row. Not covered: tolerance band, PID, curve, self-tune, solar, summer, presets, areas, new modules.

2026-12-05 AC2 section 4 (PID): rewritten with line citations at 7beaaf5 and 9c2fad9, opened this session. Corrections: the window scales with the sensor step (sensor_step*12000 s, clamped 900-1800), not with the error; the 7beaaf5 cap 5.0 is C/s (no real cap); the integral is now held outside the deadband instead of reset; the derivative now updates inside the deadband. otgw-architect.

2026-12-05 AC4 for section 4 only: a separate read-only agent opened every citation at 7beaaf5 and 9c2fad9; all line numbers held; 1 row incomplete (old restore also restores the integral, pid.py:154) and 5 wordings qualified; corrections applied, added citations re-opened by otgw-architect. Sections 1-3 and 5-7 still need their second read.

2026-12-05 AC4 for sections 1-3: a separate read-only agent opened every citation (9c2fad9, 7beaaf5, ba515c8). All 7beaaf5 claims held. Refuted: section 3 said the heating control sends min setpoint and max modulation on release; it only sets internal values, the coordinator sends (base: min setpoint, max modulation, heater off; OTGW serial and MQTT: CS=0 and clear MM). Incomplete: the loop step list lacked the resume after release. Eight qualified (same-margin row: one constant, different references; saturation needs a known floor; floor learned only in a PWM ON phase; cycle list kept by disable, cleared by reset; timer lines; frost default line; HVAC off; inside fallback tries the thermostat first). Corrections applied; every new citation re-opened by otgw-architect. Still open for AC4: sections 5 and 7.

2026-12-05 AC4 for sections 5 and 7: separate read-only agent. Section 5: services.yaml sentence refuted, corrected (climate.py:70-75). Section 7: rows 9, 12, 15 had drifted since c2be8e028 (TASK-3255): PWM now pauses through a heating-off, floor kept in a pause, flag saved off; re-cited at f365fa4bc and opened by otgw-architect. Row 11 corrected to same in practice (HeatingControl.reset() has no caller, pattern grep). Row 4 gates widened (:1692, :1714, :1746, :1900, :2559). New 7.6. Every section now has a second read except the 1.3 ADR comparison. Entry numbers not checked (submodule not initialised).

2026-12-05 register check by otgw-docs (register 80e9571, read-only): all 17 cited entry numbers exist, none superseded in the cited part. Applied its four wording fixes: section 1.3 item 5 now cites our code (satPwmReset() SATcontrol.ino:1781 via :1801 at f365fa4bc) and says what entry 524 records; clauses added for 46 amended by 115, 89 with 428 (counting only), 437/438 via 527 and 528 (net: hold). ACs left for the coordinator via otgw-docs.

2026-12-05 00:4x otgw-docs: second read of section 1.3 (the ADR comparison, the only part without one): the claims were opened against ADR-305 and ADR-306 as on dev 1c9b3eb8f. Items 2 and 4 (underheat exit waits for an established flame, heater off pauses PWM) go against ADR-305 (flame gate of entry 456 dropped; heater off disables PWM, ADR-305 Decision on heater off). Item 1 (enable needs a burning flame, 300 s look-back) differs: ADR-305 enable list has no flame or look-back clause. Item 3 (saturation needs evidence) differs: ADR-305 saturation is off time 0 for 300 s. Item 6 (restore resumes in the OFF phase) differs: ADR-305 restores the saved flag at once. ADR-306 premise (one 3.0 C margin for switch and verdict) matches ADR-306 and its entries 522, 523 and 525. All six hold. Not opened by me: the 5.1.0 code lines behind items 1-6 (second-read by the architect's agents, sections 1-3).

2026-12-05 register check by otgw-docs (register 80e9571, read-only), the 17 numbers with one-line subjects: 536 compare with the latest 5.x (Robert); 537 correction of 536 (reference already off the pin); 524 Sergeant D: thermo-nova learns the effective ON temperature; 497 overshoot test keeps this tick's request (Q-456e A); 593 PWM stays paused through heating-off (Q-PWMPAUSE1a B); 594 restart starts PWM fresh (Q-PWMBOOT1a A); 98 cold cutoff at or below; 560 underfloor request of exactly 22 idles (Q-COLD21a B); 592 no hysteresis for underfloor (Q-COLD21b B); 38 and 46 no room temperature: curve only, P/I/D 0 (46 amended by 115); 89 PWM-entry ON counts, never cut (counting amended by 428); 437 and 438 live-flow duty, 30 s start-up filter (527 overruled, 528 restored: they hold); 460, 461 and 485 frost guard 6 C / 7 C, fixed, also on the Classic board. 17 of 17 exist, none superseded in the cited part; 4 wordings fixed in 1c9b3eb8f.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 and AC3 were ticked earlier by otgw-architect. AC2: sections 1 to 5 and 7 of docs/sat/alex-sat-5.1.0-delta.md written with file:line at 9c2fad9 and 7beaaf5 (section 6 is the explicit not-verified list). AC4: every section has a second read by a separate agent that opened the cited lines (notes of 2026-12-05: sections 1-3, 4, 5 and 7, 7.5 and 7.6 by otgw-docs), the register entries were checked by otgw-docs (17 of 17 exist, 4 wordings fixed, 1c9b3eb8f) and the ADR comparison of 1.3 was read by otgw-docs against ADR-305 and ADR-306 (all six items hold). Not verified: nothing in the delta is a measurement; the document is a reading of code and records. Evidence: the notes of this task, docs/sat/alex-sat-5.1.0-delta.md at 1c9b3eb8f, section 7.5 and 7.6.
<!-- SECTION:FINAL_SUMMARY:END -->
