---
id: TASK-3040
title: >-
  SAT ground truth: the pinned thermo-nova copy (7beaaf5) is missing from fresh
  checkouts and worktrees
status: Done
assignee:
  - '@claude'
created_date: '2026-11-25T05:09:00Z'
updated_date: '2026-12-06T23:45:18Z'
labels:
  - sat
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1148000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The SAT ground-truth rules name other-projects/SAT-releases-thermo-nova/ at commit 7beaaf531ee99dc74a19ac74f3c06ce7f2922cfb as the read-only local copy. On 2026-11-24 it did not exist in the main checkout (only other-projects/SAT-develop, HEAD 2b01ba65, which is not the pin), and other-projects is a gitignored submodule that fresh worktrees do not carry. A copy with the same file content as the pin sits in the OTGW-other-projects repo. On 2026-11-25 otgw-dev fetched the pin (github.com/Alexwijn/SAT, detached HEAD 7beaaf5) into other-projects/SAT-releases-thermo-nova in the main tree and verified pwm.py:87-97, 106-108, 134, 201, 205 there. Open for Robert: how to make the pinned copy reproducible for every checkout and agent (commit the pinned snapshot into OTGW-other-projects, or a documented one-line fetch recipe in docs/sat/, or a check in evaluate.py that fails when the directory is absent or not at the pin).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Decision by Robert on how the pinned thermo-nova copy is provided
- [x] #2 A fresh checkout can obtain other-projects/SAT-releases-thermo-nova at 7beaaf5 with one documented step, and the agent rule says where to look
- [x] #3 A check (evaluate.py or a test) reports a missing or wrong-commit copy
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-02 otgw-dev. The premise moved: since the SAT ground-truth change of 2026-11-21 and 2026-11-28 the pinned copy 7beaaf5 (SAT-releases-thermo-nova) is history; OTGW-other-projects dropped that folder and the rule now names the reference copy other-projects/SAT-develop/ at the release commit in its UPSTREAM_COMMIT (5.1.0 = 9c2fad9). So AC2 and AC3 are met for SAT-develop, not for 7beaaf5. AC2 evidence: git worktree add of this lane made other-projects/SAT-develop at 9c2fad9a7cdb (UPSTREAM_COMMIT, 5.1.0) by itself through the post-checkout submodule hook (docs/guides/worktrees.md, TASK-1725); the one documented step for an empty folder is now in .claude/rules/navigation.md (git submodule update --init other-projects). AC3 evidence: evaluate.py check_sat_reference_snapshot (sat_reference_findings): PASS when UPSTREAM_COMMIT starts with the commit the rule names, WARN with the init command when the copy is absent, FAIL when it is at another commit or the file is no commit; tests/test_sat_reference_snapshot_3040.py 7 tests green, red on the old evaluate.py (AttributeError no sat_reference_findings); evaluate --quick 91/0. Not done: AC1 is Robert's decision; I took the smallest option (documented step plus check, no snapshot commit). The old thermo-nova parity test (tests/test_sat_classifier_parity.py) still skips with a reason when SAT-releases-thermo-nova is absent; whether that test should follow the new reference is a separate question for the architect. Note: the MAIN dev tree has a stale submodule (+2b01ba65 vs gitlink 206431dc) and is 1168 commits behind origin/dev; new worktrees are fine.

2026-12-02 fixup after the architect read (254d612d9 OK) and the coordinator's decision: in --quick (the push gate) a copy at another commit is a WARN with the 'git submodule update --init other-projects' hint, so a stale submodule in a worktree never blocks an unrelated push; the full run still FAILs it; a missing copy stays WARN; a rule without 'release X.Y.Z = <commit>' stays FAIL in both. evaluate_all() sets self.quick, the check passes it on. Evidence: tests/test_sat_reference_snapshot_3040.py 11 OK; on the committed evaluate.py 4 of the new tests fail (3 errors, 1 failure); evaluate --quick 91/0 (check PASS here); test_evaluate OK.

