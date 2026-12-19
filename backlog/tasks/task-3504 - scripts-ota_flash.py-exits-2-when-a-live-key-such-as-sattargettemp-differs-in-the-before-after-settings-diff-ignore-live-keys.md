---
id: TASK-3504
title: >-
  scripts/ota_flash.py exits 2 when a live key such as sattargettemp differs in
  the before/after settings diff: ignore live keys
status: To Do
assignee: []
created_date: '2026-12-17T13:06:52Z'
updated_date: '2026-12-19T14:03:18Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1409000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
After an OTA flash, scripts/ota_flash.py compares /api/v2/settings before and after (scripts/ota_flash.py:519-522) and returns 2 for any changed value. A live key that the firmware updates by itself while it runs (for example sattargettemp, seen on the bench unit .63 on 2026-12-17 at 12:27) makes a correct flash exit 2 and look like a settings loss. The diff check should compare persisted settings only and ignore live keys, and print the ignored keys so nothing is hidden.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A named list of live keys is skipped in the settings diff of ota_flash.py; the skipped keys that differed are printed
- [ ] #2 A host test: before/after settings that differ only in a live key exit 0; a differing persisted key still exits 2; red on the old script, green on the new
- [ ] #3 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified (no unit run)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone set by Robert, interactive CLI, before 15:01 (table 'Milestones' answered 'Ja, zo toepassen')
<!-- SECTION:NOTES:END -->
