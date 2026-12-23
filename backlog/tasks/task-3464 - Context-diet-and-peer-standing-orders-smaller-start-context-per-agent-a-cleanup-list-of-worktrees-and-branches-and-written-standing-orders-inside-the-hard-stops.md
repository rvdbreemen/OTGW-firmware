---
id: TASK-3464
title: >-
  Context diet and peer standing orders: smaller start context per agent, a
  cleanup list of worktrees and branches, and written standing orders inside the
  hard stops
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T12:21:30Z'
updated_date: '2026-12-23T20:07:34Z'
field_updated_at:
  status: '2026-12-23T20:07:34.229Z'
  content: '2026-12-23T20:07:34.229Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1374000
workflow_history:
  - at: '2026-12-23T20:07:34Z'
    from: In Progress
    status: Done
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Facts from the pipeline analysis of 2026-12-16 ('What does not' items 6 and 7): every agent start loads CLAUDE.md 13,994 B + rules 31,893 B + OpenWolf 6,550 B + the memory index 21,976 B, about 75 KB, with 512 memory files, 56 worktrees and 16 remote branches; the coordinator is the router for hashes, slots and relays (the number of messages is not measured). Robert approved this on 2026-12-16 as proposals F and H, interactive, relayed by the coordinator. Standing orders stay INSIDE the existing hard stops: no flash, no release, no push to main, no force-push and no PIC flash without Robert's yes for that one action. This task creates no code and no rule text; it is the plan with evidence rules.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Memory index: the auto-memory MEMORY.md of this project is under 10 KB. Evidence: byte counts before and after (21,976 B today), and nothing deleted: moved entries go to an INDEX_ARCHIVE file that stays greppable, as the index already does.
- [x] #2 Rules per role: the always-loaded rules (31,893 B of rules plus CLAUDE.md 13,994 B and OpenWolf 6,550 B today) are cut by loading role-specific rules by path or by role, with the bytes loaded per role before and after (coordinator, developer, bench-tester, architect). Evidence: the counts per role. Any text that moves is moved, not rewritten; an edit of CLAUDE.md or a rule needs Robert's yes.
- [x] #3 Cleanup list (a list only, no deletion in this AC): the 56 worktrees and 16 remote branches, each with owner, last commit, whether git cherry shows it landed, and the proposed action. Deleting follows the existing lane rules: only the owner's own, leftovers go to RvdB/OTGW-worktree-leftovers, nothing blind. Evidence: the list file path.
- [x] #4 Standing orders are written as rules for the bench-tester and the developers, inside the hard stops above. A candidate example from the coordinator, NOT yet a rule: a green CI artifact labelled candidate is flashed and reported by the bench-tester without a coordinator relay. This AC lists every order that is written, and next to each Robert's own words and the date; an order without his quoted words is not written as a rule and goes back to him as one DM question.
- [x] #5 The message count between the coordinator and the peers is measured for one day before and one day after (messages per landed commit), so the effect on the router role is a number and not an estimate. Not known today: the count.
- [x] #6 The Final Summary states what was NOT verified and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16, first standing order approved, interactive in the coordinator session (no clock time), Robert's words verbatim: "Ja, voor candidate-artifacts van lane/**". Read as relayed by the coordinator: a green CI artifact of a lane/** branch that the coordinator labels candidate may be flashed on the bench units by the bench-tester and the result reported without a coordinator relay; the coordinator still decides push and publication; every other standing order stays per case. The existing hard stops stay: no release, no push to main, no force-push, no PIC flash without Robert's yes for that one action. The order is written in docs/guides/agent-build-and-bench.md on lane/arch-process, local, not pushed; it presupposes a CI artifact of a lane/** build, which TASK-3435 only proves on a throwaway branch today. The beta.635 soak decision of the same day (publish with .63 read-only for 2 h more) is a case decision, not a rule, and is not written anywhere. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-16, three answers of Robert, interactive in the coordinator session (no clock time), his words verbatim. (a) Standing order, the developer sends the bench request (githash, artifact path, behaviour to check) straight to the bench-tester with a copy to the coordinator: "Ja (Recommended)"; written in docs/guides/agent-build-and-bench.md on lane/arch-process, local. (b) Docs-only pushes without a slot: "Nee, slot blijft (Recommended)"; so every push, docs included, still asks the coordinator for a slot first; nothing is written for this. (c) Memory index from 21,976 B to 8,565 B: "Ja (Recommended)"; the coordinator applies it himself after the beta and nobody else touches the shared memory folder; the proposed files memory-index-proposed.md and memory-index-archive-proposed.md and a line-loss check (memory-index-linecheck.py, result 0 lines lost) are ready in OTGW-architect-evidence/2026-12-16. (d) Rules per role: not asked; the coordinator decided to measure first, as recommended, and no rule file is edited. The standing orders written so far, each with his words: candidate artifacts of lane/** (note above) and the direct bench request (this note). Agent: Claude (otgw-architect), 2026-12-16.

