---
id: TASK-3885
title: >-
  MQTT: supports_pump_control and supports_remote_reset show the opposite of
  what the boiler reports (MsgID 3 bits 4 and 6)
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-26T10:29:50Z'
updated_date: '2026-12-26T10:33:22Z'
field_updated_at:
  content: '2026-12-26T10:33:12.639Z'
  status: '2026-12-26T10:33:22.640Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
In MsgID 3 two bits of the boiler configuration mean "no" when they are 1 (OpenTherm Protocol Specification v4.2, 5.3.2):
- bit 4, master low-off and pump control function: 0 = allowed, 1 = not allowed;
- bit 6, remote water filling function: 0 = available or unknown, 1 = not available.

The gateway publishes both bits as they are (print_slavememberid() in OTGW-Core.ino). So supports_pump_control is ON when the boiler does not allow it, and supports_remote_reset is ON when the function is not available. The names come from Home Assistant core (the table of ADR-105, taken over by ADR-106).

Decision: Robert, typed in the coordinator session, 2026-12-26 11:18, on point 4 of the numbered list: "omkeren". At 11:22: "Punten 4 en 5 moeten in RC3 mee."

What changes for users: this is a breaking change. The two entities switch over in Home Assistant, they no longer match Home Assistant core, and an automation that uses them has to be turned around.

Good to know for the text in the ADR and the release notes:
- Bit 6 is about filling the heating system with water, not about a reset. The name supports_remote_reset stays; the real remote reset bit is MsgID 5 (supports_lockout_reset).
- A boiler that leaves bit 6 at 0 gives ON after the change, although 0 can also mean "unknown".

Scope (reading of otgw-docs, reported to the coordinator): only the two names supports_... are turned around. With the setting for the old topic names on, master_low_off_pump_control_function and remote_water_filling_function keep the raw bit, because those names do not claim that the function is supported. slave_configuration keeps the raw bits.

Also in this task: docs/api/MQTT.md calls control_type_modulation "Modulating control type". Bit 1 = 1 means on/off control, 0 means modulating.

Source: the OpenTherm audit of 2026-12-25; the bits and the code were read again on 2026-12-26. Nothing was run.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR that amends ADR-106 is accepted by Robert: it turns the two values around, names the difference with Home Assistant core and says what 0 in bit 6 means
- [ ] #2 Host test on the real decoder, first red on the old code: bit 4 = 1 publishes supports_pump_control OFF and bit 4 = 0 publishes ON; bit 6 does the same for supports_remote_reset
- [ ] #3 With the old topic names on, master_low_off_pump_control_function and remote_water_filling_function keep the raw bit, and slave_configuration and the other names of MsgID 3 do not change. Host test
- [ ] #4 A Data-Invalid or Unknown-DataID answer to MsgID 3 publishes neither of the two topics. Host test
- [ ] #5 SAT still reads the raw bit 4: slave_low_off_denied in REST does not change. Host test
- [ ] #6 docs/api/MQTT.md describes the two topics under both names, and says that control_type (old name control_type_modulation) is ON for on/off control and OFF for modulating control
- [ ] #7 docs/BREAKING_CHANGES.md, the release notes and the CHANGELOG list it as a breaking change, with what to do with an existing automation
- [ ] #8 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->
