---
id: TASK-3567
title: >-
  Document that Push setpoint and Follow thermostat setpoint need gateway mode;
  in OT-Direct master mode the thermostat is not served
status: To Do
assignee: []
created_date: '2026-12-18T09:17:06Z'
updated_date: '2026-12-18T09:18:39Z'
labels:
  - docs
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1463000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Tester berserker_4e4c (OTGW32, OT-Direct master mode, beta.642, thermostat on the slave side, otenableslave true) reports that the SAT settings Push setpoint to thermostat (satpushsetpoint) and Follow thermostat setpoint (satfollowthermostat) do not work in master mode. Both work only where the gateway sits between thermostat and boiler: the PIC, or OT-Direct gateway mode. In OT-Direct master mode the thermostat is not served. No firmware behaviour change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The SAT settings help text (v2.js labels and help for satpushsetpoint and satfollowthermostat) says both work only in gateway mode (PIC, or OT-Direct gateway mode)
- [ ] #2 The user docs say the same, and that in OT-Direct master mode the thermostat is not served
- [ ] #3 No firmware behaviour change (diff touches only help text and docs)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Decision, Robert, interactive CLI 2026-12-18 10:13 (via the coordinator), verbatim: "Nee, in master mode mag een thermostaat volledig genegeerd worden." So: no TC= or MsgID 9 answer path in master mode, no ADR amendment, no firmware change. This task is documentation only.

Fact (capture of the tester, local, not published): 55 of 55 thermostat READs of MsgID 9 were answered Unknown-DataID (data 0000). Code: the master-mode answer comes from the boiler cache (OTDirect.ino handleMasterModeSlaveFrame, around :3712-3781); the PIC-style override answer otdRemoteOverrideReply (:1964-1985) is only called in gateway mode (replyToThermostat, :2002-2005).

Fact: in master mode TC= writes MsgID 16 and 100 to the boiler (setRemoteOverride, OTDirect.ino:3354-3386) and tells the thermostat nothing. The boiler saw MsgID 16 alternate between 21.0 (our TC=) and 16.0 (the thermostat's own write, stored by updateWriteCache(16), :3764-3766). MsgID 100 (0x0101) got Unknown-DataID from the boiler 6 of 6 times.

Fact: SAT pushed TC=21.0 six times, 30 s apart, in 5 minutes (csv/sattc.csv of the capture). TC= is event-driven (satEnqueueIfChangedTC, SATcontrol.ino:924-927), so a repeat needs a bTCAccountedValid reset (satResetCmdCache, SATcontrol.ino:656-666). Cause of the 30 s repeat NOT found; no separate task, because it cannot be stated in one line with file:line. It needs the SAT telnet debug of the same run.

Not verified: Follow thermostat setpoint in master mode. The code path looks intact (OTGW-Core.ino:6347-6349 calls satOnThermostatSetpoint) but the capture holds no thermostat setpoint change (7 thermostat MsgID 16 writes, all 16.0). Under the decision above it is documented as gateway mode only.
<!-- SECTION:NOTES:END -->
