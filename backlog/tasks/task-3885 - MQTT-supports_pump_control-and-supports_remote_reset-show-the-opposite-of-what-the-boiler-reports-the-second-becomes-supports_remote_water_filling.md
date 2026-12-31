---
id: TASK-3885
title: >-
  MQTT: supports_pump_control and supports_remote_reset show the opposite of
  what the boiler reports; the second becomes supports_remote_water_filling
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-26T10:29:50Z'
updated_date: '2026-12-31T00:02:53Z'
field_updated_at:
  status: '2026-12-31T00:02:53.473Z'
  content: '2026-12-31T00:02:53.474Z'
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
  - at: '2026-12-26T16:32:19Z'
    from: In Progress
    status: In Review
    checked: {ac: [2, 3, 4, 5, 6, 7, 8, 10]}
  - at: '2026-12-26T17:09:46Z'
    checked: {ac: [9]}
  - at: '2026-12-31T00:02:53Z'
    from: In Review
    status: Done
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
- [x] #2 Host test on the real decoder, first red on the old code: supports_pump_control is ON when bit 4 is 0 and OFF when it is 1
- [x] #3 supports_remote_reset is now called supports_remote_water_filling, on MQTT and in Home Assistant. It is ON when bit 6 is 0 (available or unknown) and OFF when it is 1. Host test, first red on the old code
- [x] #4 The old entity and the old topic supports_remote_reset are cleared on the broker. The new entity stays, and so does remote_water_filling_function. Host test
- [x] #5 With the old topic names on, master_low_off_pump_control_function and remote_water_filling_function keep the raw bit, and slave_configuration and the other names of MsgID 3 do not change. Host test
- [x] #6 A Data-Invalid or Unknown-DataID answer to MsgID 3 publishes none of these topics. Host test
- [x] #7 SAT still reads the raw bit 4: slave_low_off_denied in REST does not change. Host test
- [x] #8 docs/api/MQTT.md gives the old and the new name and the meaning of both topics, and says that control_type (old name control_type_modulation) is ON for on/off control and OFF for modulating control
- [x] #9 docs/BREAKING_CHANGES.md, the release notes and the CHANGELOG list it as a breaking change, with the old name, the new name and what to do with an existing automation
- [x] #10 python evaluate.py --quick shows no new FAIL; the image size and the static RAM are in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, #1: ADR-416 is on dev as Accepted (764fb2c11). It amends ADR-106, turns both values around, renames supports_remote_reset to supports_remote_water_filling, names the difference with Home Assistant core, and says that 0 in bit 6 means available or unknown. Accepted on Robert's decisions of 2026-12-26 (11:18 and 11:46) and his advance approval for ADRs, quoted in the ADR. Read by otgw-docs in the ADR on dev at f07331d85.

2026-12-26, otgw-dev-2: test/host/test_ha_discovery_json.py was red on this change and is repaired in 85264e65f. It read only the rows with the RETIRED-SAT-ENTITY mark from the table of retired entities, and the renamed entity is not from SAT. It now reads every row; that adds only the four topics of supports_remote_reset. f07331d85 repairs three more: test_ha_binary_device_class.py knows the one renamed entity, test_otd_command_numbers_3876.py declares otdDhwSetF88, and test_ha_discovery_json.cpp allows that a repeated empty retained clear goes out twice (agreed by The Boss, 13:26).

2026-12-26 otgw-docs, logs opened and read, and the tests run again on dev 7324b39e0 (17:26 to 17:30, OTGW-field-data/_evidence/task-3876-3884-docs/): #2 to #6: test_mqtt_slave_config_flags.py 7 green, 5 of 7 red on the old code (task-980/a_old.log). #7: test_sat_slave_lowload.py 12 green. test_ha_binary_device_class.py 4 green and test_discovery_drip_per_entity.py 13 green after f07331d85. #8: docs/api/MQTT.md read. #10: the same numbers as TASK-3886 #6. #9 stays open until the release notes of RC3 are on dev; BREAKING_CHANGES.md and the CHANGELOG have it.

2026-12-26, otgw-bench-63, on an Original OTGW with beta.999+0cbe961 (the RC3 binary) and the test broker: PASS. Boiler configuration 01000001 from the built-in recording. From RC2 (beta.835) to beta.999: supports_pump_control OFF to ON, supports_remote_reset ON to gone, supports_remote_water_filling new and OFF, slave_configuration the same. With the old 1.x topic names on, both values stay the same (OFF and ON). The discovery config of supports_remote_reset that RC2 had left on the broker is gone. Not looked at in Home Assistant itself, not tested with a real boiler.

2026-12-26 otgw-docs, #9: listed as a breaking change with the old name, the new name and what to do with an automation in docs/BREAKING_CHANGES.md, the CHANGELOG and docs/releases/RELEASE_NOTES_2.0.0-beta.999.md, on dev in c89008346. RC3 (2.0.0-beta.999+e3f3b88) is public since 2026-12-26 and carries the code. In Review: no field signal yet.

2026-12-31 00:56, Claude-dev-2: all criteria are ticked and the bench of 2026-12-26 passed. In Review only because no field signal was read back. The rule asks for one in the place of a missing bench result, and here the bench result exists. Proposal: Done.

2026-12-31 01:01: Done on the word of OMP-Coordinator (2026-12-31 01:01): the criteria are ticked and the bench result exists, so the earlier reason to wait is gone.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
supports_pump_control now says what its name says, and supports_remote_reset is called supports_remote_water_filling. This is a breaking change. In v2.0.2, first public in 2.0.0-beta.999.

#1: ADR-416 Accepted by Robert.
#2 to #6: tests/test_mqtt_slave_config_flags.py, 5 of 7 red on the old code and 7 green now.
#7: tests/test_sat_slave_lowload.py, 12 green.
#8, #9: docs/api/MQTT.md, docs/BREAKING_CHANGES.md, the CHANGELOG and the release notes.
#10: evaluate.py 0 failed; image 2366144 B (176 B more, together with TASK-3886), static RAM the same.
Bench on an Original OTGW, from beta.835 to beta.999+0cbe961, with the built-in recording and the bench broker: PASS. Both values turned around, and the old retained discovery config was cleared.

Not looked at in Home Assistant itself; no real boiler.
<!-- SECTION:FINAL_SUMMARY:END -->
