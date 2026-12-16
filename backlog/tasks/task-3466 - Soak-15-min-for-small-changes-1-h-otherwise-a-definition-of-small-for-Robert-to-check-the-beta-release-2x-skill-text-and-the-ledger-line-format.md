---
id: TASK-3466
title: >-
  Soak 15 min for small changes, 1 h otherwise: a definition of small for Robert
  to check, the beta-release-2x skill text and the ledger line format
status: To Do
assignee: []
created_date: '2026-12-16T12:23:47Z'
updated_date: '2026-12-16T12:34:00Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1376000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided on 2026-12-16, interactive, relayed by the coordinator, his words: "1 uur verkorten voor kleine wijzigingen" and, asked how long, "15 min voor klein". The rule today (.claude/skills/beta-release-2x/SKILL.md lines 56-62): a public beta needs a 60 min soak on the release build (Robert 2026-11-03 and 2026-11-25); his words of 2026-11-25 say that there is no shorter sanity soak for a beta release build. His words of today replace that for small changes only; the 1 h rule stays for everything that is not small. The skill gives a reason for 60 min: the hourly block of OTGW-firmware.ino runs only after uptime 3600 s (a leak in such a block killed 1.x units at 82 min). So a 15 min soak does not run that block: the definition of small must say how the build is proven for it. Not approved and NOT to be written: a rolling soak where bench units follow green CI artifacts. This task creates no code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A definition of small is proposed in the task and checked by Robert, with his own words quoted. The coordinator's draft for him to check: small = web UI data files, docs, tests, translations, or a SAT calculation that has no boot, network, memory or storage path; anything that touches boot, WiFi, MQTT, heap, filesystem, OTA or the PIC link stays at 1 h. The task adds a proposal for the hourly-block point above, for example that small is measured against the last build that finished a 60 min soak (the diff since that build is small), and states what this leaves unproven.
- [ ] #2 The beta-release-2x skill text changes: the soak levels paragraph names the 15 min level for small changes with Robert's words of 2026-12-16 next to his words of 2026-11-25 (both stay quoted; the later one wins for small only). Evidence: the diff of the skill file.
- [ ] #3 The ledger line format (scripts/buildledger.py, rule in docs/guides/agent-build-and-bench.md) gets a field for the soak class (small or full) and the reason for small, so that a soak line that claims small without its reason is refused by check_for_publish. Red then green: a 15 min soak line without the class and reason is refused, with them it passes, and a 15 min soak line for a change that the definition does not call small is refused. Evidence: commands and exit codes.
- [ ] #4 A worked example from a real past change of each class is listed with its diff stat, so Robert can see where the line falls (one that would be small, one that would not). Not known today: how many of the recent beta changes would have been small.
- [ ] #5 The Final Summary states what was NOT verified and names the follow-up task id or none.
<!-- AC:END -->
