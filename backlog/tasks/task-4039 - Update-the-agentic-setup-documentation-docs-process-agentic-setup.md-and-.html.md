---
id: TASK-4039
title: >-
  Update the agentic setup documentation (docs/process/agentic-setup.md and
  .html)
status: To Do
assignee:
  - '@claude-docs'
created_date: '2027-01-01 18:00'
updated_date: '2027-01-01T18:06:00Z'
labels:
  - docs
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 17:58, scope from Robert: (1) developments of the last two weeks: OMP migration + OMP/Claude side by side (roles, handles, Opus 5.6), start-up runbook OMP first (OPSTART-RUNBOOK.md), watches/runbooks/crons, DM dedupe/Q format, release and dashboard process; (2) review the roles and which were added (incl. reviewer, extra dev, bench units, duplicate sessions); (3) honest evaluation of the collaboration + improvement points; (4) inter-agent communication tools (ohmywired/omw CLI, omw-send.ps1, herdr, prefixes, agent://+task, watch-services, Discord tools via BlueFlame); (5) development pipeline, custom skills, tools for determinism (build wrapper/lock/gates, run_tests.py, evaluate.py --quick, graph.py, static-RAM baseline/check_static_ram, wrapproof, limits.py, flash tools, backlog CLI, watch/discord tools, bench scripts, ledger); (6) review of the coordinator role + what can be better + what we concretely do about it now. Owner Claude-docs; milestone 2.0.5 or none; priority high.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/process/agentic-setup.md and agentic-setup.html cover the six scope points, with roles, tools and an honest evaluation + concrete improvements.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 18:04 OMP-Coordinator team message (Robert DM 1588618685172416713): new working rules in coordinator-runbook.md + _comms/collaboration_rules.md - direct omw msg between roles allowed (cc coordinator on outcomes, not every exchange); bench quiet is hard (marker BENCH_QUIET); one source for open questions to Robert (_comms/open_asks_robert.md) and priorities (_comms/coordinator_board.md); role matrix primary/standby in agentic-setup (this task), duplicates only on request / read-only; fact-check with source or 'unconfirmed' + DM id; WIP max 2 firmware tracks + 1 dashboard track.

2027-01-01 18:05 scope extension (OMP-Coordinator): also docs/process/agentic-workflows.md factual corrections (pipeline, outdated beta/stable times); explicitly 'certain roles may communicate directly' + 'coordinator discusses changes openly with the agents' (Robert DM 1588618685172416713, 19:03) + the 7 working rules; coordinator_board.md exists now (OTGW-field-data/_comms/coordinator_board.md).
<!-- SECTION:NOTES:END -->
