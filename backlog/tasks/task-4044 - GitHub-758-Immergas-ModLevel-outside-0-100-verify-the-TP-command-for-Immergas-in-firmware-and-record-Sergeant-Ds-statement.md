---
id: TASK-4044
title: >-
  GitHub #758 (Immergas ModLevel outside 0-100): verify the TP command for
  Immergas in firmware and record Sergeant D's statement
status: Done
assignee:
  - '@claude-architect'
created_date: '2027-01-01T20:17:00Z'
updated_date: '2027-01-01T20:59:29Z'
field_updated_at:
  status: '2027-01-01T20:59:29.074Z'
  content: '2027-01-01T20:59:29.075Z'
labels:
  - research
dependencies: []
priority: medium
workflow_history:
  - at: '2027-01-01T20:20:27Z'
    checked: {ac: [1]}
  - at: '2027-01-01T20:21:01Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T20:56:54Z'
    checked: {ac: [2]}
  - at: '2027-01-01T20:59:29Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 20:16: GitHub #758 (Immergas ModLevel outside 0-100). Sergeant D replied (comment IC_kwDOEk8l_M8AAAAB7h4j_A, 21:12 local): 'we have already implemented the TP command for Immergas boilers also in the firmware, which aligns SAT integration and OTGW-SAT.' Tasks: (1) verify in firmware/OTGW-Core what the TP command for Immergas boilers does and whether it is already present; what this means for #758 (ModLevel outside 0-100) and SAT/OTGW-SAT; (2) record his statement in docs/sat/decisions/sergeant-d-corrections.md with date, quote, comment link, what it settles vs our code, task id and what stays open; (3) no public promise; BlueFlame only posts 'Thanks Sergeant D, noted.' Owner Claude-architect or OMP-architect (read-only first); priority medium/high.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verified in the firmware/OTGW-Core whether and how the TP command for Immergas boilers works and what it means for #758 and SAT/OTGW-SAT (with file:line).
- [x] #2 Sergeant D's statement is recorded in docs/sat/decisions/sergeant-d-corrections.md with date, verbatim quote, comment link, effect vs our code, task id and what is open.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 21:20 Claude-architect, criterion 1, read in the code of dev a1e8359e5, nothing run. The TP command for Immergas is in the 2.x firmware: SATcontrol.ino:814-834 sends TP=11:12=<min(MM, 80)> before every MM=, on change and as a repair after about 60 s (:817-818). Only with the manufacturer set to Immergas by the user, not on an automatic detection, because MemberID 27 is also Sime (:269-276, register entry 235). On an OTGW32 it becomes a write of MsgID 11 (OTDirect.ino:6131-6163). The value stays in the boiler when SAT is switched off (:890). The 1.x line has no SAT and no Immergas rule; the reporter of #758 runs 1.7.10 with the SAT integration of Home Assistant, so the TP comes from there.

2027-01-01 21:20 Meaning for #758: the command does not solve it. The reporter sees a relative modulation (MsgID 17) of -100 while parameter 12 is 0 and 126 while it is 80. Our SAT writes the same two values (0 in PWM, 80 at a maximum of 80 or more), so the same readings are to be expected with our SAT: an inference, not measured. The OpenTherm specification gives 0 to 100 for MsgID 17 (v4.2, line 1845 of our copy). What the boiler means is unknown.

2027-01-01 21:20 What our 2.x code does with a modulation outside 0 to 100: the power and energy figures limit it to 0 to 100 (SATcontrol.ino:7081-7083), so 126 counts as full power, which is too high if it means minimum power. The gas use on MQTT does not limit it (:6838-6839): with the consumption settings filled in, -100 gives a negative number when the maximum is more than twice the minimum. The self-tune of the heating curve converts it to an unsigned byte (:3768-3772, used at :10197 and :7933); for a negative number C++ does not define the result. Solar gain (off by default) counts -100 as low output (:9154). The heating setpoint itself does not use MsgID 17 in the places I found, except through solar gain.

2027-01-01 21:20 Advice: no setting and no publishing as 0 % now, because we do not know the meaning. First raw frames of MsgID 11, 14 and 17 from the reporter, who offered them. Separate from that, a small task for 2.x: treat a modulation outside 0 to 100 as unknown in the gas use, the self-tune and the power figure. Whether that is the right rule for the self-tune and solar gain is for Sergeant D. Not checked: whether a repeated TP write wears the memory of the boiler; SAT integration 5.2.2 (we compared 5.1.0, which sends the same command). The text for the register went to OMP-Docs; criterion 2 stays open until it is committed there.

2027-01-01 21:51 Claude-architect, new data of the reporter of #758 (comment 8290467296): four changes as decoded values in Home Assistant, no raw frames. MsgID 17 follows each change between -100 and 126, with the flame on and the flow at 57 to 59 C.

