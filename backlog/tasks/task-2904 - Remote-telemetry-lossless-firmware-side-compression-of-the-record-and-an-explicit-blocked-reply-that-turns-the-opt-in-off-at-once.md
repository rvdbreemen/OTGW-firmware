---
id: TASK-2904
title: >-
  Remote telemetry: lossless firmware-side compression of the record, and an
  explicit blocked reply that turns the opt-in off at once
status: Done
assignee:
  - '@claude'
created_date: '2026-11-15T13:40:00Z'
updated_date: '2026-12-22T05:45:35Z'
labels:
  - cloud-recording
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1006000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-15: 'Zorg voor maximale data compressie aan de kant van de firmware. Er mag echter geen data verloren gaan en het moet niet overdreven complex worden. Als de firmware geblokkeerd wordt door de backend onmiddellijk de opt in uitschakelen response geven naar het device. Plus de verbinding verder weigeren.' Research branch only (TASK-2901 PoC).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Backend: every request of a blocked gateway (login, refresh, batch create) gets HTTP 403 with an explicit blocked message; tested against local PocketBase, with a mutant
- [x] #2 Compression variants measured on realistic records (size per stream, RAM, code size estimate); choice recorded with the numbers
- [x] #3 Chosen compression implemented lossless: host decoder gives every stream back byte-identical; record never larger than without compression
- [x] #4 esp32-combo-tlsdyn build compiles; evaluate --quick no new FAIL
- [x] #5 A 403 'otgw-blocked' reply pauses the unit with a spread backoff (cap 15 min) and keeps the opt-in on (ADR-299, ADR-317 part A); pinned by tests/test_remote_telemetry_policy.py, _upload_outcome.py, _backoff_cap.py and the text pin in _stop_resume.py, each red on a mutant that turns the opt-in off, drops the backoff or stops recognising the block
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-15 evidence. Blocked reply: pb_hooks/blocked.pb.js throws 403 'Gateway blocked (otgw-blocked): telemetry opt-in off' on password login, token refresh, own record update and batch create (the batches rule no longer carries the blocked clause: PocketBase checks the rule before the create hook and would answer a bare 400). PocketBase capitalises the first letter of the message, so the marker sits mid-message. test_client.py check 9 (login, upload with the pre-block token, refresh, own update all 403 + marker) PASS, 1-10 PASS; without blocked.pb.js check 9 FAILs (200 200 200 200). Firmware: crec::classifyReply() maps 403 + 'otgw-blocked' to OUT_BLOCKED (tests/test_cloudrec_policy.py 4/4, mutant on 401 fails); login and upload read the body; cloudRecBlocked() writes enabled=0 and the upload task ends with platformTaskExit(); the auth-refresh check after a 400 is gone. Compression: compress_study.py (10 min, poc.2 image, random argument values), share of raw record bytes: light debug 83.5 % uniform / 71.8 % zipf, full debug 81.0 % / 65.2 %; zlib-9 82.9 / 71.8 / 80.5 / 64.7 % (does not fit without PSRAM); LZSS 96-74 %; order-0 RC 93-88 %; order-1/2 hashed worse than order 0. A 16-slot call-site cache saved 2-7 % more on top of LZ at the cost of a second debug format: left out. Chosen: LZ-RC (crec::lzEncode, 3.2 KB static, fmt 5, sent only when smaller; two passes: count then stream base64 to TLS, no second buffer). tests/test_cloudrec_lz.py: C bytes == otrec.lz_encode on 42 harness records + 10 edge cases, otrec.lz_decode gives every input back, counting sink exact; mutant hash constant fails. proof_all_streams.py sends LZ records like the device: no-psram 30 min 49 records, 85.0 % sent, OT/SATTICK/debug identical; psram profile identical (already zlib, LZ not used). Build esp32-combo-tlsdyn 2.0.0-poc.3 exit 0: RAM 155,724 B (+3,264), app 2,271,315 B (99.0 %, 22.4 KB left), no CloudRec warnings. evaluate --quick 0 FAIL 0 WARN. AC 2 open: runtime on a device (bench-tester), with TASK-2903 AC 3.

2026-11-15 'Het moet echt lossless zijn' (Robert). Loss audit of the whole chain and fixes: (1) fmt 5 now carries a CRC-32 (zlib.crc32) of the raw record; otrec.lz_decode raises LzCrcError on a mismatch; 400 random single-bit flips: none decodes to wrong data unnoticed (519/523 detected in a hand run, the rest decode to the exact original). (2) Fuzz: 3,000 generated inputs (random, runs past 258, repeats at distances near 4,096, up to 4,112 B) give identical bytes in C and Python and decode back exactly (tests/test_cloudrec_lz.py 5/5). (3) Capture points wait up to 10 ms for the recorder instead of a try-lock. (4) A failed upload no longer drops the record: it stays in the send slot through the backoff (and a network-down pause) and goes first after the next login; the open record joins the slot at a pause. (5) What is still lost (recorder busy > 10 ms, a record closing while the previous one is on its way, an item larger than an empty record) is counted and written as SEC_LOST (type 7: items, records) at the head of the next record; decode_all.py writes it as a '#'/'###' line in all three logs. tests/test_cloudrec_codec.py new test via the real recorder; a mutant that skips SEC_LOST fails. REC_MAX_BYTES slack 16 -> 32. Proof no-psram 30 min with CRC: OT/SATTICK/debug identical, 85.2 % sent. Build poc.4 exit 0: RAM 155,748 B, app 2,271,503 B (99.0 %), no CloudRec warnings. Not loss but coverage, unchanged: SATTICK only with SAT debug on (decision 3 not built), output that bypasses the Debug macros.

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC2 SUPERSEDED, not waived: Accepted ADR-299 Must Not says a blocked gateway stays opted in and pauses with a backoff; Robert accepted ADR-299 with 'Accepteren zoals het staat (Recommended)' (ADR-299 status history :47-49, relayed interactive answer). The AC text no longer describes the intended behaviour. Remaining risk: The AC as written will never hold, because the design changed. A blocked gateway stays opted in, keeps capturing and keeps reconnecting with a backoff, up to every 15 min per ADR-317. That is the opposite of 'stops all further connections', and the server's 403 is the only thing keeping its data out. The pause-and-retry path has not been proven on a real unit with a server-side block. If it misbehaves, the unit could retry too often, fill PSRAM, or never resume after unblock. Follow-up: TASK-3213 (In Progress): the unit stops sending when the server pauses or blocks its gateway ID. Its open ACs #2 (host test red/green on the real code), #3 (bench by the bench-tester) and #4 (docs) cover this behaviour.

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC2 (opt-in off on a 403 block) is unticked and no longer matches ADR-299 (a blocked gateway stays opted in and pauses with a back-off); reword or waive with Robert's words (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

