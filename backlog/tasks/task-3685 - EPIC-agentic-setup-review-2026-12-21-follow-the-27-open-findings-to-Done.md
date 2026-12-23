---
id: TASK-3685
title: 'EPIC: agentic setup review 2026-12-21, follow the 27 open findings to Done'
status: Done
assignee: []
created_date: '2026-12-21T23:35:31Z'
updated_date: '2026-12-23T20:07:36Z'
field_updated_at:
  status: '2026-12-23T20:07:36.169Z'
  content: '2026-12-23T20:07:36.169Z'
labels:
  - epic
  - process
  - agentic
milestone: 2.1.0
dependencies:
  - TASK-3672
  - TASK-3673
  - TASK-3658
  - TASK-2962
  - TASK-3660
  - TASK-3669
  - TASK-3662
  - TASK-3670
  - TASK-3675
  - TASK-3674
  - TASK-3679
  - TASK-3680
  - TASK-3676
  - TASK-2955.1
  - TASK-3677
  - TASK-3678
  - TASK-3296
  - TASK-3659
  - TASK-3681
  - TASK-3682
  - TASK-3667
  - TASK-3668
  - TASK-3671
  - TASK-3663
  - TASK-3665
  - TASK-3656
  - TASK-3666
  - TASK-3664
  - TASK-3657
  - TASK-3683
  - TASK-3472
  - TASK-3661
  - TASK-3684
  - TASK-3464
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: high
ordinal: 3672000
workflow_history:
  - at: '2026-12-23T20:07:36Z'
    from: In Progress
    status: Done
    checked: {ac: [27]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Epic. Robert, 2026-12-22 (Cowork session): "Ja, dit maar naar dev. Dan moeten ze wel als een epic samengevoegd worden, zodat je kan volgen of alles gedaan is."

This epic holds the 27 findings that were open in the review of the agentic setup of 2026-12-21 (docs/process/agentic-setup-reference-2026-12-21.md, chapter 13; the finding-to-task table is in 13.7). F1 to F8 and F23 were solved before. The tasks are linked as dependencies, because several existed before the epic. There is one acceptance criterion per finding.

How to follow it:
- A criterion is ticked when every task it names is Done with its own evidence. The one who closes the last task of a finding ticks it here, with a line in the notes.
- A finding that Robert decides not to act on is ticked with his words quoted in the notes.
- The epic goes to Done when all criteria are ticked. It has no work of its own: implement-next-task takes the tasks, not the epic.

Order:
1. At once, coordinator: TASK-3663 (update channel) and TASK-3664 (before 2026-12-23).
2. Robert decides before the stable 2.0.0: TASK-3665 (field rule) and TASK-3666 (soak rule).
3. No decision needed: TASK-3675, TASK-3296, TASK-3681, TASK-3682, TASK-3668.
4. Robert decides, less urgent: TASK-3667, TASK-3669, TASK-3670, TASK-3671, TASK-3672, TASK-3673, TASK-3674, TASK-3683 (after TASK-3472).
5. Clean-up, milestone 2.1.0: TASK-2955.1, TASK-3676, TASK-3677, TASK-3678, TASK-3679, TASK-3680, TASK-3684.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 F9 comms session and delegations: TASK-3672, TASK-3673 Done
- [x] #2 F10 old procedures: TASK-3658, TASK-2962 Done
- [x] #3 F11 directive changelog: TASK-3660 Done
- [x] #4 F12 binding ADRs and drift tests in CI: TASK-3669 Done
- [x] #5 F13 rules for Codex and Copilot: TASK-3658 Done
- [x] #6 F14 hook gaps: TASK-3662, TASK-3670 Done
- [x] #7 F15 last-checked stamps: TASK-3675 Done
- [x] #8 F16 backlog commands from Discord: TASK-3674 Done
- [x] #9 F17 guides and the Beast Mode profile: TASK-3679, TASK-3680 Done
- [x] #10 F18 ADR kit versions and index counts: TASK-3676, TASK-2955.1 Done
- [x] #11 F19 buglog hook and code graph: TASK-3677, TASK-3678 Done
- [x] #12 F20 SAT parity tests that skip: TASK-3296 Done
- [x] #13 F21 SAT ranking in derived texts: TASK-3659 Done
- [x] #14 F22 SAT register entries: TASK-3681 Done
- [x] #15 F24 attributed times: TASK-3682 Done
- [x] #16 F25 release skills contradict themselves: TASK-3667, TASK-3668 Done
- [x] #17 F26 clean-up plan C2, C3, C5, C8: TASK-2955.1 Done
- [x] #18 F27 rule changes without a task: TASK-3671 Done
- [x] #19 F28 session roles: TASK-3672 Done
- [x] #20 F29 update channel: TASK-3663 Done
- [x] #21 F30 field rule: TASK-3665 Done
- [x] #22 F31 soak rule: TASK-3656, TASK-3666 Done
- [x] #23 F32 check that refuses by date: TASK-3664 Done
- [x] #24 F33 one decision, two values: TASK-3657 Done
- [x] #25 F34 second copy of the ledgers: TASK-3683, TASK-3472 Done
- [x] #26 F35 publish window: TASK-3661 Done
- [x] #27 F36 worktrees: TASK-3684, TASK-3464 Done
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: ticked at the start because their tasks are Done: F11, F13, F21, F33, F35. Partly done: F10 (TASK-2962 waits for a full test sweep), F14 (TASK-3662 Done), F31 (TASK-3656 Done).

2026-12-22, second round: ticked because every task they name is Done with its own evidence: F9, F10, F12, F14, F15, F16, F17, F18, F19, F20, F22, F24, F25, F26, F27, F28, F29, F30, F31, F32, F34. Open: F36 (TASK-3464). Robert answered the open choices in the Cowork session (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt", and for the code graph "Ik wil dat je codegraph wel implementeerd, en ook gebruikt."

When the new hooks start to work: core.hooksPath and the Claude Code hooks point at the main tree, so every worktree uses the hooks of the commit that the main tree is on. On 2026-12-22 the main tree stood on claude/gallant-allen-euv97y. The checks of TASK-3662, TASK-3664, TASK-3670 and TASK-3671 and the buglog hook of TASK-3677 are live on the workstation after the main tree is on dev at or after 0db11d332. The branch protection and the CI gates are live now.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All 27 findings that were open in the agentic setup review of 2026-12-21 are followed to Done. Every AC is ticked because each task it names is Done with its own evidence; the statuses were read again from the task files when this was closed.

The last one was #27 (F36, worktrees): TASK-3684 gave the report script and the removal, TASK-3464 the cleanup list and the smaller start context.

NOT verified by this epic: the evidence in the separate tasks was not repeated here. What a task could not verify stands in its own Final Summary.

Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
