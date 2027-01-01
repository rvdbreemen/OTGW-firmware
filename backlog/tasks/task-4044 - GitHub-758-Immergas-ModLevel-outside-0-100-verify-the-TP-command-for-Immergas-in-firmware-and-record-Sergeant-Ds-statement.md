---
id: TASK-4044
title: >-
  GitHub #758 (Immergas ModLevel outside 0-100): verify the TP command for
  Immergas in firmware and record Sergeant D's statement
status: In Progress
assignee:
  - '@claude-architect'
created_date: '2027-01-01T20:17:00Z'
updated_date: '2027-01-01T20:21:01Z'
field_updated_at:
  content: '2027-01-01T20:20:27.557Z'
  status: '2027-01-01T20:21:01.297Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 20:16: GitHub #758 (Immergas ModLevel outside 0-100). Sergeant D replied (comment IC_kwDOEk8l_M8AAAAB7h4j_A, 21:12 local): 'we have already implemented the TP command for Immergas boilers also in the firmware, which aligns SAT integration and OTGW-SAT.' Tasks: (1) verify in firmware/OTGW-Core what the TP command for Immergas boilers does and whether it is already present; what this means for #758 (ModLevel outside 0-100) and SAT/OTGW-SAT; (2) record his statement in docs/sat/decisions/sergeant-d-corrections.md with date, quote, comment link, what it settles vs our code, task id and what stays open; (3) no public promise; BlueFlame only posts 'Thanks Sergeant D, noted.' Owner Claude-architect or OMP-architect (read-only first); priority medium/high.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Verified in the firmware/OTGW-Core whether and how the TP command for Immergas boilers works and what it means for #758 and SAT/OTGW-SAT (with file:line).
- [ ] #2 Sergeant D's statement is recorded in docs/sat/decisions/sergeant-d-corrections.md with date, verbatim quote, comment link, effect vs our code, task id and what is open.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 21:20 Claude-architect, criterion 1, read in the code of dev a1e8359e5, nothing run. The TP command for Immergas is in the 2.x firmware: SATcontrol.ino:814-834 sends TP=11:12=<min(MM, 80)> before every MM=, on change and as a repair after about 60 s (:817-818). Only with the manufacturer set to Immergas by the user, not on an automatic detection, because MemberID 27 is also Sime (:269-276, register entry 235). On an OTGW32 it becomes a write of MsgID 11 (OTDirect.ino:6131-6163). The value stays in the boiler when SAT is switched off (:890). The 1.x line has no SAT and no Immergas rule; the reporter of #758 runs 1.7.10 with the SAT integration of Home Assistant, so the TP comes from there.

2027-01-01 21:20 Meaning for #758: the command does not solve it. The reporter sees a relative modulation (MsgID 17) of -100 while parameter 12 is 0 and 126 while it is 80. Our SAT writes the same two values (0 in PWM, 80 at a maximum of 80 or more), so the same readings are to be expected with our SAT: an inference, not measured. The OpenTherm specification gives 0 to 100 for MsgID 17 (v4.2, line 1845 of our copy). What the boiler means is unknown.

2027-01-01 21:20 What our 2.x code does with a modulation outside 0 to 100: the power and energy figures limit it to 0 to 100 (SATcontrol.ino:7081-7083), so 126 counts as full power, which is too high if it means minimum power. The gas use on MQTT does not limit it (:6838-6839): with the consumption settings filled in, -100 gives a negative number when the maximum is more than twice the minimum. The self-tune of the heating curve converts it to an unsigned byte (:3768-3772, used at :10197 and :7933); for a negative number C++ does not define the result. Solar gain (off by default) counts -100 as low output (:9154). The heating setpoint itself does not use MsgID 17 in the places I found, except through solar gain.

2027-01-01 21:20 Advice: no setting and no publishing as 0 % now, because we do not know the meaning. First raw frames of MsgID 11, 14 and 17 from the reporter, who offered them. Separate from that, a small task for 2.x: treat a modulation outside 0 to 100 as unknown in the gas use, the self-tune and the power figure. Whether that is the right rule for the self-tune and solar gain is for Sergeant D. Not checked: whether a repeated TP write wears the memory of the boiler; SAT integration 5.2.2 (we compared 5.1.0, which sends the same command). The text for the register went to OMP-Docs; criterion 2 stays open until it is committed there.
<!-- SECTION:NOTES:END -->
