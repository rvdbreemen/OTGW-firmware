---
id: TASK-3379
title: >-
  Safeboot updater: cause of the Empty reply on the first upload after the
  handover (update page path included)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T19:41:13Z'
updated_date: '2026-12-30T15:11:00Z'
labels:
  - safeboot
  - ota
milestone: m-4
dependencies: []
ordinal: 1314000
field_updated_at:
  content: '2026-12-30T14:07:48.652Z'
  status: '2026-12-30T14:07:48.652Z'
  assignee: '2026-12-30T14:07:48.652Z'
workflow_history:
  - at: '2026-12-25T23:02:38Z'
    checked: {ac: [2]}
  - at: '2026-12-30T14:07:48Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3141 (forced Done by the 2026-12-10 backlog audit). ota_flash.py now waits for the safeboot page and retries with backoff (TASK-3141 AC2), but the cause of the 'Empty reply' on the first upload right after the handover (479 twice, 480 three times) was never reproduced or explained, and the web update page path may show the same failure. Open ACs carried over from TASK-3141: AC1 reproduce with the safeboot log or a capture, AC3 bench 5 consecutive OTA flashes on a BLE-on unit and a no-PSRAM unit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The failing sequence (handover, immediate upload) is reproduced by a host or bench test and the cause is shown with the safeboot log or a capture of the failing request, including the update page path
- [x] #2 Bench by the bench-tester: 5 consecutive OTA flashes of the combo image on a BLE-on unit and a no-PSRAM unit complete without an Empty reply fallback and without the unit staying in safeboot longer than 60 s
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-docs: milestone 2.1.0 to 2.0.0. Robert answered "A" (DM 1584865538147090517, 2026-12-22 09:29:49 UTC, reply to 1584865090946211951) on the advice to move TASK-2032, TASK-3379 and TASK-3420. Stays To Do until no task is In Progress.

2026-12-25 otgw-docs, evidence opened and read back. #2, the half with Bluetooth on: 5 app updates in a row over WiFi, 5 of 5 on the first try with HTTP 200, no Empty reply, on the Original OTGW with an S3 module and PSRAM, 2.0.0-beta.895+ede7828, 22:47 to 22:56. Time in safeboot at most 23.3 to 24.2 s, limit 60 s. The scanner ran and heard 2 or 3 sensors before each update. The image was the one already on the unit. #2 stays open: 5 updates on a unit without PSRAM are not done. Also not covered: the cause (#1), the update page and the filesystem image. Evidence: OTGW-field-data/bench-63/3379ac2/run.out, ledger line of 22:57.

2026-12-26 otgw-docs, evidence opened and read back, #2 ticked at the request of the coordinator. The second half, a unit without PSRAM: OTGW32, 2.0.0-beta.895+ede7828, 2026-12-25 23:31 to 23:41, 5 app updates in a row over WiFi, 5 of 5 on the first try with HTTP 200, no Empty reply, in safeboot at most 23.4 to 23.9 s (limit 60 s). With the half of 22:47 (Bluetooth on, at most 24.2 s) both units are done.
Limits: the app image only, and it was the image that was already on the unit; the filesystem image and the update page in the browser are not covered. Open: #1, the cause. Evidence: OTGW-field-data/bench-unit2/3379/run.out, ledger line of 23:41.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.

2026-12-30 (Claude-dev-2, lane/claude-3379). What ends an upload to safeboot without an answer, shown on the host and on a unit.

Host: tests/test_safeboot_upload_gap_3379.py runs the real parser of the Arduino WebServer library together with the real upload handler of safeboot/src/main.cpp (9 tests OK). A gap of 4.9 s inside the image is survived. After 5000 ms without a byte the library closes the connection without an answer; every received byte was read, so the close is a FIN. curl reports that as "(52) Empty reply from server". The limit counts per gap, not over the whole upload. A flash write error gives HTTP 500, so that is not the Empty reply. With the wait of the library set to 30 s in the test copy, the same gap ends in a 200, so the test does see the limit.

Unit (OMP-bench-tester, .76, 2.0.1+758d44b, safeboot 1.0.0, OTGW-field-data/bench-3379-2.0.1-758d44b/): three uploads that stopped sending after 700000 image bytes ended with a FIN 5.013, 5.009 and 5.013 s after the last data packet, all bytes ACKed, no RST, 0 answer bytes (cap-partA2.pcapng). Silences of 0.4 to 2.7 s ended in a 200.