2026-12-03 21:0x LANDED on origin/dev as 8e9d26b52 (254d612d9, e88bf0e98). tests/test_sat_reference_snapshot_3040.py 11 PASS; evaluate.py check_sat_reference_snapshot: WARN in --quick, FAIL in the full run for a wrong-commit copy; host gates 2026-12-03 evening: python evaluate.py --quick 0 failed. AC1 (Robert's decision how the pinned copy is provided) stays open.

2026-12-06 23:55 otgw-architect: AC1 decided by Robert, interactive 2026-12-06 23:43 (relayed by the coordinator, no DM id), verbatim: 'Dit is een oude referentie verplaatst de referentie naar de nieuwe versie van het SAT component van Alex wijn'. The pinned 7beaaf5 copy is not provided; the reference is the latest Alexwijn SAT 5.x release in other-projects/SAT-develop/ at UPSTREAM_COMMIT (5.1.0 = 9c2fad9), already checked by check_sat_reference_snapshot and tests/test_sat_reference_snapshot_3040.py (8e9d26b52). Recorded as ADR-329 (Proposed, amends ADR-292 decision item 4; acceptance is Robert's). Still open in ADR-329: the skipping pin tests (tests/test_thermo_nova_pin.py, thermo-nova oracle of tests/test_sat_classifier_parity.py, scripts/inspect_sat_reference.py) and the rule/skill edits (diff sent to the coordinator).

2026-12-07 00:20 otgw-architect: ADR-329 ACCEPTED via adr-kit (--changed-by 'Robert van den Breemen'), Robert interactive 2026-12-07 00:02 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03): 'Ja: ADR-329 accepteren + regels aanpassen (Aanbevolen)'. Rule diffs a-c applied: .claude/rules/sat-ground-truth.md:15 and AGENTS.md mirror (thermo-nova-spec.md historical), .claude/rules/navigation.md and AGENTS.md SAT/BLE row (firmware-sat-spec.md + alex-sat-5.1.0-delta.md), .claude/skills/analyze-capture/SKILL.md (citation of our implementation or a recorded decision). No CLAUDE.md edit. tests/test_sat_ground_truth_block.py::test_navigation_rows_point_at_the_spec now requires the new pointers and forbids thermo-nova-spec.md: red on the old rule files (1 failed, 5 passed, 1 skipped), green on the new (34 passed, 1 skipped with the governance/core-block tests). ADR-329 Open Question 1 (retire or repoint tests/test_thermo_nova_pin.py, the thermo-nova oracle of tests/test_sat_classifier_parity.py, scripts/inspect_sat_reference.py) is handed to otgw-dev; its follow-up task id is added here once the backlog create lock (held by another session at 00:12-00:2x) frees.

2026-12-07 00:45 otgw-architect: ADR-329 Open Question 1 follow-up created: TASK-3296 (owner otgw-dev, milestone 2.0.0, priority low): retire or repoint tests/test_thermo_nova_pin.py, the thermo-nova oracle of tests/test_sat_classifier_parity.py and scripts/inspect_sat_reference.py.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: Robert decided (interactive 2026-12-06 23:43, verbatim in the notes) that the pinned 7beaaf5 copy is not provided; the reference is the latest Alexwijn SAT 5.x release, recorded as ADR-329 (Proposed, amends ADR-292 item 4). AC2 and AC3: met for the 5.x snapshot other-projects/SAT-develop/ (8e9d26b52: tests/test_sat_reference_snapshot_3040.py 11 PASS, evaluate.py check_sat_reference_snapshot), as noted 2026-12-02/03. Not done here, tracked in ADR-329 Open Questions: the skipping pin tests (tests/test_thermo_nova_pin.py, thermo-nova oracle of tests/test_sat_classifier_parity.py); the rule and skill wording (diff sent to the coordinator for Robert).
<!-- SECTION:FINAL_SUMMARY:END -->
