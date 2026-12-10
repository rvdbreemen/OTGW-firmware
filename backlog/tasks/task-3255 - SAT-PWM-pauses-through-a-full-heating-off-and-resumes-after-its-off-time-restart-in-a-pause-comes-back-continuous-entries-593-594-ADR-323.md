---
id: TASK-3255
title: >-
  SAT: PWM pauses through a full heating-off and resumes after its off time;
  restart in a pause comes back continuous (entries 593/594, ADR-323)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T15:36:00Z'
updated_date: '2026-12-10T22:13:55Z'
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
- [x] #1 Host test on the real SATcontrol code: PWM ON, then a full heating-off (cold cutoff, valves closed, summer simmer: one case each), then heating back. Red on origin/dev (mode continuous after the stop), green after (mode stays PWM; CH 0, minimum CS, maximum modulation while paused)
- [x] #2 One pause helper replaces satPwmDisableOnHeaterOff() at the three heater-off call sites (summer, valves, cold); it does not call satSetControlMode() and does not arm _pwm_entryPending; source test checks all three sites
- [x] #3 Resume through the normal schedule only: the first ON phase after heating returns starts once the off time since the anchor has passed and the per-hour limit allows it; mutant that skips the off wait goes red
- [x] #4 satPwmSaveStep saves mode==PWM and not paused (entry 594): host test pause gives flag 0, pause ending in PWM gives flag 1, restore after a restart inside a pause gives continuous; mutant without the paused check goes red; flash writes per heating-off counted
- [x] #5 Unchanged paths stay green: tolerance-band stop and hot water keep PWM as before, a heating-off in continuous stays continuous, switching SAT off still ends PWM; full SAT test sweep with no new failure
- [x] #6 evaluate.py --quick no new FAIL; prerelease bump; esp32-combo build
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 18:10 otgw-dev: implemented in SATcontrol.ino: _pwm_paused flag, satPwmPauseOnHeaterOff() (replaces satPwmDisableOnHeaterOff at the 3 sites: summer simmer, valves closed, cold cutoff), satPwmResumeAfterHeaterOff() before satPwmSchedule in the tick, satPwmSchedule returns while paused, satPwmSaveStep saves PWM && !paused. No satSetControlMode, no _pwm_entryPending. debugStuff.h comment fix folded in (coordinator 17:55).

Evidence: tests/test_sat_pwm_pause_3255.py (7 scenario tests on the real compiled loop + 3 mutants + 3 source tests). RED on origin/dev SATcontrol.ino: 4 FAIL + 1 ERROR of 7 (log OTGW-field-data/_comms/red_3255.txt); GREEN on the fix: Ran 10 OK, mutants m1 (pause arms entry-pending) m2 (save ignores pause) m3 (schedule runs while paused) all RED for the right reason. Neighbours: python scripts/run_tests.py sat before = 9 failed, after test updates = files 141 passed 140 failed 0 skipped 1. Existing tests updated for the semantic change (mode 1->2 at cutoff, recovery CS) in test_sat_pwm_override, previous_cs_clamp, exit_resets_3151, fresh_on_time, hp_pwm, start_limit, cold_cut_min_burn, loop_integration r3, restart_quiet stub. evaluate.py --quick: 0 failed (103 passed, 7 info). Bump beta.538 -> beta.539. NOT verified: esp32-combo build, bench (AC6 build part, AC7).

