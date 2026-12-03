---
id: TASK-3237
title: >-
  SAT self-tune ADR-319 unit 2: day-part median, sized step and file v4 in the
  tuner (host test red/green)
status: To Do
assignee: []
created_date: '2026-12-03T22:16:57Z'
updated_date: '2026-12-03T22:51:37Z'
labels:
  - sat
  - self-tune
  - adr-319
milestone: 2.0.0
dependencies:
  - TASK-3236
priority: high
ordinal: 1235000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-319 unit 2 of 4, milestone 2.0.0. Implement ADR-319 Decision 1-8 in SATcurveTune.h and satTuneCloseDay() (SATcontrol.ino:6935-6992 at c4e146d60): winPart[12] uint8 and winShape[12] float per counted hour; day-part from local time at the hour midpoint through the satAdviceToday() path (SATcontrol.ino:7442); E = mean of the per-part medians (at least 2 parts); every part with 2 or more hours agrees; the ADR-228 phase verdict has the same sign (0 = hold); step clamp(0.8*|E|/(mean shape/4), 0.05, 0.20); rounding and range clamp as today; empty window after a step; no-clock legacy path (0.05, reason no_clock_legacy); /sat_tune.json v4 (a v3 file is dropped); ADR-310 advice slots untouched. No heap, no String, no ArduinoJson. Test plan: design note OTGW-field-data/_comms/selftune_daypart_design_2026-12-03.md section 5.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 tests/test_sat_curve_selftune.py cases (a)-(f) of design note 5.1 call the real satTuneCloseDay(); cases (a), (b), (d) and (e) fail on the code before this task and pass after, both runs quoted
- [ ] #2 A full 12-hour window formats to under 1024 B in v4; a v3 file is dropped on restore
- [ ] #3 The ADR-310 advice slot bytes are unchanged across a tuner step (asserted)
- [ ] #4 The per-decision log line shows E, the per-part medians, the step and the reason
- [ ] #5 python evaluate.py --quick shows no new FAIL; prerelease bump; esp32-combo build green
- [ ] #6 Host test on the real tuner block pins the shift (step x shape/4 per stored hour) and the 2-new-hours spacing: red on the ADR-319 emptying code, green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 23:5x re-cut (otgw-architect): implement ADR-320 (6 counted hours, minimum 6 hours over 2 day-parts, shift by step x shape/4 after a step and keep the hours, next decision after 2 new counted hours, cap 0.20, ADR-228 veto kept), unless the TASK-3236 verdict changes the after-step rule; then ADR-320 is updated first. Starts right behind 3236, not held for Sergeant D (Robert 23:38).
<!-- SECTION:NOTES:END -->
