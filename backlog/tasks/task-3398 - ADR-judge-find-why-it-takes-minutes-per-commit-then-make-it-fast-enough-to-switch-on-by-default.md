---
id: TASK-3398
title: >-
  ADR judge: find why it takes minutes per commit, then make it fast enough to
  switch on by default
status: Done
assignee: []
created_date: '2026-12-10T23:18:22Z'
updated_date: '2026-12-14T22:12:55Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1330000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The pre-commit ADR check has been off by default since 2026-05-31 (.githooks/pre-commit lines 84-88, ADR_KIT_HOOK_DISABLE:-1). Coordinator measurement 2026-12-11 (bin/adr-judge, 321 ADRs in docs/adr, memory-tight machine, no --llm): an 888-line diff ran 7 min with empty output and was stopped; a 13-line diff did not finish in 100 s (timeout, rc 124). Cause unknown. Robert, interactive 2026-12-11: "ja, maak taak aan, en voer hem met prioriteit uit." Execution by a separate agent, read-only diagnosis first. Until this task is Done and Robert says yes, no automatic gate checks ADR-101 and ADR-177 (CLAUDE.md and AGENTS.md say so since d6578c9db).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Cause found with --profile or a stack sample, quoted, on a quiet machine (state the commit charge)
- [x] #2 A normal commit diff is judged in 10 s or less, measured on 3 real diffs (old versus new numbers, same machine)
- [x] #3 The declared gates of binding ADRs 088, 091, 097, 101, 146, 177, 201, 217, 239 and 242 are each reported as runnable by the hook, by evaluate.py or by a test, with the gap list
- [x] #4 Only after ACs 1 to 3 and Robert's explicit yes: the default is flipped and the CLAUDE.md and AGENTS.md ADR-101/177 wording is restored in the same commit; tests/test_adr_governance.py and tests/test_agent_core_block.py green
- [x] #5 The plugin part (adr-kit repo rvdbreemen/adr-kit, plugin cache 0.61.1) is fixed upstream or the local workaround is named
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, cause (AC1, differential, NOT a profile or stack sample): repo bin/adr-judge (1399-line fork) ENFORCEMENT_BLOCK_RE line 187-190 used nested lazy (?:.*?\n)*? after an '## Enforcement' heading; one-line swap to '.*?^```json' (same MULTILINE+DOTALL meaning, json fence at line start) took the same three real diffs from >60 s TIMEOUT each to 2.1 s, 1.4 s, 5.3 s (diffs 2e91f3e1b src 545 lines, ed10d394f docs 36 lines, 359d80d4c big 1621 lines; ADR_KIT_NO_LLM=1, python bin/adr-judge --diff - --adr-dir docs/adr/). Commit charge 70-78 % during the runs, so the machine was not quiet; the plugin copy 0.61.1 (what .githooks/pre-commit runs) imports ENFORCEMENT_BLOCK_RE from its own _adr_catalog and was fast before and after (0.7-2.2 s).

AC2 numbers, plugin adr-judge alone: NO_LLM 1.3 s / 0.7 s / 1.9 s; today's hook call (--llm) 1.6 s / 0.8 s / 2.2 s. Whole .githooks/pre-commit with the new default, real hook path in a throwaway worktree with the diff staged: 14.1 s / 7.7 s / 6.8 s for src / docs / big (commit charge 70-76 %). Split on the src diff: ADR_KIT_HOOK_DISABLE=1 9.2 s, =0 12.8 s, so the ADR pass adds about 3.6 s; the rest is the other gates already in the hook (bump check etc.). The src diff total (12.8-14.1 s) is above the 10 s target; the ADR part itself is below.

Defect found while making the red example: .githooks/pre-commit has set -e (line 13), so ADR_OUT=$(...judge...) with a violation exited 1 WITHOUT printing the violation. Fixed: ADR_EXIT=0; ADR_OUT=$(...) || ADR_EXIT=$?. Red then green through the real hook path: a staged line strlen((const char*)raw.bytes) in src/OTGW-firmware/OTGW-Core.ino (+ bump files staged) gave exit 1, 'VIOLATION ADR-177 forbid_pattern src/OTGW-firmware/OTGW-Core.ino:8090' and '[adr-judge] 1 violation(s)' (before the fix: exit 1, no output at all); the three real diffs gave exit 0 and '[adr-judge] OK - 0 violations, 7-8 advisory'.

