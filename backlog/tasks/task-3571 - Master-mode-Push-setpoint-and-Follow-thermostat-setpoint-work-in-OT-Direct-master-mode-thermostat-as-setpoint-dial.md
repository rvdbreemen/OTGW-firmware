---
id: TASK-3571
title: >-
  Master mode: Push setpoint and Follow thermostat setpoint work in OT-Direct
  master mode (thermostat as setpoint dial)
status: To Do
assignee:
  - otgw-poc-dev
created_date: '2026-12-18T10:28:53Z'
updated_date: '2026-12-18T11:34:38Z'
labels:
  - ot-direct
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1465000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
In OT-Direct master mode the thermostat works as a setpoint dial: Push setpoint shows the SAT setpoint on the thermostat by answering its reads of MsgID 9 and 100, and Follow thermostat setpoint adopts the setpoint the user dials, while the gateway keeps control of the boiler. The proposal came from the tester berserker (Discord messages 1583417574887133256 and 1583428880042295347). Robert decided to build it for 2.0.0 (Discord #beta-testing 1583441988760633539 and interactive 2026-12-18 12:29, see the notes); TASK-3567, which made master mode ignore the thermostat, is closed as superseded.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 In OT-Direct master mode a thermostat READ of MsgID 9 (TrOverride) and 100 (flags) is answered through otdRemoteOverrideReply with the same state arguments as in gateway mode, so Push setpoint shows the SAT setpoint on the thermostat (host test red first on the current code, where the answer comes from the boiler cache or is Unknown-DataID)
- [ ] #2 A TC= or TT= override in master mode is answer state only while a thermostat is served (signal and timeout as decided in the ADR of AC7); with no thermostat served it keeps today's write of MsgID 16 and 100 to the boiler (TASK-500). A pending write is handled as the ADR says when a thermostat appears or disappears
- [ ] #3 The release and accept rule onThermostatMsgID16 (PIC roomsetptdiff parity) also runs in the master mode WRITE 16 branch, so the thermostat's own write of MsgID 16 releases or accepts the override as in gateway mode and the two writers no longer share one write-cache slot (host test red first; the 21.0/16.0 alternation of the berserker capture is the case)
- [ ] #4 Follow thermostat setpoint adopts the setpoint dialled on the thermostat in master mode: a host test on the existing path (the master handler logs the thermostat frame as T, OTGW-Core.ino feeds satOnThermostatSetpoint) shows it; no firmware change is expected for this AC
- [ ] #5 The gateway keeps control of the boiler: with Push and Follow on in master mode the control setpoint and CH state that SAT sends to the boiler are unchanged compared with today (host test), and a master mode unit without a thermostat behaves as today
- [ ] #6 The grey-out code of TASK-3567 (satThermostatServed gate in SAT, disabled toggles in the web UI) is not shipped: branch lane/poc-3567-master-thermostat stays local and unpushed, and Push and Follow stay switchable in master mode
- [ ] #7 A new ADR (Proposed via adr-kit, amends ADR-223 and ADR-241, touches ADR-066) records what served means (signal and timeout), what happens to a pending write of MsgID 16 and 100 when a thermostat appears or disappears, and whether a user TC= set while no thermostat was served becomes answer state; Robert accepts it after a second reader before the code of AC2 lands
- [ ] #8 Host tests are red on the current code and green on the fix, and the same tests show PIC and OT-Direct gateway mode unchanged; python evaluate.py --quick shows no new FAIL
- [ ] #9 One Opus refute review of the firmware change; findings fixed or accepted with a reason
- [ ] #10 Bench by otgw-bench-tester on an OT-Direct unit in master mode with a thermostat (run of at most 60 minutes): Push shows the SAT setpoint on the thermostat, Follow adopts a dialled setpoint, MsgID 16 on the boiler no longer alternates; evidence line in the build ledger. Longer evidence comes from remote telemetry (field row in TASK-3482)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sources, no work started: tester berserker, Discord messages 1583417574887133256 and 1583428880042295347 (proposal: the thermostat works as a setpoint dial in master mode). Robert decided in TASK-3567: interactive 2026-12-18 10:13 'Nee, in master mode mag een thermostaat volledig genegeerd worden.' and interactive 2026-12-18 11:22 'Besluit blijft, 3567 door' (quoted as relayed by the coordinator). This task stays a proposal until Robert asks for it.

How master mode answers the thermostat today (origin/dev 84931bdbf, src/OTGW-firmware/OTDirect.ino): handleMasterModeSlaveFrame at :3711 answers a thermostat READ from the boiler cache: READ_ACK when the id is cached, Unknown-DataID when the boiler's last answer for it was Unknown-DataID (getUnknownCount), else Data-Invalid (TASK-1808). A thermostat WRITE is acknowledged with WRITE_ACK and stored in the write cache (MsgID 16 via updateWriteCache) and logged as a T frame through bridgeFrameToParser.

MsgID 9 (TrOverride) and 16: the remote-override answer otdRemoteOverrideReply (OTDirect.ino:1964) is used in gateway mode only (replyToThermostat). In master mode a thermostat READ of ID 9 is answered from the boiler cache, so with a boiler that answers Unknown-DataID for ID 9 the thermostat gets Unknown-DataID (berserker capture: 55 of 55 ID 9 reads). TC= in master mode (setRemoteOverride, OTDirect.ino:3354) writes MsgID 16 and 100 to the boiler through the queue and tells the thermostat nothing. The master-mode relay (otdMasterRelaysWrite, :2349-2357) excludes IDs 1, 16 and 24.

What the proposal would need (not designed): a master-mode reply for ID 9 that carries the SAT setpoint (like otdRemoteOverrideReply does in gateway mode), and the follow path (satOnThermostatSetpoint, called from OTGW-Core.ino for a thermostat WRITE of ID 16) kept active in master mode. TASK-3567 switches both off in master mode and disables the two toggles with the hint 'Needs gateway mode'; this task would revert that for master mode. Needs Robert's decision and a design check against the OpenTherm specification (5.3.9, 5.3.10) first.

2026-12-18 otgw-architect, on the coordinator's order (12:32 and 12:33). DECISION CHANGED, work moved here from TASK-3567 (closed as superseded). Robert, Discord #beta-testing 1583441988760633539: "I agree with this. Let's keep the follow option and push option. Follow his suggestion." and interactive in the coordinator CLI 12:29: "2.0.0: opties werken in master". This replaces his 10:13 and 11:22 decisions quoted above (master mode ignores the thermostat completely): they no longer apply, the task is no longer only a proposal, the label needs-maintainer-ok is removed because Robert released it, milestone 2.0.0, priority high, assignee otgw-poc-dev. Scope from otgw-poc-dev (12:33): (a) master mode READ 9 and 100 answered via otdRemoteOverrideReply like gateway mode; (b) TC= in master answer state only while a thermostat is served, else today's 16 and 100 write; (c) onThermostatMsgID16 release rule in the master WRITE 16 branch; (d) Follow proven by a test, the path is already live; (e) the grey-out code is not shipped. The ACs below carry these points plus the ADR (point b), the Opus review and the bench.
<!-- SECTION:NOTES:END -->
