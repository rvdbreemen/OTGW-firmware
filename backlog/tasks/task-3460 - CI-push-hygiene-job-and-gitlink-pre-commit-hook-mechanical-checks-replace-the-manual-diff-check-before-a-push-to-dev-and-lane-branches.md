---
id: TASK-3460
title: >-
  CI push-hygiene job and gitlink pre-commit hook: mechanical checks replace the
  manual diff check before a push to dev and lane branches
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T12:19:09Z'
updated_date: '2026-12-16T12:36:09Z'
labels:
  - ci
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1371000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the coordinator checks every push by hand for dashes, gitlinks, unit ids and IP addresses (pipeline analysis 2026-12-16, step 7). A stray docs/sat/decisions gitlink got into a commit twice on 2026-12-16 (commit e7a5b55d0, a helper script) and was caught by a person, not by a hook (analysis, 'What does not' item 2). Robert approved this on 2026-12-16 as proposals B and E, interactive, relayed by the coordinator. Source: OTGW-field-data/_comms/pipeline_analysis_2026-12-16.md. This task creates no code; it is the plan with evidence rules for the developer who implements it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A CI job runs on pushes to dev and lane/** and checks the ADDED lines of the push for: en and em dashes, gitlink changes (only the register pointer docs/sat/decisions is allowed), the unit-id pattern otgw-<12 hex>, IPv4 addresses outside test fixtures, and a _VERSION_PRERELEASE bump for every commit that touches src/OTGW-firmware or src/libraries. Evidence: workflow file path and one run URL per check.
- [ ] #2 A pre-commit hook rejects any gitlink change unless a documented environment variable is set by the coordinator; the variable name and the doc that names it are in the evidence. The register-pointer commit by the coordinator still passes with the variable set.
- [ ] #3 Red then green per check: the red case for the gitlink check is a commit of the shape of e7a5b55d0 (a stray docs/sat/decisions gitlink in a script commit), rejected by the hook and flagged by the CI job; one red case each for a dash, a unit id, an IPv4 outside fixtures and a missing bump; then green on a clean commit. Evidence: commands, exit codes and run URLs, not a statement.
- [ ] #4 The job is run over the last commits of dev as a dry run and the hits are listed (count, and which are false positives), so the false-positive rate is known before the manual check is dropped. Not known today: the rate.
- [ ] #5 The push checklist names the job. The manual check by the coordinator stays until Robert says it can go; this task does not remove it.
- [ ] #6 The Final Summary states what was NOT verified (for example pushes from forks, rebases that rewrite many commits, binary files) and names the follow-up task id or none.
<!-- AC:END -->
