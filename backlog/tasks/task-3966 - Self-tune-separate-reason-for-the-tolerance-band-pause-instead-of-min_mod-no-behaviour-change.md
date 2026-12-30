---
id: TASK-3966
title: >-
  Self-tune: separate reason for the tolerance band pause instead of min_mod (no
  behaviour change)
status: To Do
assignee: []
created_date: '2026-12-30 14:38'
updated_date: '2026-12-30T14:40:00Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3961 (Claude-dev-2): the tolerance band pause of ADR-250 currently counts as min_mod; give it its own exclusion reason in the self-tune log, with no change in behaviour.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The band pause has its own reason counter instead of min_mod; behaviour unchanged; host tests green.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30: the rule behaviour does not change, but the self-tune log, REST and MQTT get an extra counter (so not 'no change at all'; no behaviour change).
<!-- SECTION:NOTES:END -->
