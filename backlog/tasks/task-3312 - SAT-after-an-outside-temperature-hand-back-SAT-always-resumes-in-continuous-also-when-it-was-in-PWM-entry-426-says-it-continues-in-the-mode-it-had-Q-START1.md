---
id: TASK-3312
title: >-
  SAT: after an outside-temperature hand-back SAT always resumes in continuous,
  also when it was in PWM; entry 426 says it continues in the mode it had
  (Q-START1)
status: In Progress
assignee:
  - otgw-dev
created_date: '2026-12-07T06:55:27Z'
updated_date: '2026-12-11T06:37:42Z'
labels:
  - sat
  - needs-sergeant-d
milestone: 2.0.0
dependencies: []
ordinal: 1283000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the TASK-2978 TLC model (rule START_4) and confirmed by a second reader. Our firmware at origin/dev fb61400a2: a missing outside temperature during operation hands back through satDisable() (SATcontrol.ino:4521-4524), which sets the mode OFF (SATcontrol.ino:4311). The takeover then writes CONTINUOUS (SATcontrol.ino:8478-8479) without reading the saved PWM flag; satLoadPwmEnabled is read only at initSAT (SATcontrol.ino:4122-4126, :6431). Exception: the boot hand-back (_sat_quietHandedBack, SATcontrol.ino:4503) skips satDisable and keeps PWM. The same code existed at 2f1b9f48a (2026-11-19), the day of entry 426, so ADR-305 did not cause it; entry 426 called this 'what the firmware does now' for a case that was in continuous. Alex SAT 5.1.0 (9c2fad9) keeps the mode: async_release suspends PWM and keeps it enabled (heating_control.py:254-263), _resume_control does not reset PWM (demand_control.py:993-997). Decision is Sergeant D's: question Q-START1 (draft OTGW-field-data/_comms/q_verdict1_q_start1_drafts_2026-12-07.md). No code change before his answer is recorded in the register.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D's answer to Q-START1 is recorded as a register entry (number cited) before any code change
- [ ] #2 If the answer is A: a host test on the real hand-back and takeover path shows PWM before the hand-back resumes in PWM (paused) and fails on the old code
- [ ] #3 If the answer is B: the task is closed with the entry number and no code change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
lane otgw-dev started 2026-12-11, worktree wt-otgw-dev

2026-12-11 otgw-docs, on the coordinator's order. Robert's DM answer 'A' (verbatim, DM channel 1570160296146899116, reply id 1580814774982156431), relayed by the coordinator: for ADR-338 ask the open question OQ6 first (register id Q-HANDBACK5, through BlueFlame, queued until the post id is given), then update the ADR text, accept it, and create an implementation task for the 2.0.0 outside-temperature part beside TASK-3036. Gate: ADR-338 is Proposed on origin/dev; its acceptance waits for Sergeant D's answer to Q-HANDBACK5; the architect does the four gates with signer Robert; nothing is Accepted by otgw-docs. The implementation task is not created yet (the architect drafts its wording). No code claim; no AC ticked; the parked AC rewording of this task still waits for Robert's words.
<!-- SECTION:NOTES:END -->
