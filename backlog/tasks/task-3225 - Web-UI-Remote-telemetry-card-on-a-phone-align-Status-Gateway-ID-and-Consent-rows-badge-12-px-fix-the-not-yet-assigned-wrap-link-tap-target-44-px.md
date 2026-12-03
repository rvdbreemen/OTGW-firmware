---
id: TASK-3225
title: >-
  Web UI: Remote telemetry card on a phone: align Status, Gateway ID and Consent
  rows, badge 12 px, fix the not-yet-assigned wrap, link tap target 44 px
status: To Do
assignee: []
created_date: '2026-12-03T17:07:00Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
ordinal: 1227000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Design review 2026-12-03 of the Remote telemetry settings card on beta.522 plus TASK-3214 (20 screenshots, synthetic data, 320 and 375 px, en/de/nl, light and dark). Bug 1: the Status row shows label and value in two columns, but Gateway ID and Consent put the value on its own line under the label, so three rows use two patterns. Bug 2: the Experimental badge is 11.2 px. Bug 3: the 'not yet assigned (appears after you first turn this on)' text wraps under a bare label. Minor: the 'What is sent' link is 36 px high. Web only, no firmware. Plan: one row pattern for all three rows (label above value, or a two-column grid from 360 px), badge font 12 px, restructure the Gateway ID empty text, 44 px minimum height for the link; one-file test for row pattern and sizes; screenshots before and after at 320 and 375 px in en, de, nl.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 At 320 and 375 px the Status, Gateway ID and Consent rows use one layout pattern (screenshots before and after, en/de/nl)
- [ ] #2 The Experimental badge renders at 12 px or more
- [ ] #3 The Gateway ID empty text does not wrap under a bare label at 375 px
- [ ] #4 The What is sent link has a tap height of 44 px or more
- [ ] #5 One-file web UI test asserts row pattern, badge size and link height; red on the old UI, green on the fix
<!-- AC:END -->
