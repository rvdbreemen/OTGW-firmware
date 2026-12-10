---
id: TASK-3363
title: >-
  Remote telemetry unit frees a queued record without a lost counter when the
  collection point answers anything but a 5xx or no answer (yfhd lost 8 records
  in the 2026-12-10 PocketBase stop, SEC_LOST 0)
status: To Do
assignee: []
created_date: '2026-12-10T07:57:10Z'
labels:
  - remote-telemetry
  - firmware
  - data-loss
dependencies: []
priority: medium
ordinal: 1310000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The remote telemetry unit frees a queued record without any lost counter when the collection point answers anything other than a 5xx or no answer. During the PocketBase stop of the dashboard 0.9.0 hook step on 2026-12-10, unit yfhd lost 8 records (seq +13 to +19 and +21) while the lost counter in its next records stayed 0, so neither the unit nor the dashboard knows. Found by the seq continuity check after the stop. Cause NOT verified; this task is the evidence and the test, no fix design.

Evidence (read-only, NAS 2026-12-10, times UTC, unit id shortened):
- Stop: docker compose stop pocketbase 07:48:06 to 07:48:33; PocketBase health 200 again 07:50:15 (129 s from stop command, 101.6 s with the process down).
- yfhd writes one batch about every 3 s (consecutive created times 2.8 to 3.1 s apart). Last batch stored before the stop: seq+12 (record start 07:47:59, created 07:48:07). Missing: seq+13 to +19 (record starts 07:48:02 to 07:48:20) and seq+21 (record start about 07:48:25). First stored after the restart: seq+20 (record start 07:48:23, created 07:50:40), then seq+22 onward contiguous and in order. Still missing 07:53:39, no late arrival.
- The other 6 units (3sbc, iyo7, lbtd, qtoe, rexa, vuon; 4,252 batches since 06:50 read in all) have 0 missing seq inside their boot run across the same stop, no duplicates.
- The unit counted nothing: the SEC_LOST section (decode.lost in the dashboard decoder, otrec.lost_counts) is 0 in all 23 yfhd batches from 07:47:50 to 07:51:30.
- Firmware read from origin/dev 441802824, src/OTGW-firmware/RemoteTelemetryDevice.h: lines 1851 to 1880: after remoteTelemetryUpload() an outcome OUT_DOWN or OUT_AUTH goes to remoteTelemetryBackoff() and "the record stays queued"; every other outcome runs q->busy = false (OUT_OK, OUT_REFUSED, OUT_DUPLICATE), which frees the slot. Lines 1216 to 1234: classifyReply(); a 400 that is not a unique-index duplicate is OUT_REFUSED, logged once per boot (remoteTelemetryRefusalLogged, line 295); remoteTelemetryFailed++ counts it. Lines 353 to 366: SEC_LOST counts evicted and dropped slots (lostRecords++), not a slot freed after a refusal. RemoteTelemetryPolicy.h classify(): 200 OK, 400 REFUSED, 401/403 AUTH, anything else DOWN.
- Tunnel side: cloudflared logged "connection refused" for 2 requests at 07:48:10 and about 6 DNS failures ("lookup pocketbase") between 07:48:56 and 07:49:59. It logged no 400 (it would not show the status of an answered request). PocketBase request logs need a superuser; not read.

Hypothesis, NOT verified: during PocketBase shutdown (container stop took 27 s) yfhd's uploads got an answer that the unit treats as final (a 400 or another non-5xx), so the slot was freed. Other explanations not excluded: a counter or decode gap (SEC_LOST not written for this case), an eviction whose count the next record lost, a unit-side reset of the queue. The unit's /api/v2/health remote_telemetry (failed, dropped, evicted, slots, planned slots, last status) and the telnet log line "telemetry: seq ... refused, HTTP ..." would tell; neither was read.

Why it matters: any PocketBase maintenance stop, a restart or an upstream hiccup can lose records silently, and the dashboard cannot show it (gaps_30d shows it only as a small gap). The send queue is at most 128 slots of about 4 KB on a PSRAM board and ONE slot without (RemoteTelemetryDevice.h 262 to 275, 1291 to 1314), so the margin of a stop is slots times the record interval (yfhd: 128 x 3 s = 6.4 min), not the 1.5 MB local ring.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause named with evidence from the unit: which answer or path freed the 8 slots (health JSON remote_telemetry counters, the refused log line, or a host test that reproduces it); the hypothesis in this task is confirmed or refuted
- [ ] #2 Red test first (host test, no fix): a fake collection point answers 400 (not a duplicate), 403, 404, 429, 5xx, a closed connection and a timeout while records are queued; for each answer the queued record is either still queued and sent later, or counted as lost and visible; the test is red on origin/dev 441802824 for every answer that frees a record without a count
- [ ] #3 A record the collection point did not store is never freed silently: it stays queued or it is counted in the SEC_LOST section of the next record and in the health JSON, so the dashboard decode.lost shows it (decision which statuses may free a record is recorded in the task notes by the coordinator or Robert)
- [ ] #4 Measured on a bench unit: stop the collection point for 2 minutes with the unit uploading at its fastest cadence; after the restart the seq numbers are contiguous or SEC_LOST accounts for every missing record
<!-- AC:END -->
