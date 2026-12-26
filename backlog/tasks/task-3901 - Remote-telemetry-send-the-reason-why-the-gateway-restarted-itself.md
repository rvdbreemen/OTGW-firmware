---
id: TASK-3901
title: 'Remote telemetry: send the reason why the gateway restarted itself'
status: To Do
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-26T19:19:49Z'
updated_date: '2026-12-26T19:19:55Z'
field_updated_at:
  content: '2026-12-26T19:19:55.725Z'
labels:
  - telemetry
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3857000
workflow_history:
  - at: '2026-12-26T19:19:53Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A restart by the firmware itself is reported as "Software reset", whatever the cause: an update, the nightly restart, the user, or a network fault. The firmware already keeps its own reason text over the restart (g_rtcRebootReason, read once at the start by captureRebootReason() in helperStuff.ino), but remoteTelemetryEvBoot() (RemoteTelemetryDevice.h) sends the third field of the event EV_REBOOT empty. So 4 restarts in the telemetry of 5 days could not be explained.

The dashboard now counts every filled third field as a crash. Its change therefore comes first; that part is for dashboard-builder and putting it live needs a separate yes of Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 After a restart by the firmware the third field of EV_REBOOT holds the stored reason text. After a power-on, a crash or a watchdog reset it is empty. Host test on the real code, red on the old code
- [ ] #2 The texts that can be sent are listed in the notes with file:line. They are fixed texts of the firmware, without a name, an address or a setting of the user
- [ ] #3 The dashboard no longer counts a filled reason text as a crash before a build with this change reaches gateways with telemetry on
- [ ] #4 A run on a gateway with telemetry on: a restart from the web page arrives at the collection point with its reason text
- [ ] #5 python evaluate.py --quick shows no new FAIL and the telemetry tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-26, before 20:17, passed on by the coordinator: "Ja, in 2.0.0 (Recommended)". For otgw-dev-2; the dashboard part is for dashboard-builder, and making it live is asked separately. The criteria are a proposal of otgw-docs.

ADR-302 already names reboots as something that is collected. The implementer checks whether the reason text fits in that line or needs a word in the text about what is sent. Analysis: OTGW-field-data/_comms/stable_telemetry_2026-12-26.md (local).
<!-- SECTION:NOTES:END -->
