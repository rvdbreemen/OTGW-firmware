---
id: TASK-3833
title: >-
  Every gateway makes its telemetry id at boot, also without PSRAM and without
  remote telemetry
status: To Do
assignee:
  - '@otgw-heap'
created_date: '2026-12-24T21:20:29Z'
updated_date: '2026-12-24T21:21:28Z'
field_updated_at:
  content: '2026-12-24T21:21:28.421Z'
  assignee: '2026-12-24T21:21:28.421Z'
labels:
  - telemetry
  - registration
milestone: 2.0.0
dependencies: []
references:
  - ADR-302
priority: high
ordinal: 3789000
workflow_history:
  - at: '2026-12-24T21:20:30Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert ordered this for the registration in 2.0.0 (typed in the coordinator session, 2026-12-24 22:19): "Ja maak het ID altijd aan. Ongeacht of remote telemetry gebruikt gaat worden." And at 22:15: "Er moet wel gewerkt worden met dezelfde remote telemetry id. Die is uniek en niet herleidbaar."
Today the id is made in remoteTelemetryIdentity() (RemoteTelemetryDevice.h:2309 on dev), which runs only when remote telemetry or a local recording starts, or when the user asks for a new id. Without PSRAM neither starts, so an OTGW32 without PSRAM never has an id (found by otgw-architect by reading, not run).

TASK-3834 and TASK-3835 are reserved for the registration step and the server side; their text follows with the design.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a boot every gateway reports a telemetry id of 10 characters over REST, also a board without PSRAM and a gateway where remote telemetry was never used
- [ ] #2 A gateway that already has an id keeps the same id after the update and after a restart
- [ ] #3 Making the id does not start remote telemetry or a recording, allocates no recording buffer, opens no connection, and does not create or change the login secret or the opt-in state
- [ ] #4 The login secret of remote telemetry is never in a REST answer, on MQTT or in the debug text
- [ ] #5 When the store (NVS) cannot be read or written, the gateway starts normally and reports an empty id; it does not make a different id at every boot
- [ ] #6 The host test is red on the code before the change and green after it. Bench: a board without PSRAM (.76) shows the id and shows the same id after a restart; .63 keeps the id it has. Compare only as equal or not equal; the id itself is not written down
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Read by otgw-docs in RemoteTelemetryDevice.h on dev (e0279b913), not run: remoteTelemetryIdentity() is called at two places, the start of the recorder and the reset of the id. The same function also makes the login secret, so AC3 needs the two parts split. It does not check whether prefs.putBytes() has stored the random value: when that write fails, the next boot makes another id, which AC5 forbids. The id is the first 50 bits of SHA-256 over the MAC address and that random value; a full erase of the flash gives a new id.

Owner otgw-heap, build beta.873 (the coordinator, 2026-12-24 22:21).
<!-- SECTION:NOTES:END -->
