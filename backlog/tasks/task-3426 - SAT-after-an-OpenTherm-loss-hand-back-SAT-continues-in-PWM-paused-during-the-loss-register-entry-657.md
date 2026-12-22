---
id: TASK-3426
title: >-
  SAT: after an OpenTherm-loss hand-back SAT continues in PWM, paused during the
  loss (register entry 657)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-12T00:37:35Z'
updated_date: '2026-12-22T23:19:34Z'
labels:
  - sat
milestone: 2.0.0
dependencies:
  - TASK-3312
references:
  - src/OTGW-firmware/SATcontrol.ino
  - >-
    docs/adr/ADR-338-sat-continues-a-paused-pwm-after-an-outside-temperature-or-flow-hand-back-instead-of-starting-in-continuous-amends-adr-305.md
priority: medium
ordinal: 1360000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided by Robert (register entry 657, Q-HANDBACK7 option A): after an OpenTherm-loss hand-back SAT continues in PWM, with PWM paused during the loss, as ADR-338 decides for the outside-temperature and flow hand-backs; a gateway restart during the loss comes back in continuous (entry 628). Today satOtLinkStep() (SATcontrol.ino:4440-4476) hands back through satDisable(persistPid) (:4465), which sets the mode to OFF (:4355) and resets PWM through satPwmReset() (:4357); the resume branch (:4469-4473) restores no mode. Sequenced after TASK-3312, which builds the continue-paused-PWM path for the other two hand-backs under ADR-338 and shares the satDisable() and satPwmReset() path. Release 2.0.0 (entry 661). Cites opened by otgw-docs at origin/dev 22a571ae2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real SATcontrol.ino (compiled from the real source, not a copy), red on origin/dev: PWM running, the OpenTherm link lost for 30 s, hand-back through satOtLinkStep(), the boiler answers again: SAT resumes in PWM with PWM paused, not in continuous (register entry 657)
- [x] #2 A gateway restart during the loss comes back in continuous, also when SAT was in PWM before the loss (entries 628 and 657): that test is red on the old code and green on the fix.
- [x] #3 Built after TASK-3312 (same satDisable() and satPwmReset() path, ADR-338 Accepted by then); whether satOtLinkStep() (:4440-4476, resume at :4469-4473) reuses the TASK-3312 resume helper or gets its own is decided in the task notes with the reason
- [ ] #4 python scripts/run_tests.py is green for the SAT tests (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [x] #5 Bench run by otgw-bench-tester on that esp32-combo build, or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up task id or none; the result is a line in the build ledger and the bench-tester ticks this AC
- [x] #6 Docs after the build (otgw-docs): TASK-3386 AC9 gets its text updated to the decided behaviour; the SAT spec names it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev 4a0112457 (src identical to 22a571ae2 where noted). Release 2.0.0 by register entry 661. Depends on TASK-3312.

2026-12-22 AC2 text replaced. Old text: "A gateway restart during the loss still comes back in continuous (entry 628): that test stays green". New text approved by Robert, relayed by the coordinator (cross-session message, 20:27), not seen by me first-hand: interactive, shown to the coordinator 20:26, "Ja, aanpassen (Recommended)". Same message: Robert accepted ADR-371, typed 20:05: "2. Ja accepteer ADR 371" (30ee36ae7 on arch-adr371, local).

Evidence per criterion, 2026-12-22. Code: db9d6133c (beta.748, otgw-dev-2, ADR-371 Accepted): the only code change is that satOtLinkStep() calls satDisable(persistPid, true), the keep-PWM argument. Under-heat case: 85f3f9a31. src unchanged from there to the build tip 16e6e0871 except the later commits of TASK-3424 and TASK-3392.

AC1: tests/test_sat_pwm_handback_3312.py, real SATcontrol.ino: test_pwm_is_paused_and_resumes_after_the_off_time, test_outside_missing_then_link_lost_keeps_the_pause, test_link_back_with_the_flow_still_missing_keeps_the_pause, test_mutant_without_keep_pwm_is_caught, test_after_an_opentherm_loss (the under-heat verdict ends the pause). Red on the old source: 4 behaviour tests red (run by otgw-dev-2, quoted from its commit message, not rerun by me). Green, run by me on 051fa5f40 at 22:2x in the stopped run: Ran 14 tests OK; tests/test_sat_ot_loss.py Ran 24 tests OK; the run on the build tip follows under AC4.

AC2: test_restart_during_the_loss_comes_back_in_continuous (same file): the saved PWM flag goes to 0 in the same pass as the pause, so a restart during the loss starts in continuous. Text of this AC changed on Robert's yes (relayed by the coordinator 20:27: interactive, 'Ja, aanpassen (Recommended)'; not seen by me first-hand). Architect second read of db9d6133c (class A): not refuted; it traced this case to SATcontrol.ino:1962.

AC3, decision: no helper of its own. satOtLinkStep() takes the same road as the outside-temperature and the flow hand-back of TASK-3312: the keep-PWM argument of satDisable(), the pause through satPwmPauseOnHeaterOff() and the resume through the first control tick. Reason: one mechanism for all three hand-backs, so a link loss while PWM is already paused by another hand-back keeps the one pause and its anchor (architect, SATcontrol.ino:1960), and a second helper would need the same exits again (switch-off during the loss ends PWM: test_switched_off_during_the_loss_ends_pwm). Open: AC4 gates, AC5 bench, AC6 docs.

AC6, checked per part on 5b9005d93 (read-only subagent): the spec names it: docs/sat/firmware-sat-spec.md:3665 (in PWM the mode stays PWM and PWM is paused, ADR-371, entry 657; resume from a paused PWM), commit 5faba6eeb; pointers docs/adr/README.md:856 and :896. TASK-3386 AC9 text updated today on Robert's yes (interactive, question 23:31, answer 23:54). Bench, reported by the coordinator from the ledger (not measured by me): red on beta.745 on .63 (PWM before the link loss, continuous after), green on beta.750 on .63 (control_mode 2 after the loss), same work point, PIC path, replay, one run each; the bench-tester ticks AC5.

AC5 ticked for the bench-tester on its tick list of 2026-12-23 00:20 (the bench-tester decides the evidence, the keystroke is mine, agreed by the coordinator); typed at 00:19. Green: ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md line 2026-12-23 00:12 (run 3C on .63, PIC path, replay, beta.750: control_mode 2 before the loss, ot_link_lost true during, 2 after the return, 0 misses of 4) and line 2026-12-22 23:56 (run 3C on .76, OT-Direct: PWM kept after the return). Red counterpart: ledger OTGW-field-data/_builds/2.0.0-beta.745+4984436.md line 2026-12-22 23:07 (.63, beta.745: control_mode 2 before, 1 after). 1 run each, replay, no boiler.
<!-- SECTION:NOTES:END -->
