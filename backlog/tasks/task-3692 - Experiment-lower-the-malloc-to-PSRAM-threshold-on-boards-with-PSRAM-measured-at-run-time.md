---
id: TASK-3692
title: >-
  Experiment: lower the malloc-to-PSRAM threshold on boards with PSRAM, measured
  at run time
status: Done
assignee:
  - '@claude'
created_date: '2026-12-22T02:11:41Z'
updated_date: '2026-12-25T13:29:37Z'
field_updated_at:
  content: '2026-12-25T13:29:37.247Z'
  status: '2026-12-25T13:29:37.247Z'
labels:
  - firmware
  - heap
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3678000
workflow_history:
  - at: '2026-12-24T10:28:05Z'
    checked: {ac: [3]}
  - at: '2026-12-24T13:19:13Z'
    checked: {ac: [4]}
  - at: '2026-12-25T13:29:37Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
malloc requests of 4096 B and less come from internal RAM first. A lower limit (heap_caps_malloc_extmem_enable) moves the web send buffers and REST snapshots to PSRAM. Expected: lower peaks per REST request; no idle gain is proven and it does not explain the 7668 B state. Prerelease only: a debug route sets the limit at run time, default 4096, so nothing changes for users. Side effect: the 4096 B OTA buffer moves as well, so an update always runs at 4096. TASK-988 asked the same question and was closed without a measurement. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The route exists only in prerelease builds, refuses a board without PSRAM and values outside its range, and the default stays 4096 (host test)
- [x] #2 An OTA update always runs with the limit at 4096
- [x] #3 Bench Classic S3, one boot, alternating arms, at least 30 samples per arm: result written down against the go line fixed before the run
- [x] #4 Decision to Robert: ship through an ADR that amends ADR-053 and ADR-263, or remove the route
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Landed on dev with aed94ad3e (2.0.0-beta.736), pushed 2026-12-22 16:05:21, alpha message 1584950023442010163. Build: ino.bin sha256 7bc47a827171. evaluate.py --quick on aed94ad3e: 110 passed, 0 warnings, 0 failed. Short bench check of that binary PASS on .63 (Classic S3, PSRAM) and .76 (OTGW32, no PSRAM): over the web app and filesystem, MQTT connected, page 200, no crash log, settings diff empty.

AC1: tests/test_heap_diag_dram_and_psram_limit.py, class Limit, OK: prerelease only; authentication, board and range (1024 to 4096) are checked before the limit is set. These are checks on the source text. On the bench the default read 4096 on both units, and .76 answered 409 "This board has no PSRAM" to limit=2048 and kept 4096.

AC2: test_an_ota_upload_sets_the_default_before_update_begin is OK (source text: _handleUploadStart sets the default before Update.begin). Not run on a unit with a lowered limit; add that to the AC3 run. Open: AC3 (the A/B run on the Classic S3) and AC4 (decision by Robert). No effect has been measured.

2026-12-24 11:24 (otgw-bench-63): AC3 run on .63, Classic S3 with PSRAM, 2.0.0-beta.823+5d0cbb4, one boot, ABBA, 40 samples per arm per route; go line fixed before the run (agreed by the coordinator and the heap session). Median peak of internal RAM per request, limit 4096 to 1024: device/info 8920 to 4384 B, sat/status 8532 to 4452 B, settings 5596 to 4452 B; noise 168 B or less. Against the go line: not GO, because settings gains 1144 B and the line asks 2048 B on device/info and settings both; not NO GO either. Time per request: no difference shown on settings and sat/status; undecided on device/info, the spread is too large. No broken answers, no restart, limit back at 4096. Valid for boards with PSRAM only. Not measured: idle memory, requests at the same time, an OTA with a lowered limit. Evidence: _builds/2.0.0-beta.823+5d0cbb4.md, line of otgw-bench-63 with TASK-3692; bench-63/3692/.

2026-12-24 otgw-docs: AC4 is decided: the route goes out. Robert, interactive in the coordinator session, 14:13: "Weghalen (Recommended)". The limit on boards with PSRAM stays 4096. This task closes when the route is out of the firmware (otgw-heap).

On dev in the merge 291a85ceb (2026-12-24), change of beta.860. The alpha zip is in #alpha-testing, message 1585755486538432614.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The debug route that could change the limit between internal memory and PSRAM was built, measured on a unit and removed again. The limit stays 4096.

- #1: the route existed only in prerelease builds, with its checks tested, in beta.736.
- #2: an update set the limit back to 4096 before it started: shown by a test on the source text, not run on a unit with a lowered limit.
- #3: 40 samples per arm on an Original OTGW with S3 module (2.0.0-beta.823+5d0cbb4): below the go line that was fixed before the run.
- #4: Robert, interactive 14:13 on 2026-12-24: "Weghalen (Recommended)".

Removed in 3265c0b7f (beta.860), on dev and public in 2.0.0-beta.883. Read back on dev: nothing in src sets the limit, and tests/test_heap_diag_dram_and_psram_limit.py guards that. The gaps named above have no effect any more, because the route is gone. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
