---
id: TASK-4043
title: >-
  settings.ini exists but cannot be opened: readSettings sets defaults dirty and
  the flush overwrites the file
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-01 18:31'
updated_date: '2027-01-01T18:31:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-dev 2027-01-01 18:31 (found by Claude-dev2 and Claude-architect2, read in settingStuff.ino, behaviour of TASK-1495, frequency unconfirmed): when settings.ini exists but opening fails, readSettings() marks the settings dirty and the next flush writes the defaults over it. Follow-up task (2.1.0).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 settings.ini is not overwritten with defaults when it exists but cannot be opened; a test is red on the old code.
<!-- AC:END -->
