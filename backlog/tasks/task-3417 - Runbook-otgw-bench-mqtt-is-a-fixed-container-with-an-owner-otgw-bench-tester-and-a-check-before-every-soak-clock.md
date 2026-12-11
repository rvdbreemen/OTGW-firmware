---
id: TASK-3417
title: >-
  Runbook: otgw-bench-mqtt is a fixed container with an owner
  (otgw-bench-tester) and a check before every soak clock
status: Done
assignee: []
created_date: '2026-12-11T13:48:38Z'
updated_date: '2026-12-11T13:59:11Z'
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
- [x] #1 The passages that say the bench broker is started per run and removed afterwards (agent-build-and-bench.md:147, beta-release-2x SKILL.md:241 and any other found by grep) are rewritten: otgw-bench-mqtt is a fixed container on the NAS, owner otgw-bench-tester, no start or removal per run
- [x] #2 The soak preflight says that before every soak clock starts the unit reports mqttconnected true against otgw-bench-mqtt and not against the production broker, and the bench-tester's ledger line names the check
- [x] #3 The guide and the skill text agree: grep for the bench broker shows no remaining 'removed afterwards'; docs-only commit with a coordinator slot (the files are under docs/ and .claude/)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, docs-only commit with the coordinator's slot (message of the same day). The replacement text is the bench-tester's (OTGW-field-data/_bench_tools/TASK-3417_runbook_text.md, sections 1 to 3), pasted by otgw-docs with two changes: the NAS address is left out of the new text (the Bench broker paragraph of the guide carries it), and the phrase 'never stopped or removed afterwards' became 'no run starts it and no run stops or removes it' so that the grep of AC3 finds nothing. Robert's words are quoted as 'interactive 14:30' with the batch return time of questions 18 to 23; the harness gives no per-answer minute.

Changed: docs/guides/agent-build-and-bench.md (the Soak preflight bullet, six lines becoming one paragraph; one sentence in the Bench broker paragraph: fixed container, owner otgw-bench-tester, nobody stops, removes or recreates it) and .claude/skills/beta-release-2x/SKILL.md (the MQTT preflight and PASS criterion paragraph, found by text because the line numbers moved to 146 and 240). The guide and the skill now say the same: the container runs all the time, the bench-tester owns it, and before every soak clock starts each unit under soak must report mqttconnected true against it and not against the production broker, checked with soak_mqtt_preflight.py, the result as a bench line in the build ledger.

Left unchanged and possibly stale, not verified by otgw-docs: the Bench broker paragraph still says 'since 2026-11-21 01:27' while the bench-tester's notes say the container has run since 2026-11-26, and it names two bench units by their old list. The bench-tester also did not look on the NAS for a scheduled job that starts or removes the container (section 6 of his text); nothing on the NAS was changed or read by otgw-docs.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the two passages that said the bench broker is started per run and removed afterwards (agent-build-and-bench.md Soak preflight bullet, beta-release-2x SKILL.md MQTT preflight paragraph) are rewritten; evidence: git diff of this commit, and grep -c for 'removed afterwards|started per run|started for this run' on both files returns 0 and 0 (run this session). AC2: the guide and the skill say that before every soak clock starts each unit reports mqttconnected true against otgw-bench-mqtt and not against the production broker, name the check script and say the bench-tester puts the result in the build ledger as a bench line; evidence: the same diff. AC3: guide and skill agree (same owner, same check, same ledger line); docs-only commit under the coordinator's slot; 0 dashes on the added lines. Not verified by otgw-docs: soak_mqtt_preflight.py was not run by me (it reads the settings endpoint of a bench unit, which holds secrets); its result is the bench-tester's in section 4 of his text file (both bench units PASS, red on an unreachable host and on three synthetic wrong-broker cases; the wrong broker on a real unit was not tried, by his own statement). Nothing on the NAS was inspected. Waiver: none.
<!-- SECTION:FINAL_SUMMARY:END -->
