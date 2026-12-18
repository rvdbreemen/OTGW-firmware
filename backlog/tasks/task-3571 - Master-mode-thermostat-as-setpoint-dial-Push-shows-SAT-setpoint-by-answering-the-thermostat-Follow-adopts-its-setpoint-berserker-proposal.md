---
id: TASK-3571
title: >-
  Master mode: thermostat as setpoint dial (Push shows SAT setpoint by answering
  the thermostat, Follow adopts its setpoint) - berserker proposal
status: To Do
assignee: []
created_date: '2026-12-18T10:28:53Z'
updated_date: '2026-12-18T10:30:53Z'
labels:
  - needs-maintainer-ok
  - ot-direct
  - sat
dependencies: []
priority: low
ordinal: 1465000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposal from the tester berserker (Discord messages 1583417574887133256 and 1583428880042295347): in OT-Direct master mode the thermostat could work as a setpoint dial. Push setpoint would show the SAT setpoint on the thermostat by answering its reads, and Follow thermostat would adopt the setpoint the user dials. TASK-3567 (Robert, interactive 2026-12-18 10:13 and 11:22: decision stays) makes master mode ignore the thermostat completely instead. This task only records the proposal for a later decision by Robert; no work starts without his OK.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sources, no work started: tester berserker, Discord messages 1583417574887133256 and 1583428880042295347 (proposal: the thermostat works as a setpoint dial in master mode). Robert decided in TASK-3567: interactive 2026-12-18 10:13 'Nee, in master mode mag een thermostaat volledig genegeerd worden.' and interactive 2026-12-18 11:22 'Besluit blijft, 3567 door' (quoted as relayed by the coordinator). This task stays a proposal until Robert asks for it.

How master mode answers the thermostat today (origin/dev 84931bdbf, src/OTGW-firmware/OTDirect.ino): handleMasterModeSlaveFrame at :3711 answers a thermostat READ from the boiler cache: READ_ACK when the id is cached, Unknown-DataID when the boiler's last answer for it was Unknown-DataID (getUnknownCount), else Data-Invalid (TASK-1808). A thermostat WRITE is acknowledged with WRITE_ACK and stored in the write cache (MsgID 16 via updateWriteCache) and logged as a T frame through bridgeFrameToParser.

MsgID 9 (TrOverride) and 16: the remote-override answer otdRemoteOverrideReply (OTDirect.ino:1964) is used in gateway mode only (replyToThermostat). In master mode a thermostat READ of ID 9 is answered from the boiler cache, so with a boiler that answers Unknown-DataID for ID 9 the thermostat gets Unknown-DataID (berserker capture: 55 of 55 ID 9 reads). TC= in master mode (setRemoteOverride, OTDirect.ino:3354) writes MsgID 16 and 100 to the boiler through the queue and tells the thermostat nothing. The master-mode relay (otdMasterRelaysWrite, :2349-2357) excludes IDs 1, 16 and 24.

What the proposal would need (not designed): a master-mode reply for ID 9 that carries the SAT setpoint (like otdRemoteOverrideReply does in gateway mode), and the follow path (satOnThermostatSetpoint, called from OTGW-Core.ino for a thermostat WRITE of ID 16) kept active in master mode. TASK-3567 switches both off in master mode and disables the two toggles with the hint 'Needs gateway mode'; this task would revert that for master mode. Needs Robert's decision and a design check against the OpenTherm specification (5.3.9, 5.3.10) first.
<!-- SECTION:NOTES:END -->