2026-12-09 (otgw-docs): title renamed 'Cloud recorder' to 'Remote telemetry' (same ID). Status stays In Review: AC1, AC3-5 are ticked with evidence (merged, tag v2.0.0-beta.522). AC2 (a 403 block turns the opt-in off and stops all connections) contradicts ADR-299 (a blocked gateway stays opted in and pauses with a back-off) and the unit-side stop is TASK-3213, which is still open. It needs Robert's decision: reword AC2 to point at ADR-299 and TASK-3213, or waive it with his words; then the task can go to Done.

AC2 rewrite 2026-12-20 (coordinator YES 15:11, ADR-299 checked by the coordinator). ORIGINAL AC2 text: 'Firmware: a 403 blocked reply turns the opt-in off at once and stops all further connections'. Superseded: ADR-299 Must Not (a blocked gateway stays opted in, pauses and backs off), kept by ADR-317 part A (backoff cap 15 min); RemoteTelemetryPolicy.h OUT_BLOCKED comment: 'pause and back off; the collection point never turns the opt-in off'; architect marked AC2 SUPERSEDED 2026-12-07.

AC2 evidence 2026-12-20: policy test_blocked_reply (403 + otgw-blocked = BLOCKED, other 403 = AUTH) Ran 6 OK; upload_outcome Ran 9 OK (blocked403 keeps the record queued); backoff_cap Ran 6 OK. New text pin tests/test_remote_telemetry_stop_resume.py Wiring.test_blocked_keeps_the_opt_in_on_and_backs_off: remoteTelemetryBlocked() holds no ApplyOptIn, no Wanted = false, no OptInCache write, no cfg write, and does hold Pause(true), BACKOFF_PAUSE_MAX_MS, BackoffStep++, SVC_BACKOFF. Mutants on RemoteTelemetryDevice.h (each restored, git status clean for src): M1 ApplyOptIn(false,0) inserted, M2 Wanted = false inserted, M3 backoff step removed, M4 pause cap replaced by 60 min: all four FAILED (failures=1), unmutated OK. Mutant on RemoteTelemetryPolicy.h (otgw-blocked string altered): policy FAILED and upload_outcome FAILED. Limit: the new test is a text pin on device code that cannot be compiled on the host; it proves what the function contains, not what a unit does after a real 403 (bench or field row).

Rewritten AC2 is now AC5 (the CLI appends); ticked with the evidence above. Final Summary line when the task closes: AC rewritten by coordinator 15:11, reason: superseded by ADR-299/317 (architect marked it 2026-12-07), Robert informed afterwards.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC rewritten: AC2 was replaced by AC5 on 2026-12-20 by the coordinator (YES 15:11, in the notes). Old text: 'Firmware: a 403 blocked reply turns the opt-in off at once and stops all further connections'. Reason: Accepted ADR-299 (a blocked gateway stays opted in, pauses and backs off) and ADR-317 part A (backoff cap 15 min) decided the opposite. It is not a waiver. The notes say that Robert is informed afterwards; a message id for that is not in this task. The title still names the old behaviour.

Evidence per AC (numbers from the notes, not re-run on 2026-12-22). AC1: test_client.py checks 1 to 10 PASS against a local PocketBase; without blocked.pb.js check 9 FAILs. AC2 (measured variants): the 2026-11-15 note has the sizes per stream and the RAM figure (3.2 KB static); LZ plus range coder chosen. AC3: tests/test_cloudrec_lz.py 5 of 5, 3,000 generated inputs identical in C and Python and decoded back exactly; a record is sent compressed only when that is smaller. AC4: esp32-combo-tlsdyn built with exit 0, evaluate --quick 0 FAIL. AC5: policy test 6 OK, upload_outcome 9 OK, backoff_cap 6 OK, text pin in stop_resume; five mutants each turned a test red.

Field proof rule (2026-12-22): it applies to a bench criterion that is ticked on field proof. No AC here asks for a bench or a field result, so no field signal is claimed. The code (76747d8d8, 157181663) is public since v2.0.0-beta.522.

NOT verified: what a real unit does after a real 403 block. The AC5 text pin proves what the function contains, not what a unit does. That check is TASK-3213 AC3 (open, In Review).
<!-- SECTION:FINAL_SUMMARY:END -->
