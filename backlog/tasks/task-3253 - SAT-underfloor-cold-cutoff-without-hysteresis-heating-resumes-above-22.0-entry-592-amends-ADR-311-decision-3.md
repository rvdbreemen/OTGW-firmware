---
id: TASK-3253
title: >-
  SAT underfloor cold cutoff without hysteresis: heating resumes above 22.0
  (entry 592, amends ADR-311 decision 3)
status: To Do
assignee: []
created_date: '2026-12-04T13:22:00Z'
updated_date: '2026-12-06T23:16:49Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1244000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D answered B on Q-COLD21b (register entry 592, Discord 1578384539061854299). For underfloor heating the cold cutoff gets no 0.5 C hysteresis: after a cutoff, heating resumes as soon as the requested water temperature is above 22.0, as SAT 5.1.0 does (heating_control.py:90, const.py:41 at 9c2fad9). Radiators keep the 0.5 C (entry 199 stands for radiators, resume above 28.7). Entry 98 ('at or below') stays: exactly 22.0 idles, 22.1 heats. Entry 560: underfloor cold setpoint 22.

Release: 2.0.0. Robert, interactive 14:1x 2026-12-04, relayed by the coordinator 14:20: '2.0.0, met flap-simulatie als poort (Recommended)'. The flap simulation (AC 5) is a gate: it must be run and reported before the change ships.

Code (origin/dev ef6447f28): the single constant SAT_COLD_HYSTERESIS_C 0.5f (SATcontrol.ino:143) is read at :486 (satColdThreshold), :8767 (latch) and :8897 (narration). Change: a per-heating-system hysteresis helper next to satGetColdSetpoint() (:455-459): 0.0 for underfloor, 0.5 for radiators; all three call sites use it. satColdCutoffLatched() (SATchEnable.h:71-74) stays unchanged (band 0 = bare 'at or below').

User sees: before, an underfloor house cut off at 22.0 heats again only above 22.5 ('Heating on: requested 22.6 is above the cold setpoint 22.0 + 0.5 hysteresis'). After, it heats again at 22.1; no '+ 0.0 hysteresis' text for underfloor. Radiator houses: no change.

Risk: flapping near 22.0, which option A was meant to avoid. With band 0 the rule is the bare 'at or below' that TASK-1547 replaced; the cold cutoff acts at once, without the 180 s minimum burn (tests/test_sat_cold_cut_min_burn.py:179), so CH can toggle every control tick while the request hovers around 22.0. Gate (AC 5): otgw-poc-dev runs tests/sim_sat_cold_hysteresis_day.cpp with a new cold-setpoint argument at 22.0, band 0 vs 0.5, several outside temperatures and seeds, counting starts, CH on-edges and room error. Decision line written before the run: more than 2 extra starts per day (median) with band 0 goes to Sergeant D before shipping. The sim uses a radiator-house model (cold 28.2 hard-coded at :19 today), so it is a weak witness for underfloor: it shows the rule's sensitivity, not a real floor. After release: count 'Heating off/on' narration pairs per hour and off-to-on gaps in underfloor tester captures.

Implementer: otgw-dev. ADR: ADR-322 (Proposed, amends ADR-311 decision 3, otgw-architect). Draft: OTGW-field-data/_comms/adr311_cold21b_followup_2026-12-04.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test: underfloor, cut state, request 22.1 gives CH on; red on origin/dev before the change (stays cut, band 0.5), green after
- [ ] #2 Host test: radiators, cut state, request 28.6 stays cut and 28.8 heats; green before and after
- [ ] #3 Source test: the hysteresis helper returns 0.0 for underfloor and 0.5 for radiators; no direct SAT_COLD_HYSTERESIS_C read left at the threshold, latch and narration call sites
- [ ] #4 tests/test_sat_cold_cut_min_burn.py mutant (lines 239-240) updated to the new latch line; shown red on the mutant and green on the fix
- [ ] #5 Gate: flap simulation (sim_sat_cold_hysteresis_day.cpp with cold 22.0, band 0 vs 0.5) run by otgw-poc-dev; starts/day, CH on-edges and room error recorded in this task, plus the count of PWM paused/resumes pairs (flag writes) next to the underfloor flap count (TASK-3255: 2 flag writes per heating-off, worst case 120 per hour when unbanded); more than 2 extra starts/day median goes to Sergeant D before shipping; noted as radiator-house model
- [ ] #6 Amending ADR-322 on ADR-311 decision 3 written (Proposed), README note on ADR-311, adr relate both ways; acceptance only after the sim result and Robert's yes
- [ ] #7 python evaluate.py --quick no new FAIL; esp32-combo build; bench run by otgw-bench-tester in underfloor mode shows the cut at 22.0 and the resume at 22.1 in the narration
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Flap sim first run (otgw-poc-dev, 2026-12-04 14:2x, uncommitted: C:/Users/rvdbr/AppData/Local/Temp/coldsim/sim_sat_cold_hysteresis_day_coldarg.cpp, tests/sim_sat_cold_hysteresis_day.cpp plus a cold=<C> argument, real SATchEnable.h): cold 22.0, band 0 (satColdCutoff) vs 0.5 (satColdCutoffLatched), 9 seeds, one day. Median extra starts/day (band0 minus band0.5), range: 8+-3: 0; 11+-3: 0; 14+-3: 2.0 (1..5); 16+-3: 1.0 (0..3); 18+-3: 0 (0..1); 20+-3: 0; 22+-3: 0 (0..1); 16+-6: 2.0 (1..2); 20+-6: 0. Median extra CH on-edges/day: 14+-3: 11; 16+-3: 3; 16+-6: 3; 18+-3: 2; others 0-1. Heat and mean room within 1 %, below_min identical. Highest median 2.0 = on the decision line (more than 2 goes to Sergeant D), not over it. Caveats: radiator-house model (C 1.5e7, UA 150, 28.2-based curve, PI Kp2 Ki2, own boiler on/off), not the firmware PID, not an underfloor house; hover appears at 14-18 C outside here. AC 5 not ticked: the sim file is not committed yet (test dir to be named) and the coordinator decides on the at-the-line result.

otgw-architect second read of 0c866f7c3 (2026-12-04 16:5x): no blocking finding. Re-run from git objects: underfloor 5 OK, source 5 OK; the same new tests on the parent: red (helper missing, 2 source FAILs); min_burn 12 OK, 'MUTANT cutoff-waits RED: first cut at 240 instead of 90'. Nit: the red on old code is structural (no helper), not the behaviour 22.1 stays cut. Ship view: beta yes. Stable only after (1) an underfloor flap count on tester captures: Heating off/on narration pairs per hour and off-to-on gaps, compared with the same testers before the change (pairs a few minutes apart = flapping), because the sim gate passed at exactly 2.0 on a radiator-house model (worst case 12.5 extra CH edges/day); (2) AC7: esp32-combo build and bench, not done per the commit message.

otgw-architect 2026-12-04 19:3x: the TASK-3255 field count (pause ended by the end-of-cycle UNDERHEAT_PWM verdict) is defined in the TASK-3255 notes; run it on the same real-boiler captures as this task's underfloor flap count, which also counts the PWM paused/resumes pairs (flash writes of the PWM flag, 2 per heating-off).

2026-12-07 00:15 otgw-architect: Robert, interactive 2026-12-06 23:57 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03 from its log; no DM id), verbatim: 'A: accepteren na schone simulatie (Aanbevolen)'. Coordinator's reading: the flap simulation runs first; ADR-322 acceptance stays his explicit yes after a clean run at 22.0 C. Nothing accepted yet.
<!-- SECTION:NOTES:END -->
