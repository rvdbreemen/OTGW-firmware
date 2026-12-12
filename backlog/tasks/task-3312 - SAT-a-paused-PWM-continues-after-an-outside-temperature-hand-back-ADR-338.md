---
id: TASK-3312
title: 'SAT: a paused PWM continues after an outside-temperature hand-back (ADR-338)'
status: In Progress
assignee:
  - otgw-dev
created_date: '2026-12-07T06:55:27Z'
updated_date: '2026-12-12T00:38:50Z'
labels:
  - sat
  - needs-sergeant-d
milestone: 2.0.0
dependencies: []
ordinal: 1283000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the TASK-2978 TLC model (rule START_4) and confirmed by a second reader. Our firmware at origin/dev fb61400a2: a missing outside temperature during operation hands back through satDisable() (SATcontrol.ino:4521-4524), which sets the mode OFF (SATcontrol.ino:4311). The takeover then writes CONTINUOUS (SATcontrol.ino:8478-8479) without reading the saved PWM flag; satLoadPwmEnabled is read only at initSAT (SATcontrol.ino:4122-4126, :6431). Exception: the boot hand-back (_sat_quietHandedBack, SATcontrol.ino:4503) skips satDisable and keeps PWM. The same code existed at 2f1b9f48a (2026-11-19), the day of entry 426, so ADR-305 did not cause it; entry 426 called this 'what the firmware does now' for a case that was in continuous. Alex SAT 5.1.0 (9c2fad9) keeps the mode: async_release suspends PWM and keeps it enabled (heating_control.py:254-263), _resume_control does not reset PWM (demand_control.py:993-997). Behaviour: decided by Sergeant D in register entries 622, 624 and 626 as recorded in ADR-338 (Proposed), release 2.0.0 by entry 627. Robert chose on 2026-12-11 (option A, Discord DM 1580814774982156431) that Sergeant D answers OQ6 first (Q-HANDBACK5, one sub-case: a flame the thermostat lit that still burns at the resume), then ADR-338 is accepted. This task is the outside-temperature part of that work (ADR-338 OQ5), built and benched next to the flow part (TASK-3036). No code change before ADR-338 is accepted. The original description, which asked Q-START1, is kept in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D's answer to Q-HANDBACK5 (ADR-338 OQ6, a flame the thermostat lit that still burns at the resume) is recorded as a register entry before any code change: recorded as register entry 638 (option A); the code follows entry 638
- [ ] #2 A host test on the real hand-back and takeover path shows that a PWM running before an outside-temperature hand-back resumes in PWM (paused) after it, and fails on the old code
- [ ] #3 ADR-338 is Accepted and a bench run (otgw-bench-tester, SAT simulator) shows one hand-back from PWM, pause and resume in the narration
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
lane otgw-dev started 2026-12-11, worktree wt-otgw-dev

2026-12-11 otgw-docs, on the coordinator's order. Robert's DM answer 'A' (verbatim, DM channel 1570160296146899116, reply id 1580814774982156431), relayed by the coordinator: for ADR-338 ask the open question OQ6 first (register id Q-HANDBACK5, through BlueFlame, queued until the post id is given), then update the ADR text, accept it, and create an implementation task for the 2.0.0 outside-temperature part beside TASK-3036. Gate: ADR-338 is Proposed on origin/dev; its acceptance waits for Sergeant D's answer to Q-HANDBACK5; the architect does the four gates with signer Robert; nothing is Accepted by otgw-docs. The implementation task is not created yet (the architect drafts its wording). No code claim; no AC ticked; the parked AC rewording of this task still waits for Robert's words.

2026-12-11 otgw-docs, correction of the note above: it says Q-HANDBACK5 (OQ6 of ADR-338) is queued until the post id is given. That was wrong: BlueFlame already posted it on 2026-12-10 11:31:18 UTC as Discord message 1580547455299358756 in #dev-sat-mqtt (read back by otgw-docs on 2026-12-11; found by otgw-architect, verified by the coordinator by REST), with options A and B and recommendation A. No answer from Sergeant D is recorded (his bare A 1580546727998525592 is reply-linked to Q-REL1, register entry 627, and came earlier). Robert's A on ADR-338 stands: OQ6 first, then update the text and accept; the ask was already done, what remains is his answer, via a short re-ask that links the original post. The gate is unchanged: the acceptance of ADR-338 waits for that answer. Register entry 636 records the correction.

