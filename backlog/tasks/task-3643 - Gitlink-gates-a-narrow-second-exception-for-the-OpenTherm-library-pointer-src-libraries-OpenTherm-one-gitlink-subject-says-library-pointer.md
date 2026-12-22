---
id: TASK-3643
title: >-
  Gitlink gates: a narrow second exception for the OpenTherm library pointer
  (src/libraries/OpenTherm, one gitlink, subject says 'library pointer')
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T14:34:07Z'
updated_date: '2026-12-21T14:46:50Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3634000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert approved a pointer move of the OpenTherm library (his words, typed in the otgw-dev session, read back by the coordinator 2026-12-21: "ja, ik ben akkoord met het verzetten van de verwijzing"). Today the gitlink rules allow only the register pointer docs/sat/decisions: scripts/check_push_hygiene.py check_commit() (the CI range run in .github/workflows/push-hygiene.yml) and scripts/check_push_gate.py check_gitlink() (pre-push) refuse the library pointer, and pre-commit section 0 (check_push_hygiene.py --staged) refuses every staged gitlink unless OTGW_GITLINK_ALLOW=1. Wanted: a narrow second exception in both range checks: path exactly src/libraries/OpenTherm, exactly one gitlink line in the commit, and the subject contains the words 'library pointer'. Everything else stays refused: any other submodule, two gitlinks, the library path without the words, the words without the path. Lands before the firmware push that needs it. No src/ change, so no prerelease bump.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 check_push_hygiene.py check_commit() and check_push_gate.py check_gitlink() allow exactly one gitlink line at src/libraries/OpenTherm when the subject contains 'library pointer'; the register rule is unchanged
- [x] #2 Refused on the old and the new scripts: another submodule path, two gitlinks in one commit, the library path without the words, the words without the library path
- [x] #3 Tests: the allowed case is red on the old scripts and green on the new; every refused case is red on both
- [x] #4 pre-commit section 0 and commit-msg pass 0 are checked and the result stated (changed or why not)
- [x] #5 .githooks/README.md documents the library pointer exception
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 otgw-docs. Lines opened on origin/dev e1c90460d: check_push_hygiene.py check_commit() :110-112 (register only, subject 'register pointer', no count), run_staged() :152 (any staged gitlink refused unless OTGW_GITLINK_ALLOW=1); check_push_gate.py check_gitlink() :85-92 (exactly one line and docs/sat/decisions); .githooks/commit-msg pass 0 :39-52 checks only docs/sat/decisions; check_prerelease_bump.py :45-47 counts a path under src/libraries/ by --name-only, so a library pointer commit needs its own bump. The real submodule path is src/libraries/OpenTherm (.gitmodules line 5, git ls-tree HEAD: 160000 e150abfa).

2026-12-21 follow-up (coordinator's order, text only, no behaviour): the push_check.py summary line now says 'the gate allows only the register or the library pointer', and the comment in .githooks/pre-push check 5 names the library pointer. bash -n .githooks/pre-push: syntax OK; tests/test_push_check.py Ran 11 OK.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Both range checks now allow a second pointer: src/libraries/OpenTherm, only as the one gitlink line of the commit and only with 'library pointer' in the subject (case ignored); the register rule is unchanged. AC1: scripts/check_push_hygiene.py check_commit() (LIBRARY constant, len(links) == 1 and the words) and scripts/check_push_gate.py check_gitlink() (one line, LIBRARY, subject read only for that case). AC2 and AC3: new tests, 6 in tests/test_push_gate.py and 5 in tests/test_push_hygiene.py. On the old scripts: test_push_gate 'Ran 34 ... FAILED (failures=2)' (the two allowed cases), test_push_hygiene 'Ran 21 ... FAILED (failures=2)' (the allowed case, and the no-bump case that must show only the bump finding); every refused case (other submodule, prefix OpenTherm2, two gitlinks with both sets of words, path without the words, words without the path) was already refused. On the new scripts: 'Ran 34 ... OK' and 'Ran 21 ... OK'. Six mutants each turned their named test red (drop the count, drop the words, drop the path, words always true, prefix match, any-line match), originals restored. Neighbour tests: test_prepush_bump_check Ran 15 OK, test_push_check Ran 11 OK; evaluate.py --quick Failed 0, Health Score 100.0%. AC4: pre-commit section 0 is unchanged: it runs before the message exists, so it cannot read the subject; the library pointer commit sets OTGW_GITLINK_ALLOW=1 for that one commit, like the register commit, and the two range checks enforce the words. commit-msg pass 0 is unchanged: it only checks docs/sat/decisions (.githooks/commit-msg:43), read in code, not run. AC5: .githooks/README.md, the pre-commit section and the fifth pre-push check. Not verified: a real library pointer commit through the hooks and the CI workflow; the first one is otgw-dev's firmware commit. A 200-commit false-positive run was not needed: the change only allows more, so it cannot add a finding. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
