---
id: TASK-4079
title: 'Release texts for the stable 2.1.0: notes, CHANGELOG and README'
status: To Do
assignee:
  - '@claude-docs'
created_date: '2027-01-02T19:07:53Z'
labels:
  - docs
milestone: 2.1.0
dependencies: []
references:
  - backlog/tasks/task-4025
priority: medium
ordinal: 3924000
workflow_history:
  - at: '2027-01-02T19:07:55Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The texts of the 2.1.0 betas were made under TASK-4025, which is Done. The stable release needs its own task. Ordered by OMP-Coordinator, 2027-01-02 19:58. RELEASE_NOTES_2.1.0.md is a draft; its lists Tested and Not tested are not final. Publishing is not part of this task: a stable release needs a separate yes from Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 RELEASE_NOTES_2.1.0.md names every user-visible change since 2.0.5, checked against the commits up to the release commit; what is left out is named in the notes of this task with the reason
- [ ] #2 The lists Tested and Not tested come from the ledger of the build that is released; nothing tested only on an earlier build is presented as tested on this one
- [ ] #3 The CHANGELOG has a 2.1.0 section and an empty Unreleased section, and the README names 2.1.0 as the stable 2.x release
- [ ] #4 evaluate.py --quick shows no new failure, and the notes hold no open places, no relative links and no long dashes
<!-- AC:END -->
