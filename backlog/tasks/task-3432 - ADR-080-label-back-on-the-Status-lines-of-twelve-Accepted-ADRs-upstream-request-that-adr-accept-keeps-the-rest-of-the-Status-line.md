---
id: TASK-3432
title: >-
  ADR-080 label back on the Status lines of twelve Accepted ADRs; upstream
  request that adr accept keeps the rest of the Status line
status: Done
assignee:
  - '@claude'
created_date: '2026-12-12T07:39:04Z'
updated_date: '2026-12-12T07:53:03Z'
labels:
  - adr
  - docs
  - governance
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1365000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
adr accept (adr-kit 0.61.1, bin/adr set_status_line) replaces the whole Status line with 'Accepted, <date>.', so the ADR-080 classification sentence (guideline-level, gate or test) went missing on ADR-315, 323, 330, 331, 333, 334, 336, 337, 338, 341, 344 and 347. ADR-080 Gate: the Status line of an Accepted ADR names its gate, a test or a label, checked by PR review. Robert, interactive 2026-12-12, batch 7, option label 'B+C' (OTGW-field-data/_comms/robert_dm_answers_2026-12-12.md): put the label back in one docs commit (like item 9) and ask adr-kit upstream that accept keeps the rest of the Status line. Found by otgw-architect in the ADR-343 readiness check (OTGW-architect-evidence/2026-12-12/adr343-acceptance-readiness.md, finding A).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The Status lines of ADR-315, 323, 330, 331, 333, 334, 336, 337, 338, 341, 344 and 347 carry one ADR-080 classification sentence each again (the sentence they had before adr accept, made true for today), in one docs-only commit; no decision text and no frontmatter changed; strict adr-lint shows no new finding against the parent commit and test_adr_governance passes
- [x] #2 The README bullet header of ADR-330 reads Accepted 2026-12-12 (it said Proposed 2026-12-07 after the accept), and the hand-written README spots of the other eleven carry no stale Proposed; in the same commit
- [x] #3 An upstream request text for adr-kit (accept and the other lifecycle commands keep the rest of the Status line, or offer an option for it) is drafted and shown to Robert via the coordinator; it is sent only after his yes, and its link is recorded in this task
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-12 otgw-architect, lane/architect-adr080-labels on origin/dev db8d9ff6d. AC1: one label sentence appended to each of the twelve Status lines (adr-kit's own Accepted, <date>. kept first). Verbatim the pre-accept sentence where still true: 315, 330, 331, 333, 341, 344 (their tests or ACs are not done yet, so the until/once wording holds). Tense made true: 323 (TASK-3255 Done, tests/test_sat_pwm_pause_3255.py names ADR-323: checked by), 338 and 347 (no test yet: to be checked / to be verified). New, because their Status line never had a label (pre-accept line was Proposed, <date>. only): 334 (tests/test_sat_frost_guard.py names ADR-334: checked by), 336 and 337 (to be checked by the tests named under Verification). Evidence: strict adr-lint 7 gates, base db8d9ff6d vs after: FAIL files 163 and 163, no finding added or removed (only the gate-scan timeout text of ADR-088 and ADR-239 differs, noise); all twelve PASS; adr-doctor --fix-index 0 drift; test_adr_governance PASS 17; em/en dashes added 0.

AC2: README bullet headers ADR-315 (Proposed -> Accepted 2026-12-11), ADR-330 (Proposed 2026-12-07 -> Accepted 2026-12-12), ADR-341 (Proposed 2026-12-11 -> Accepted 2026-12-11); Amended-by lines ADR-315 twice and ADR-341 once to Accepted; two stale acceptance clauses: under ADR-305 'Amended by ADR-323' (Needs Robert's yes -> Robert accepted) and 'Amended by ADR-338' (acceptance after OQ6 -> accepted after OQ6, entry 638). The other hand-written spots of 323, 331, 333, 334, 336, 337 carry no stale Proposed (grep). AC3: draft held for Robert in OTGW-architect-evidence/2026-12-12/adrkit-upstream-request-status-line-DRAFT.md (upstream rvdbreemen/adr-kit); not sent.

2026-12-12 otgw-architect, AC3: Robert answered on the upstream request (interactive, relayed by the coordinator, answers file last line, bare option label): 'Eerst proefaccept, dan indienen'. Repro first, outside any repo: throwaway git repo in the session scratchpad, synthetic ADR-001 (adr new, sections filled, strict lint 7 gates PASS), adr-kit 0.61.1, Python 3.12.9: case 1 Status line 'Proposed, 2026-12-12. Guideline-level: checked by tests/test_example.py, no CI gate.' with status_history -> adr accept --confirm --changed-by Maintainer exit 0, line 'Accepted, 2026-12-12.' (label gone); case 2 extra date, no status_history -> exit 2, refused, nothing changed (#120 guard); case 3 extra date with status_history -> exit 0, line replaced. Output kept in OTGW-architect-evidence/2026-12-12/adrkit-accept-repro-output.md; throwaway repo removed. No duplicate upstream (gh issue search; #120 is a different, closed issue). Body scanned: 0 em/en dashes, no IP, MAC, unit id or name. Filed: https://github.com/rvdbreemen/adr-kit/issues/219 (read back: OPEN, created 2026-12-12T07:51:10Z).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: one ADR-080 classification sentence back on the Status lines of ADR-315, 323, 330, 331, 333, 334, 336, 337, 338, 341, 344 and 347 (verbatim where still true, tense made true for 323/338/347, new for 334/336/337); commit 30a89ddbc on origin/dev; strict adr-lint 7 gates base db8d9ff6d vs after: 163 FAIL files both, no finding added, all twelve PASS; adr-doctor 0 drift; test_adr_governance PASS 17. AC2: README headers of ADR-315, 330, 341, three Amended-by lines and two stale acceptance clauses under ADR-305 corrected in the same commit 30a89ddbc, read by the coordinator. AC3: Robert's 'Eerst proefaccept, dan indienen' (bare option label, interactive, relayed by the coordinator); reproduced on a synthetic ADR in a throwaway repo (accept exit 0, label dropped; #120 guard refuses only without status_history), then filed https://github.com/rvdbreemen/adr-kit/issues/219. No waiver. Follow-up: none in this repo; the upstream fix is tracked by issue 219.
<!-- SECTION:FINAL_SUMMARY:END -->
