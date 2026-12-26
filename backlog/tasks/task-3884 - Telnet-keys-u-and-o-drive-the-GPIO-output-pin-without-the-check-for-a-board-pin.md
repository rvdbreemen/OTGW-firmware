---
id: TASK-3884
title: >-
  Telnet keys u and o drive the GPIO output pin without the check for a board
  pin
status: In Progress
assignee:
  - '@otgw-dev'
created_date: '2026-12-26T10:29:39Z'
updated_date: '2026-12-26T14:18:21Z'
field_updated_at:
  assignee: '2026-12-26T10:52:32.584Z'
  content: '2026-12-26T14:16:13.661Z'
  status: '2026-12-26T14:18:21.265Z'
labels:
  - firmware
  - bug
  - telnet
  - gpio
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3840000
workflow_history:
  - at: '2026-12-26T10:29:47Z'
    status: To Do
  - at: '2026-12-26T14:18:21Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The telnet keys u and o call digitalWrite(settings.outputs.iPin, ...) directly (handleDebug.ino:596-608), also when the output is switched off. All other code for this output first refuses a pin that the board uses (outputs_ext.ino) and does nothing on a board without an output pin (boardHasOutputPin()).

The default pin is 16. On the OTGW32 that is the reset line of the network chip W5500 (PIN_SPI_RST), and Ethernet.ino makes it an output. ON is LOW, so key u holds the network chip in reset. An OTGW32 on a network cable then loses its connection. On an Original OTGW with an ESP32-S3 module the start of the gateway moves the default to a free pin.

Why: a debug key must not be able to cut off the network. The repair is small: the same checks as initOutputs().

Found by reading the code (otgw-dev, 2026-12-26). Not tried on a gateway.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:18: "JA, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a board without an output pin, with a pin that the board uses and with the output switched off, keys u and o write nothing and say why on telnet. Host test on the real code, first red on the old code
- [ ] #2 With a free pin and the output switched on, both keys work as before
- [ ] #3 The manual (chapter 7, telnet keys, English and Dutch) says when the keys do nothing
- [ ] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: before RC3, owner otgw-dev. Robert, typed in the coordinator session, 2026-12-26 11:42, on the question whether this task goes before RC3: "4. Ja".

What it does. Keys u and o call outputKeyPressed() (outputs_ext.ino). It writes the pin only when boardHasOutputPin() is true, the output is on in the settings, and settingGpioInRange() and isBoardReservedPin() accept the pin. In every other case it writes nothing and says why, at every key press: validateGPIOOutputsConfig() reports a refused pin only once. The levels are the same as before (ON is LOW). Key i already had the checks (initOutputs()), key j only reads.

Callers, from the code graph: handleDebugChar() is the only one.

Evidence. Old code = beta.981 (764fb2c11): on the OTGW32 key u wrote GPIO 16, the reset line of the network chip. tests/test_telnet_output_keys_3884.py is red there and green on this commit; four variants, each without one of the checks, are refused. The older tests are counted in the note of TASK-3876, the commit before this one. evaluate.py --quick: 115 passed, 1 warning, 0 failed, on the two commits of this row together.

Not proven. No gateway has run this yet: a press of u on an OTGW32 must give the line "nothing written, this board has no output pin" and no restart of the network chip. That chip is not on our bench units, so the bench can show the line only.
<!-- SECTION:NOTES:END -->
