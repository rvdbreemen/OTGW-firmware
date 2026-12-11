---
id: TASK-3386
title: >-
  SAT fault stop: open points for Sergeant D (MM during the stop, PWM pause in a
  fault, resume and clear criterion with debounce, fault after a hand-back
  (Q-FAULTORDER2), boot with the fault bit set)
status: To Do
assignee: []
created_date: '2026-12-10T21:31:55Z'
updated_date: '2026-12-11T08:50:02Z'
labels:
  - needs-sergeant-d
  - sat
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1320000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3328 (the fault stop: CS=10 and CH=0 every tick while MsgID 0 slave status bit 0 is set, the fault wins over the flow and the outside-temperature hand-back; built and in beta.588; register entries 606, 623, 625, 629). TASK-3328 was closed by the maintainer rule with these points NOT decided by Sergeant D and therefore NOT built (or left as the code happens to behave, not by a decision). Status only: this task changes no SAT behaviour by itself; every behaviour change waits for his recorded answer, one question per message through BlueFlame.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 MM during the stop: asked and answered (entry 623 gap d); what MM is sent during a fault is recorded as a register entry before any code
- [ ] #2 PWM during a fault: does the PWM pause (ADR-323 precedent only, not his words) or stay frozen; asked, answered and recorded; the current code freezes it by not running the PWM path in the fault block
- [ ] #3 Resume and clear criterion: when does a fault count as cleared (first status without bit 0, or after a delay or debounce; entry 606 open) and what SAT does when it resumes; asked, answered and recorded
- [ ] #4 Which faults count (the fault bit of MsgID 0 only, or OEM fault codes; entry 606 open) and the priority of a hot-water draw over the fault stop (today the draw returns before the fault block); asked, answered and recorded
- [ ] #5 A fault that begins AFTER a hand-back already happened: Q-FAULTORDER2 (posted 2026-12-10 13:04:58 UTC, Discord 1580571029384859671, asked, no answer recorded; register entry 630 corrects our earlier label) and the boot decision with the fault bit set; asked, answered and recorded
- [ ] #6 The OT-loss hand-back against a fault was never asked of Sergeant D (it appears only as our stated reading in the Q-FAULTORDER1 context, entry 630); decide whether to ask it; if asked, answered and recorded; for every answer in this task that changes behaviour an implementation task with a red/green host test is created
- [ ] #7 CS keepalive during the fault stop (entry 623 gap e): entries 605 and 606 record Q-FAULTKA1 as answered with 'stop the boiler, CH=0 and CS=10 until the fault clears', but entry 606 marks that reading as not confirmed and entry 623 says it does not answer Q-FAULTKA1; establish from the code what the stop sends on each tick and whether that covers the CS keepalive; where the entries do not settle it, ask Sergeant D, answer and record before any code
- [ ] #8 Frost guard in a fault with a missing flow (entry 623 gap f, 'not looked at'): entry 608 and ADR-334 let the frost guard act during a hand-back without a thermostat (ADR-294: CS=30 with CH=1 at or below 6 C until 7 C), while the fault stop sends CH=0 and CS=10; establish from the code what happens when both apply, with a host test on the real code (red or green as found); where no entry decides which of the two wins, ask Sergeant D, answer and record before any code
- [ ] #9 Resume mode after an OpenTherm-loss hand-back (ADR-338 OQ2): does SAT continue a paused PWM cycle after the loss, as ADR-338 decides for the outside-temperature and flow hand-backs, or resume in continuous as today; until Sergeant D answers it stays as today in 2.0.0 (mode OFF, PWM reset, resume in continuous, no behaviour change); ask him one question with the code of satOtLinkStep, record the answer in the register before any code, then host test red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Correction 2026-12-10 23:2x (otgw-docs): the title and AC6 called Q-FAULTORDER2 'the OT-loss hand-back', copied from the Open line of register entry 629. The posted question (Discord 1580571029384859671, read by otgw-docs) asks what SAT does when a fault starts after a hand-back; the OT-loss hand-back against a fault was never asked. Register entry 630 records the correction. Title, AC5 and AC6 reworded; nothing else changed.

2026-12-11 otgw-docs, on the coordinator's order: every gap a to f of register entry 623 has an owner. (a) the order of a fault against the outside-temperature, flow and OT-link hand-backs: the outside-temperature case is settled by entry 629 (Q-FAULTORDER1 = A); a fault that starts after a hand-back is AC5 (Q-FAULTORDER2); the OT-loss hand-back is AC6. (b) CH=0 and CS=10 on every tick while the fault bit is set: stated by entry 606; the build is TASK-3328 (ADR-333 OQ8 says it is built on origin/dev), so it is not an open point of this task. (c) resume after the fault and the clear criterion: AC3. (d) MM during the stop: AC1. (e) CS keepalive during the stop: AC7, new. (f) frost guard in a fault with a missing flow: AC8, new. AC2 (PWM in a fault) and AC4 (which faults count, hot-water priority) come from other points of entries 606 and 623. No AC ticked, milestone unchanged.