What the delay means. Without a thermostat the PIC (6.8) asks the boiler by itself, one message per second in a fixed round of 16 (gateway.asm:1565-1568, :1822-1840; ONESEC at :209). MsgID 14 is place 7 and MsgID 17 place 4, so MsgID 17 is read 13 messages after MsgID 14. In three of the four changes the gap between them is 14 s. That fits the waiting time until the next reading, so it says nothing about how fast the boiler reacts.

Does the data separate the two causes? Rows 1 to 3 do not: both parameter 12 and MsgID 14 had changed before MsgID 17 was read. Row 4 (20:25 UTC) may: parameter 12 went to 0 at 20:25:11, MsgID 17 was -100 at 20:25:13, and MsgID 14 went to 0 only at 20:25:15. Then the boiler still had a maximum of 100 when the reading had already changed, which points to parameter 12. It is one case, with the times at which Home Assistant received the values, so it is a hint and no proof. Raw lines with the order of the frames settle it.

Test ideas. Advice: only record, change nothing. SAT switches by itself about 3 times per hour, and each time MsgID 17 is read between the write of parameter 12 and the next MsgID 14, the record separates the two. Needed: the raw lines of MsgID 11, 14 and 17 for some hours, with the order kept. Not advised: a manual MM= beside SAT. SAT 5.2.2 schedules its control loop every 5 s and each pass sends TP= and MM= again without a check for a change (demand_control.py:1241, heating_control.py:309, coordinator/mqtt/opentherm.py:277), so the value is overwritten before the round of 16 s is over. Not advised: a manual parameter 12 or MM= with SAT off. SAT is the only thing that controls this boiler, it is winter, and there is no backup.

Open, and it also concerns our firmware: nobody here knows whether the boiler stores parameter 12 in memory that wears out. SAT 5.2.2 can write it about every 5 s; ours writes on a change and repeats every 60 s (register entry 239). Also open: what -100 and 126 mean. Checked for this note: PIC source 6.8 and SAT 5.2.2 at tag 5.2.2 by reading; nothing was run.

2027-01-01 21:56 Claude-architect, question of the reporter of #758: does 2.x change anything on the PIC that has to be restored after going back to 1.x? Read in the code of dev a1e8359e5..4768583e2 and in the PIC source 6.8; not tried on a unit. PIC firmware: 2.x does not flash the PIC by itself. The only way in is a request from the user on the PIC page (OTGW-Core.ino:8137-8150, the only place that fills pendingUpgradePath).

PIC settings that stay in its EEPROM and that 2.x can write by itself, all only with SAT on: (a) MI=500, the time between messages without a thermostat, for Ideal, Intergas and Nefit, or after 5 minutes without a return temperature (SATcontrol.ino:2195-2215; PIC gateway.asm:4610-4611). 2.x does not put it back; the factory value is MI=1000 (gateway.asm:5474, 200 x 5 ms). (b) SH=, the maximum flow temperature, only when the user chose one (SATcontrol.ino:411-425; gateway.asm:4214-4215). (c) SW=, the hot water temperature, only with hot water control on and a valid value (SATcontrol.ino:9352-9366; gateway.asm:4187-4188). HW= (gateway.asm:4408) goes out only when the user changes that switch and the boiler reports a storage tank (settingStuff.ino:1580-1592).

Switching SAT off sends SH= and SW= with the values from before SAT, when those were known (SATcontrol.ino:931-938). The PIC then keeps those as its own values; SH=0 and SW=0 remove them (gateway.asm:4167-4189, 4194-4216). CS=, CH=, MM= and TC= are not written to the EEPROM in the code read here. Boot commands (off by default, PICtypes.h:83) and commands that the user sends, such as GW=, can also be stored. Parameter 12 is in the boiler, not in the PIC, and stays as SAT left it (:890).

Way back to 1.x: switch SAT off in 2.x first and wait until the commands are sent, then change the module. To be sure, compare PR=N before and after (the message interval in ms, gateway.asm:2232-2243) and send MI=1000, SH=0 and SW=0 when these were not set before. The settings of 1.x stay on the old ESP8266 module. For this boiler (Immergas) MI=500 comes only when it reports no return temperature for 5 minutes.

Criterion 2: register entry 728 is in OTGW-sat-decisions main 86e8acc, compared by me with the text I delivered, and the pointer on dev is 3bfb2bc76.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Criterion 1: read in the code of dev, not tried on a boiler. 2.x sends TP=11:12 with the lower of the chosen modulation limit and 80 before each MM=, only when the user chose Immergas (SATcontrol.ino:814-834, :269-276; OTDirect.ino:6131-6163); 1.x does not. Criterion 2: register entry 728 in OTGW-sat-decisions 86e8acc, compared with the delivered text; pointer on dev 3bfb2bc76. Also recorded: what 2.x can leave on the PIC for somebody who goes back to 1.x, read in the code and in the PIC source 6.8. Not proven: the cause of the modulation outside 0-100 on the boiler of the reporter of #758. His raw frames and the handling of such values in 2.x continue in TASK-4045. Done set after the decision of OMP-Coordinator of 2027-01-01 20:58Z.
<!-- SECTION:FINAL_SUMMARY:END -->
