---
id: TASK-3288
title: >-
  ADR-318 text lists browser geolocation as rejected (ADR-318:220) while the
  3284 GPS tab uses it on HTTPS
status: Done
assignee:
  - '@claude'
created_date: '2026-12-05T11:50:00Z'
updated_date: '2026-12-06T22:18:43Z'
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
- [x] #1 otgw-architect records the difference between ADR-318 (browser geolocation rejected) and the shipped GPS tab, through a new or amending ADR, or states why none is needed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:18 otgw-architect: AC1 holds through ADR-327 (Accepted 2026-12-06; Robert, interactive 17:10: 'Ja, accepteren (Recommended)'), which amends ADR-318 on its rejected alternative 'Browser geolocation' (ADR-318:220-221). Browser geolocation is allowed only on a secure page, rounded to 2 decimals through locCheck, with no third service and no call from the gateway. ADR-318 itself is unchanged. Commits 169a3f9b4 (Proposed) and cf8a628a2 (accept). README entry docs/adr/README.md:595-596. The browser vendor's location service is named as INFER under ADR-327 Consequences.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the difference is recorded through the amending ADR-327 (Accepted 2026-12-06 by Robert, interactive 17:10, 'Ja, accepteren (Recommended)'), commits 169a3f9b4 and cf8a628a2, README :595-596. Evidence: the ADR-327 file and git log on origin/dev e4f3ec5d5, read 23:17. Not verified: whether the browser vendor's location service is used (INFER in ADR-327). No new ADR was written.
<!-- SECTION:FINAL_SUMMARY:END -->
