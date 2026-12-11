---
id: TASK-3420
title: >-
  Settings write overlap during an OTA restore: async_tcp and loop task share
  /settings.tmp and the cMsg scratch
status: To Do
assignee: []
created_date: '2026-12-11T14:56:27Z'
updated_date: '2026-12-11T14:56:58Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1354000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bookkeeping task from the coordinator, 2026-12-11; the text is the architect's, read at origin/dev d5445c021. The line numbers come from otgw-poc-dev's caller table and were NOT re-opened by the architect or by otgw-docs. Claim: OTGW-ModUpdateServer-esp32.h:890 writes the settings on the async_tcp task during an OTA restore, while the loop task calls writeSettings(false) from OTDirect, SATcontrol, MQTTstuff and OTGW-Core without being gated by isFlashing; both paths use the same /settings.tmp file and the same cMsg scratch buffer. If that is true, two writers can overlap on one temp file and one buffer. Separate from TASK-3405 (a settings POST lost when it lands in the same millisecond as the deferred settings flush): AC5 of TASK-3405, the wider fix with updateSetting() on the loop task through a ring like ADR-242, is decided not now and is not built there.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The six call sites of the caller table (the async_tcp write at OTGW-ModUpdateServer-esp32.h:890 and the loop-task writeSettings(false) calls in OTDirect, SATcontrol, MQTTstuff and OTGW-Core) are re-opened on the current origin/dev, and the overlap on /settings.tmp and on the cMsg scratch is shown or refuted with file:line
- [ ] #2 If the overlap is real: a host test reproduces it, red on the old code and green on the fix, and otgw-bench-tester checks the fix on a unit
- [ ] #3 If the overlap is refuted: the task is closed with the file:line citations in its Final Summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, on the coordinator's order (architect's wording): re-weigh the milestone if AC1 shows the overlap can happen in a normal OTA. Until then the milestone is 2.1.0 and the priority low.
<!-- SECTION:NOTES:END -->
