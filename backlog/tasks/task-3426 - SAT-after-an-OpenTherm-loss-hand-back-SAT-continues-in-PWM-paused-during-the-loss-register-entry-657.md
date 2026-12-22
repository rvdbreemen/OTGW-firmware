---
id: TASK-3426
title: >-
  SAT: after an OpenTherm-loss hand-back SAT continues in PWM, paused during the
  loss (register entry 657)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-12T00:37:35Z'
updated_date: '2026-12-22T19:40:00Z'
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
- [ ] #1 Host test on the real SATcontrol.ino (compiled from the real source, not a copy), red on origin/dev: PWM running, the OpenTherm link lost for 30 s, hand-back through satOtLinkStep(), the boiler answers again: SAT resumes in PWM with PWM paused, not in continuous (register entry 657)
- [ ] #2 A gateway restart during the loss comes back in continuous, also when SAT was in PWM before the loss (entries 628 and 657): that test is red on the old code and green on the fix.
- [ ] #3 Built after TASK-3312 (same satDisable() and satPwmReset() path, ADR-338 Accepted by then); whether satOtLinkStep() (:4440-4476, resume at :4469-4473) reuses the TASK-3312 resume helper or gets its own is decided in the task notes with the reason
- [ ] #4 python scripts/run_tests.py is green for the SAT tests (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #5 Bench run by otgw-bench-tester on that esp32-combo build, or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up task id or none; the result is a line in the build ledger and the bench-tester ticks this AC
- [ ] #6 Docs after the build (otgw-docs): TASK-3386 AC9 gets its text updated to the decided behaviour; the SAT spec names it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev 4a0112457 (src identical to 22a571ae2 where noted). Release 2.0.0 by register entry 661. Depends on TASK-3312.

2026-12-22 AC2 text replaced. Old text: "A gateway restart during the loss still comes back in continuous (entry 628): that test stays green". New text approved by Robert, relayed by the coordinator (cross-session message, 20:27), not seen by me first-hand: interactive, shown to the coordinator 20:26, "Ja, aanpassen (Recommended)". Same message: Robert accepted ADR-371, typed 20:05: "2. Ja accepteer ADR 371" (30ee36ae7 on arch-adr371, local).
<!-- SECTION:NOTES:END -->
