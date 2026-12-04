---
id: TASK-3255
title: >-
  SAT: PWM pauses through a full heating-off and resumes after its off time;
  restart in a pause comes back continuous (entries 593/594, ADR-323)
status: To Do
assignee: []
created_date: '2026-12-04T15:36:00Z'
updated_date: '2026-12-04T15:41:00Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1245000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D answered B on Q-PWMPAUSE1a (register entry 593) and A on Q-PWMBOOT1a (entry 594). Robert put it in 2.0.0 (coordinator 16:31, 2026-12-04, interactive: "A, in 2.0.0"). Design: ADR-323 (Proposed; it stays Proposed until the bench run of this task passes).

What changes: on a full heating-off (cold cutoff, all valves closed, summer simmer) SAT pauses PWM instead of ending it, as SAT 5.1.0 does (heating_control.py:302, pwm.py:132-143). The mode stays PWM; an ON phase becomes OFF with its anchor set to now; an OFF phase keeps its anchor. When heating returns, the normal PWM schedule decides the next ON phase (off time since the anchor, per-hour limit, 180 s minimum ON). A heating-off that starts in continuous stays continuous. The tolerance-band stop and hot water are not touched (they keep PWM today). Switching SAT off still ends PWM.

Restart (entry 594, no change): while paused, the saved PWM flag is written as off, so a gateway restart inside a pause comes back in continuous, as today.

Code places (origin/dev 34482bdf3, opened by otgw-architect; lines move after TASK-3253): the three calls of satPwmDisableOnHeaterOff() at SATcontrol.ino:8638 (summer), :8656 (valves), :8902 (cold) go to one new pause helper; satPwmDisableOnHeaterOff() :1825-1835; satSetControlMode arms _pwm_entryPending :1808 (the helper must not); satPwmSaveStep() :4144-4148; satSavePwmEnabled() :4117-4124 writes only on a change.

What the user sees: before, after a cold cutoff or summer stop the next heating start runs in continuous and goes back to PWM after a few minutes of overshoot (count: 44 of 52 restarts within 10 min). After, the next heating start continues in PWM once its off time is over.

Order: otgw-dev picks this up AFTER TASK-3253 and its test-fix follow-up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real SATcontrol code: PWM ON, then a full heating-off (cold cutoff, valves closed, summer simmer: one case each), then heating back. Red on origin/dev (mode continuous after the stop), green after (mode stays PWM; CH 0, minimum CS, maximum modulation while paused)
- [ ] #2 One pause helper replaces satPwmDisableOnHeaterOff() at the three heater-off call sites (summer, valves, cold); it does not call satSetControlMode() and does not arm _pwm_entryPending; source test checks all three sites
- [ ] #3 Resume through the normal schedule only: the first ON phase after heating returns starts once the off time since the anchor has passed and the per-hour limit allows it; mutant that skips the off wait goes red
- [ ] #4 satPwmSaveStep saves mode==PWM and not paused (entry 594): host test pause gives flag 0, pause ending in PWM gives flag 1, restore after a restart inside a pause gives continuous; mutant without the paused check goes red; flash writes per heating-off counted
- [ ] #5 Unchanged paths stay green: tolerance-band stop and hot water keep PWM as before, a heating-off in continuous stays continuous, switching SAT off still ends PWM; full SAT test sweep with no new failure
- [ ] #6 evaluate.py --quick no new FAIL; prerelease bump; esp32-combo build
- [ ] #7 Bench run by otgw-bench-tester: narration shows PWM paused at a cold cutoff and the next ON phase after the off time; a reboot inside the pause comes back in continuous
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (otgw-architect draft for otgw-dev; check every line number on your HEAD before coding).
Entries relied on: 593 (pause, B), 594 (restart, A: no change), 462 (fresh start after restart and full heating-off; 593 revisits only its heating-off part, 594 keeps its restart part), 592 (underfloor cold cutoff without band: the cold path is one of the three call sites, so a flapping cutoff now pauses and resumes PWM instead of resetting it). ADRs: ADR-323 (this design, amends ADR-305), ADR-305 (start in continuous; exception added here), ADR-307 (b)/(f) answered, ADR-236 (flame condition removed, cold-setpoint gate), ADR-250 (tolerance band keeps PWM, not touched).
1. Red first: host test that drives the real SATcontrol code through PWM ON -> full heating-off (cold, valves, summer, one case each) -> heating back. On origin/dev it shows mode continuous after the stop; the fix keeps mode PWM, CH 0, CS minimum, modulation maximum, and the first ON phase only after the off time since the anchor.
2. Pause helper next to satPwmDisableOnHeaterOff(): ON phase -> OFF with anchor now; OFF keeps anchor; idle stays idle; CS min, modulation max, sustain guards cleared. No satSetControlMode(), no _pwm_entryPending. In continuous: unchanged (nothing to pause).
3. The three call sites call the helper. SAT off path keeps ending PWM.
4. satPwmSaveStep(): save mode==PWM && !paused. Test: pause, run save step, flag 0; pause ends in PWM, flag 1; restore after a restart inside a pause gives continuous. Count flash writes per heating-off (expect 2).
5. Mutants: helper calls satSetControlMode (red: off wait skipped or mode continuous); save step without !paused (red: restart restores PWM).
6. Unchanged paths stay green: tolerance band, hot water, SAT off, heating-off in continuous; full SAT test sweep.
7. evaluate.py --quick, prerelease bump, esp32-combo build, bench request via coordinator.
<!-- SECTION:PLAN:END -->
