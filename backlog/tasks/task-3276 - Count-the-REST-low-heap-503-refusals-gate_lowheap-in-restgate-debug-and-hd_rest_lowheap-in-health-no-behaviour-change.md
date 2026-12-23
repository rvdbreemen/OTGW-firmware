---
id: TASK-3276
title: >-
  Count the REST low-heap 503 refusals: gate_lowheap in restgate debug and
  hd_rest_lowheap in health (no behaviour change)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-05T04:54:00Z'
updated_date: '2026-12-23T17:35:15Z'
field_updated_at:
  content: '2026-12-23T17:35:15.179Z'
labels:
  - rest
milestone: 2.0.0
dependencies: []
ordinal: 1256000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench 2026-12-05 (build 557+c4461e3): the page saw 25 of 27 refusals in one run that iRest503Count, gate_* and health did not count. sendApiBusy(F(low heap)) at 7 sites (restAPI.ino x5, SATcontrol.ino, graphHistoryStuff.ino) refuses on a per-handler floor (maxblock < 8192), not on the ADR-300 admission rule (maxblock 8192 AND freeheap 22528). Add one counted reason through one helper; no change to which requests are refused.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test calling the real helper shows the counter rises per low-heap refusal; red on the code before
- [ ] #2 hd_rest_lowheap in health debug block, gate_lowheap in /api/v2/debug/restgate and the restgate telnet line (prerelease)
- [ ] #3 evaluate --quick no new FAIL; no change to which requests are refused
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 backlog audit: code on origin/dev (3030bd329, 91507e575) with tests/test_rest_lowheap_count.py, first in beta.574. The task file has no notes or ticks; I did not run the test.

Waiver AC1 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC2 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC3 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC1 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"

Waiver AC2 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"

Waiver AC3 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"

2026-12-23, otgw-heap, test repair: scripts/tests/test_heap_soak_driver.py stopped before its first test since this task moved the message "low heap" from sendDeviceInfoV2() into sendApiBusyLowHeap(). The test now reads the message there and checks that device/info refuses through that helper. Behind it stood a second difference: the simulate status has a field "timing" since TASK-1508, which the stub did not fill. Only the test changed.

Evidence of the test repair, 2026-12-23: before, the contract stopped with "no sendApiError(503, ...) found" and 0 tests ran; with only that repaired, Ran 19, 11 failures (the missing "timing" value); now Ran 19 tests in 97.930s, OK. The contract still goes red when device/info no longer calls the helper and when the text leaves the helper (both tried on a changed copy of restAPI.ino).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Forced Done by maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Open AC: AC1 host test shows the counter rises per low-heap refusal (red before), AC2 hd_rest_lowheap in the health debug block and gate_lowheap in /api/v2/debug/restgate and the restgate telnet line, AC3 evaluate --quick no new FAIL and no change to which requests are refused. Risk that stays: code and tests/test_rest_lowheap_count.py are on dev in beta.574, but no run of the test or of evaluate --quick is recorded in this task and I did not run them (read-only audit); 'no change to which requests are refused' is not separately evidenced. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
