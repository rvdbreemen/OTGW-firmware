---
id: TASK-2999
title: >-
  WebSocket /ws A/B with Nagle on the ws socket (after the TASK-2949.5 MQTT
  soak; HTTP and 25238 stay NoDelay)
status: To Do
assignee: []
created_date: '2026-11-21T08:18:00Z'
updated_date: '2026-12-24T13:40:12Z'
field_updated_at:
  content: '2026-12-24T13:40:12.030Z'
labels:
  - mqtt
  - websocket
  - heap
milestone: 2.0.0
dependencies:
  - TASK-2949.5
priority: medium
ordinal: 1124000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's decision 2026-11-21 (relayed by the coordinator): 'Volg het advies. MQTT afmaken. Na soak de websocket testen met Nagle en webserver zo laten.' Order: (1) finish MQTT Nagle in TASK-2949.5 (.63, per-event incl. republish, 60 min soak, then the ADR-266 Accept to Robert). (2) AFTER that soak, this task: an A/B of Nagle on the /ws socket only: client()->setNoDelay(false) at the ws connect (webBeginRequest/onEvent), no library change. (3) HTTP port 80 and port 25238 stay NoDelay; telnet 23 already has Nagle. Basis: the architect's ADR-267 draft. Method as TASK-2949.5 on the NAS: n=3 boots per arm alternating, arm identified by sha256, bench by otgw-bench-tester.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 One image carries both arms: wsnagle 0 and wsnagle 1. Before each run the value is read back from /api/v2/debug and stands in the build ledger with the githash and the sha256.
- [ ] #2 On an OTGW32 without PSRAM, 3 restarts per arm, the arms in turn, with one slow /ws reader and no other page load: lowest free heap (hd_min_free_heap), largest free block and ws_txpbuf_max per run. wsnagle is not kept over a restart, so it is set again before the /ws client connects.
- [ ] #3 Live-update latency per arm: /ws frame timestamp vs the same value on MQTT/telnet, p50/p95, with build githashes and config per run
- [ ] #4 Decision to Robert by DM (via the coordinator) with the numbers; if Nagle on /ws is chosen, ADR-267 updated and the setting placed in one spot with a comment citing the ADR and numbers
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, on the coordinator's order (no new task: this is the Nagle A/B task). Robert answered question 21 of 23 (ADR-267, Nagle on the WebSocket /ws) interactive 14:30 (the time the answer batch of questions 18 to 23 (the batch came back between 14:26 and 14:30; stamped with the end of that window) reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: meten op marvin' (label as relayed by the coordinator): measure first on marvin-otgw32 (OTGW32, no PSRAM), build with ADR-266 and ADR-295, a slow /ws reader, with and without Nagle, n=3 per arm; success lines: minimum heap above 10 KB and log latency under 250 ms. The bench slot comes after SAT, remote telemetry and the boot path, in his order. The plan is also in TASK-2954. As put to him: if the dip stays above 10 KB without the change, ADR-267 is Rejected; if it drops below, TASK-2954 lands (one line of code) and ADR-267 is accepted. AC4 (decision to Robert by DM with the numbers) stays as it is. Nothing ticked.

Landed on dev with aed94ad3e (2.0.0-beta.736), pushed 2026-12-22 16:05:21, alpha message 1584950023442010163. Build: ino.bin sha256 7bc47a827171. evaluate.py --quick on aed94ad3e: 110 passed, 0 warnings, 0 failed. Short bench check of that binary PASS on .63 (Classic S3, PSRAM) and .76 (OTGW32, no PSRAM): over the web app and filesystem, MQTT connected, page 200, no crash log, settings diff empty.

What landed is a prerelease switch at run time (wsnagle, default 0, for /ws connections opened after the change) and ws_txpbuf_max, not a pair of builds. tests/test_ws_nagle_knob_2999.py: 3 tests OK on 82272efca. Both bench units report wsnagle 0. So both arms can run in one image, and AC1 as written (two builds, objdump, different sha256) no longer fits; its text needs a new version before the run. No AC is ticked. The A/B run has not been done, and its bench slot is planned after SAT, remote telemetry and the boot path.

2026-12-24 otgw-docs: AC1 and AC2 have a new text: the switch is in the image, and the counter web_sndq_hwm does not exist in the firmware. Robert, interactive in the coordinator session, read back 14:24 on 2026-12-24: "Ja, beide (Recommended)" (for this task and TASK-3515). The go line of 2026-12-11 stays: lowest free heap above 10 KB and log latency under 250 ms. The same run serves TASK-2954 AC1 to AC3. The run comes after the RC3 measurements.

Old text of AC1: A/B build pair: arm ws-nagle (setNoDelay(false) on the /ws client at connect) vs control, one source difference, proven by objdump and different sha256

Old text of AC2: n=3 boots per arm on a bench unit (otgw-bench-tester, NAS method): hd_min_free_heap, largest free block, web_sndq_hwm, largest drop inside one loop() with a /ws client connected

Correction, 2026-12-24 otgw-docs: the run gives the numbers for TASK-2954, but it does not close AC3 of that task. AC3 names another unit (.61) and this run is on .76. A new text for AC3 is with Robert.
<!-- SECTION:NOTES:END -->