2026-12-04 19:30 otgw-dev: BENCH FINDING (bench-tester on .76, build 1afa098, relayed by the coordinator 19:20; evidence path to be added by the bench-tester in the build ledger): cold cutoff with flame 140 s PASS (pause, mode stays PWM, flag 1 to 0, resume after the off time, reboot inside the pause comes back continuous with flag 0). Valves closed and cold cutoff #2 with flame 200 s: 70 ms after 'PWM paused' the flame-off verdict 'cycle underheat_pwm, 200s on, peak flow 25C' runs satCycleApplyEndOfCycle (SATcycles.ino:1036-1047) and switches to continuous (SATMODE 2 to 1). Architect read: this IS 5.1.0 behaviour (heating_control.py:301-302 suspend, pwm.py:132-143, cycles/tracker.py:121,129, classifier.py:28-57 UNDERHEAT after >=180 s with tail p90 <= -3, pwm.py:298-306 disable); our SATcycles.ino:931-947 and :1036-1047 port it line for line; entry 593 says do as 5.1.0. Skipping the verdict would go beyond 5.1.0 and needs Sergeant D (Q-PWMPAUSE1b), so no guard is added. AC wording, honest: the pause keeps PWM unless the end-of-cycle verdict of the pause's own flame-off is underheat or overshoot (flame >= 180 s and tail 3 C under the request), as in 5.1.0. NOT shown: summer simmer, the off-time wait on the bench, OT-link-lost-after-pause. Host tests did not reach the verdict path (the stub boiler never produced a 3 C underheat tail); a test that documents it goes into TASK-3260. Rebased onto origin/dev cf483c0ca (docs-only commits since 1bcbe5175): git diff 1afa098b8 HEAD -- src is empty (0 lines); the githash of the image changes with the rebase, ledger note needed. evaluate.py --quick on the rebased tree: 0 failed (104 passed of 111).

