---
id: TASK-3615
title: >-
  Remote telemetry: one reused TLS connection per upload burst (ADR-353 rule 7,
  AC5 of TASK-3516)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-20T13:24:25Z'
updated_date: '2026-12-25T13:33:53Z'
field_updated_at:
  content: '2026-12-25T13:33:53.747Z'
labels:
  - telemetry
  - firmware
  - enhancement
milestone: 2.0.0
dependencies:
  - TASK-3516
priority: medium
ordinal: 3608000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3516 landed the scheduled catch-up tokens (burst B = 5 records at least 300 ms apart, then a fixed 2.5 s gap, R = 24 a minute; 7d2e72964 and 410e57596, beta.682/683), but every record still opens its own esp-tls connection. ADR-353 rule 7 and AC5 of TASK-3516 ask for the burst on ONE reused connection, so a catch-up of 5 records costs one TLS handshake and not five. This task moves AC5 out of TASK-3516. Scope: RemoteTelemetryDevice.h upload path (the esp-tls connection of TASK-2905, the token code remoteTelemetryMayUpload/tokenSpend, the heap gate of TASK-2901 and the internal RAM floor of TASK-3001). Part of the ADR-353 scope, no new maintainer decision needed. Refs: TASK-3516, docs/adr/ADR-353-*.md, tools/remote-telemetry.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 host test: a burst of up to 5 records uses one connection (one connect and one TLS handshake counted by a connection model), red on the current code (5 connects), green on the change
- [x] #2 the connection is closed after the burst, at the first failure (the burst ends and returns to the backoff ladder), when the heap gate refuses, or when restInFlightNow() reports a waiting REST request; host test for each end
- [x] #3 the scheduled token rules of TASK-3516 stay green unchanged (tests/test_remote_telemetry_tokens.py: 24.00 a minute, burst at most 5, at most 28 per 60 s), and the internal RAM floor of TASK-3001 holds while the connection is kept open between records of a burst
- [x] #4 logins per burst counted: zero extra logins while the token is valid; the refusal, cursor and duplicate rules (TASK-3363) unchanged, existing remote telemetry tests green
- [ ] #5 bench through the coordinator: the bench-tester forces an outage on a PSRAM unit and records connects per burst and the drain rate after recovery (telnet seq/HTTP lines); when the bench cannot run it, a remote telemetry field row after the beta per the 2026-12-16 rule
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (otgw-dev-2, 2026-12-20). ADR-353 rule 7 already says "up to B records ... on one reused TLS connection" and "at most B records, then close" (docs/adr/ADR-353-*.md:115, :169): no ADR amendment needed; this task implements the text that is already Accepted.

Current code (read at 741b3e38d): remoteTelemetryUpload() (RemoteTelemetryDevice.h:1236) makes a RemoteTelemetryTls on the stack, connects (remoteTelemetryConnect :1173, heap gate first), logs in when the token is empty, POSTs one batch, the location PATCH (ADR-337) on the same connection, then c.stop(st > 0) (:1276). The task loop (:2144) sleeps 500 ms per pass and sends at most one record per pass, so a burst of B = 5 is 5 passes and 5 TLS connections (resumed when CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS is set, else full). Requests already send Connection: keep-alive (:987-999). remoteTelemetryReadStatus (:951) reads the body by Content-Length only.

FIELD TABLE (before code). No settings, REST or health field changes (a conn_reused health field was considered and dropped: no AC asks for it, the telnet line carries the bench evidence).
- burst connection: a LOCAL RemoteTelemetryTls inside one call that sends the whole burst; it dies with the scope, so no other path (token refresh :2204 on its own fresh connection, user Off :2182, own network down :2184, stop or block) can find it open, and two TLS connections never overlap.
- telnet upload line: adds "reused N" next to "TLS resumed N full N" (counter since boot, telnet only).
- rtel::burstMore(outcome, run, reusable, more) in RemoteTelemetryPolicy.h (pure): send the next record on the same connection only when the record was stored (OUT_OK or OUT_DUPLICATE), the token run is below BURST_B, the reply allows reuse (Content-Length present, no Connection: close) and the ring holds another unsent record.

