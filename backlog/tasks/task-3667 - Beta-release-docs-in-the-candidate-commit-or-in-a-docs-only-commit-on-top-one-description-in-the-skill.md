---
id: TASK-3667
title: >-
  Beta release docs: in the candidate commit or in a docs-only commit on top,
  one description in the skill
status: Done
assignee: []
created_date: '2026-12-21T23:24:52Z'
updated_date: '2026-12-22T00:01:50Z'
labels:
  - release
  - docs
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3653000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
beta-release-2x contradicts itself. Lines 104 to 105 say the release docs go into the candidate commit and "no docs-only release commit on top of the candidate". Line 373 says to push the docs-only release commit, and line 429 calls that "the normal case". The changelog row of 2026-11-27 also names a docs-only commit at T-75. In practice 15 of the 16 beta tags from 2026-11-29 to 2026-12-21 are on a docs-only commit; beta.706 is another (tag on 08cfeaf27, docs(release)). scripts/beta_publish.py supports both through --build-commit.

Robert decides. Options:
A. In the candidate commit, before the build. The tag is on the commit of the binary, but the text must be ready before the soak starts and cannot hold the soak result.
B. In a docs-only commit on top, with the tag there and the soaked binary as the asset. The tag and the githash in the binary differ.

Recommendation: B. It is the practice, the notes can state the soak result, and buildledger.py accepts a commit without a firmware difference as the same binary (TASK-3358).

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F25) and chapter 14 (P21, question 6). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes
- [x] #2 beta-release-2x describes one route in Phase 0, 2, 4 and 6; the other route is gone from the text
- [x] #3 The T-75 wording in docs/process/directive-changelog.md matches the choice
- [x] #4 With option B: the skill says that the asset is the soaked binary and names the sha256 check of beta_publish.py as the proof
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F25 B, a docs-only commit on top of the soaked binary.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Phase 0, 2, 4 and 6 describe one docs-only commit on top of the soaked candidate. Consequence written down: that commit gets its push slot before the next firmware push, because beta_publish.py refuses a firmware difference between the two.
<!-- SECTION:FINAL_SUMMARY:END -->
