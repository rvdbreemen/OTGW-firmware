---
id: TASK-3560
title: >-
  Gateway mode: optionally request selected extra Data-IDs (18 CH pressure, 26
  DHW temperature) when the thermostat never asks
status: To Do
assignee: []
created_date: '2026-12-18T07:30:43Z'
updated_date: '2026-12-18T07:31:29Z'
labels:
  - needs-maintainer-ok
  - tester-request
  - github-not
milestone: 2.1.0
dependencies: []
ordinal: 1459000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A tester with a Nefit boiler on OT-Direct (OTGW32) reports Data-ID 18 and Data-ID 26 empty in gateway mode and visible in master mode. His screenshot shows OT Support cell 18, value 2.10 bar, Boiler Read ack, thermostat row empty. His hypothesis: the thermostat never asks, so the gateway could ask itself. Known in code: OT-Direct implements PM= for any Data-ID 0-255 (OTDirect.ino:2090-2095); the answers of ID 18 and ID 26 are parsed (OTGW-Core.ino:5333 and :5344); ADR-224 reads ID 28 in a thermostat slot as a precedent. Not verified: that his boiler answers 18 and 26 in gateway mode, his firmware version, and how often the gateway may ask without disturbing the thermostat slot timing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Decision from Robert whether gateway mode may poll extra Data-IDs, and which ones
- [ ] #2 If yes: design with slot-timing evidence from a capture
- [ ] #3 Bench proof
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Origin: this is a request from a tester, not a decision and not released. Labelled needs-maintainer-ok until Robert decides.

Milestone 2.1.0 (not 2.0.0). Created by otgw-poc-dev at the coordinator's request, 2026-12-18 08:30. No code, build, bench or push done.
<!-- SECTION:NOTES:END -->
