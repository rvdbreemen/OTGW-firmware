---
id: TASK-3885
title: >-
  MQTT: supports_pump_control and supports_remote_reset show the opposite of
  what the boiler reports; the second becomes supports_remote_water_filling
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-26T10:29:50Z'
updated_date: '2026-12-26T13:09:07Z'
field_updated_at:
  status: '2026-12-26T10:33:22.640Z'
  content: '2026-12-26T13:09:07.072Z'
labels:
  - firmware
  - bug
  - mqtt
  - ha
  - breaking
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/audit_opentherm_2026-12-25.md
priority: high
ordinal: 3841000
workflow_history:
  - at: '2026-12-26T10:29:56Z'
    status: To Do
  - at: '2026-12-26T10:33:22Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T13:09:07Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
In MsgID 3 two bits of the boiler configuration mean "no" when they are 1 (OpenTherm Protocol Specification v4.2, 5.3.2):
- bit 4, master low-off and pump control function: 0 = allowed, 1 = not allowed;
- bit 6, remote water filling function: 0 = available or unknown, 1 = not available.

The gateway publishes both bits as they are (print_slavememberid() in OTGW-Core.ino). So supports_pump_control is ON when the boiler does not allow it, and supports_remote_reset is ON when the function is not available. The second name is also wrong: the bit is about filling the heating system with water, not about a reset. The real remote reset bit is in MsgID 5 (supports_lockout_reset). The names come from Home Assistant core (the table of ADR-105, taken over by ADR-106).

Decision: Robert, typed in the coordinator session, 2026-12-26 11:18: "omkeren", and 11:22: "Punten 4 en 5 moeten in RC3 mee." On the second topic he answered at 11:42 "Alleen supports pump control (volg advies)", at 11:43 "A" by DM (turn around and rename), and at 11:45 "Hernoem en omkeer supports remote waterfilling." The last answer counts: both are turned around and the second one gets a new name.

What changes for users: this is a breaking change. The two entities switch over in Home Assistant, the second one gets a new name, they no longer match Home Assistant core, and an automation that uses them has to be changed.

A boiler that leaves bit 6 at 0 gives ON after the change, although 0 can also mean "unknown".

The old topic names keep the raw bit, because those names do not claim that the function is supported (confirmed by the coordinator, 2026-12-26 11:37). slave_configuration keeps the raw bits.

Also in this task: docs/api/MQTT.md calls control_type_modulation "Modulating control type". Bit 1 = 1 means on/off control, 0 means modulating.

Source: the OpenTherm audit of 2026-12-25; the bits and the code were read again on 2026-12-26. Nothing was run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ADR-416, which amends ADR-106, is accepted by Robert: it turns both values around, renames the second one, names the difference with Home Assistant core and says what 0 in bit 6 means
- [ ] #2 Host test on the real decoder, first red on the old code: supports_pump_control is ON when bit 4 is 0 and OFF when it is 1
- [ ] #3 supports_remote_reset is now called supports_remote_water_filling, on MQTT and in Home Assistant. It is ON when bit 6 is 0 (available or unknown) and OFF when it is 1. Host test, first red on the old code
- [ ] #4 The old entity and the old topic supports_remote_reset are cleared on the broker. The new entity stays, and so does remote_water_filling_function. Host test
- [ ] #5 With the old topic names on, master_low_off_pump_control_function and remote_water_filling_function keep the raw bit, and slave_configuration and the other names of MsgID 3 do not change. Host test
- [ ] #6 A Data-Invalid or Unknown-DataID answer to MsgID 3 publishes none of these topics. Host test
- [ ] #7 SAT still reads the raw bit 4: slave_low_off_denied in REST does not change. Host test
- [ ] #8 docs/api/MQTT.md gives the old and the new name and the meaning of both topics, and says that control_type (old name control_type_modulation) is ON for on/off control and OFF for modulating control
- [ ] #9 docs/BREAKING_CHANGES.md, the release notes and the CHANGELOG list it as a breaking change, with the old name, the new name and what to do with an existing automation
- [ ] #10 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, #1: ADR-416 is on dev as Accepted (764fb2c11). It amends ADR-106, turns both values around, renames supports_remote_reset to supports_remote_water_filling, names the difference with Home Assistant core, and says that 0 in bit 6 means available or unknown. Accepted on Robert's decisions of 2026-12-26 (11:18 and 11:46) and his advance approval for ADRs, quoted in the ADR. Read by otgw-docs in the ADR on dev at f07331d85.
<!-- SECTION:NOTES:END -->
