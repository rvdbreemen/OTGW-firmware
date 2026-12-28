---
id: TASK-3926
title: >-
  Agents as peers: run every role as its own top-level OMP session
  (agent://peers) with the coordinator as peer
status: To Do
assignee: []
created_date: '2026-12-28T21:59:41Z'
updated_date: '2026-12-28T22:00:14Z'
field_updated_at:
  content: '2026-12-28T22:00:14.659Z'
labels:
  - infra
  - tooling
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 3880000
workflow_history:
  - at: '2026-12-28T21:59:47Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, CLI 2026-12-28 22:59, verbatim: "Zet een taak klaar om het om te bouwen naar losse OMP sessies zodat de agents elkaars peer worden."

Context: the Claude setup was 10 separate agent sessions with coordination between them. Now launch-session.ps1 starts ONE coordinator session and launches the workers as task subagents (task tool, maxConcurrency 1), so everything lives under and returns into the coordinator and workers are not peers.

Current state (verified on 2026-12-28):
- %USERPROFILE%/.omp/agent-restart/launch-session.ps1 starts omp with --session-id 69bc2268-..., --agent-name otgw-coordinator, --config omp-restart.yml, --append-system-prompt coordinator-system.md and the recovery prompt.
- config.json holds rolesPath (%USERPROFILE%/.claude/agent-restart/roles.json), coordinatorSessionId, defaultAgentDir, knowledgeBankVault and the mutex names.
- restart-omp.ps1 and daily-restart-omp.ps1 restart the coordinator; sync-omp-agents.ps1 syncs the role models (aliases now @default).
- The coordinator tool list includes task and wait; workers have their own context and model but are children of the coordinator session.
- OMP CLI supports separate processes and sessions: omp --session-id <id> --cwd <dir> --agent-name <slug> --thinking <level> --config <overlay> --only-mcp <...> --tools <...> --append-system-prompt <role prompt> <startup message>; cross-instance messaging works via agent://peers, agent://<pid> (main agent) and agent://<pid>/<id> (subagent), read and write in any folder.

Target: every long-lived role (dev, bench-tester, docs, architect, webui, blueflame, dashboard, release, coordinator) runs as its own top-level OMP session with its own session id, agent name, role prompt, model and thinking level from roles.json and its own worktree; short analysis work stays allowed as task subagents (hybrid). The coordinator coordinates the peers via peer messages (agent://<pid>) instead of spawning tasks for the peers, and remains one of the peers.

Needed work: extend launch-session.ps1 with a role loop (skip the coordinator entry; start each role with its own session id, cwd, agent name, tools and role prompt); config.json gets a role session-id map and an enabled flag; a supervisor or watchdog starts all roles, restarts crashed peers, enforces exactly one live session per role (lease/mutex like the coordinator live mutex and Test-OmpLease) and keeps all OMP processes within the laptop commit-charge and RAM limits (measure 10 processes); role worktrees policy (one writer per checkout; role dirs in roles.json); a durable mailbox fallback (files) for when a peer is down; updates to coordinator-system.md, coordinator-reboot.md, the runbooks and the role prompts to use peer messaging instead of task spawn for peers; a rollback path to the current task-subagent setup.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design and the launcher/config change are written and reviewed: launch-session.ps1 role loop, config.json role session-id map and enabled flag, role worktree policy, and the lease or mutex for one live session per role
- [ ] #2 All roles start as top-level OMP sessions via the supervisor with one session per role, each with its own session id, agent name, role prompt, model and thinking level from roles.json; short analysis as task subagents still works
- [ ] #3 Peer messaging is proven coordinator<->peer and peer<->peer, including after a coordinator restart (agent://peers, agent://<pid>)
- [ ] #4 Crash of one peer is restarted by the supervisor without duplicate sessions (lease/mutex), proven by killing one peer
- [ ] #5 Memory and commit charge are measured with all roles running (10 OMP processes) and stay within the laptop limits
- [ ] #6 Coordinator-system.md, coordinator-reboot.md, the runbooks and the role prompts use peer messaging instead of task spawn for peers, and are consistent
- [ ] #7 A durable mailbox fallback (files) exists for when a peer is down, proven by a message sent while a peer is stopped and delivered when it starts
- [ ] #8 Rollback to the current task-subagent launch is tested and documented
- [ ] #9 End-to-end try with two peers first, then the full team
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Source and references read on 2026-12-28: %USERPROFILE%/.omp/agent-restart/launch-session.ps1, config.json, restart-omp.ps1, daily-restart-omp.ps1, sync-omp-agents.ps1, coordinator-system.md, coordinator-reboot.md; roles in %USERPROFILE%/.claude/agent-restart/roles.json and handoff/; the repo rules in AGENTS.md (one build at a time, worktrees) and limits.json. OMP peer addressing: agent://peers lists peers in this folder, agent://peers?all every folder's, agent://<pid> is one main agent, agent://<pid>/<id> its subagent (read and write, any folder). Open design points for the implementer: session-id allocation and stability (fixed session id per role from config.json, so a restart resumes the same role session); which role keeps the coordinator session id; how the supervisor knows a peer is down (process handle, heartbeat, or lease on a per-role mutex); how a peer receives a mailbox message after a cold start; how MCP tools are limited per role (--only-mcp, --tools) so 10 sessions do not load every MCP server; and how the laptop commit-charge limit (statewatch limits) is checked when all roles run. Not implemented here; this task is the preparation only.
<!-- SECTION:NOTES:END -->
