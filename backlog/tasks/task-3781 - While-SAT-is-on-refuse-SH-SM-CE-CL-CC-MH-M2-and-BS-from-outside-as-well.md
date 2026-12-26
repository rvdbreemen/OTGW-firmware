---
id: TASK-3781
title: While SAT is on, refuse SH, SM, CE, CL, CC, MH, M2 and BS from outside as well
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-23T18:32:14Z'
updated_date: '2026-12-26T09:31:29Z'
field_updated_at:
  status: '2026-12-26T09:17:04.303Z'
  assignee: '2026-12-26T09:17:04.303Z'
  content: '2026-12-26T09:31:29.894Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:10: "Ja, weigeren. En NEE, het gaat niet langs Sergeant D." 19:25, on the list: "Alle acht, ook SH (Recommended)". Extends TASK-1695 (CS, CH, MM, C2, H2, TT, TC) and changes its part that SH= stays free. Free: HW, SW, BW, MW, OT, VS, SC, reading and service commands.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 With SAT on the eight commands are refused and logged from MQTT, REST and port 25238 on both boards, SAT itself can still send SH; red on the old code, green on the fix
- [ ] #2 With SAT off all of them are accepted
- [ ] #3 Hot water commands HW, SW, BW and MW are never blocked by this rule
- [ ] #4 ADR-380 is accepted by Robert and the register entry exists
- [ ] #5 Manual, MQTT and REST docs and the release notes name the commands
- [ ] #6 With SAT on the MQTT topic otgw32/room_setpoint is refused and logged on the OTGW32, with SAT off it is accepted; red on the old code, green on the fix
- [ ] #7 When SAT is switched on, a value from before is cleared and is no longer sent to the boiler: MQTT otgw32/room_setpoint on the OTGW32, and BS= on the OTGW32 and on the Original OTGW; red on the old code, green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26, otgw-dev-2: committed locally as e49313dc8, not built, not pushed. The tests have not run yet. Not covered by ADR-380 and not changed: the MQTT topic otgw32/room_setpoint writes MsgID 16 on the OTGW32, the same value as BS=, and does not go through the command list, so it still works while SAT is on. The coordinator put the question whether it must be refused too to Robert.

2026-12-26 otgw-docs: the MQTT topic otgw32/room_setpoint is refused too while SAT is on. Robert, DM 1586312517162893434 (10:19): "A", on the question in DM 1586307583046582283: "ook weigeren als SAT aan staat; het effect is hetzelfde als `BS=`". It is not in e49313dc8 yet; otgw-dev-2 builds it. This answers the open question in the note above.

2026-12-26 otgw-docs: criterion 6 is new. It records the answer of Robert, DM 1586312517162893434, so that the task cannot be closed without proof for this topic. Register entry 710, which extends entry 701.

2026-12-26 otgw-docs: criterion 7 is new. Robert, DM 1586313884397080658 (10:25): "A", on the question in DM 1586313750460370965: "SAT wist zo'n oude waarde bij het aanzetten. Anders doet de weigering maar half werk." The question names otgw32/room_setpoint and says "Voor `BS=` vermoedelijk hetzelfde". For the OTGW32 that is so in the code (OTDirect.ino:4967 and further at 4191976e9): BS= is kept until BS=0. Read, not tested. A BS= that the PIC of an Original OTGW holds is not in the question and not in this criterion.

2026-12-26 otgw-docs: criterion 7 now holds for both boards. The coordinator, 10:32: the question to Robert named BS= ("vermoedelijk hetzelfde"), so his "A" holds for BS= on both boards; the coordinator tells Robert. This replaces the last sentence of the note above.
<!-- SECTION:NOTES:END -->
