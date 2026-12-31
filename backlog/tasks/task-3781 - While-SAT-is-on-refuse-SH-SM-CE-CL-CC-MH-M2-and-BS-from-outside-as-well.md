---
id: TASK-3781
title: While SAT is on, refuse SH, SM, CE, CL, CC, MH, M2 and BS from outside as well
status: Done
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-23T18:32:14Z'
updated_date: '2026-12-30T23:57:19Z'
field_updated_at:
  status: '2026-12-30T23:57:19.490Z'
  assignee: '2026-12-26T09:17:04.303Z'
  content: '2026-12-30T23:57:19.490Z'
labels:
  - firmware
  - sat
  - mqtt
  - rest
milestone: 2.0.0
dependencies: []
priority: high
type: enhancement
ordinal: 3740000
workflow_history:
  - at: '2026-12-23T18:34:15Z'
    status: To Do
  - at: '2026-12-26T09:17:04Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T04:27:18Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3, 4, 5, 6, 7]}
  - at: '2026-12-30T23:57:19Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:10: "Ja, weigeren. En NEE, het gaat niet langs Sergeant D." 19:25, on the list: "Alle acht, ook SH (Recommended)". Extends TASK-1695 (CS, CH, MM, C2, H2, TT, TC) and changes its part that SH= stays free. Free: HW, SW, BW, MW, OT, VS, SC, reading and service commands.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With SAT on the eight commands are refused and logged from MQTT, REST and port 25238 on both boards, SAT itself can still send SH; red on the old code, green on the fix
- [x] #2 With SAT off all of them are accepted
- [x] #3 Hot water commands HW, SW, BW and MW are never blocked by this rule
- [x] #4 ADR-380 is accepted by Robert and the register entry exists
- [x] #5 Manual, MQTT and REST docs and the release notes name the commands
- [x] #6 With SAT on the MQTT topic otgw32/room_setpoint is refused and logged on the OTGW32, with SAT off it is accepted; red on the old code, green on the fix
- [x] #7 When SAT is switched on, a value from before is cleared and is no longer sent to the boiler: MQTT otgw32/room_setpoint on the OTGW32, and BS= on the OTGW32 and on the Original OTGW; red on the old code, green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, otgw-dev-2: committed locally as e49313dc8, not built, not pushed. The tests have not run yet. Not covered by ADR-380 and not changed: the MQTT topic otgw32/room_setpoint writes MsgID 16 on the OTGW32, the same value as BS=, and does not go through the command list, so it still works while SAT is on. The coordinator put the question whether it must be refused too to Robert.

2026-12-26 otgw-docs: the MQTT topic otgw32/room_setpoint is refused too while SAT is on. Robert, DM 1586312517162893434 (10:19): "A", on the question in DM 1586307583046582283: "ook weigeren als SAT aan staat; het effect is hetzelfde als `BS=`". It is not in e49313dc8 yet; otgw-dev-2 builds it. This answers the open question in the note above.

2026-12-26 otgw-docs: criterion 6 is new. It records the answer of Robert, DM 1586312517162893434, so that the task cannot be closed without proof for this topic. Register entry 710, which extends entry 701.

2026-12-26 otgw-docs: criterion 7 is new. Robert, DM 1586313884397080658 (10:25): "A", on the question in DM 1586313750460370965: "SAT wist zo'n oude waarde bij het aanzetten. Anders doet de weigering maar half werk." The question names otgw32/room_setpoint and says "Voor `BS=` vermoedelijk hetzelfde". For the OTGW32 that is so in the code (OTDirect.ino:4967 and further at 4191976e9): BS= is kept until BS=0. Read, not tested. A BS= that the PIC of an Original OTGW holds is not in the question and not in this criterion.

2026-12-26 otgw-docs: criterion 7 now holds for both boards. The coordinator, 10:32: the question to Robert named BS= ("vermoedelijk hetzelfde"), so his "A" holds for BS= on both boards; the coordinator tells Robert. This replaces the last sentence of the note above.