2026-12-11 otgw-docs, milestone discrepancy, NOT changed: Robert decides 2.0.0 or 2.1.0. This task has milestone 2.1.0. Sergeant D was told 2.0.0 twice, in posts read back by otgw-docs on 2026-12-11: BlueFlame's post of Q-FAULTORDER2, Discord 1580571029384859671 (2026-12-10 13:04:58 UTC), says "We plan this for 2.0.0, like the fault stop."; its re-post 1580814219429814333 (2026-12-11 05:11:20 UTC) says "this is part of the fault stop follow-up TASK-3386, which is on the list of SAT work for the stable 2.0.0." The posts and the task disagree until Robert decides.

2026-12-11 otgw-docs, on the coordinator's order: ADR-338 OQ2 is carried here as AC9. Source: the deferral text of ADR-338 OQ2 (docs/adr/ADR-338 file, OQ2 line, commit 706d77c97, otgw-architect, coordinator decision 2026-12-11): the OpenTherm-loss hand-back stays as today in 2.0.0, no behaviour change, and the question goes with this task. This is not AC6: AC6 is the OpenTherm-loss hand-back against a fault, AC9 is the resume mode after the loss. Code at origin/dev 706d77c97: satOtLinkStep sets state.sat.bOtLinkLost = true after satDisable() (SATcontrol.ino:4466), a new boiler reply resumes it (satOtLinkDecide, SATcontrol.ino:4437-4439); the ADR cites :4424-4431 from before its own refresh. The question is not asked yet and no register entry answers it. No AC ticked, milestone unchanged.

2026-12-11 otgw-docs, on the coordinator's order, source: the architect's second read of TASK-3402 (local packet TASK-3402_second_read_review.md, residuals R1 and R2; its probes are the architect's, run on the real loop in his scratchpad, NOT re-run by me). Checked: TASK-3386 already covers both, so no new task is filed. R1 (pre-existing, low, fault and DHW together): the hot-water branch runs before the fault stop, sends MM to the maximum through satSendMMDuringDhw() (SATcontrol.ino:8603, defined :8277, origin/dev 8115d8053) and returns. The quiet boot hand-back flag _sat_quietHandedBack (declared :4502, set :4547, read :4570, cleared :4593 when a valid outside temperature arrives) therefore stays set. Probe C of the architect, as he reports it: fault bit and DHW bit together during a quiet boot hand-back (no valid state, outside temperature missing): at 60 s the queue holds CS=0, CH=1, MM=100 (MM=100 replaces the boot hand-back's MM=T); the fault clears during the draw, the draw ends: 0 sends; end state outMissing=1. So the boiler is 'handed back' with SAT's MM=100 left on the bus until the next MM=. His fix idea: the same one line after :8603, with probe C as its test. Mapping: AC4 of this task already asks 'the priority of a hot-water draw over the fault stop (today the draw returns before the fault block)'. R2 (pre-existing, open): a fault that starts after the outside hand-back went out is not stopped (architect's probe B: fault on from 170 s to 290 s gives 0 sends, because the outside gate returns before its fault check once bOutsideTempMissing is true). This is AC5 (Q-FAULTORDER2, entry 629 interpretation flagged) of this task. Nuance for the coordinator, not a decision: AC4 is a priority question for Sergeant D. R1's leftover MM=100 after the fault cleared during a draw is a bookkeeping gap that exists under any answer except 'the fault wins over the draw' (then the DHW branch changes anyway). Because the coordinator ruled R1 a bug of the same class as entry 629 (code not matching it), the fix is an implementation task of otgw-dev after the TASK-3402 bench and the coordinator's slot; if he wants it tracked apart from AC4, one follow-up under milestone 2.0.0 (the milestone of TASK-3402, this task has 2.1.0, see the milestone note above) with probe C as AC1, red then green on the real loop. Not filed: nothing in this task changed, no AC ticked.

2026-12-11 otgw-docs, coordinator ruling on R1 (his message after push d500d8598; it corrects his earlier ruling of R1 as a pure code-versus-entry-629 bug): R1 is tied to the answer to AC4. The leftover MM=100 on the bus after a fault cleared during a hot-water draw only matters when the draw wins over the fault (today's order, in which the draw returns before the fault block; AC4 asks Sergeant D whether that stays). If his answer is 'the fault wins over the draw', the situation disappears. So R1 stays tracked under AC4 of this task and NO separate task is filed. The architect's probe C (fault bit and DHW bit together during a quiet boot hand-back: MM=100 replaces the boot hand-back's MM=T; the fault clears during the draw and the draw ends: 0 sends; end state outMissing=1; probe script in the architect's scratchpad, not a repo test, not re-run by otgw-docs) is the reproduction to use for it. A fix after SATcontrol.ino:8603 (the same one line the quiet flag needs) is only needed under draw-wins; under fault-wins the DHW branch changes anyway. Nothing in this task changed, no AC ticked.
<!-- SECTION:NOTES:END -->
