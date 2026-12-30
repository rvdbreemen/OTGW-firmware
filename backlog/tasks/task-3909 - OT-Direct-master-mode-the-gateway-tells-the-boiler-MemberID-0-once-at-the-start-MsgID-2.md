---
id: TASK-3909
title: >-
  OT-Direct master mode: the gateway tells the boiler MemberID 0, once at the
  start (MsgID 2)
status: To Do
assignee: []
created_date: '2026-12-27T08:24:06Z'
updated_date: '2026-12-29T23:26:32Z'
field_updated_at:
  content: '2026-12-29T23:26:32.850Z'
labels:
  - firmware
  - ot-direct
  - github
milestone: 2.1.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/issues/683
priority: low
ordinal: 3865000
workflow_history:
  - at: '2026-12-27T08:24:11Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
In master mode OT-Direct writes MsgID 2 once, after the boiler first answered at the start: 0x0100, Smart Power on and MemberID 0 (OTDirect.ino, otdBootHandshake()). It is not repeated and there is no setting for it.

In GitHub issue #683 two users with a Baxi boiler, one of them with an ESPHome gateway, report on what their boiler needs before it heats the tank. The controller of that brand sends 0x011B, MemberID 27. That a boiler depends on the MemberID, or on MsgID 2 being repeated, is plausible and not proven: one of them says that sending the ID alone did not help, with another boiler setting still wrong at that time. That issue is about a 1.x gateway with a PIC; nobody reported it for an OTGW32.

https://github.com/rvdbreemen/OTGW-firmware/issues/683

Robert, interactive in the coordinator session, 2026-12-27, 09:21, to the question whether to make a task for 2.0.1: "Ja, taak 2.0.1 (Recommended)". The option said: recorded without delaying RC5. What the gateway should do is not decided.

Related: TASK-1861 is about the answer to the thermostat for MsgID 2, TASK-1835 about the moment of these messages.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The notes say what the OpenTherm specification and at least two other masters do with MsgID 2: which MemberID they send and whether they repeat it, with the source
- [ ] #2 Robert has chosen what the gateway does: leave it as it is, repeat it, take over the MemberID that the boiler gives in MsgID 3, or a setting
- [ ] #3 When something changes: a host test on the real code is red on the old code and green on the fix, and in gateway, monitor and bypass mode the gateway still sends no MsgID 2 of its own
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29). Not quick per otgw-dev-4 (needs spec/ADR or memory bench); moved to keep 2.0.1 a minor.
<!-- SECTION:NOTES:END -->
