---
id: TASK-3328
title: >-
  Q-FAULTKA1: design the fault stop (CH=0 + CS=10 until the fault clears, then
  resume heating)
status: To Do
assignee: []
created_date: '2026-12-07T21:35:53Z'
updated_date: '2026-12-07T21:41:10Z'
labels:
  - needs-sergeant-d
  - sat
dependencies: []
ordinal: 1295000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D wrote on 2026-12-07 21:26 UTC, as a reply to part 2 of our batch (register entry 606), that SAT should stop the boiler when a fault occurs: send CH=0 and CS=10 until the fault clears, then resume heating (reason: some boilers keep trying to ignite while the fault is present, which wears the gas valve). It differs from options A and B of Q-FAULTKA1. Our reading that this answers Q-FAULTKA1 (and that his bare A of entry 605 was meant for it) is NOT confirmed; BlueFlame asks. No code before the confirmation. Today (origin/dev 6dccf96ee): the control tick skips a boiler fault (SATcontrol.ino:8609-8615, nothing sent, resend disarmed), satCmdResend pauses on SlaveStatus & 0x05 (:799-806), and the PIC keepalive keeps re-sending the last CS every 31 s also in a fault (:722-748, call :8474). SAT does not stop the boiler in a fault today; OT-Direct has no fault action in OTDirect.ino (not traced further). Precedent for the form: the PWM OFF phase sends CS=10 and CH=0 (entry 230). Open points he did not name: which fault counts (fault bit of MsgID 0, OEM code), how long the stop lasts and when the fault counts as cleared, OT-Direct boards, interaction with hot water and with PWM pauses and the tolerance band, what SAT does when it resumes, the release.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D confirms through BlueFlame (one question per message) that his words answer Q-FAULTKA1 and what the bare A of entry 605 meant; recorded as a register entry before anything else
- [ ] #2 A design note names the fault definition, the length and the clear condition, OT-Direct behaviour, the interaction with hot water, PWM pauses and the tolerance band, and what happens when SAT resumes; it quotes our current code and the decisions it rests on, and waits for his OK
- [ ] #3 Release (2.0.0 or 2.1.0) decided and the milestone set; only then an implementation task is created
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 22:4x otgw-architect (parked at SLOWDOWN): draft v2 of the fault-stop design questions Q-FAULTSTOP1-3 (what is sent / when cleared / fault vs flow hand-back), facts F1-F8 on origin/dev 6dccf96ee, second read by otgw-docs done (F1-F8 confirmed, 2 refinements applied). Path: C:\Users\rvdbr\AppData\Local\Temp\claude\d9c572fbc7f8e9ee\5b348062-5395-47e7-8a06-4244fb40c192\scratchpad\DRAFT_Q_FAULTSTOP.md (scratchpad, may be cleared on reboot; facts are also in the coordinator report of 22:31). Waits for Sergeant D's confirmation that message 1579610018020458588 answers Q-FAULTKA1; then texts to BlueFlame (Q-ids his). Not posted.
<!-- SECTION:NOTES:END -->