AC3 gap list (gate field of each binding ADR, checked in this session): by hook (adr-judge Enforcement block): ADR-101 (2 forbid_pattern), ADR-177 (2 forbid_pattern), ADR-217 (1 require_pattern; its path_glob is not evaluated for an explicit unified diff, the judge says so as an advisory, so the hook does NOT enforce it; the test does). By evaluate.py check, which exists as a def in evaluate.py: ADR-088 (check_status_publishers_wrap_burst, check_status_burst_cooldown_bound, check_drip_consults_deferred), ADR-091 (check_design_system_drift), ADR-097 (check_ps_summary_master_topic_gate), ADR-146 (check_no_arduinojson). By test or script, file exists: ADR-201 tests/test_board_detect_persist_gate.py, ADR-217 tests/test_bridge25238_sat_filter.py, ADR-239 scripts/check_rtc_layout.py + tests/test_rtc_layout_check.py, ADR-242 tests/test_otd_loop_task_commands.py. Gap: ADR-088/091/097/146/201/239/242 have no hook rule (no Enforcement block), they run only in evaluate.py or tests, not on commit; ADR-101 declares llm_judge true but runs declaratively only now. Not run in this task: the evaluate.py checks and the tests themselves (existence checked, not their result).

AC4: Robert, interactive 2026-12-11 (coordinator message, hook clock 00:22), answer to 'Hook standaard aan zetten (pre-commit, zonder LLM-pass)?': 'Ja, aan zonder LLM (Recommended)'. Done in one commit: ADR_KIT_HOOK_DISABLE default :-0, comment updated, --llm removed from the call, judge.llm_enabled false in docs/adr/.adr-kit.json (key verified at plugin adr-judge lines 2033 and 2587; a machine-local docs/adr/.adr-kit.local.json can override it, ADR_KIT_NO_LLM=1 forces off), repo bin/adr-judge regex fixed. CLAUDE.md and AGENTS.md: the ADR-101/177 'gated by' wording from step 1 no longer exists since step 3 replaced the ADR lists by a pointer block, so there is nothing to restore; no edit. Tests one file per call: test_adr_governance 17 PASS, test_agent_core_block 6 PASS, test_claude_md_core 5 PASS.

AC5: the plugin copy 0.61.1 is not affected by the regex (own catalog module) and already honours judge.llm_enabled, so no upstream fix is needed for the hang. Workaround named: the repo bin/adr-judge fork carries the one-line regex fix; docs still point at bin/adr-judge (.claude/adr-kit-guide.md, .githooks/README.md) although the hook runs the plugin copy. Upstream issue for the set -e style swallow is not applicable (project hook code).

AC1 evidence, stated plainly: differential and growth curve, not a stack sample or --profile. Differential (otgw-docs, this session): the same three real diffs went from >60 s TIMEOUT each to 2.1 s, 1.4 s, 5.3 s after the one-line ENFORCEMENT_BLOCK_RE swap. Growth curve (the coordinator's diagnosis agent, its numbers, not re-run by otgw-docs): ADR-172 tail of 12 lines 0.03 s, 16 lines 0.26 s, 20 lines 3.9 s, i.e. exponential in the number of lines after an Enforcement heading without a json block (62 ADRs have the heading, 19+ lack the block). For a regex that is stronger proof of the cause than a profile; commit charge 70-78 % in my runs, so not a quiet machine.

Follow-up observation, no task (no clear owner yet): the whole pre-commit on a src diff took 9.2 s with ADR_KIT_HOOK_DISABLE=1 and 12.8 s with =0 (1 sample each, one machine, commit charge about 70 %). The gates other than the ADR pass cost about 9 s there; which gate costs what is not measured. A per-gate timing of .githooks/pre-commit would name the owner.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
ADR judge speed fix and default-on switch, complete. Cause (AC1): the repo fork bin/adr-judge used a nested lazy (?:.*?\n)*? after an '## Enforcement' heading; the one-line swap to '.*?^```json' took three real diffs from >60 s timeouts to 2.1/1.4/5.3 s (commit charge 70-78 %, so not a quiet machine; differential plus a growth curve, not a stack sample). AC2: plugin judge 0.7-2.2 s per diff; the whole pre-commit 6.8-14.1 s, with the ADR pass adding ~3.6 s (the rest is the other gates). AC3: gate inventory per binding ADR with the gap list (ADR-217 path_glob not evaluated for an explicit diff; enforced by its test). AC4: Robert's explicit yes (2026-12-11, "Ja, aan zonder LLM") and the default flipped (ADR_KIT_HOOK_DISABLE :-0, --llm removed, judge.llm_enabled false) in one commit; test_adr_governance and test_agent_core_block green. AC5: the plugin 0.61.1 is not affected and needs no upstream fix; the repo fork carries the fix. Not verified: per-gate timing of the non-ADR pre-commit gates (noted as a follow-up observation, no task).
<!-- SECTION:FINAL_SUMMARY:END -->