Evidence per criterion. #1 (With SAT on the eight commands are refused): red on the old code, green on the new code, run 2026-12-26 on the real code: test_sat_command_delivery.py, test_bridge25238_sat_filter.py, test_rest_command_sat_refusal.py. Bench on the Original OTGW with an S3 module (with PSRAM) and the OTGW32 without PSRAM. #2 (With SAT off all of them are accepted) and #3 (Hot water commands): the same tests and the bench. #4 (ADR-380 is accepted by Robert): 2026-12-23 19:42, in the ADR; register entries 701 and 710. #5 (Manual, MQTT and REST docs): docs/api/MQTT.md:921 and :1228, docs/manuals/en/ch09-api-reference.md:418 with its Dutch text, CHANGELOG.md:25. #6 (the MQTT topic otgw32/room_setpoint): test_otgw32_room_text_3808.py, red and green; bench on the OTGW32 without PSRAM. #7 (When SAT is switched on, a value from before is cleared): test_sat_on_clears_room_setpoint_3781.py, 3 of 4 red on the old code (the fourth says what must stay the same), green on the new code; bench on the Original OTGW with an S3 module (with PSRAM) and the OTGW32 without PSRAM.

Robert, DM 2026-12-26 10:19, "A": MQTT otgw32/room_setpoint is also refused while SAT is on (criterion 6). Robert, DM 2026-12-26 10:25, "A": SAT clears an earlier room setpoint from outside when it is switched on (criterion 7). Also after a restart with SAT on, agreed by the coordinator 10:29.

While SAT is on, a message holds one command; a message with more is refused.

Limits. The gateway clears its own value with BS=0; a boiler can keep the last value it received. CL= and C2= from before SAT are not changed by SAT (coordinator, 2026-12-26 08:12). On the OTGW32, CL=0 is a real level of 0 % that stays; CL= without a number clears it.

Bench, build ledger of beta.1014+f07e579. On the Original OTGW with an S3 module (with PSRAM) (Original OTGW with S3 module) 24 of 24 commands refused over REST, MQTT and port 25238; with SAT off the PIC (firmware 6.8) confirmed 7 of 8, it answers NG to CC=, which a PIC does not know (ADR-380). SAT on and BS=0 were seen there in the command queue with the simulation on, not on the PIC. On the OTGW32 without PSRAM (OTGW32) all eight refused over the three channels, all accepted with SAT off, and the override of MsgID 16 was gone after SAT was switched on. One run per unit, no thermostat and no boiler.

2026-12-27, landed on origin/dev in cb46d74c6 (RC4, beta.1017). The bench ran on beta.1014+f07e579. The firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9). Full test round: OTGW-field-data/_evidence/rc4-full/result.txt and _evidence/rc4-1017/PROOF_RC4.md; five test files were stopped by Windows Defender and count as not run there (rc4-full/DEFENDER_BLOCKED.md).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
While SAT is on, the gateway also refuses SH, SM, CE, CL, CC, MH, M2 and BS from outside, and the MQTT room setpoint of the OTGW32. A value from before is cleared when SAT is switched on. In v2.0.2, first public in 2.0.0-beta.1017.

#1, #2, #3: tests/test_sat_command_delivery.py (23), test_bridge25238_sat_filter.py (15) and test_rest_command_sat_refusal.py (5), red on the old code and green now. Bench PASS on the Original OTGW with an S3 module (24 of 24 refused over REST, MQTT and port 25238) and on the OTGW32 (all eight refused over the three channels, all accepted with SAT off), ledger of beta.1014+f07e579.
#4: ADR-380 Accepted by Robert; register entries 701 and 710.
#5: docs/api/MQTT.md, chapter 9 of the manual, CHANGELOG and docs/BREAKING_CHANGES.md.
#6: tests/test_otgw32_room_text_3808.py, red and green; bench on the OTGW32.
#7: tests/test_sat_on_clears_room_setpoint_3781.py, 3 of 4 red on the old code (the fourth says what must stay the same) and green now; bench on both boards.

Limits: a boiler can keep the last value it received. On the Original OTGW, BS=0 was seen in the command queue, not on the PIC. No thermostat and no boiler on the bench.
<!-- SECTION:FINAL_SUMMARY:END -->
