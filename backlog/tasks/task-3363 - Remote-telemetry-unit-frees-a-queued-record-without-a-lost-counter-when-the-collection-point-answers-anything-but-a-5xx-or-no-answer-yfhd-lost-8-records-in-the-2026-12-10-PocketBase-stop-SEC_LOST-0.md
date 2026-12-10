---
id: TASK-3363
title: >-
  Remote telemetry unit frees a queued record without a lost counter when the
  collection point answers anything but a 5xx or no answer (yfhd lost 8 records
  in the 2026-12-10 PocketBase stop, SEC_LOST 0)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T07:57:10Z'
updated_date: '2026-12-10T11:56:25Z'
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
- [x] #2 Red test first (host test, no fix): a fake collection point answers 400 (not a duplicate), 403, 404, 429, 5xx, a closed connection and a timeout while records are queued; for each answer the queued record is either still queued and sent later, or counted as lost and visible; the test is red on origin/dev 441802824 for every answer that frees a record without a count
- [ ] #3 A record the collection point did not store is never freed silently: it stays queued or it is counted in the SEC_LOST section of the next record and in the health JSON, so the dashboard decode.lost shows it (decision which statuses may free a record is recorded in the task notes by the coordinator or Robert)
- [ ] #4 Measured on a bench unit: stop the collection point for 2 minutes with the unit uploading at its fastest cadence; after the restart the seq numbers are contiguous or SEC_LOST accounts for every missing record
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC1 evidence so far (read-only; the telemetry data stays local). Eviction is excluded: 43 records (+20 and +22 to +63) stayed queued and contiguous from 07:48:23 until the unit resumed at 07:50:37 UTC, so the queue held at least 43 slots and never ran full (RemoteTelemetryPolicy.h:117-125 evicts only when no slot is free). A reboot or an opt-in change is excluded: uptime counter 227117 s at 07:49:13 and 227177 s at 07:50:14, no consent or opt-in setting event in the window; remoteTelemetryPause(false) is never called and remoteTelemetryDropCaptured only runs from Start and Stop. The only path left that frees a queued record after an upload is RemoteTelemetryDevice.h:1868 (q->busy = false) after outcome OK, DUPLICATE or REFUSED (origin/dev 04e1c3e2f line numbers).

Classification at origin/dev 04e1c3e2f, same code as the unit build beta.574: RemoteTelemetryPolicy.h:46-63. 200 is OK; 400 is REFUSED whatever its body, except a body that names "seq" validation_not_unique (DUPLICATE, :61); 401 and 403 are AUTH; 403 with otgw-blocked is BLOCKED; everything else is DOWN: status 0 for a closed connection, a timeout or a first line that does not start HTTP/1. (RemoteTelemetryDevice.h:938-943), other 2xx, 3xx, 404, 408, 429, 5xx including Cloudflare 502, 520 to 524 and 530. DOWN and AUTH keep the record and back off (:1865-1866). So a 400 from any hop (Cloudflare edge, cloudflared, PocketBase) freed the record uncounted. Pinned in tests/test_remote_telemetry_upload_outcome.py (test_u1b).

THE INCIDENT CAUSE IS NOT ESTABLISHED. Window 1 (lost +13 to +19, about 07:48:00 to 07:48:35 UTC): the first DOWN starts a 30 to 60 s backoff and uploads only run while the service is UP (RemoteTelemetryDevice.h:1860), so seven records leaving at the 2 s upload gap needed seven answers that were neither DOWN nor stored; with PocketBase not listening only a 400 from the tunnel, the edge or a draining PocketBase fits. That is an inference: the outcome log line is muted (:1221-1233) and failed/duplicates are only in /api/v2/health, so the unit stream does not hold the answer. Window 2 (lost +21 after the restart): the PocketBase container log shows "Server started" at 07:50:14.968Z and no stop line; the unit resumed at 07:50:37.167 and delivered +20 at 07:50:40; +21 is the cleaner PocketBase-side candidate. The other 6 units are weak evidence (one record a minute against about one every 3 s on this unit). AC1 stays open until the PocketBase request log is read (status codes of that device POSTs 07:48:00 to 07:48:35 and 07:50:37 to 07:50:45 UTC, superuser only; put to Robert by the coordinator).

