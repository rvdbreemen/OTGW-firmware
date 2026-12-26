---
id: TASK-3884
title: >-
  Telnet keys u and o drive the GPIO output pin without the check for a board
  pin
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-26T10:29:39Z'
updated_date: '2026-12-26T16:32:22Z'
field_updated_at:
  status: '2026-12-26T16:32:22.319Z'
  assignee: '2026-12-26T10:52:32.584Z'
  content: '2026-12-26T16:32:22.319Z'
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
  - at: '2026-12-26T16:32:22Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4]}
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
- [x] #1 On a board without an output pin, with a pin that the board uses and with the output switched off, keys u and o write nothing and say why on telnet. Host test on the real code, first red on the old code
- [x] #2 With a free pin and the output switched on, both keys work as before
- [x] #3 The manual (chapter 7, telnet keys, English and Dutch) says when the keys do nothing
- [x] #4 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: before RC3, owner otgw-dev. Robert, typed in the coordinator session, 2026-12-26 11:42, on the question whether this task goes before RC3: "4. Ja".

What it does. Keys u and o call outputKeyPressed() (outputs_ext.ino). It writes the pin only when boardHasOutputPin() is true, the output is on in the settings, and settingGpioInRange() and isBoardReservedPin() accept the pin. In every other case it writes nothing and says why, at every key press: validateGPIOOutputsConfig() reports a refused pin only once. The levels are the same as before (ON is LOW). Key i already had the checks (initOutputs()), key j only reads.

Callers, from the code graph: handleDebugChar() is the only one.

Evidence. Old code = beta.981 (764fb2c11): on the OTGW32 key u wrote GPIO 16, the reset line of the network chip. tests/test_telnet_output_keys_3884.py is red there and green on this commit; four variants, each without one of the checks, are refused. The older tests are counted in the note of TASK-3876, the commit before this one. evaluate.py --quick: 115 passed, 1 warning, 0 failed, on the two commits of this row together.

Not proven. No gateway has run this yet: a press of u on an OTGW32 must give the line "nothing written, this board has no output pin" and no restart of the network chip. That chip is not on our bench units, so the bench can show the line only.

2026-12-26 otgw-docs, logs opened and read, and the tests run again on dev 7324b39e0 (17:26 to 17:30, OTGW-field-data/_evidence/task-3876-3884-docs/): #1 and #2: test_telnet_output_keys_3884.py 9 green, red by assertion on the code before df0f5c2e5. Bench on beta.994: an OTGW32 without an output pin and an Original OTGW with the output off say why, no restart, no crash log (bench-76/2026-12-26/994/keys.out, bench-63/994/c.out). #3: chapter 7 in English and Dutch read, build_manual.py --check ok. #4: evaluate.py 115 passed, 0 failed on df0f5c2e5. Host test only: a pin that the board uses, and #2, a free pin with the output on. The level of the pin was not measured. In Review: no field signal of a public beta yet.
<!-- SECTION:NOTES:END -->