Steps (each ends green):
1. Host harness first (red): tests/test_remote_telemetry_burst_conn.py compiles the real send step and remoteTelemetryUpload with a fake RemoteTelemetryTls that counts connect(), stop(), logins and the number of live connections (asserts at most 1 at any moment), and a server model. Red on current code: a burst of 5 = 5 connects.
2. Policy: rtel::burstMore + its truth-table test.
3. Device, option (a): the send step becomes remoteTelemetrySendBurst(): connect once (heap gate unchanged), then per record: upLoad under the ring lock, tokenSpend, POST, UploadDone; then platformTaskDelay(BURST_MIN_MS) and re-check before the next record: burstMore, tokenMay, restInFlightNow() == 0, rtel::heapGateOk (same 12288/4096 thresholds as before a connect: the TLS buffers sit in PSRAM since ADR-313, so an open connection barely lowers internal heap; a harness case where the gate passes at connect and is asked again before record 2), svc UP, not stopped, network up. Any no closes with c.stop(st > 0) and returns to the loop. ADR-353 :115 already says the task yields between records. remoteTelemetryReadStatus reports whether the reply allows reuse. A reused connection that fails before any HTTP status (server closed the idle socket) is closed and the burst ends; the record stays held and goes on the next pass on a fresh connection; a resend after a lost reply is answered as a duplicate (TASK-3199), nothing lost or doubled.
4. Source pins to update in the same commit (grep -l of every touched function, 741b3e38d): remoteTelemetryUpload: test_location_devicerecord_3341, test_remote_telemetry_backoff_reset, test_remote_telemetry_duplicate_reply, test_remote_telemetry_no_addresses, test_remote_telemetry_stop_resume, test_remote_telemetry_upload_outcome; remoteTelemetryTask: test_remote_telemetry_acetime_loop, local_start_leak, no_addresses, optin, psram_gate, queue, stop_resume, upload_outcome, test_rtel_two_mb_upload_and_local; remoteTelemetryMayUpload and tokenSpend: test_remote_telemetry_queue, test_remote_telemetry_tokens; remoteTelemetryUploadDone: backoff_reset, no_addresses, upload_outcome; remoteTelemetryConnect: test_remote_telemetry_heap_gate, test_tlsdyn_env_config; remoteTelemetryReadStatus: test_location_devicerecord_3341. Each pin keeps its intent (checked by order, not by call text where it moves) and the whole set runs before the push request.

How each AC is proven:
- AC1 (one connection per burst): host harness, red 5 connects on 741b3e38d, green 1 connect for 5 records.
- AC2 (ends): host harness, one case per end (failure, heap gate before a reused record, REST in flight, run = B, ring empty, stop or Off or network down mid-burst, server closed idle socket), the live-connection counter never above 1 (also with a token refresh due mid-burst); mutants: no close on failure, no heap check on reuse.
- AC3 (tokens and RAM floor): tests/test_remote_telemetry_tokens.py unchanged and green; reuse makes no new allocation (no connect = no esp_tls_init), and the heap gate is evaluated before every reused record (harness case); the internal RAM floor of TASK-3001 is in the allocator and unchanged.
- AC4 (logins): harness counts logins: 0 extra per burst while the token is valid, 1 after a 401 on a reused connection; the full remote telemetry area (grep -l of every touched function in tests/) green before the push request.
- AC5 (bench): through the coordinator, bench-tester outage on a PSRAM unit, telnet "reused N" and conn_reused per burst, drain rate after recovery; else a remote telemetry field row after the beta.
Not verified on the host: real esp-tls keep-alive behaviour of the server and the tunnel (idle timeout); covered by the fallback in step 3 and by AC5.
Open source: none needed, project-specific glue on the existing esp-tls wrapper.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented (otgw-dev-2, 2026-12-20): remoteTelemetrySendBurst() sends a burst on one local RemoteTelemetryTls; ReadStatus reports reuse (Content-Length read whole, no Connection: close); rtel::burstMore decides on the outcome (one guard only: a second guard in Upload hid mutant 1, removed); a reused connection without an HTTP answer ends the burst with no outcome (no backoff step), the record stays held. Evidence: tests/test_remote_telemetry_burst_conn.py red on 398107493 (6 failed: burst of 5 = 5 connects), green on the fix (9 passed: 1 connect, overlap 0, livepass 0); mutant burstMore-without-outcome red (test_c), mutant no-heap-check-on-reuse red (test_e). Full area (71 files, grep -l of every touched name): 633 passed, 2 planned pin updates (no_addresses test_g, queue 30-a-minute) fixed and green 18 passed; test_location_devicerecord_3341 stub/pin updated, 78 passed. evaluate --quick 114 checks, 0 failed. Costs: a silently closed kept connection spends one token; the task now blocks once per burst (same total as before).

