---
id: TASK-3288
title: >-
  ADR-318 text lists browser geolocation as rejected (ADR-318:220) while the
  3284 GPS tab uses it on HTTPS
status: To Do
assignee: []
created_date: '2026-12-05T11:50:00Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1263000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: coordinator 12:48 for otgw-architect, an ADR note only. ADR-318 Alternatives Considered says browser geolocation (navigator.geolocation) is 'Not usable. Rejected (TASK-1349 parked)' because the gateway is plain HTTP on the LAN (ADR-003). The location dialog of TASK-3284 gets a third tab 'Use my device location' that uses it, on HTTPS or localhost only (Robert chose B, interactive, after 09:08), and the older Detect location button already did the same in a secure context. The ADR text and the build disagree; otgw-architect decides how to note it (an Accepted ADR is immutable: amend or supersede, not edit). Task id only, no work started.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 otgw-architect records the difference between ADR-318 (browser geolocation rejected) and the shipped GPS tab, through a new or amending ADR, or states why none is needed
<!-- AC:END -->
