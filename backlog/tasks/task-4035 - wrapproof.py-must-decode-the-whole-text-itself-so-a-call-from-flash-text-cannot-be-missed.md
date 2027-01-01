---
id: TASK-4035
title: >-
  wrapproof.py must decode the whole text itself so a call from flash text
  cannot be missed
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 15:16'
updated_date: '2027-01-01T15:16:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 15:16: change wrapproof.py so the stored script itself decodes completely (per section -b binary -m xtensa or per function) and a call from flash text cannot be missed; include the 3 mentioned small points (text order/padding bytes, flash address that is not a function start, xtensa objdump required); test red on the current script/image, green after. Owner @claude-dev-2; milestone 2.1.0. No blocker for image T (full decode confirmed: PROVEN stands; old run decoded only ~25.8% of .flash.text).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 wrapproof.py decodes all code in every loaded section; a test is red on the old script and green on the new one, and the same image gives the same PROVEN result.
<!-- AC:END -->
