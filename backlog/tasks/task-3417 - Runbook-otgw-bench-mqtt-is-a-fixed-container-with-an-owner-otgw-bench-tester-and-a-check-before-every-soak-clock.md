---
id: TASK-3417
title: >-
  Runbook: otgw-bench-mqtt is a fixed container with an owner
  (otgw-bench-tester) and a check before every soak clock
status: To Do
assignee: []
created_date: '2026-12-11T13:48:38Z'
labels:
  - docs
  - bench
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1351000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 14:30 on 2026-12-11 (question 23 of 23, answer batch relayed by the coordinator), picked 'C: vast met eigenaar + check'. The runbook says two things: the broker is started per run and removed afterwards (docs/guides/agent-build-and-bench.md:147 and .claude/skills/beta-release-2x/SKILL.md:241, lines opened on origin/dev 3973d0c24), and it is a fixed container on the NAS with restart unless-stopped (docs/guides/agent-build-and-bench.md:200). Both bench units use the fixed container (reported by the bench-tester). Decision: the fixed container stays, otgw-bench-tester owns it, and before every soak clock starts the unit must report mqttconnected true against otgw-bench-mqtt, not against the production broker. No AC of another task is waived. Docs-only change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The passages that say the bench broker is started per run and removed afterwards (agent-build-and-bench.md:147, beta-release-2x SKILL.md:241 and any other found by grep) are rewritten: otgw-bench-mqtt is a fixed container on the NAS, owner otgw-bench-tester, no start or removal per run
- [ ] #2 The soak preflight says that before every soak clock starts the unit reports mqttconnected true against otgw-bench-mqtt and not against the production broker, and the bench-tester's ledger line names the check
- [ ] #3 The guide and the skill text agree: grep for the bench broker shows no remaining 'removed afterwards'; docs-only commit with a coordinator slot (the files are under docs/ and .claude/)
<!-- AC:END -->
