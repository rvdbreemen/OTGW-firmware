---
id: TASK-3852
title: 'Review PR #750: boot id and control revision on GET /api/v2/otgw/overrides'
status: To Do
assignee: []
created_date: '2026-12-25T08:54:21Z'
labels:
  - github
  - pr
milestone: 2.1.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/pull/750
  - TASK-3627
priority: high
ordinal: 3808000
workflow_history:
  - at: '2026-12-25T08:54:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An external draft pull request, https://github.com/rvdbreemen/OTGW-firmware/pull/750, by MrBambix, opened on 2026-12-24 against dev. It belongs to issue #737 and TASK-3627.

It adds a boot id and a control revision to GET /api/v2/otgw/overrides. It changes five firmware files, one of them new, and seven existing tests, and adds one test file.

Robert welcomed the change on 2026-12-22 for a release after 2.0.0, so the milestone is 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The pull request is reviewed against the four changes of the review by otgw-architect (OTGW-field-data/_comms/gh737_review_architect_2026-12-24.md)
- [ ] #2 The changes in the existing tests are reviewed: no test checks less than before without a reason
- [ ] #3 The tests and the build are green on the head of the pull request
- [ ] #4 Bench-tested by the bench-tester
- [ ] #5 Merged only after a yes of Robert for this pull request
<!-- AC:END -->
