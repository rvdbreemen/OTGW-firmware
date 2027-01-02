---
id: TASK-4054
title: >-
  ESPAsyncWebServer: empty 303 response waits for a 500 ms TCP timer (upstream
  fix 4f8f09ec7)
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 23:34'
updated_date: '2027-01-02T00:04:00Z'
labels:
  - firmware
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 23:33 (TASK-4029 analysis): the answer (303 without content) is ready but not sent; ESPAsyncWebServer 3.11.2 does not send the header when content is empty, so the answer waits up to 500 ms for a TCP timer. Upstream repaired it on 2026-12-06 with two commits: 4f8f09ec7 and then 142b4e442; our patch sends once per answer, like the second. Apply as a checked patch like existing ones; the web interface also wins at 304 (up to 250 ms, not measured). Evidence: OTGW-field-data/_evidence/task-4029/speed/ANALYSIS-claude-dev-2.md. Owner @claude-dev-2; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A 303/304 response without content is sent at once (no 500 ms TCP timer wait), as a checked library patch; a test is red on the old library and green with the patch.
<!-- AC:END -->
