---
id: TASK-3827
title: >-
  Remote telemetry: mask the short address of a wired sensor in the legacy topic
  format
status: Done
assignee: []
created_date: '2026-12-24T18:03:29Z'
updated_date: '2026-12-29T20:11:11Z'
field_updated_at:
  content: '2026-12-29T20:11:11.666Z'
  status: '2026-12-29T20:11:11.666Z'
labels:
  - remote-telemetry
  - privacy
milestone: 2.0.1
dependencies:
  - TASK-3793
priority: low
ordinal: 3783000
workflow_history:
  - at: '2026-12-24T18:03:32Z'
    status: To Do
  - at: '2026-12-29T20:11:11Z'
    from: To Do
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session at 18:54 on 2026-12-24: "Ja, in 2.0.1 (Recommended)". The option said that it stays in the documentation as a known limit until then.

With "Legacy topic format" (gpiosensorslegacyformat, off by default) on, getDallasAddress() (src/OTGW-firmware/sensors_ext.ino:541 in beta.855) writes the address of a wired temperature sensor in a short form of 8 or 9 characters instead of 16. The filter of remote telemetry looks at 12 and 16 characters, so the short form stays readable in MQTT topics and debug text. It holds about half of the serial number, so it can still recognise a sensor. Example with made-up addresses: 2807924402685965 gives 279426565, 28FF641E8216C3A1 gives 2F6181CA1.

Found by otgw-architect in the second read of TASK-3793, by reading the code and replaying the function; not seen in recorded data. The known limit is described in docs/telemetry/field-list.md on the lane of TASK-3793.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With the legacy topic format on, the short address of a connected wired sensor is masked in recorded MQTT topics and debug text, for an address with letters and for one with only digits
- [ ] #2 A host test on the real functions is red on the code before the change and green after it
- [ ] #3 Ordinary numbers and words of 8 or 9 characters that are not the address of a connected sensor stay as they are, shown by a test
- [ ] #4 MQTT topics and Home Assistant entities of the user do not change, only the recorded copy
- [ ] #5 The known limit is removed from docs/telemetry/field-list.md, and the remote telemetry guide and consent text agree with the new behaviour
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: closed as duplicate of TASK-3820 (DiagShortRomNumber 5ff758e77, diagShortRomNumber, tests/test_remote_telemetry_short_sensor_number_3820.py), which is the carrier and has its ACs ticked (In Review, milestone 2.0.0). The behaviour asked here (short address of a wired sensor masked in the legacy topic format and debug text) is delivered there; unchecked ACs are left unchecked on purpose.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-29 as duplicate of TASK-3820 (carrier, 5ff758e77, diagShortRomNumber, test_remote_telemetry_short_sensor_number_3820.py). Not part of 2.0.1.
<!-- SECTION:FINAL_SUMMARY:END -->
