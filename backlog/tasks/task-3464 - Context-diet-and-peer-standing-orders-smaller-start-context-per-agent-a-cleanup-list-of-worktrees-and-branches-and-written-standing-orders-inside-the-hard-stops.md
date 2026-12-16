---
id: TASK-3464
title: >-
  Context diet and peer standing orders: smaller start context per agent, a
  cleanup list of worktrees and branches, and written standing orders inside the
  hard stops
status: To Do
assignee: []
created_date: '2026-12-16T12:21:30Z'
updated_date: '2026-12-16T12:45:32Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1374000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Facts from the pipeline analysis of 2026-12-16 ('What does not' items 6 and 7): every agent start loads CLAUDE.md 13,994 B + rules 31,893 B + OpenWolf 6,550 B + the memory index 21,976 B, about 75 KB, with 512 memory files, 56 worktrees and 16 remote branches; the coordinator is the router for hashes, slots and relays (the number of messages is not measured). Robert approved this on 2026-12-16 as proposals F and H, interactive, relayed by the coordinator. Standing orders stay INSIDE the existing hard stops: no flash, no release, no push to main, no force-push and no PIC flash without Robert's yes for that one action. This task creates no code and no rule text; it is the plan with evidence rules.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Memory index: the auto-memory MEMORY.md of this project is under 10 KB. Evidence: byte counts before and after (21,976 B today), and nothing deleted: moved entries go to an INDEX_ARCHIVE file that stays greppable, as the index already does.
- [ ] #2 Rules per role: the always-loaded rules (31,893 B of rules plus CLAUDE.md 13,994 B and OpenWolf 6,550 B today) are cut by loading role-specific rules by path or by role, with the bytes loaded per role before and after (coordinator, developer, bench-tester, architect). Evidence: the counts per role. Any text that moves is moved, not rewritten; an edit of CLAUDE.md or a rule needs Robert's yes.
- [ ] #3 Cleanup list (a list only, no deletion in this AC): the 56 worktrees and 16 remote branches, each with owner, last commit, whether git cherry shows it landed, and the proposed action. Deleting follows the existing lane rules: only the owner's own, leftovers go to RvdB/OTGW-worktree-leftovers, nothing blind. Evidence: the list file path.
- [ ] #4 Standing orders are written as rules for the bench-tester and the developers, inside the hard stops above. A candidate example from the coordinator, NOT yet a rule: a green CI artifact labelled candidate is flashed and reported by the bench-tester without a coordinator relay. This AC lists every order that is written, and next to each Robert's own words and the date; an order without his quoted words is not written as a rule and goes back to him as one DM question.
- [ ] #5 The message count between the coordinator and the peers is measured for one day before and one day after (messages per landed commit), so the effect on the router role is a number and not an estimate. Not known today: the count.
- [ ] #6 The Final Summary states what was NOT verified and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16, first standing order approved, interactive in the coordinator session (no clock time), Robert's words verbatim: "Ja, voor candidate-artifacts van lane/**". Read as relayed by the coordinator: a green CI artifact of a lane/** branch that the coordinator labels candidate may be flashed on the bench units by the bench-tester and the result reported without a coordinator relay; the coordinator still decides push and publication; every other standing order stays per case. The existing hard stops stay: no release, no push to main, no force-push, no PIC flash without Robert's yes for that one action. The order is written in docs/guides/agent-build-and-bench.md on lane/arch-process, local, not pushed; it presupposes a CI artifact of a lane/** build, which TASK-3435 only proves on a throwaway branch today. The beta.635 soak decision of the same day (publish with .63 read-only for 2 h more) is a case decision, not a rule, and is not written anywhere. Agent: Claude (otgw-architect), 2026-12-16.
<!-- SECTION:NOTES:END -->
