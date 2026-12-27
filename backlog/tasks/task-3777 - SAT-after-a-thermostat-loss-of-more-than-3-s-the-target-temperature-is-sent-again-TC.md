---
id: TASK-3777
title: >-
  SAT: after a thermostat loss of more than 3 s the target temperature is sent
  again (TC=)
status: In Review
assignee:
  - '@otgw-dev'
created_date: '2026-12-23T18:21:31Z'
updated_date: '2026-12-27T04:27:11Z'
field_updated_at:
  status: '2026-12-27T04:27:11.055Z'
  assignee: '2026-12-26T09:39:40.416Z'
  content: '2026-12-27T04:27:11.056Z'
labels:
  - firmware
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3736000
workflow_history:
  - at: '2026-12-23T18:23:33Z'
    status: To Do
  - at: '2026-12-26T09:39:40Z'
    from: To Do
    status: In Progress
  - at: '2026-12-27T04:27:11Z'
    from: In Progress
    status: In Review
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. After the thermostat has been away for more than 3 s and comes back, SAT does not send TC= again until its target changes, so the thermostat may miss the value. Check the register entries on SAT and the thermostat first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 With Push setpoint on, SAT sends its target temperature (TC=) once more when the gateway reported the thermostat lost and it is back, without a change of the target. With Push setpoint off nothing is sent, and a thermostat that refuses gets no second try
- [x] #2 A host test is red on the old code and green on the fix
- [x] #3 With Push setpoint and Follow thermostat on: when the user changed the setpoint on the thermostat while it was disconnected, SAT sends nothing at its return and takes over the value of the thermostat. Host test, red on a version that sends SAT's old target
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: the title said "room temperature"; TC= carries the target temperature. Criterion 1 has the two limits of Robert, interactive in the coordinator session, 2026-12-26, 09:57, passed on by the coordinator: "Ja, één keer". The question and its options are in the local file _comms/task-3777/question.md. Register entry 709, which amends entry 16 for this case.

Robert, interactive in the coordinator session, 2026-12-26, asked between about 19:47 and 20:04, passed on by the coordinator: "Wat 27 dec klaar is (Recommended)", to the question what happens with TASK-3705, TASK-3777, TASK-3779 and TASK-3881 in 2.0.0. The option said: what is done and tested on 27 December goes into 2.0.0; the rest goes to 2.0.1, with his waiver and as a known issue. So this task stays on 2.0.0 until the end of 27 December. And on this task: "Ja, één keer (Recommended)": after the thermostat was away, SAT sends its target once more (option A). The criteria stay as they are. The limit of option A, as the coordinator wrote it down that day: a change made on the thermostat while it was disconnected is lost.

Robert, interactive in the coordinator session, 2026-12-26, before 20:21, passed on by the coordinator: "Draai overnemen (Recommended)", to the question what happens when somebody turned the thermostat while it was disconnected: SAT sends nothing and takes over the value of the thermostat. #3 added for this, text by otgw-docs. It replaces the limit in the note above, which said that such a change is lost. "Ja, één keer" stays for a return without a change (#1).

Register entry 712 (local, not pushed yet) holds this choice; it amends entry 709. With Follow thermostat off, entry 709 stays: SAT sends its target once.

beta.1010 (note of otgw-dev, 2026-12-26). What it does. The status code of the PIC and of OT-Direct tells SAT when the thermostat is lost and when it is back (satNotifyThermostat()). At the loss SAT marks its value, after the return satPushAgainStep() sends TC= once more. When the gates of the control loop hold SAT back, the step waits until SAT regulates again. A full queue: the value goes with the next control tick.

When not. Push setpoint off; a value that SAT adopted from the thermostat; SAT switched off in between; a thermostat that had refused the value (push_refused, known 300 s after the push). A thermostat that is lost before that verdict gets one extra push, and no further one until it has shown a pushed value. On OT-Direct a start without a thermostat also counts as a loss, so one extra TC= with SAT's own target can follow when the thermostat appears for the first time.

With Follow thermostat on. The first MsgID 16 after the return decides. SAT remembers the setpoint the thermostat had by itself, so not an echo of a TC=. The same value (within 0.095 C) or still the pushed one (within 0.25 C): the target goes out. Another value: the normal Follow rule takes it over after two equal frames, and nothing is sent. Until then the control tick sends no TC= either; lost again during that wait, the same rule starts once more at the next return. No usable value in 5 minutes: the target goes out. A thermostat that never wrote MsgID 16 is not waited for.

Decisions. Entry 709 and Robert 2026-12-26: "Ja, één keer" (only with Push setpoint on, no second try for a thermostat that refuses). Entry 712 and Robert 2026-12-26: "Draai overnemen (Recommended)".

Limits. 1) Turned back to exactly the old own setpoint, or to within 0.25 C of SAT's target: not seen as a change, SAT sends its target. 2) The thermostat's own schedule moved on during the loss: counts as a change. 3) After a restart of the gateway the own setpoint is not known when the first value it reads is an echo of SAT's TC=: then the value of the thermostat is taken over, as without this change. 4) A TC= that goes out while the thermostat is away (the target changed on the web page, or a restart of the PIC) is in force at the return, and a thermostat that follows it shows that value instead of the changed one.

Static RAM. 3 bytes more for this change; state.debug.iRestCap (one byte) moves next to the one-byte flags of DebugSection, which saves 4 bytes. Sums, not yet measured in a build.

Evidence. Old code = 87a88d30f (beta.1006); nothing in this part changed between that and the base of this commit. tests/test_sat_push_after_return_3777.py runs the real SAT, OT-Direct and PIC status code together, for every second between the control tick and the MsgID 16 of the thermostat. 51 tests green, with 30 wrong variants that must fail; on the code without this change 22 of the tests fail, without an error. On the code of beta.1012, with TASK-3900 on top: 51 tests green as well. evaluate.py --quick: 114 checks passed, 1 warning (as before), 0 failed.

Not proven. A real thermostat on a gateway: no bench unit has one.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9).

Evidence: tests/test_sat_push_after_return_3777.py, 51 of 51 green on f07e5796e. #1: test_back_after_20_s_shows_the_target_of_sat_again, test_each_loss_and_return_gives_one_push, test_push_off_sends_nothing, test_a_thermostat_that_refused_gets_no_second_push. #2: without the change 22 of the 51 fail, no errors; 30 wrong variants of the code are refused. #3: test_with_follow_on_a_change_during_the_loss_is_taken_over, red on the earlier version that sends SAT's old target (13 scenes). Not proven: a run on a gateway with a thermostat.
<!-- SECTION:NOTES:END -->
