---
id: TASK-3916
title: >-
  Manual: say that the gateway keeps the last OT= outside temperature and that
  SAT can go on using it
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-27T12:20:43Z'
updated_date: '2026-12-27T12:43:57Z'
field_updated_at:
  status: '2026-12-27T12:43:57.186Z'
  assignee: '2026-12-27T12:30:48.416Z'
  labels: '2026-12-27T12:30:48.416Z'
  content: '2026-12-27T12:43:57.186Z'
labels:
  - docs
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3872000
workflow_history:
  - at: '2026-12-27T12:20:47Z'
    status: To Do
  - at: '2026-12-27T12:30:48Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T12:33:38Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-27T12:43:57Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The manual says that a value sent with OT= counts as a fresh outside temperature for SAT, but not that the gateway keeps that value and that SAT can go on using it after the user stops sending.

Source: a question in #beta-testing, message 1586719803052400763 (2026-12-27), about whether SAT uses the pushed outside temperature. Passed on by the coordinator at 13:20. Not approved by Robert yet: do not start.

What happens, read in the code and in gateway.asm 6.8, not tried on a gateway:

- Original OTGW: SetOutsideT stores the value and sets the flag OutsideTemp. MessageID27 then puts the stored value in every request of the thermostat for the outside temperature. The value has no age. Clearing it is ClrOutsideT.

- OTGW32: otdOutsideSet and otdOutsideF88 in OTDirect.ino keep the value in the same way.

- Each of those messages gives the outside temperature a new time in otFrameIsFreshOutsideTemp(), so the limit of 1 hour in satResolveOutsideTemp() never runs out while the thermostat keeps asking for the outside temperature. The old value then also goes before the weather service. When the thermostat never asks for it, this does not happen that way.

- This holds for the topics outside and outside_temp (both send OT=). A value sent to sat/outdoor_temp goes straight to SAT and does expire after 1 hour.

How to clear it: OT=99 or OT=-. "A value of 64 or more" in chapter 9 is too wide: only 64 up to 128 clears. On OTGW32 the comment in the code says that OT=200 is stored as -56 C, as on the PIC.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The section about the outside-temperature number in Home Assistant (chapter 4, en and nl) says that the gateway keeps the last value, that SAT can go on using it after the user stops sending, on both boards, and how to clear it
- [x] #2 The text about the outside temperature in chapter 5 (en and nl) says that the limit of 1 hour does not end such a kept value while the thermostat asks for the outside temperature, and that a value sent to sat/outdoor_temp does expire
- [x] #3 The rule for clearing in chapter 9 (en and nl) names the right range, checked against GetFloatArg and SetOutsideT in gateway.asm and against the real code of otdPicFloatF88()
- [x] #4 The behaviour is shown before the text is written: on a gateway or in a test with the real functions, a value sent once with OT= is still used by SAT more than 1 hour later while the thermostat asks for MsgID 27, and no longer after OT=99
- [x] #5 scripts/build_manual.py --check is green and docs/MANUAL.md is rebuilt from the chapters
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-docs, 2026-12-27: the number in Home Assistant goes from -40 to 50 (MQTTHaDiscovery.cpp, the entry for Toutside_override), so a value of 99 cannot be entered there. The text must name another way to send OT=99. Whether the kept value survives a restart of the PIC was not checked.

Robert, interactive, answer read back from the session log of 2026-12-27 12:29 UTC: "In 2.0.0 (Recommended)" (manual text only, no firmware change).

The host test is on dev in d7baf670c. Done on the word of the coordinator, 2026-12-27 13:43.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The manual (en and nl) now says that the gateway keeps the last outside temperature sent with OT=, that SAT can go on using it after the user stops sending, and how to clear it. #1: chapter 4, with the full command topics (the old text named the topic as <pub>/outside, but the command topic is {TopTopic}/set/{UniqueId}/outside) and a warning below the English example automation that sends this value. #2: chapter 5. #3: chapter 9, 64 up to 128 clears, and on OT-Direct also a value above 255; 128 to 255 is stored as a negative temperature; read in SetOutsideT and ClrOutsideT of gateway.asm 6.8 and run against the real otdPicFloatF88(). #4: tests/test_outside_kept_value_3916.py, 4 of 4, with the real functions of the OTGW32 path: a value sent once is still used after 180 minutes and goes before a fresh weather value; after OT=99 the weather value is used. #5: build_manual.py --check green. evaluate.py --quick: 0 failed, 2 warnings. Not tested: a real gateway. The PIC path of the Original OTGW was read in the assembler source, not run. Whether a PIC keeps the value over a restart was not checked.
<!-- SECTION:FINAL_SUMMARY:END -->