otgw-architect 2026-12-04 19:3x, field count for the end-of-cycle verdict that ends a pause (ADR-323 Risks; coordinator 19:26). Not run yet: run it on the next real-boiler tester captures (beta with TASK-3255), not on bench or sim data. Script task, small, read-only on capture zips (analyze-capture inputs: hourly telnet.log narration + per-tick SATTICK lines). Per capture: (a) find each pause: narration 'PWM paused (heating off), resumes after its off time'; take its cause from the narration in the same tick ('Heating off: requested ... cold setpoint' = cold, valves path = no CS above 10 with bValvesOpen 0, summer = summer narration); (b) for each pause, the burn before it: flame-on edge to the flame-off that follows the pause, in s; keep only burns >= 180 s; (c) the cycle verdict logged at that flame-off (cycle line 'cycle <class>, <n>s on, peak flow ..'): count UNDERHEAT_PWM vs other; (d) whether 'Control mode: continuous (the last PWM cycle stayed under the setpoint, PWM ended)' follows within 1 s of the pause; (e) cross-check the verdict from the tail: flow minus requested setpoint over the last min(180 s, duration) excluding warm-up min(60 s, 0.25 x duration), p90 <= -3.0 C. Output per tester and pooled: pauses, pauses with burn >= 180 s, of those UNDERHEAT_PWM, of those that ended in continuous, plus the off-to-next-ON gap for the pauses that survived. Decision line, written before the run: if more than 1 in 4 pauses with a burn >= 180 s end in continuous through this verdict (pooled, at least 3 testers and 20 such pauses), the coordinator gives BlueFlame Q-PWMPAUSE1b (should the verdict be skipped while paused, deviating from 5.1.0); below that, no question. Limits: narration text must match the build in the capture; underfloor houses also feed the TASK-3253 flap count (same pause/resume pairs).
2026-12-04 19:25 bench-tester (relayed, written by otgw-dev; AC7 stays UNCHECKED as a whole): AC7 PARTLY shown on .76 beta.540+1afa098 (c2be8e028 has identical src, diff empty). SHOWN: cold cutoff with flame 140 s: pause narration, mode stays PWM, /sat_pwm_state.json pwm 1 to 0, resume narration and flag 1; reboot inside a pause with mode PWM gives 'Restart: saved PWM flag off, continuous', flag 0. FINDING: with flame >= 180 s at the pause (valves closed 18:58:39; cold cutoff #2 19:09:09, both simulated boiler) the flame-off verdict 'cycle underheat_pwm, 200s on, peak flow 25C' runs satCycleApplyEndOfCycle 70 ms after the pause and switches to continuous (SATMODE 2 to 1): the pause is undone as in 5.1.0, no PWM resume afterwards. NOT shown: summer simmer, the off-time wait (duty 1.00, pwm_off 0 s), OT-link-lost-after-pause, flash writes counted only by flag polling. Evidence: OTGW-field-data/bench-76/2026-12-04_task3255_1afa098/ (telnet_run1.log, run_cold1.txt, run_cold2_reboot.txt, run_reboot_in_pause_clean.txt) and OTGW-field-data/_builds/2.0.0-beta.540.md.

2026-12-10 otgw-architect: ADR-323 is Accepted (Robert, interactive at about 07:54 via the BlueFlame session, relayed by the coordinator: "A: Nu accepteren (Recommended)"; release 2.0.0 per his "A, in 2.0.0" of 2026-12-04 16:31). AC7 (the rest of the bench run) and the field count of the ADR-323 Risks section stay open on this task.

Robert, interactive 23:08 (relayed by the coordinator), typed: "Push taak TASK-3255 naar done, zodra het kan.". Waived AC7 text: Bench run by otgw-bench-tester: narration shows PWM paused at a cold cutoff and the next ON phase after the off time; a reboot inside the pause comes back in continuous Risk that stays: see the Final Summary. Follow-up: TASK-3392.

Waiver AC7 (Robert, interactive 23:08): "Push taak TASK-3255 naar done, zodra het kan."
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed by Robert's words, interactive 23:08 on 2026-12-10 (relayed by the coordinator, no DM id), typed: 'Push taak TASK-3255 naar done, zodra het kan.'. AC7 is NOT met; the waiver text is on the Waiver AC7 line in the notes. Evidence per AC, quoted from the notes of this task: AC1: tests/test_sat_pwm_pause_3255.py, 7 scenario tests on the real compiled loop, red on origin/dev SATcontrol.ino (4 FAIL and 1 ERROR of 7, log OTGW-field-data/_comms/red_3255.txt), green on the fix (Ran 10 OK). AC2: the three heater-off sites use satPwmPauseOnHeaterOff(); three source tests. AC3: resume through the normal schedule; mutant m3 (schedule runs while paused) goes red. AC4: satPwmSaveStep saves PWM and not paused; mutant m2 (save ignores the pause) goes red. AC5: python scripts/run_tests.py sat before = 9 failed, after the test updates = files 141 passed 140 failed 0 skipped 1 (as written in the notes, line 'files 141 passed 140 failed 0': read as 140 passed, the notes text is ambiguous and was not re-run by otgw-docs). AC6: evaluate.py --quick 0 failed (103 passed, 7 info), bump beta.538 to beta.539; a build exists: bench on .76 ran beta.540+1afa098 (ledger OTGW-field-data/_builds/2.0.0-beta.540.md). AC7 WAIVED: text: 'Bench run by otgw-bench-tester: narration shows PWM paused at a cold cutoff and the next ON phase after the off time; a reboot inside the pause comes back in continuous'. Shown on .76 beta.540+1afa098: cold cutoff with a 140 s flame pauses PWM, mode stays PWM, flag 1 to 0, resume after the off time; a reboot inside a pause comes back in continuous with flag 0 (evidence OTGW-field-data/bench-76/2026-12-04_task3255_1afa098/). Risk that stays: NOT shown on the bench: summer simmer, the off-time wait (that run had duty 1.00 and pwm_off 0 s), the OT-link-lost-after-pause case, flash writes counted per heating-off; and the finding that with a flame of 180 s or more at the pause the end-of-cycle underheat verdict (SATcycles.ino:1036-1047) ends the pause 70 ms later and switches to continuous, which is 5.1.0 behaviour per the architect's read and needs Sergeant D (Q-PWMPAUSE1b) to change; the field count of those verdicts was not run. ADR-323 is Accepted (Robert, 2026-12-10, release 2.0.0). Follow-up: TASK-3392 (milestone 2.0.0, priority high, label sat) carries the bench items and the field count. NOT verified by otgw-docs: the test counts and the bench evidence were read from the notes, none was re-run.
<!-- SECTION:FINAL_SUMMARY:END -->