AC3 decision taken under the bug-fix mandate by the coordinator on 2026-12-10, to be shown to Robert in the coordinator DM batch: option B. A plain 400 keeps the record queued and backs off like a failure; the third refusal of the same seq gives it up and counts it lost (SEC_LOST of the next record through lostRecords, and health refused_lost). Reason: Robert rule that a record is never thrown away silently, and the cap of 3 stops a record the server can never take from blocking the oldest-first queue. Option A (free it and count it at once) was the alternative. The fix assumes only that a plain 400 can reach the unit. It is a defensive fix and is NOT shown to explain the incident.

Red then green, this session. tests/test_remote_telemetry_upload_outcome.py compiles the real "upload outcome" block of RemoteTelemetryDevice.h with the real RemoteTelemetryPolicy.h. On the behaviour-preserving seam with the old behaviour: 16 violations, exactly the four plain-400 bodies (missing, too big, empty, no body) freed with no count and the three refusal-run scenarios (poison, healed, reseq); the 401, 403, 404, 429, 5xx and status 0 answers already kept the record. After the fix (option B): 9 tests OK, including 4 mutants that must fail (no count on give-up, the run never ends, DOWN freed, run not keyed by seq).

CORRECTION to the notes above (two statements were inferences, not facts). (1) The PocketBase container log has "Server started" at 07:50:14.968Z and no stop line; that the 07:49:43Z start in the dashboard-builder notes is the container start, 31 s before PocketBase listened, is my guess, not a source. (2) "The unit delivered +20 at 07:50:40" has no source: the batches route carries no created field; what the data shows is that the unit resumed (EV_PAUSE upload resumed) at 07:50:37.167 and that +20 and +22 onward were delivered contiguous afterwards, with +21 absent. Window times 07:50:37 to 07:50:45 are the coordinator window, not a measured delivery time.

Cost of decision B, derived from code (not measured). After a refusal the task calls remoteTelemetryBackoff (RemoteTelemetryDevice.h:1554-1569): backoffMs(step) = 50 to 100 percent of BACKOFF_FIRST_MS 60 s shifted by the step (RemoteTelemetryPolicy.h:25,31-35). At the end of the wait the probe runs and on 200 remoteTelemetryResume() sets the step back to 0 (:1545-1547, :1924). So every refusal of a poison record costs a wait of 30 to 60 s, never longer, and the third refusal gives the record up without a further wait: one poison record blocks the oldest-first queue for 2 waits, about 60 to 120 s plus two probes. A chatty unit (record spacing about 3.2 s) queues about 19 to 38 records in that time, a normal unit (60 s spacing) 1 to 2; the queue has 128 slots at most (:268). If the server refused a whole class of records (for example a schema or rule change at the collection point), the queue drains at about one record per 60 to 120 s while a chatty unit produces one per 3 s, so it fills in about 7 min and then evicts the oldest; every loss is counted (refused_lost for the given-up records, SEC_LOST through lostRecords for the evictions). The old behaviour lost the same records faster and silently. So B turns silent loss into counted loss and keeps the queue longer; it does not lose fewer records in a class-wide refusal.

Known limits of the fix, stated so they are not found later. (a) A 400 from the login inside the upload (the second auth after an enrol) also reads as REFUSED and advances the refusal run of the record at the head of the queue, so three such login answers would give up a record the server never refused; not changed here (out of the decision B scope), candidate follow-up: return OUT_DOWN when the 400 came from the login. (b) The refusal path cannot be exercised on a device with a plain fake collection point: the unit always uses TLS with certificate verification against four pinned roots (RemoteTelemetryDevice.h:11-12, :139), and /telemetry.cfg only changes host and port (:12-13); a bench fake would need a certificate that chains to one of those roots. So AC4 (2 min collection-point stop) re-checks the DOWN path, which the old code already kept (see the red run), and does NOT prove the 400 path on a device; that path is proven by the host test only (compiled from the real block and policy header, MSVC here, g++ on the NAS run).

Line-number note for the two paragraphs above: citations are line numbers of the lane files after the TASK-3363 edit (the earlier paragraphs cite origin/dev 04e1c3e2f). The certificate verification against four pinned roots is stated at RemoteTelemetryDevice.h:10-11 (not :11-12), the /telemetry.cfg override of host and port at :12-13, and the roots are attached at :139.
<!-- SECTION:NOTES:END -->
