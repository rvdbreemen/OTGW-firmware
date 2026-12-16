---
id: TASK-3466
title: >-
  Soak 15 min for small changes, 1 h otherwise: a definition of small for Robert
  to check, the beta-release-2x skill text and the ledger line format
status: To Do
assignee: []
created_date: '2026-12-16T12:23:47Z'
updated_date: '2026-12-16T21:07:31Z'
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
- [ ] #2 The beta-release-2x skill text changes: the soak levels paragraph names the 15 min level for small changes with Robert's words of 2026-12-16 next to his words of 2026-11-25 (both stay quoted; the later one wins for small only). Evidence: the diff of the skill file. The same paragraph states the upper bound: The cap is 60 minutes for every validation run, also for the stable candidate (Robert, interactive 22:06: "A / altijd 60 min"); anything longer is read from remote telemetry of tester units as a TASK-3482 field row (F1 for the stable condition: no restart, no REST 503, largest block >= 8192 B).
- [ ] #3 The ledger line format (scripts/buildledger.py, rule in docs/guides/agent-build-and-bench.md) gets a field for the soak class (small or full) and the reason for small, so that a soak line that claims small without its reason is refused by check_for_publish. Red then green: a 15 min soak line without the class and reason is refused, with them it passes, and a 15 min soak line for a change that the definition does not call small is refused. Evidence: commands and exit codes.
- [ ] #4 A worked example from a real past change of each class is listed with its diff stat, so Robert can see where the line falls (one that would be small, one that would not). Not known today: how many of the recent beta changes would have been small.
- [ ] #5 The Final Summary states what was NOT verified and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16, Robert's answer on the definition of small, interactive in the coordinator session (no clock time), his words verbatim: "Ja, zoals voorgesteld (Recommended)". Read as relayed by the coordinator: small = web UI data files in data/, docs, tests and translations, plus the version bump; anything that touches boot, WiFi, MQTT, heap, the filesystem, OTA or the PIC link stays at 1 h; the last full 60 min soak is the reference build; and the AC text must state that the hourly timer (the block after 3600 s uptime) is NOT exercised by a 15 min soak. The earlier draft clause 'or a SAT calculation without boot, network, memory or storage path' is not in this reading and is dropped from the text; if Robert's question held it, the coordinator says so. The draft text is in the beta-release-2x skill and the build guide on lane/arch-process, local, not pushed. The ledger-format code change (class and reason field, check_for_publish) is not in that text and stays for the developer. Agent: Claude (otgw-architect), 2026-12-16.

Robert, 2026-12-16: (1) interactive 21:40, relayed by the coordinator in his own wording, NOT verbatim: no validation run longer than 60 minutes, shorter is fine, anything longer is taken from remote telemetry field data; (2) interactive 21:55, verbatim: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry. Dus stop daarmee in AC's. Verder kort de ACs in naar 60min, en kijk wat er al gedaan is."; (3) interactive 22:06, answer to "always, or an exception for the stable candidate?": "A / altijd 60 min". On that instruction the architect edited the soak-rule AC(s) so they carry the cap (old text kept in git history). No AC ticked.
<!-- SECTION:NOTES:END -->