Correction on the test client: the pause of stall_upload.py version 1 started when sendall() returned, while Windows still held 3 to 4 s of data in its send buffer. Its runs with a pause of 4 and 6 s say nothing about the limit. Version 2 starts the pause at the ACK of the last byte (SIO_TCP_INFO) and reports the real silence as quiet_s. Against a slow fake unit, a pause of 6 s gave 0.61 s of silence with version 1 and a close after 5 s with version 2. Version 2 has not run against a real unit yet.

scripts/ota_flash.py now prints the HTTP status, the bytes sent and the time after a failed try. The November logs held none of these, which is why their cause cannot be read back.

AC1 stays open. The mechanism is shown; that it caused the failures of builds 479 and 480 in November is not. Part B (20 immediate uploads with a capture and a ping log) runs on .76. Zero failures in 20 would bound the rate at about 14 % (95 %) and prove nothing more.

Proposal, not built: safeboot can raise the wait to 30 s at the start of the upload and answer an aborted upload with an HTTP 500 and a reason. In the host test the 5.1 s gap then gives a 200 and a silence gives a 500 after 30 s. Safeboot is only replaced over USB, so units in the field would not get it over WiFi.

2026-12-30, part B and the stored logs (Claude-dev-2). Part B by OMP-bench-tester on .76 (2.0.1+758d44b): 20 of 20 uploads with scripts/ota_flash.py HTTP 200 at the first try, 0 empty replies, largest gap inside an upload 0.369 s (runsB.jsonl, cap-partB.pcapng). The bench request named no unit, which was a mistake: the failures of November were on .63, so these runs bound nothing for .63.

The stored ota_flash.py logs of all bench units (330 logs with attempts, file names with "ota" only) say more. All 10 empty replies are from one day and one unit: 27 November, .63, at 09:09, 11:04, 21:33 and 21:45. 13 other uploads to .63 on that day worked at the first try. From 3 December on there are 0 empty replies in 284 attempts, 91 of them on .63. The source of safeboot did not change since 22 October; ota_flash.py (TASK-3141) and the partition layout (TASK-3218) did change in early December.

The failed tries of 27 November took about 38 s (21:45) and 24 s (11:04) each, calculated from the file times with 10 s assumed for the handover; a good upload takes 13 s. Four successful runs of that day took 206 to 299 s instead of 81 to 95 s. A bad link of .63 on that day would explain both, through gaps of more than 5 s. That is an inference: there is no capture, ping or safeboot log of that day.

Neither update page was tested on a unit with such a gap. By the code, the page of safeboot says "Upload failed (connection lost)." and the user starts again.

Waiver AC1 (Robert, interactive 2026-12-30 16:10, his words: 'A'): for 'The failing sequence (handover, immediate upload) is reproduced by a host or bench test and the cause is shown with the safeboot log or a capture of the failing request, including the update page path': AC1 is accepted with a waiver, including the limitation that the update-page path was not tested on a unit. Ground: Part A proved on a real unit the empty reply at more than 5 s of silence (FIN at exactly 5.01 s, 0 RST, curl 52); Part B on .76: 20/20 uploads succeeded, 0 empty replies, 0 gaps >= 5 s; the 10 earlier empty replies all on 27 November on .63, no capture; since 3 December 0 in 304 uploads; the script tries 5 times and reports bytes/duration. Remaining risk: someone with poor WiFi can still get the error; safeboot stays at 5 s closing (no change C). Follow-up: none.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC2 done by bench (5 consecutive OTA flashes complete without an Empty reply fallback and without the unit staying in safeboot longer than 60 s). AC1 accepted with a waiver by Robert (interactive 2026-12-30 16:10, 'A'): Part A showed on a real unit the empty reply at >5 s silence (FIN 5.01 s, curl 52), Part B on .76 had 20/20 uploads succeeded and 0 gaps >=5 s; the update-page path was not tested on a unit. Remaining risk: a user with poor WiFi can still hit the error; safeboot stays at 5 s; follow-up none.
<!-- SECTION:FINAL_SUMMARY:END -->
