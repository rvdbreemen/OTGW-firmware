---
id: TASK-4054
title: >-
  ESPAsyncWebServer: empty 303 response waits for a 500 ms TCP timer (upstream
  fix 4f8f09ec7)
status: In Progress
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01T23:34:00Z'
updated_date: '2027-01-02T01:46:53Z'
field_updated_at:
  status: '2027-01-02T00:07:41.415Z'
  content: '2027-01-02T01:46:53.253Z'
labels:
  - firmware
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-02T00:07:41Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 23:33 (TASK-4029 analysis): the answer (303 without content) is ready but not sent; ESPAsyncWebServer 3.11.2 does not send the header when content is empty, so the answer waits up to 500 ms for a TCP timer. Upstream repaired it on 2026-12-06 with two commits: 4f8f09ec7 and then 142b4e442; our patch sends once per answer, like the second. Apply as a checked patch like existing ones; the web interface also wins at 304 (up to 250 ms, not measured). Evidence: OTGW-field-data/_evidence/task-4029/speed/ANALYSIS-claude-dev-2.md. Owner @claude-dev-2; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A 303/304 response without content is sent at once (no 500 ms TCP timer wait), as a checked library patch; a test is red on the old library and green with the patch.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Test with the real library functions against a stand-in for lwIP, red on ESPAsyncWebServer 3.11.2. 2. The repair as a checked patch in the way of ADR-232 (sha256 before and after, the build stops on another file). 3. Wire it in scripts/patch_pio_libs.py and in the input list of scripts/buildledger.py. 4. Build, and a run on unit 2 in the speed measurement of TASK-4029: at most 1 upload with a late answer per recording of 60 s.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02, Claude-dev-2. Patch: scripts/espasyncws_empty_body_patch.py with scripts/patches/espasyncwebserver-3.11.2-empty-body-send.patch, step 8 in scripts/patch_pio_libs.py. AsyncBasicResponse::write_send_buffs() now calls send() once after the headers of an answer without content are queued. Used by every 204, 303, 304 and 507 that goes through webSendStatus().

Why a patch and not a newer version: 3.12.0 and 3.12.1 do not have the repair, and 3.12 needs AsyncTCP 3.5.0, while our patches are on 3.4.10. Upstream has it on main in two commits of 2026-12-06: 4f8f09ec7 sends at every poll, and 142b4e442 replaced that by a send only after something was queued. We do not take the first form: each send() also sets the time from which the limit of 5 s for an answer without acknowledgement counts (ADR-189), so that limit would never be reached. Ours sends once per answer.

Evidence: tests/test_espasyncws_empty_body_patch.py 10 tests OK (host compiler cl). It compiles the real functions of WebResponses.cpp and AsyncTCP.cpp. On 3.11.2 without the patch the header of 137 bytes stays in the queue; with the patch it leaves at once. Five wrong versions are red, the form of 4f8f09ec7 is one of them. The tests of our other library patches are green: mutex, accept, parse heap floor, cut answer, build ledger inputs. evaluate.py --quick: 0 failed, 1 warning.

Not proven: the time on a unit, and the gain for 304 in the browser (not measured). Not built. The build is another binary than before, because the patch changes the compiled library.

Drop this patch when the library pin moves to a release that has 142b4e442. The sha256 check stops the build then, so it cannot be forgotten.
<!-- SECTION:NOTES:END -->
