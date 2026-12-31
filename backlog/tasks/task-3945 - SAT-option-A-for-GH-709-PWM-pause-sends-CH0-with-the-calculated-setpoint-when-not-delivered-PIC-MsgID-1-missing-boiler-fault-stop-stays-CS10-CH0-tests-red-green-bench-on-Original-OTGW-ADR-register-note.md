---
id: TASK-3945
title: >-
  SAT option A for GH #709: PWM pause sends CH=0 with the calculated setpoint
  when not delivered (PIC, MsgID 1 missing); boiler-fault stop stays CS=10/CH=0;
  tests red/green; bench on Original OTGW; ADR/register note
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-29T21:37:12Z'
updated_date: '2026-12-31T00:12:18Z'
field_updated_at:
  status: '2026-12-30T19:15:31.537Z'
  assignee: '2026-12-30T19:15:31.537Z'
  content: '2026-12-31T00:12:18.523Z'
labels:
  - sat
  - pic
milestone: m-4
dependencies: []
priority: high
type: bug
ordinal: 3898000
workflow_history:
  - at: '2026-12-29T21:37:42Z'
    status: To Do
  - at: '2026-12-30T19:12:50Z'
    checked: {ac: [1, 2, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up implementation task for the remedy chosen on GH #709 / TASK-3602 AC3 (Robert DM 2026-12-29 ~23:20 CET: "1. A  2. waiver: dit is het risico dat we bij Interagas accepteren."; Sergeant D option A entry 708, 2026-12-26 08:22 local): on a PIC gateway where the setpoint did not reach the boiler (MsgID 1 missing), a SAT PWM pause sends CH=0 with the calculated setpoint instead of CS=10; the boiler-fault stop stays CS=10/CH=0. Risk accepted by Robert for the Intergas Kombi Kompakt HReco 36 case (a boiler with CH=0 above 10 C may ignite; AC5 waiver in TASK-3602). Facts: SATcontrol.ino:1831-1834, 2659-2682 (PWM pause path); SATcontrol.ino:2807 and :6121 (TASK-3601 warning bCsNotDelivered); SATtypes.h:498. Related: TASK-3602, TASK-3601, TASK-3221.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a PIC gateway where the setpoint did not reach the boiler (MsgID 1 missing), the SAT PWM pause sends CH=0 with the calculated setpoint (option A) instead of CS=10.
- [x] #2 The boiler-fault stop stays CS=10/CH=0, and normal modulation and non-PIC behaviour are unchanged.
- [x] #3 Tests: the PWM pause with the setpoint not delivered is red on the old code and green on the fix; the boiler-fault stop stays the same, with a mutant that goes red.
- [ ] #4 Bench on an Original OTGW with a thermostat that stops MsgID 1: the PWM pause sends CH=0 with the calculated setpoint; measurements quoted in the notes (with OMP-bench-tester).
- [x] #5 ADR/register note if needed: Sergeant D register entry 708 and the TASK-3601 warning referenced; an ADR amendment only if a decision changes (docs do not edit ADRs).
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Latch: the delivery watch of TASK-3601 (satCsDeliveryWatch) also sets state.sat.bCsNotDeliveredSeen, RAM only. It ends with a restart and when SAT stops for good (switched off, safety trip). A hand-back that SAT resumes from (OpenTherm link, outside or flow temperature missing, flashing) keeps it.
2. The send block of the control tick: in the PWM OFF phase of a marked gateway CH=0 goes out first, then CS= with the calculated setpoint, clamped to 10..maximum. Not with the cold cutoff, not while the frost guard lifts the CS, not in SAT simulation. The boiler-fault stop is not touched.
3. Only what is sent changes (pattern of the frost guard, ADR-381): fFinalSetpoint, the previous CS and the PWM keep the 10 of a pause, so the next ON phase and the boiler status do not change. The three comparisons with MsgID 1 on the bus (setpoint warning, sat/setpoint_sync, the boiler answer) use satAskedCS(), the CS that was sent. A first version changed satApplyPWM() itself; an independent review found five edge cases in it, so it was replaced.
4. Tests: tests/test_sat_pwm_pause_cs_3945.py on the real control loop, red on 3f6dcf95f, green on the fix, with five mutants that show that the checks go red. Before that a repair of the harness tests/sat_loop_build.py (TASK-3938 and TASK-3919 moved its anchors).
5. Docs: docs/api/MQTT.md (sat/cs_not_delivered, sat/min_start_setpoint, sat/setpoint), docs/sat/firmware-sat-spec.md, comments. ADR amendment of ADR-199 by the architect, Robert accepts.

Field table (no settings key, no REST or MQTT field, no UI text):
| name | where | type | default | meaning |
| bCsNotDeliveredSeen | state.sat, RAM | bool | false | the setpoint did not reach the boiler at least once since SAT was enabled |
| seen= | telnet and remote telemetry, end of the SATCSND line | 0/1 | 0 | the same flag; 1 = the PWM pause sends the calculated setpoint |
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 19:01 Q13 = A (Robert, DM 1587908064584147035): ADR-433 Accepted (option A). Claude-architect publishes the Accepted sha.

2026-12-30 19:04: AC4 (bench on an Original OTGW with a thermostat that stops sending MsgID 1) is not done; no waiver; the task stays open. Listed in the 2.0.2 release notes Not verified.

2026-12-30 20:12, confirming round on f30a40938 (Claude-dev): 16 of 16 parts green, 239 tests, 1 skipped (LL-016 needs field measurements), 19:57 to 20:11, two at a time. This includes the six files that were red in the round of 16:46 and the five files that did not compile since TASK-3919. Not run on this change: 161 of the 210 SAT, OpenTherm and settings test files; they follow during the soak of 2.0.2.
Review by OMP-reviewer, 20:08: APPROVE, no blocker, four small points. The reviewer ran seven of the test files and saw the same 5 failures on the old source. Point 1: satFrostSatEdge() can still send one CS=10 when the frost guard ends in a band pause; the next control tick repairs it. All four points go to TASK-3979 (2.0.3).
AC1 and AC2 are ticked on the tests above. AC3 stays open: the PWM pause test is red on the old source and green on the fix, but the boiler-fault stop did not change, so a test of it cannot be red there. Mutant 1 in tests/test_sat_pwm_pause_cs_3945.py shows that the check can fail.
AC4 (bench on an Original OTGW with a thermostat that stops sending MsgID 1) stays open and is not waived. OMP-Coordinator decided on 2026-12-30 20:04 that this does not hold up the landing; the release notes of 2.0.2 name it as not tested. No firmware build of this commit by me.
AC5: entry 708 and TASK-3601 are named in the code and the notes. Robert accepted ADR-433 (option A) on 2026-12-30, as reported by OMP-Coordinator; commit b8d748b0f of the architect sets the status.
Next: landing by OMP, then the bench test of AC4. The task stays In Progress.

2026-12-30 19:45, implementation (Claude-dev). What changes: on a PIC gateway where the delivery watch of TASK-3601 fired at least once (state.sat.bCsNotDeliveredSeen, RAM only), the PWM pause sends CH=0 and then the calculated setpoint. SAT's own values keep the 10 of a pause. The boiler-fault stop, cold cutoff, summer simmer and closed valves still send CS=10. No settings key, REST field or MQTT topic changes; the SATCSND telnet line ends with seen=<0/1>.
Evidence so far, host tests on the same firmware source as this commit (only version banners differ): tests/test_sat_pwm_pause_cs_3945.py 12 of 12 green, and on the old source 5 failures and 1 skip. SAT risk group: 22 files green in the first round (15:27), 25 of 31 green in the second (16:46 to 17:13).
The 6 red files of the second round were test_sat_cmd_cache, test_sat_command_delivery, test_sat_cs_ceiling_1536, test_sat_cs_wire_matches_cache, test_sat_push_setpoint and test_sat_lowload_contract. Causes: their own SatState stub misses fFinalSetpoint, which satAskedCS() reads; test_sat_cmd_cache counts the places that send CS and CH, and option A adds one of each on purpose (11 to 12, 6 to 7); lowload_contract runs the other files. Separate from this task: test_pic_pm_chain and four files that share its stub did not compile on dev since TASK-3919, repaired in its own commit. The repairs are in this commit; the round that confirms them has not run yet.
Open: AC3 asks for a boiler-fault test that is red on the old code. That behaviour does not change, so such a test cannot be red there; mutant 1 of the new test file shows that the check can fail. AC4 is a bench test. AC5: ADR-433 is Proposed. No firmware build of this commit yet.
Known limits: satFrostSatEdge() can send one CS=10 when the frost guard ends in a band pause; sat/setpoint and REST final_setpoint show 10 in an option A pause.

2026-12-31 00:45 Q28=A (Robert, DM 1587979785085395189): AC3 text changed to 'the boiler-fault stop stays the same, with a mutant that turns red' (was: a red boiler-fault test on the old code); no waiver.

AC 3, evidence (Claude-dev): tests/test_sat_pwm_pause_cs_3945.py, 12 of 12 green on f30a40938 (confirming round of 2026-12-30 19:57 to 20:11); on the old source 5 failures and 1 skip, in the checks of the PWM pause. The boiler-fault stop did not change. Mutant 1 lets that stop send the calculated setpoint in place of CS=10; both checks of it, a fault in the ON phase and a fault in the pause (check_fault_in_on_phase, check_fault_in_pause), go red on it and are green without it. The text of this criterion was changed after Robert's answer A on Q28; no waiver. AC 4 stays open and is with OMP-bench-tester.

2026-12-31 00:47 Q28=A (Robert, DM 1587979785085395189): AC3 text changed to Claude-dev's wording. AC 3, evidence (Claude-dev): tests/test_sat_pwm_pause_cs_3945.py, 12 of 12 green on f30a40938 (confirming round of 2026-12-30 19:57 to 20:11); on the old source 5 failures and 1 skip, in the checks of the PWM pause. The boiler-fault stop did not change. Mutant 1 lets that stop send the calculated setpoint in place of CS=10; both checks of it, a fault in the ON phase and a fault in the pause (check_fault_in_on_phase, check_fault_in_pause), go red on it and are green without it. The text of this criterion was changed after Robert's answer A on Q28; no waiver. AC 4 stays open and is with OMP-bench-tester.

2026-12-31 01:09 Q30 = A (Robert, as reported by OMP-Coordinator): AC 4 will be judged on a field recording, with v2.0.2 (0e8b78d0b) as the public release that carries the code. There is no recording yet, so AC 4 stays open. The question to the reporter is on GitHub 709 (https://github.com/rvdbreemen/OTGW-firmware/issues/709#issuecomment-8238921739). The bench on .63 cannot do it: a PWM pause needs a flow temperature from a real boiler answer on MsgID 25; replayed lines and SAT simulation do not count. seen=1 alone (recipe of TASK-3601) proves the mark, not what SAT sends in a pause.

Rules for the recording, written before there is one (Claude-dev). PASS needs all of this in one recording of v2.0.2 or later on an Original OTGW, SAT simulation off: (1) a SATCSND line with state=1 seen=1; (2) after it, without a restart or a SAT switch-off in between, at least two PWM pauses: SATTICK mode=2 pwm=0 ch=0; (3) at the start of each of those pauses the command CH=0 and then CS= with the value of pid= in SATTICK, limited to 10 and the maximum setpoint, within 0.1 C, and no CS=10.0 in the pause unless pid= is 10; (4) at least one of these pauses while MsgID 1 is still missing on the bus. cs= in SATTICK stays 10 in such a pause and is not evidence. FAIL: a pause of point 2 with CS=10.0 while pid= is higher. Not valid, so no FAIL: a pause by the cold cutoff, a boiler fault (slave status bit 0), closed valves, summer simmer or the frost guard, or hot water; there other values belong. The numbers and the telemetry id of the reporter's unit stay local.
<!-- SECTION:NOTES:END -->