2026-12-11 otgw-docs, on the coordinator's order. Robert answered DM question 1 of 23 (the wording of AC3 of this task) with the single letter "A" (verbatim), Discord DM 1580930841578700871, reply to question message 1580917373416771657. Option A as put to him is a REWRITE of the task, not a waiver. Title rewritten to "SAT: a paused PWM continues after an outside-temperature hand-back (ADR-338)": this is the task that ADR-338 OQ5 names for the outside-temperature part, so the old title (SAT always resumes in continuous, entry 426 says it continues in the mode it had, Q-START1) no longer describes the work. AC3 rewritten. Old AC3 text kept here verbatim: "If the answer is B: the task is closed with the entry number and no code change". New AC3: "ADR-338 is Accepted and a bench run (otgw-bench-tester, SAT simulator) shows one hand-back from PWM, pause and resume in the narration". Dependency and gate: ADR-338 is still Proposed and gated by Q-HANDBACK5 (OQ6), which Sergeant D has not answered, so AC3 stays open, nothing is ticked, and no code lands before his answer is recorded and ADR-338 is accepted. The lane wt-3312 stays local and unpushed. AC1 and AC2 keep their Q-START1 wording for now (not part of this order); they are for the architect to reword when ADR-338 is accepted. No register entry was added for this reply: it settles the wording of a task, not SAT behaviour.

2026-12-11 otgw-docs, on the coordinator's order (the same way as the title and AC3 rewrite in the note above; the coordinator's follow-up to Robert's answer A, not Robert's words). AC1, AC2 and the Description are reworded to match ADR-338 and the new AC3: the question behind the old texts (Q-START1) is answered through the ADR-338 decisions, what is open is Q-HANDBACK5 (OQ6) and the acceptance of ADR-338. Old AC1, verbatim: "Sergeant D's answer to Q-START1 is recorded as a register entry (number cited) before any code change" Old AC2, verbatim: "If the answer is A: a host test on the real hand-back and takeover path shows PWM before the hand-back resumes in PWM (paused) and fails on the old code" Old Description, verbatim: "Found by the TASK-2978 TLC model (rule START_4) and confirmed by a second reader. Our firmware at origin/dev fb61400a2: a missing outside temperature during operation hands back through satDisable() (SATcontrol.ino:4521-4524), which sets the mode OFF (SATcontrol.ino:4311). The takeover then writes CONTINUOUS (SATcontrol.ino:8478-8479) without reading the saved PWM flag; satLoadPwmEnabled is read only at initSAT (SATcontrol.ino:4122-4126, :6431). Exception: the boot hand-back (_sat_quietHandedBack, SATcontrol.ino:4503) skips satDisable and keeps PWM. The same code existed at 2f1b9f48a (2026-11-19), the day of entry 426, so ADR-305 did not cause it; entry 426 called this 'what the firmware does now' for a case that was in continuous. Alex SAT 5.1.0 (9c2fad9) keeps the mode: async_release suspends PWM and keeps it enabled (heating_control.py:254-263), _resume_control does not reset PWM (demand_control.py:993-997). Decision is Sergeant D's: question Q-START1 (draft OTGW-field-data/_comms/q_verdict1_q_start1_drafts_2026-12-07.md). No code change before his answer is recorded in the register." AC3 text is unchanged (Robert's answer A); numbering 1 to 3 as before; nothing is ticked.

ACs: 2026-12-12 otgw-docs, on the coordinator's order: AC1 text updated, the answer to Q-HANDBACK5 exists as register entry 638 (option A). No AC ticked, AC2 and AC3 unchanged.
<!-- SECTION:NOTES:END -->
