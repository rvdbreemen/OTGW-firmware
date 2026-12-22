---
id: TASK-3611
title: >-
  Gate hygiene: retire the duplicate push hygiene script or allow-list its
  fixtures
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-20T11:59:11Z'
updated_date: '2026-12-22T12:08:28Z'
labels:
  - tooling
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3605000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3460 added scripts/check_push_hygiene.py and tests/test_push_hygiene.py, a second hygiene check beside scripts/check_push_gate.py. Both files hold the gate patterns as fixtures and are refused by the gate on the 200-commit run (commit 0f7d16879, dash and IPv4 hits). Options: (A, recommended) retire the duplicate script and its test, since scripts/push_check.py and the pre-push hook now use the one gate; (B) add both paths to the ALLOW list of check_push_gate.py with the reason. Option B relaxes a gate, so it needs the maintainer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Maintainer decision recorded in the notes: retire the duplicate (A) or allow-list the two paths (B)
- [ ] #2 The chosen option is done and a 200-commit run shows no hit from those two files
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
