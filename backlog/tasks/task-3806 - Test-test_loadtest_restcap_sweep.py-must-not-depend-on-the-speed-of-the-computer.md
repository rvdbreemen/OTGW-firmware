---
id: TASK-3806
title: >-
  Test test_loadtest_restcap_sweep.py must not depend on the speed of the
  computer
status: Done
assignee: []
created_date: '2026-12-24T01:23:22Z'
updated_date: '2026-12-27T05:42:42Z'
field_updated_at:
  status: '2026-12-27T05:42:42.391Z'
  content: '2026-12-27T05:42:42.391Z'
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
  - at: '2026-12-26T07:20:36Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-27T05:41:46Z'
    from: To Do
    status: In Review
  - at: '2026-12-27T05:42:42Z'
    from: In Review
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/test_loadtest_restcap_sweep.py checks scripts/loadtest_sweep.py against a simulated gateway with real threads and real waiting times. On 2026-12-24 test_a_higher_cap_sheds_fewer_503_and_the_cap_is_restored was red three times on the laptop: at 02:07 and 02:11 on 192fc9d45 and at 02:14 on fc1e3aaac. It expects that a limit of 6 requests at a time gives less than half the refusals (HTTP 503) of a limit of 2. Measured: 64 %, 59 % and 57 %, allowed 49 %. The simulated clients try again at once after a refusal, so the number of refusals probably follows the speed and the load of the computer. That was read in the code, not measured. The test does not use the firmware source. It is done after the landing of TASK-3740.

Robert, interactive in the coordinator session, read back 02:16 on 2026-12-24: "Ja, in 2.0.0".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The cause is shown by a measurement: the same test with a different speed or load of the computer gives another share of refusals.
- [x] #2 The test still answers its question: does a higher limit give fewer refusals.
- [x] #3 The test gives the same result on an idle and on a busy laptop: 10 runs of each, all green, with the share of refusals of each run in the notes.
- [x] #4 The test goes red when the limit has no effect (a planted fault in the simulated gateway).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Nine more measurements by otgw-dev-2 on eab86695c, 2026-12-24 (OTGW-field-data/_evidence/rc2-full/PROOF_RC2.md). Rule written before the run: all 9 inside the limit, else not explained. Result: 5 of 9 outside. Full file at 13:13: 0.559 against a limit of 0.490. The 8 repeats (share of refusals at cap 6 divided by that at cap 2, limit 0.500): 0.511, 0.555, 0.430, 0.538, 0.472, 0.487, 0.586, 0.469. Processor per repeat 38 to 49 % on average, highest 74 %, so a busy laptop is not needed for the red. The higher cap refused less in all 8 (42 to 57 % against 98 %); only the factor two is missed. The test was green at 09:58 on 5d0cbb4da, and the test and the script did not change since then.

AC1 expects the speed or the load of the computer as the cause. These measurements do not support that; the cause is not known. The text of AC1 is unchanged: a change needs the words of Robert. RC2 went out with this test red (Robert, interactive 13:30 on 2026-12-24: "Ja, RC2 mag uit (Recommended)").

2026-12-25, otgw-dev, test only, no firmware change. Cause, measured on the old scene with 6 clients and one more reader, two runs per setting: when a refusal takes no extra time, a limit of 6 refuses 24.1 % and 43.2 % of the requests, that is 0.25 and 0.45 times the share at a limit of 2, and the test allowed 0.50. With 20 ms more per refusal it is 4.2 % and 1.3 % (0.06 and 0.02 times). So the result follows the time of a refusal and also differs much between two equal runs. None of these ten runs went over 0.50; the red runs are the ones in the description. Now at most 6 requests come in at the same time, so a limit of 6 refuses nobody and a limit of 2 still refuses many. The test file: 32 tests green, with one test on a slower simulated computer and one where the limit has no effect. Ten runs without extra load from this test, while other work kept the laptop at 88 %: 10 green, share of 503 at a limit of 2 between 0.949 and 0.952, at a limit of 6 exactly 0. Ten runs on a busy laptop (8 busy processes on 16 processors, 100 % during the test): 10 green; at a limit of 2: 0.956, 0.955, 0.955, 0.955, 0.956, 0.955, 0.956, 0.955, 0.957, 0.957; at a limit of 6 exactly 0 each time. Ten runs on a quiet laptop with no other test next to it: 10 green, processor at 43 % before and 23 to 33 % during the test; at a limit of 2: 0.956, 0.956, 0.955, 0.956, 0.955, 0.956, 0.956, 0.956, 0.956, 0.956; at a limit of 6 exactly 0 each time. No tick in this note.

2026-12-26 otgw-docs, evidence opened and read. On dev in cdf01c505, test only. #1: the share of refusals follows the time that a refusal takes: at a limit of 6 it is 24.1 % and 43.2 % without extra time and 4.2 % and 1.3 % with 20 ms more (wt-rc3-top_m3806.txt). #2: the test compares a limit of 6 with a limit of 2 as before: 0 against about 0.955. #3: 10 runs on a quiet and 10 on a busy laptop, all green, the shares are in the note above (x7/wt-rc3-top_r3806.txt and wt-rc3-top_r3806.txt). #4: test_a_cap_without_effect_is_noticed. Whole file 32 green. Evidence: OTGW-field-data/_comms/task-3806-20261225/results/.

In Review, 2026-12-27, on the decision of the coordinator (06:44). Not proven: nothing is open in the criteria. Limits: the gateway in this test is a simulation on the computer, so it says nothing about the speed or the refusals of a real gateway. The ten measuring runs of 2026-12-25 did not go over the old limit of 0.50, so they show that the result depends on the time of a refusal, not each red run of 2026-12-24. The change is in the test only, so there is no signal from the field to wait for.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The test of the load tool no longer depends on the speed of the computer (cdf01c505, test only, no firmware change). At most 6 requests now come in at the same time, so a limit of 6 refuses nobody and a limit of 2 still refuses many. #1: cause measured on the old scene, two runs per setting: at a limit of 6 the share of refusals is 24.1 % and 43.2 % when a refusal takes no extra time, and 4.2 % and 1.3 % when it takes 20 ms more. #2: the test still compares a limit of 6 with a limit of 2: 0 against about 0.955. #3: 10 runs on a quiet laptop (processor 23 to 33 %) and 10 on a busy one (100 %), all green, shares in the notes. #4: test_a_cap_without_effect_is_noticed, with a planted fault in the simulated gateway. The whole file is 32 of 32 green in the full round for RC4 (OTGW-field-data/_evidence/rc4-1017/result.txt, 2026-12-27 05:10). Other evidence: OTGW-field-data/_comms/task-3806-20261225/results. Limits: the gateway in this test is simulated, so it says nothing about a real gateway; the measuring runs did not go over the old limit of 0.50, so the red runs of 2026-12-24 were not repeated one by one. Follow-up: none. Waivers: none.
<!-- SECTION:FINAL_SUMMARY:END -->
