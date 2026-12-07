---
id: TASK-3199
title: >-
  Telemetry client: tell a unique-index duplicate (400) from a validation
  refusal, count it apart from sent, and pin the record size to the 65,536 limit
status: Done
assignee:
  - '@claude'
created_date: '2026-12-02T14:46:00Z'
updated_date: '2026-12-07T05:06:54Z'
labels:
  - telemetry
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1221000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in the 14:14Z soak on .63 (beta.521): a POST timed out (HTTP 0, 18745 ms), the retry of the same seq got HTTP 400, the collection point holds the seq once. The 400 is the designed duplicate answer (unique index idx_batches_dev_stream_seq, pb_migrations/1763100000_otgw_recorder.js:69), but the client does not read the body: rtel::classify maps every 400 to OUT_REFUSED (RemoteTelemetryPolicy.h:47), RemoteTelemetryDevice.h:1861-1863 releases the slot for it, and :1214 counts it as sent. A real validation refusal would be dropped silently and counted as sent. Record size is bounded today (REC_MAX_BYTES 4,144 B = 5,528 base64 chars against the 65,536 limit), but nothing in a test pins that.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test classifies the collection point reply: a 400 whose body names a unique-index violation on seq is DUPLICATE, any other 400 is REFUSED; red on the code before the change, green after
- [x] #2 A duplicate acknowledged frees the slot and increments its own counter (remoteTelemetryDuplicates, shown in the telemetry health output); it is no longer counted as sent; a REFUSED 400 is counted as failed and logged once with the reason
- [x] #3 A host test pins REC_MAX_BYTES base64 length (4*ceil(n/3)) below 65,536 and fails when a section budget grows past it
- [x] #4 Bench check by otgw-bench-tester with a forced duplicate (resend of a stored seq): server rows unchanged, unit duplicates +1, sent unchanged, no failed
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Size bound read in code 2026-12-02 15:5x (poc-dev): a record is at most REC_MAX_BYTES = 384+512+1792+1408+48 = 4,144 B (RemoteTelemetryCodec.h:411-412); close() is called with that cap (RemoteTelemetryDevice.h:365); LZ is used only when smaller (cnt.n < q.len, :1169-1170), so sendLen <= 4,144 B; base64 = 4*ceil(4144/3) = 5,528 chars against max 65,536 (pb_migrations/1763100000_otgw_recorder.js:65): a factor 11.9 of room. A record cannot exceed the limit today; AC 3 keeps it that way.

Bench protocol line (for the R1-R5 / soak protocol, which is not a file in the repo): the unit counter 'sent' counts a refused 400 as sent (RemoteTelemetryDevice.h:1214), so unit sent versus server rows differs by the number of acknowledged duplicates (a retry after a lost reply). Compare against the collection point by seq (gaps and duplicates), not by the unit counter alone.

2026-12-07 00:4x otgw-poc-dev. AC3 done: tests/test_remote_telemetry_record_size_pin.py reads REC_*_BYTES from RemoteTelemetryCodec.h (4,144 B) and the payload max from pb_migrations/1763100000_otgw_recorder.js:65 (65,536), asserts base64 5,528 < 65,536; mutants from the real text (REC_DBG_BYTES 1792 -> 49152, limit -> 4096) turn it red (2 tests), 3 of 3 OK. No old-code defect to be red on, this is a new pin. AC1/AC2/AC4 BLOCKED on a fact I do not have: the real body of PocketBase's duplicate 400 (composite unique index idx_batches_dev_stream_seq on device, stream, seq). Nothing in the repo or in my field data holds one (grep validation_not_unique, 'Failed to create record': none), and PocketBase reports a DB unique-index failure differently from the field-level unique validation, so I will not write a classifier against a guessed body. Needed: a captured duplicate reply (status line + body, no token) from the deployed collection point, e.g. the bench-tester resends a stored seq with curl against the NAS PocketBase test instance, or the 2026-12-02 14:14Z soak log if it kept the body. Not built, not benched.

