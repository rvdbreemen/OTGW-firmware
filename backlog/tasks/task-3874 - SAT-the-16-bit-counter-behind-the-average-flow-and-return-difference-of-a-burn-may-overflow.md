---
id: TASK-3874
title: >-
  SAT: the 16 bit counter behind the average flow and return difference of a
  burn may overflow
status: To Do
assignee: []
created_date: '2026-12-25T23:01:17Z'
updated_date: '2026-12-26T08:56:16Z'
field_updated_at:
  content: '2026-12-26T08:56:16.775Z'
labels:
  - sat
  - bug
milestone: 2.0.1
dependencies: []
priority: medium
ordinal: 3830000
workflow_history:
  - at: '2026-12-25T23:01:20Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
During a burn SAT adds up the difference between flow and return temperature and counts the samples in a 16 bit counter (_cycle_deltasamples, SATcycles.ino:107 and :1282-1283). At the end of the burn it divides the sum by the counter (:1232). After 65535 samples the counter starts again at 0 and the sum does not, so the average becomes too high, or is left out when the counter is just 0.

Robert, interactive in the coordinator session, 2026-12-25, about 23:49, passed on by the coordinator: he chose "16-bits teller SAT" in a list of new tasks. This comes from reading the code. It was not seen on a unit or in a test, so the proof comes first.

How soon it happens is not known. The sample is taken on every pass of the loop, not once per second (SATcontrol.ino:9170-9171), while the temperature samples right below it are taken once per second. At 100 passes per second the counter would be full after about 11 minutes; the real number of passes has to be measured.

What it touches: the two values sat/4h_flow_ret_delta_p50 and sat/4h_flow_ret_delta_p90. A search in the firmware found no control decision that uses them, only MQTT and the debug log.

Point for the implementer: a wider counter alone leaves a sum of very many small values in a float, which loses precision. Taking this sample once per second too, with the temperature samples, solves both.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The number of samples per second is measured on a unit, and the notes say after how many minutes of burn the counter is full
- [ ] #2 A test on the real code with more than 65535 samples and a constant difference is red on the old code and gives that difference on the fix; when the test is green on the old code the task is closed without a code change
- [ ] #3 A short burn gives the same average as before, within 0.1 C, and a burn without a return temperature still gives no value
- [ ] #4 The notes name every place that reads the two values, so that it is clear that SAT controls the boiler as before
- [ ] #5 python evaluate.py --quick shows no new FAIL and the SAT cycle tests are green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".
<!-- SECTION:NOTES:END -->