2026-12-22: finding F36 (77 worktrees on the workstation). The list of AC3 comes from the script of TASK-3684, which also covers the removal. See docs/process/agentic-setup-reference-2026-12-21.md, chapter 13.

2026-12-22, AC3: the list is OTGW-field-data/_comms/cleanup_2026-12-22.md (coordinator, with the removal log: branch, commit and what was saved per tree), on data of scripts/worktree_report.py and a content comparison with origin/dev. 77 worktrees at the start, 49 trees removed in the coordinator's round, no branch deleted. Remote branches: 5 (dev, main, otgw-1.x.x, gh-pages, lane/task-3329-707). AC4: two standing orders are written, both in docs/guides/agent-build-and-bench.md with Robert's words and date (2026-12-16): candidate artifacts of lane/** ("Ja, voor candidate-artifacts van lane/**") and the direct bench request ("Ja (Recommended)"). No other order is written.

2026-12-22, AC5, counted from the session transcripts on the workstation (SendMessage calls, each call once) against the non-merge commits on origin/dev. Before the orders, 2026-12-10 to 12-12: 3818 messages, 433 commits, 8.8 per commit, of which 2.8 to the coordinator. After, 2026-12-17 to 12-19: 1589 messages, 313 commits, 5.1 per commit, of which 1.4 to the coordinator. Three days each, because one day varies too much. Caveat: this shows a drop, not its cause; the team changed in the same period. Messages from the coordinator to the peers are not counted apart.

2026-12-22, correction to the AC3 note: the log in cleanup_2026-12-22.md names 48 removed trees when read at 02:47, not 49; git worktree list shows 27 then. AC2, proposal ready and waiting for Robert's yes: OTGW-field-data/_comms/task3464_ac2_rules_per_role_2026-12-22.patch gives sat-ground-truth.md and discord.md a paths: list, so they load with the files they are about, and lets the coordinator and the comms session read both at the start. Always loaded per session now 52279 B (CLAUDE.md 15466, three rules 16059, OPENWOLF 6662, MEMORY 14092). With the patch: 37748 B for a developer, bench-tester or architect without a SAT or Discord file open (14531 B less), about 46.8 kB with a SAT file open, and no saving for the coordinator and the comms session. No rule text is dropped. Not applied.

2026-12-22, AC1: the coordinator brought MEMORY.md from 14092 to 9352 bytes (21976 when the task was written); 24 index lines moved to INDEX_ARCHIVE_20261222.md (5193 bytes) in the same folder. His script compared the old lines with both files: 0 lost. Read again by this session at 02:55: the byte counts and a check that the linked topic files exist.

2026-12-22, AC2: Robert allowed the change of CLAUDE.md and the two rule files, "A. Laden op onderwerp (Recommended)" (interactive 09:41, question 22), confirmed with "ja" in the wt-docs-agentic session (interactive 10:13). Applied: sat-ground-truth.md and discord.md have a paths: list, CLAUDE.md says who reads them at the start; no rule is dropped or reworded, only the line in each file that said when it loads. Bytes always loaded (CLAUDE.md, OPENWOLF.md, openwolf.md, MEMORY.md of 10069 B, plus the two files where they load), before and after: coordinator 48256 and 49042 (reads both at the start); developer, bench-tester and architect 48256 and 33725, or 42826 with a SAT file open. The change saves 14531 B; the earlier figures were higher because MEMORY.md was larger. Checked in two real headless sessions in this worktree (Haiku, asked whether a named sentence is in its context): without a SAT file neither rule text was there; after reading SATtypes.h the SAT rules were there and the Discord rules were not. Not measured: the Discord file loading on its own paths.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A session of a developer, the bench-tester or the architect starts with 14531 bytes less context; the cleanup list, the standing orders and the message count are recorded.

AC1: met. MEMORY.md went from 21976 to 9352 bytes on 2026-12-22, 0 lines lost; the moved lines are in INDEX_ARCHIVE_20261222.md. The file keeps changing: 10029 bytes when this was closed.

AC2: met. sat-ground-truth.md and discord.md load with the files they are about; no rule is dropped or reworded. Always loaded, before and after: developer, bench-tester and architect 48256 and 33725 bytes (42826 with a SAT file open); coordinator 48256 and 49042, because it reads both at the start. Robert allowed the edit of CLAUDE.md and the two rule files: "A. Laden op onderwerp (Recommended)" (interactive 09:41), confirmed with "ja" (interactive 10:13). Two real headless sessions showed that the SAT rules are absent without a SAT file and present after SATtypes.h is read.

AC3: met. The list is OTGW-field-data/_comms/cleanup_2026-12-22.md: 77 worktrees at the start, 48 removed trees in its log, no branch deleted.

AC4: met. Two standing orders are written in docs/guides/agent-build-and-bench.md, each with Robert's words and date (2026-12-16): candidate artifacts of lane/** and the direct bench request.

AC5: met, over three days on each side instead of one, because one day varies too much. 8.8 messages per landed commit before (2026-12-10 to 12-12) and 5.1 after (2026-12-17 to 12-19).

AC6: met by this list. NOT verified:
- the Discord rules loading on their own paths; only that they stay out when a SAT file is read;
- the cause of the drop in messages, since the team changed in the same period;
- a real start of a coordinator or comms session that reads both files; it is an instruction in CLAUDE.md, nothing enforces it.
Known leftover: the overview plate (tools/agentic-plates/plate_overview.py and its rendered images) still draws the SAT and Discord rules as always loaded.

In scripts/check_done_gate.py and .githooks/pre-commit only comments, the docstring and one warning text changed; ENFORCE is still False (TASK-3416).

Tests, all run on 2026-12-23 through the shared test queue, exit code 0. The hashes are local commits of before the last rebases. dev moved during the runs, so a part was run again only when a file it reads had changed:
- on 309f554c6: test_adr_governance (21), test_done_gate_waiver_form (11, also with OTGW_DONE_GATE=enforce), test_claude_md_core (5), test_done_gate_3497 (13), test_done_gate (15), evaluate.py --quick (0 failed);
- on c7e88347b: test_rebump_range (13), test_graph_tool (7);
- on c972cf2b3: test_backlog_task_id_check (7), test_sat_ground_truth_block (7, 2 skipped), test_agent_core_block (6), test_sat_reference_snapshot_3040 (11, 1 skipped), test_rule_change (3);
- on d248ca2fa: test_prepush_bump_check (15), test_push_hygiene (26). git diff --stat over the scripts, hooks and test files they read is empty since then.
The first run had four red parts. Three were a fault in my own runner, which did not pass PYTHONUTF8=1 to the git hooks as scripts/run_tests.py does; they went green with only that change. The fourth was six ADR references in ADR-368, repaired on dev in ad7ec5227.
On 2026-12-22 test_done_gate_3497 and one test of test_done_gate hung for 17 to 23 minutes. That did not come back; the cause is unknown.

Follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