AC evidence (otgw-dev-2, 2026-12-20, code c8cd13355, beta.686): AC1 tests/test_remote_telemetry_burst_conn.py test_a: red on 398107493 (conn=5), green (conn=1 for 5 records). AC2 test_c (first failure: records 1-2 on conn 1, 3 on a fresh one), test_d (REST in flight), test_e (heap gate before a reused record), test_h/i/j (stop, network down, Off), test_g (Connection: close), test_f (server-closed idle socket: every record stored once, fails 0, no backoff step); live connections never above 1 and 0 after every loop pass; mutants burstMore-without-outcome (test_c) and no-heap-check-on-reuse (test_e) red. AC3 test_remote_telemetry_tokens.py and test_remote_telemetry_tls_floor.py unchanged and green in the 119-file area run; a reused record allocates nothing (no connect, no esp_tls_init) and the same heap gate (12288/4096) runs before every reused record (test_e). Internal RAM with the connection held open was not measured on hardware: host-level only. AC4 test_a logins=0 for a 5-record burst with a valid token, test_k logins=1 after a 401 on a reused connection; area run 655 passed, 0 failed (647 + 8 after the chain-test stub fix), 14 skipped, 6 xfailed. Build e90c1ba04 SUCCESS 00:07:15.615 and incremental c8cd13355 SUCCESS 00:03:17.102 (ledgers 2.0.0-beta.686+e90c1ba / +c8cd133); alpha post 1584232206061281431. AC5 open: bench-tester has no unit access until Monday; the real collection point and tunnel keep-alive (idle close, proxy Connection: close) are not provable on the host; bench run through the coordinator or a remote telemetry field row after the beta. In Review on that basis (coordinator 16:29).

AC5 field row 1 (otgw-dev-2 2026-12-21; pull by dashboard-builder 05:58, tier A dashboard series, read-only; unit of a public tester on 2.0.0-beta.686+c8cd133, id kept out of this note; window 2026-12-20 15:50Z-21:00Z, step 60 s): 310 of 310 one-minute points, no gap; unit active, last_seen 2026-12-21 04:47Z; 12112 batches on 2026-12-20. So the upload kept delivering on the build with the burst connection reuse, with no outage of 1 minute or more in the first 5 hours. NOT shown: the 'reused' counter, connects per burst, upload errors, validation_not_unique, heap and uptime resets (tier A has no debug text, frames, events or boot field; tier B' needs the batches route, which still answers 502 after 30 s). AC5 stays open for bench or a tier B' field read; no tick.

AC5 field row 2 (otgw-dev-2 2026-12-21; pull by dashboard-builder 10:28, tier A dashboard series, read-only; same public tester unit as row 1, id kept out of this note; window 2026-12-20 21:00Z to 2026-12-21 09:20Z, step 60 s). SEEN: 740 of 740 one-minute points (21:00Z to 09:19Z), no gap; room, roomSet, flow, mod and flame without nulls; firmware 2.0.0-beta.686+c8cd133, state active, last_seen 08:26Z, the same build as row 1; batches per day 12215 (12-19), 12112 (12-20), 4519 (12-21 so far), no dip at day level. With row 1 (310 of 310 points, 15:50Z to 21:00Z) the upload delivered every minute for about 17.5 h on the build with burst connection reuse. NOT SEEN (the source cannot show it): the 'reused' counter, connects per burst, upload errors, validation_not_unique, heap and uptime resets (tier A carries no debug text, frames, events or boot field); a restart shorter than about 1 minute would leave no gap; whether the firmware changed inside the window (unit.json holds only the current value); dips per hour (days[] is per day). The batches route (tier B') still answers HTTP 502 after 30.3 s (one light probe), so no debug text. AC5 stays open: the field rows show delivery without interruption, not connection reuse; closing it needs the telnet 'reused' count from a bench unit or a tier B' read once the batches route is fixed.

2026-12-25, judgement of otgw-bench-63 on #5: the log of 2026-12-23 (build 802, Original OTGW with S3 module) does not cover it, so it stays open. Shown there: nine groups of four or five records about 0.4 s apart, each on one connection. Missing: the drain rate after a forced outage. A run of today with a backlog made by low memory will give a drain rate, but the server stays reachable in it, so it is not the outage that the criterion asks for.
<!-- SECTION:NOTES:END -->
