---
id: TASK-3806
title: >-
  Test test_loadtest_restcap_sweep.py must not depend on the speed of the
  computer
status: To Do
assignee: []
created_date: '2026-12-24T01:23:22Z'
updated_date: '2026-12-24T12:43:11Z'
field_updated_at:
  content: '2026-12-24T12:43:11.507Z'
labels:
  - testing
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/task-3740-wip-20261223/round-192fc9d45/
priority: low
ordinal: 3762000
workflow_history:
  - at: '2026-12-24T01:23:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/test_loadtest_restcap_sweep.py checks scripts/loadtest_sweep.py against a simulated gateway with real threads and real waiting times. On 2026-12-24 test_a_higher_cap_sheds_fewer_503_and_the_cap_is_restored was red three times on the laptop: at 02:07 and 02:11 on 192fc9d45 and at 02:14 on fc1e3aaac. It expects that a limit of 6 requests at a time gives less than half the refusals (HTTP 503) of a limit of 2. Measured: 64 %, 59 % and 57 %, allowed 49 %. The simulated clients try again at once after a refusal, so the number of refusals probably follows the speed and the load of the computer. That was read in the code, not measured. The test does not use the firmware source. It is done after the landing of TASK-3740.

Robert, interactive in the coordinator session, read back 02:16 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The cause is shown by a measurement: the same test with a different speed or load of the computer gives another share of refusals.
- [ ] #2 The test still answers its question: does a higher limit give fewer refusals.
- [ ] #3 The test gives the same result on an idle and on a busy laptop: 10 runs of each, all green, with the share of refusals of each run in the notes.
- [ ] #4 The test goes red when the limit has no effect (a planted fault in the simulated gateway).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Nine more measurements by otgw-dev-2 on eab86695c, 2026-12-24 (OTGW-field-data/_evidence/rc2-full/PROOF_RC2.md). Rule written before the run: all 9 inside the limit, else not explained. Result: 5 of 9 outside. Full file at 13:13: 0.559 against a limit of 0.490. The 8 repeats (share of refusals at cap 6 divided by that at cap 2, limit 0.500): 0.511, 0.555, 0.430, 0.538, 0.472, 0.487, 0.586, 0.469. Processor per repeat 38 to 49 % on average, highest 74 %, so a busy laptop is not needed for the red. The higher cap refused less in all 8 (42 to 57 % against 98 %); only the factor two is missed. The test was green at 09:58 on 5d0cbb4da, and the test and the script did not change since then.

AC1 expects the speed or the load of the computer as the cause. These measurements do not support that; the cause is not known. The text of AC1 is unchanged: a change needs the words of Robert. RC2 went out with this test red (Robert, interactive 13:30 on 2026-12-24: "Ja, RC2 mag uit (Recommended)").
<!-- SECTION:NOTES:END -->
