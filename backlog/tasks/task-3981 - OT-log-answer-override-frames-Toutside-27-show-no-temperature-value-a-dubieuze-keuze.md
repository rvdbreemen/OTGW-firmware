---
id: TASK-3981
title: >-
  OT log: answer-override frames (Toutside 27) show no temperature value ('a
  dubieuze keuze')
status: To Do
assignee: []
created_date: '2026-12-30 19:54'
updated_date: '2026-12-30T19:54:00Z'
labels:
  - sat
  - logging
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From .otgw's comment on Discord (1587921391674593362, reply to 1587920322575867957): answer-override frames (Toutside 27) show in the OT log only '>' + name without the temperature value (the worldview gate since 1.5.0: print_f88 / is_value_valid_for_master_topic skips bAnswerOverride); .otgw calls it 'een dubieuze keuze'. Investigate whether the override value can be shown in the log/UI without breaking the worldview, or explain why not; not a bug by code, no change for 2.0.2. Owner Claude-dev with architect review.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Either the override value is shown in the OT log/UI without breaking the worldview, with a test, or the reason it cannot be shown is written down.
<!-- AC:END -->
