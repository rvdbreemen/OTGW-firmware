---
id: TASK-4042
title: >-
  Upload settings.ini then update the filesystem without a restart: the file is
  lost
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-01 18:21'
updated_date: '2027-01-01T18:22:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-dev 2027-01-01 18:19: a settings.ini uploaded and then a filesystem update without a restart loses that file. Read in the source only, not reproduced.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The file is kept (or the user is told to restart); a host test is red on the old code and green on the fix.
<!-- AC:END -->
