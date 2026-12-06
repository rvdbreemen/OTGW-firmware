---
id: TASK-3286
title: >-
  Test two gateways in series (OTGW Classic+S3 and OTGW32): OTGW32 shows no room
  temperature
status: To Do
assignee: []
created_date: '2026-12-05T11:11:00Z'
updated_date: '2026-12-06T22:59:16Z'
labels:
  - needs-maintainer-ok
  - parked
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1261000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: tjfs, DM 1578696978064216065: "I did an experiment. Schelte often tests OTGW by putting two in series. I did that with one OTGW + S3 and one OTGW32 both running recent 2.0 beta. The thermostat on the end still worked but I did notice the OTGW32 wasn't showing room temperature." Follow-up DM 1578697374182809712: "Unfortunately I took that setup apart and it wouldn't be easy for me to redo. Robert may decide it's unlikely any of our users will want to connect two in series." Cause unknown: it may only follow from which unit sees the thermostat; not checked. No capture and no firmware versions available.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The bench builds the two-unit chain (OTGW Classic+S3 and OTGW32) and records what each unit reports for room temperature (web UI, MQTT, OT log), with a capture and the two firmware versions; or Robert drops the task
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-06 23:57 otgw-architect: PARKED for 2.1.0 or later, kept open (not Done). Robert, interactive 2026-12-06 23:56 (relayed by the coordinator at 23:57, no DM id), verbatim: 'Alles parkeren.' Reason: waits for a capture from tjfs.
<!-- SECTION:NOTES:END -->
