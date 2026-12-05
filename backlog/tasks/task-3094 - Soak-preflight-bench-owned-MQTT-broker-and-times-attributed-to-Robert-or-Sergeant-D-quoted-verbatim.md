---
id: TASK-3094
title: >-
  Soak preflight: bench-owned MQTT broker, and times attributed to Robert or
  Sergeant D quoted verbatim
status: Done
assignee: []
created_date: '2026-11-26T05:56:00Z'
updated_date: '2026-12-05T07:39:00Z'
labels:
  - docs
dependencies: []
ordinal: 1161000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Docs-only. (1) Soak preflight: mqttconnected=true against bench-owned otgw-bench-mqtt before the soak clock, counted PASS criterion >= 99 percent of health samples, switch rule (Robert DM 1575388089852108851). Evidence: overnight soak 0 of 247 samples connected (_retro/2026-11-26.md finding 3). (2) discord.md rule: attributed times, dates and numbers quoted verbatim with message id (Robert DM 1575388608725000225).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 agent-build-and-bench.md soak section and beta-release-2x Phase 3 carry the MQTT preflight and the 99 percent criterion
- [x] #2 .claude/rules/discord.md carries the verbatim-quote rule
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: docs/guides/agent-build-and-bench.md:146 carries the soak preflight (bench-owned MQTT broker, Robert DM 1575388089852108851) and the 99 percent criterion; .claude/skills/beta-release-2x/SKILL.md Phase 3 carries MQTT preflight and PASS criterion (git grep 99 percent: 1 hit in each file). AC2: .claude/rules/discord.md:35 carries the verbatim-quote rule (DM 1575388608725000225). Re-verified 2026-12-05 on origin/dev by reading the lines.
<!-- SECTION:FINAL_SUMMARY:END -->
