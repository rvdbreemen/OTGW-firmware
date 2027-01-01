---
id: TASK-4039
title: >-
  Update the agentic setup documentation (docs/process/agentic-setup.md and
  .html)
status: Done
assignee:
  - '@claude-docs'
created_date: '2027-01-01T18:00:00Z'
updated_date: '2027-01-01T18:28:00Z'
labels:
  - docs
dependencies: []
priority: high
field_updated_at:
  status: '2027-01-01T18:23:12.326Z'
  content: '2027-01-01T18:23:12.326Z'
workflow_history:
  - at: '2027-01-01T18:22:59Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T18:23:04Z'
    checked: {ac: [1]}
  - at: '2027-01-01T18:23:12Z'
    from: In Progress
    status: Done
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 17:58, scope from Robert: (1) developments of the last two weeks: OMP migration + OMP/Claude side by side (roles, handles, Opus 5.6), start-up runbook OMP first (OPSTART-RUNBOOK.md), watches/runbooks/crons, DM dedupe/Q format, release and dashboard process; (2) review the roles and which were added (incl. reviewer, extra dev, bench units, duplicate sessions); (3) honest evaluation of the collaboration + improvement points; (4) inter-agent communication tools (ohmywired/omw CLI, omw-send.ps1, herdr, prefixes, agent://+task, watch-services, Discord tools via BlueFlame); (5) development pipeline, custom skills, tools for determinism (build wrapper/lock/gates, run_tests.py, evaluate.py --quick, graph.py, static-RAM baseline/check_static_ram, wrapproof, limits.py, flash tools, backlog CLI, watch/discord tools, bench scripts, ledger); (6) review of the coordinator role + what can be better + what we concretely do about it now. Owner Claude-docs; milestone 2.0.5 or none; priority high.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/process/agentic-setup.md and agentic-setup.html cover the six scope points, with roles, tools and an honest evaluation + concrete improvements.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 18:04 OMP-Coordinator team message (Robert DM 1588618685172416713): new working rules in coordinator-runbook.md + _comms/collaboration_rules.md - direct omw msg between roles allowed (cc coordinator on outcomes, not every exchange); bench quiet is hard (marker BENCH_QUIET); one source for open questions to Robert (_comms/open_asks_robert.md) and priorities (_comms/coordinator_board.md); role matrix primary/standby in agentic-setup (this task), duplicates only on request / read-only; fact-check with source or 'unconfirmed' + DM id; WIP max 2 firmware tracks + 1 dashboard track.

2027-01-01 18:05 scope extension (OMP-Coordinator): also docs/process/agentic-workflows.md factual corrections (pipeline, outdated beta/stable times); explicitly 'certain roles may communicate directly' + 'coordinator discusses changes openly with the agents' (Robert DM 1588618685172416713, 19:03) + the 7 working rules; coordinator_board.md exists now (OTGW-field-data/_comms/coordinator_board.md).

Claude-docs, AC1: the six points and the scope extension are in agentic-setup.md (news since 21 December, roles and duty matrix, who may talk to whom, evaluation, tools between agents, pipeline with skills and scripts, coordinator review with a status per change), in short form in agentic-setup.html; agentic-workflows.md has the corrected release times and order. agentic-setup-geek.html only says that it shows 21 December 2026.

Evidence: 85 links and anchors in the four pages, 0 broken (the check goes red when a heading is renamed). All 27 Mermaid diagrams rendered. HTML page rendered in headless Chrome at 1280 and 375 pixels: 11 cards, 10 roles around the flame, no console messages; after that only table text and one note changed. evaluate.py --quick 0 failed, test_docs_no_em_dash OK. Not checked: the pages as GitHub shows them.

2027-01-01 18:26 after-bench correction round (OMP-Coordinator): contradictions noted by Claude-docs in the docs table (who pushes, who updates tasks, beta test 15 vs 60 min); also private-DM quotes are out of current task notes but remain in git history (deliberately not in the public text).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Both pages describe the state of 1 January 2027. AC1: covered by the parts and the evidence named in the notes. Each improvement is marked as a lock, in use, an agreement, or a proposal that is not decided. Follow-up: TASK-4040 (session-roles). The geek page and the overview plate still show 21 December 2026 and say so.
<!-- SECTION:FINAL_SUMMARY:END -->
