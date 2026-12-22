---
id: TASK-3666
title: 'Soak rule: one text for a public beta, with the waiver as a named exception'
status: Done
assignee: []
created_date: '2026-12-21T23:24:48Z'
updated_date: '2026-12-22T00:01:39Z'
labels:
  - release
  - process
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: high
ordinal: 3652000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The beta-release-2x skill says three things about the soak of a public binary: line 88 "takes 60 min and nothing else", line 97 "No soak waiver", and Phase 4 describes --soak-waiver (TASK-3636, 2026-12-21). beta.694 and beta.706 both went out that day after 15 minutes on Robert's words. The hourly block after 3600 s does not run in 15 minutes, which is why 60 was the minimum. The third contradiction, the 24 hour soak in /release-2x, was solved by TASK-3656.

Robert decides. Options:
A. 60 minutes for every public binary; shorter only with Robert's words quoted per release. This is what the script does now.
B. 15 minutes as the standard for betas, 60 for the stable release. The hourly block then runs on the bench for no beta before it is published.
C. 60 minutes without exception, and --soak-waiver is removed. An urgent fix always waits an hour.

Recommendation: A. It follows "altijd 60 min" (2026-12-16) and the option added since. Two shortened soaks in one day show how quickly an exception becomes a habit; the notes of beta.706 report low memory at 5 of 8 starts of one unit, which a 15 minute soak does not follow over time.

The label needs-maintainer-ok keeps the auto-advance away from this task until he has chosen.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F31) and chapter 14 (P27, question 8). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Robert's choice is quoted in the notes
- [x] #2 The beta-release-2x skill has one description of the soak of a public binary; lines 88 and 97 and Phase 4 agree with it and with scripts/beta_publish.py
- [x] #3 With option A: the text says that a shortened soak is stated in the release notes and which later evidence covers the hourly block
- [x] #4 docs/process/directive-changelog.md has the row
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in a Cowork session, 2026-12-22 (read between 00:43 and 00:46): "Voer uit zoals jij voorstelt." He answered a table that named this choice: F31 A, 60 minutes, shorter only with his words per release.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
One rule in the beta skill: 60 minutes, shorter only with his words for that release through --soak-waiver, stated in the notes, with a row in TASK-3482. The sentences "takes 60 min and nothing else" and "No soak waiver" are gone.
<!-- SECTION:FINAL_SUMMARY:END -->