AC1 and AC2 code (lane/poc-3199, beta.563): rtel::OUT_DUPLICATE; classifyReply(400, body) returns it only when the body holds "seq":{"code":"validation_not_unique" (real PocketBase 0.40.6 body, OTGW-field-data/_comms/pb_duplicate_400_2026-12-07.md). Device: duplicate counted in remoteTelemetryDuplicates (health: duplicates), not as sent; a refused 400 is now counted failed (was counted sent) and logged once with the reply text. Test tests/test_remote_telemetry_duplicate_reply.py: RED on HEAD code (3 failures: real duplicate body stays REFUSED, no counter, no health field), GREEN on the fix (6 OK), run in WSL g++ 13.3. AC4 bench check and push still open.

Build e0346ea (beta.565, esp32-combo): SUCCESS 573 s, app 2287536 B, flash 94.3 %, RAM 44.3 %. AC4 cannot be done on a unit: /telemetry.cfg cannot move the collection point in a normal build (host/port under OTGW_TELEMETRY_HOST_OVERRIDE, RemoteTelemetryDevice.h:1934, ADR-302 decision 6) and TLS is pinned to 4 roots, so a forced duplicate needs a write to production. Coordinator decision 05:58: A + C. A: host test UploadCountingTest cuts the real counting lines out of RemoteTelemetryDevice.h and compiles them with the real policy header: red 5 failures on the old source, green 10/10 on the fix (WSL g++ 13.3). Real TLS reply parsing on a unit was not tried with a duplicate. C: read the duplicates counter in the field when a natural one occurs. AC4 stays open; a waiver is Robert's.

Honesty note: UploadCountingTest cuts the counting lines out of remoteTelemetryUpload() between two markers and compiles them apart; it fails loudly (AssertionError) when a marker is not found exactly once or the cut lacks one of the three counters (mutant with a renamed marker: AssertionError (1, 0), verified). The device path as a whole is not compile-tested outside the firmware build.

AC4 WAIVER (Robert, interactive 05:47, via the coordinator, AskUserQuestion answer): 'Waiver, bewijs via hosttest (Recommended)'. Waived AC4 text: 'Bench check by otgw-bench-tester with a forced duplicate (resend of a stored seq): server rows unchanged, unit duplicates +1, sent unchanged, no failed'. Residual risk: 'real TLS reply parsing on a unit was not tried with a duplicate' (no host override in a normal build, so a forced duplicate would need a write to production). Follow-up: none; field counters are read when a natural duplicate occurs (counts only). Proof instead: UploadCountingTest (red 5 failures on old source, green 10/10 on the fix).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/test_remote_telemetry_duplicate_reply.py compiles the real RemoteTelemetryPolicy.h; the real PocketBase 0.40.6 duplicate body (OTGW-field-data/_comms/pb_duplicate_400_2026-12-07.md) is OUT_DUPLICATE, too-big, missing-payload, empty-data and uid-only 400 bodies stay OUT_REFUSED. Red on the old source (5 failures), green on the fix (10/10), WSL g++ 13.3. AC2: UploadCountingTest cuts the counting lines out of remoteTelemetryUpload() and compiles them with the real policy header: duplicate counts in its own counter, not as sent; refused 400 counts failed (old code counted it sent); the refusal is logged once with the reply text; health field duplicates (restAPI.ino). The cut fails loudly when a marker moves (mutant verified). Build e0346ea (beta.565, esp32-combo) SUCCESS 573 s; bench regression on the PSRAM unit PASS (n=1, 13 min): sent +57, failed 0, duplicates field present and 0 in 14 reads, last_status 200, no reboot, no refused line. AC3 was ticked earlier. AC4 WAIVED by Robert, interactive 05:47: 'Waiver, bewijs via hosttest (Recommended)'. Waived AC text: 'Bench check by otgw-bench-tester with a forced duplicate (resend of a stored seq): server rows unchanged, unit duplicates +1, sent unchanged, no failed'. Residual risk: real TLS reply parsing on a unit was not tried with a duplicate; the device path as a whole is not compile-tested outside the firmware build. Follow-up: none (field counters are read when a natural duplicate occurs, counts only). Pushed: origin/dev 4451ba4dc (src commit ff4058289 keeps beta.565; rebased on 73e319d7a, non-banner src diff against the built e0346eac8 is only dev's TASK-3285 patch and parse_refused counter plus the ux v2.css line).
<!-- SECTION:FINAL_SUMMARY:END -->
