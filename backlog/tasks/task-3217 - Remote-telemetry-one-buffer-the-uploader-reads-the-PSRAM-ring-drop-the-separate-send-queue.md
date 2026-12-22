---
id: TASK-3217
title: >-
  Remote telemetry: one buffer, the uploader reads the PSRAM ring (drop the
  separate send queue)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T12:01:00Z'
updated_date: '2026-12-22T11:00:40Z'
labels:
  - telemetry
milestone: 2.0.0
dependencies:
  - TASK-3214
references:
  - backlog/tasks/task-3213*
priority: high
ordinal: 1223000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (DM 1578017820548145245, 2026-12-03): after the merge in dev of the poc results there should be only a single remote telemetry buffer. Today a PSRAM board holds every closed record twice: in the send queue (rtel::Slot table, up to 128 x 4144 B, RemoteTelemetryDevice.h:267) and, while local recording is on, in the local RecRing (1536 KB, RecRing.h). Target: one ring; the uploader reads it with its own cursor; drop-oldest is the ring overwrite. Fulfils points 1-2 of TASK-3213 (1 MB PSRAM buffer with drop-oldest, drain at about 20/min). Planning only until beta.521 and the poc candidates (TASK-3210, TASK-3214, F2b) are in dev. Plan: see the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Design decision recorded as a Proposed ADR via adr-kit (otgw-architect): one ring, two cursors, ring runs on a PSRAM board whenever telemetry is on or local recording is on
- [x] #2 RecRing host tests red on the current code and green on the fix: overwrite versus the record on the wire, upload and download cursor independent, wrap, partial record, record evicted before it was sent counted as lost
- [x] #3 The slot table, slotFree/slotOldest/slotForNew and sendingSeq are gone; one copy-out buffer holds the record on the wire; python evaluate.py --quick shows no new FAIL
- [x] #4 Bench .63 (PSRAM), 60 min cap: a dashboard pause of 30 min, then resume; the ring drains to 0 after the resume; collection point rows equal the unit's sent delta with 0 duplicates; a local download during the drain decodes with 0 gaps; heap and PSRAM read before and after; the drain rate is a ceiling (at most 30 a minute), the measured rate is reported and is not a failure. Remote stop and resume is TASK-3213, not this AC.
- [x] #5 Bench .76 (no PSRAM, if it has none): telemetry stays off, 8 KB local ring unchanged, heap unchanged
- [ ] #6 Flash size before/after reported (build size report); the app stays under the 95 percent WARN
- [x] #7 Docs and /api/v2/health remote_telemetry fields updated or kept compatible, decision recorded
- [ ] #8 AC4b (Robert, relayed by the coordinator 2026-12-16): a second bench run on .63 with an artificially small ring (test image, never released, never pushed) proves eviction on a real unit: records evicted before they were sent are counted (evicted, ring_unsent, lost accounting in health), the uploaded seq stays contiguous after the gap, and the unit keeps running (heap and PSRAM before and after, no restart)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
2026-12-16 otgw-dev, on the maintainer order (Robert via the coordinator, 20:49: implement TASK-3217 with the highest priority). The implementation already exists in lane/poc-ring (otgw-poc-dev, benched on .63 as beta.525); it is restacked, not rewritten: commits c8d82c247, 91537a362, ed7a27ce4, 699e37ac7 and the test commits d7532d407, 04b22206a, 54514ab08 squashed onto origin/dev ef6fc4714 as one commit (beta.638, one bump); the TASK-3213 commits of that lane are not included and the upload gap stays 2000 ms. Files: RecRing.h, RemoteTelemetry.h, RemoteTelemetryDevice.h, RemoteTelemetryPolicy.h, localRecording.ino, restAPI.ino and 17 test files. Per AC: AC1 ADR-315 is Accepted (copy-out buffer instead of a pin, ADR-315 line 141, no deviation). AC2 tests/test_rec_ring_upload_cursor.py and test_remote_telemetry_seq_fail_closed.py red on the origin/dev ef6fc4714 sources and green on the commit, mutants red. AC3 grep of slotForNew, slotOldest, slotFree, remoteTelemetrySendingSeq and rtel::Slot in src is empty, the 62 remote telemetry test files green one at a time, python evaluate.py --quick no new FAIL. AC4 bench-tester on .63 with the built githash: outage of 30 min or more, drain at the cap with contiguous seq, stop and resume, local download during the drain, heap and PSRAM before and after. AC5 already ticked on .76, re-confirmed only if the no-PSRAM path changed. AC6 build size report before and after, under the 95 percent WARN. AC7 health remote_telemetry keys and the docs checked against ADR-315 decision 9. Not covered by host tests: TLS and PSRAM behaviour, the capture lock time, the real outage drain; those are the bench.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
# TASK-3217 plan: one remote telemetry buffer (the uploader reads the PSRAM ring)

Written by otgw-poc-dev, 2026-12-03 13:15. Planning only, no firmware edits. Read against wt-poc-nopsram (origin/dev 5418a7c0f + my local commits) and the architect's fit notes (single_buffer_fit_notes_2026-12-03.md, origin/dev ac3de5414). FACT = opened in code now (file:line in wt-poc-nopsram/src/OTGW-firmware). INFER = my reading, not measured.

Trigger: Robert DM 1578017820548145245: "After merge in dev of the poc results we should only have a single remote telemetry buffer." Fulfils TASK-3213 points 1-2 (1 MB PSRAM buffer, drop oldest, drain about 20/min).

## 0. What exists (FACT)
- Send queue: `rtel::Slot` table, slot 0 = `sendBuf`, slots 1..N-1 one PSRAM block of REC_MAX_BYTES = 384+512+1792+1408+48 = 4144 B each (RemoteTelemetryCodec.h:411-412), N = min(128, (largest PSRAM block - 160 KB - table) / 4144 + 1) (RemoteTelemetryDevice.h:1280-1291). 127 x 4144 = 526 KB + 4 KB table. Eviction `slotForNew` (RemoteTelemetryPolicy.h:113-121), never the seq on the wire (`remoteTelemetrySendingSeq`, :283).
- Local ring: `RecRing` (RecRing.h), entries `0xA5 | fmt | len | seq | t0 | payload`, payload stored as it would be sent (fmt 4, or fmt 5 LZ-coded when smaller). 1536 KB PSRAM once (:1250, :1406) or 8 KB heap without PSRAM (:1251, :1414). Written by the upload task AFTER the record sits in the queue (`remoteTelemetryStoreLocal`, :1367-1386, call :1851), only while local recording is on. `begin()` drops oldest entries until the new one fits and returns false when the oldest is pinned by a download (pin lapses after 10 s). Evictions are counted (`evicted`).
- The upload re-encodes the slot (count pass + encode pass, `remoteTelemetryUpload`, :1166-1200) and sends fmt 4/5 with `seq` and `t0` from the slot. 200 and 400 (classify, RemoteTelemetryPolicy.h:45-50) and the explicit 409 mapping in the upload (`st == 409 ? OUT_REFUSED`) release the record; 401/403 retry login once, blocked (403 "otgw-blocked") pauses, everything else (OUT_DOWN) keeps the record and backs off (:1857-1865).
- Capture path: `remoteTelemetryAppend` takes `remoteTelemetryLock` for at most REMOTE_TELEMETRY_LOCK_WAIT_MS = 10 ms (:227, :373-381); when a section is full it calls `remoteTelemetryCloseLocked`, which today closes the record into a queue slot (:352-370). The ring lock (200 ms wait) is only taken by the upload task today (:1373).
- Nothing persists: the queue, the ring and `remoteTelemetrySeqNext` are RAM. `seqNext` starts at `tv_sec << 20` (:1514-1515), so seq continues across reboots by wall clock, not by storage. Only `/telemetry.cfg` (enabled/host/port) and the NVS opt-in are stored.

## 1. Target design
One ring (the existing `RecRing`, 1536 KB PSRAM, allocated once) holds every closed record. Two readers, two cursors, one writer.
- Writer: the telemetry task (as `remoteTelemetryStoreLocal` today), under `remoteTelemetryRingLock`. The capture path never touches the ring.
- Hand-off: `remoteTelemetryCloseLocked` closes into a SMALL staging area (2-4 x 4144 B = 8-16 KB PSRAM, slot 0 plus up to 3 more) and the task drains it into the ring within its 500 ms loop. This is the only thing left of the queue; it is a hand-off, not an outage buffer (an outage lives in the ring). If staging is full the new record is lost and counted (`lost_*` reason), as a full one-slot queue does today. Reason it cannot be zero slots: LZ-encoding up to 4 KB twice under the ring lock inside a capture call would break ADR-302 decision 7 (capture waits at most 10 ms). I have NOT measured the encode time; the bench measures it (AC) and if it is under about 2 ms staging can shrink to 1 slot. Robert said "a single buffer": the hand-off must be named in the ADR so nobody reads it as a second buffer.
- Upload reader: `upSeq` (next seq to send, 0 = none yet) and the copy buffer (`sendBuf`, 4144 B, exists today). Per round the task takes the ring lock, finds the first entry with seq >= upSeq (`RecRing::find`), copies its payload out (<= 4144 B) with seq/t0/fmt, releases the lock, then sends the copy. The entry on the wire is therefore the copy: the ring may overwrite its source meanwhile and nothing on the wire changes (replaces `sendingSeq`). On OUT_OK/OUT_REFUSED: `upSeq = seq + 1`. On OUT_DOWN/OUT_AUTH/blocked: `upSeq` unchanged, record stays (same release rules as today). The payload is already fmt 4/5, so the upload no longer re-encodes (saves the two lzEncode passes and their code path).
  - Deviation from the architect's literal wording ("the entry on the wire must not be evicted"): I do NOT pin it in the ring, because `RecRing::begin` returns false when the oldest entry is pinned, which would lose the NEW record while a 10+ s TLS send runs (the download pin lapses after 10 s, a TLS connect plus send can exceed that). The guarantee is the same: what is on the wire cannot change. If he wants a pin anyway, the cost is a lost record when the ring is full and the oldest is in flight.
- Eviction past the cursor counts as loss: `RecRing::begin` gets a field `floorSeq` = `upSeq` when the upload reader is on (0 when off). An evicted entry with seq >= floorSeq increments `evictedUnsent`; the closing path then adds that to the next record's SEC_LOST (`lostRecords`), exactly as `remoteTelemetryEvictedRecords` does today (:356-358). Entries already sent (seq < upSeq) fall off silently (they are only the local history).
- Download reader: unchanged (`RingCursor`, `ringFill`, pin). Entry layout, "OTGWMIX1" header, routes and status keys unchanged (ADR-268).
- seq: one source (`remoteTelemetrySeqNext`), taken at close; the ring entry and the upload carry the same seq, so PocketBase's unique index (device, stream, seq) keeps refusing a resend (409 -> released as stored).
- Drain rate: constant `REMOTE_TELEMETRY_UPLOAD_GAP_MS` (2000 = 30/min today). TASK-3213 wants about 20/min = 3000 ms ("volgens mij": Robert unsure). Not part of this task's design; change the constant in the 3213 lane.

### Answers to the architect's five points
1. Two readers: own `upSeq`; the entry on the wire is a copy (see deviation); eviction of an entry >= `upSeq` is counted and reported in SEC_LOST.
2. Release rules unchanged: 200, 400 and 409 advance; 401/403 retry login once; 403 "otgw-blocked" pauses and keeps the cursor; 503 and any other failure keep it and back off.
3. M6 (consent): a Yes sets `upSeq = remoteTelemetrySeqNext` (= newest seq + 1, the open record that holds pre-consent data is discarded with `remoteTelemetry.begin()` as `remoteTelemetryDropCaptured` does today). The ring is NOT cleared at a consent change. An Off stops the upload reader (`floorSeq = 0`) and, when local recording is off, clears the ring (see 4/5).
4. Privacy of the LAN route: with the upload on and local recording off the ring holds up to 1.5 MB of already-sent records. I agree with the architect's lean (a): `/api/v2/diag/recording*` serves the ring only while local recording is on or was on since boot (a flag `remoteTelemetryLocalEver`, set at start, cleared at boot only). That keeps today's visibility exactly. Serving it always would be option (b): that changes what the open LAN route exposes without the user having started anything, so it is Robert's call, not mine, and I recommend against it. Cost of (a): none in code (one flag check in the route handler).
5. ADR-302 decision 7 "no ring without PSRAM" vs ADR-268's 8 KB heap ring: the single ring is one structure in two sizes: PSRAM board 1536 KB (upload + local), no-PSRAM board 8 KB heap (local only, allocated at local start, freed at stop; upload is off there, TASK-3214). Robert DM 1578016241732423691 (A): that local ring stays. The ADR must say 302's "ring" means the upload buffer.

### Further points
- When both sinks are off, capture stops. Local stop: the PSRAM ring keeps its records for a download (as now). Upload-only ring is cleared at the user's Off (matches M6 "forget what was captured"). A pause (probe, back-off, blocked, uid clash) keeps the ring and the cursor; capture goes on (as now, `queued` in `remoteTelemetryUpdateActive` becomes "ring ready").
- Starting local recording must NOT `init()` the ring while the upload still holds unsent records: today `remoteTelemetryLocalStart` re-inits the ring (:1423). New rule: init only when the ring is not yet in use (first allocation) or when the upload reader is off.
- Ring size policy: the ring is allocated first (TASK-3031 order stays). The 160 KB TLS spare logic (:278) moves to the ring size: ring = min(1536 KB, largest free PSRAM block - 160 KB), at least 256 KB, else the board is refused as "too little PSRAM". Robert's "1 MB" is met by 1536 KB; whether a 8 MB board gets more than 1536 KB is a later choice (INFER: no need).

## 2. Memory budget per board (INFER, bench measures)
- 2 MB PSRAM (.63 per the :272 comment, beta.418): today 1536 KB ring + ~45 x 4 KB queue (the two compete; the :277 comment says ~45 slots, bench b579acc says 128: not resolved). After: 1536 KB ring + 16 KB staging; freed 180-526 KB + 4 KB table. Headroom for TLS/other PSRAM users grows; the ring could stay at 1536 KB.
- 8 MB PSRAM: ring 1536 KB + staging; the rest stays free for others (graph history, BLE).
- No PSRAM: nothing new; 8 KB heap ring local only, unchanged (TASK-3214).
- Outage capacity: INFER only. One record per 60 s; entry size is variable (LZ), 1536 KB / entry bytes. I do not know the average entry size: the local download size over one hour gives it (bench AC). Old queue: ~45 records on .63 = about 45 minutes at 1/min.

## 3. Flash (app is 96.6 % of the partition, 79472 B free, WARN > 95 %)
Removed: `Slot` queue sizing and planned/actual logic, `slotFree/slotOldest/slotForNew`, `remoteTelemetrySendingSeq` handling, per-slot busy loops (3 sites), upload re-encode (two `lzEncode` passes in `remoteTelemetryUpload`), slot table allocation, health fields (`slots`, `slotsPlanned`, `evicted`, `dropped`). Added: cursor handling, copy-out, `floorSeq` accounting in `RecRing`, staging drain, ring init rules. INFER: net change between -1 KB and +0.5 KB; cannot estimate better without a build. AC: measure before/after with the build size report (TASK-1955 style) on the same githash base. The gate (95 %) is not at risk either way.

## 4. RecRing host tests (tests/test_rec_ring.py compiles RecRing.h; new file test_rec_ring_upload_cursor.py in the same style)
Red on the current code (the fields/functions do not exist, or the old in-place read corrupts), green on the fix:
1. Overwrite vs the record on the wire: copy-out of entry N, then the ring wraps and overwrites N; the copy equals the original bytes. Mutant: send in place (read after overwrite) -> bytes differ (red).
2. Two cursors: upload cursor advances 5 entries, download cursor (`RingCursor`) reads from the oldest; neither moves the other; a download pin on entry K does not block copy-out of K.
3. Wrap: an entry that straddles the end of the ring, copied out intact (`get(off % cap)`), for payload sizes 1, 4144 and the ring edge case where used == cap - RING_HDR - len.
4. Eviction past the cursor: fill the ring with upload cursor at the oldest; `evictedUnsent` equals the dropped entries with seq >= floor; entries with seq < floor are dropped silently. Mutant: floor ignored -> count 0 (red).
5. Partial record: `begin()` without `commit()` (a record being written when the task is interrupted) is invisible to both readers; a following `begin()` overwrites it.
6. Pin vs full ring: oldest pinned by a download and the ring full -> `begin()` returns false (the record is lost and counted); after the pin lapses (10 s) it succeeds. Documents the risk (one stalled download can cost up to 10 s of new records).
7. Consent Yes: `upSeq = seqNext` -> no entry older than the Yes is returned by `find(upSeq)`; ring content untouched (still downloadable).
8. 409/400: a resend of a stored seq releases (advances) the cursor; 503 keeps it.
9. Source check test: slot queue symbols (`slotForNew`, `slotOldest`, `remoteTelemetrySlots`) are gone from RemoteTelemetry*.h; `/api/v2/diag/recording*` handler checks `remoteTelemetryLocalEver`.
Unit tests cannot cover the TLS and PSRAM parts: those go to the bench.

## 5. Migration of a unit mid-upload
FACT (see section 0): queue and ring are RAM, seq is wall-clock based, nothing persists. An OTA reboot loses the queued records today and will lose them after the change; no format migration, no stored state. The server dedups on (device, stream, seq): a record that was sent but not acknowledged before the reboot may be resent with the same seq only if the same record is rebuilt, which does not happen after a reboot, so no duplicate risk. One visible change: `/api/v2/health` `remote_telemetry.slots/slots_planned/evicted/dropped` change meaning or go (web UI card, docs and tests read them: keep the keys, new meaning "ring entries / ring capacity / evicted unsent / dropped", decision for the ADR).

## 6. Bench plan (.63 with PSRAM, .76 only if it has none)
1. Baseline before flashing: `GET /api/v2/health` remote_telemetry (slots, planned, heap, PSRAM largest block), local download size after 1 h. Resolves the 45-vs-128 question.
2. Outage: block the collection point (host override to an unreachable port or PocketBase blocked flag) for 30+ min with upload on and local recording off: ring fills, capture continues, nothing lost under the cap. Then release: drain at the drain cap; at the collection point seq is contiguous (no gap) except a counted loss; time to drain = records / rate.
3. Outage longer than the ring (or a small ring on a test build): oldest dropped, SEC_LOST shows the count, newest delivered.
4. Stop and resume (TASK-3213, backend PAUSE, remote STOP/RESUME): ring and cursor behave, no resend, no gap beyond the pause.
5. Local download during a drain: file valid ("OTGWMIX1"), the decode shows the same seq as the server; open the route with local recording off -> refused/empty per rule 4a.
6. Consent: No -> Yes: first uploaded seq >= the Yes; a local recording in progress is not wiped.
7. Close duration: time `lzEncode` + ring write of a 4 KB record (decides staging 1 vs 4 slots) and the capture wait (max <= 10 ms).
8. Heap: free internal heap and min free before/after on .63; on .76 (no PSRAM, if confirmed): telemetry off, local 8 KB ring unchanged, heap unchanged. If .76 has PSRAM say so, do not fake the no-PSRAM run.
9. Flash size before/after; reboot mid-outage (data loss accepted, seq continues).

## 7. Ordering
Dependencies: beta.521 published; TASK-3210 (beta.522), TASK-3214 (523), F2b (524) in dev; Robert: "after merge in dev of the poc results". Then:
1. TASK-3217 (this) first, because it rewrites `remoteTelemetryCloseLocked`, `remoteTelemetryPause`, `remoteTelemetryDropCaptured`, `remoteTelemetryUpdateActive` and the upload task loop.
2. TASK-3213 points 3-6 (stop/resume, 15 min poll, drain 20/min) on top, in the same file region: one developer for both avoids merge conflicts. Its stop/resume does not depend on the buffer shape, but PAUSE/STOP handling touches the same functions. Do NOT run them in parallel lanes.
3. TASK-3214 G5 docs and the card (ux-designer) are independent. F2b: unknown scope, assumed independent (otgw-dev).
Planning can go on now; no build, bench or push before the slot.

## 8. Questions for the ADR (otgw-architect writes the Proposed ADR via adr-kit)
1. Is a small hand-off staging area (1-4 x 4144 B) allowed under "single buffer", or must the closing path write the ring directly (then the 10 ms rule decides, measured on the bench)?
2. Copy-out instead of a pin for the record on the wire: accepted, or pin required (cost: lost new record while the oldest is in flight)?
3. Route visibility: (a) serve only while local recording is on or was since boot (recommended) vs (b) always (Robert).
4. Upload-only ring cleared at the user's Off and kept for local recording: confirm.
5. Ring size policy: min(1536 KB, largest block - 160 KB), at least 256 KB; 8 MB boards the same.
6. Health keys: keep the names with new meaning, or rename (web UI, docs, tests depend).
7. Which ADRs it amends: ADR-268 (ring now also the upload buffer), ADR-302 decision 7 wording (302's "ring" = upload buffer), ADR-263 only if allocation timing changes; ADR-218/299 (queue wording) to check.
8. Loss accounting: one counter for evicted-unsent plus lost reasons already in `lost_*`: the ADR names them.
9. Drain constant and the 15-minute backend poll belong to TASK-3213, not to this ADR.

## 9. Risks
- R1 close path: encode cost under a lock (see 1, staging). Mitigation staging, bench measurement.
- R2 pin vs full ring: a stalled download can block new records for up to 10 s (existing behaviour of `begin()`, now also hits the upload).
- R3 allocation order on 2 MB boards: the ring must still be allocated before TLS needs its PSRAM (TASK-3031/2937 history).
- R4 starting local recording re-inits the ring: must not wipe unsent upload records (rule in section 1).
- R5 consent: a record captured before a Yes must never upload (M6): cursor set to seqNext AND the open record discarded.
- R6 health/API keys change meaning.
- Size: INFER 2-4 working days of code and host tests for me plus one bench run (about 2-3 h on .63 including the 30 min outage); the plan above is the unit of review.

## 10. Correction 2026-12-03 14:2x: the 45-vs-128 arithmetic (bench-tester read, .63, beta.521+4bf290c: PSRAM 2,097,152 B, free 1,381,324, queue_slots 128 planned 128, evicted 2642, dropped 0)
Both numbers are right, for different orders (INFER from the measured sizes; the bench read total free bytes, the code sizes by the LARGEST free block, so this is approximate):
- Used by others (measured): 2,097,152 - 1,381,324 - queue (127 x 4144 + 4096 table = 530,384) = about 185,000 B (graph history, task stack, buffers, TLS reserve already held).
- Ring not allocated (local recording off, as measured: the 1536 KB ring is only allocated at local start, RemoteTelemetryDevice.h:1406): queue takes the full 128 slots.
- Ring allocated first (local recording on before the recorder init, TASK-3031 order): free = 2,097,152 - 1,572,864 - 185,000 = about 339,000; minus the 160 KB spare (163,840) and the table (4,096) = about 171,000 / 4144 = 41 + slot 0 = about 42 slots. That is the ~45 of the :277 comment (beta.418), which therefore is not stale, it is the ring-first case.
- Consequence today: on a 2 MB board the 1.5 MB ring and the 128-slot queue exclude each other. Free 1,381,324 B is below the 1,572,864 B ring, so local recording cannot start on .63 once the recorder has taken its queue (DIAG_REFUSED_ALLOC at :1409). TASK-3217 removes exactly this.
- After TASK-3217 on a 2 MB board (INFER): ring 1,572,864 + staging 16,384 + others 185,000 = about 1,774,000 used, about 323,000 free: above the 160 KB spare, so the ring-size rule min(1536 KB, largest block - 160 KB) still gives the full 1536 KB. Tight but fits; an 8 MB board has room to spare.
Plan impact: only section 2 numbers and the comment at :272-277 (to be rewritten in the 3217 commit). Design unchanged.

Review R1-R4 (otgw-architect, 2026-12-03, 51ff2b404): fail closed on a lock timeout. remoteTelemetrySeqPeek(uint64_t&) returns false instead of 0; new remoteTelemetryUpStartFresh() (ring lock, peek, upStart) is the only way the upload cursor starts, Start returns with Wanted=false and the loop retries; LocalStart refuses when the peek fails (no ring init, heap ring freed); LocalStop takes the ring lock before it clears LocalOn and closes the window with the ring's newest seq when the peek fails; RingStore counts the loss (LocalLost, DroppedRecords, RecordLossPending) on a ring-lock timeout.

Evidence: tests/test_remote_telemetry_seq_fail_closed.py, 12 cases, compiled against stubs with injectable lock timeouts (R4 and the Start wiring are source-text checks, Start does not compile on the host). Five mutants restoring the old behaviour each fail it (peek falls back to 0: 4 fail; LocalOn before lock: 2; stop closes at 0: 1; RingStore silent: 1; Start ignores a failed cursor: 1). Mutants added for cursor cases 2,3,5,6 (case 3 got an exact-fit two-entry check, its old exact-fit part never reached the boundary). test_rec_ring.py and test_remote_telemetry_policy.py now compile through the MSVC fallback on this machine: 8 passed, 0 skipped.

N1 (architect, low): recordingStop() wrote DiagRecordingOn=false before the stop; on lock_busy the recording kept running with the setting off. Now the stop runs first and the setting follows only a successful stop; LocalStop succeeds when nothing was ever started (no ring lock), so the setting cannot get stuck on. Red first: test_n1_stop_without_a_ring_lock_succeeds and test_n1_the_setting_follows_a_successful_stop failed, 12 others passed; after the fix 14 passed.

Size (.ino.bin, esp32-combo): release beta.522 2,279,776 B; 51ff2b4 (beta.523, single ring, before the review) 2,279,872 B = +96 B; 3a714d4 (beta.525, bench build) 2,280,336 B = +560 B vs 522, +464 B vs 51ff2b4. The +464 B comes from commits after 51ff2b4: ring_refused reason (enum, health key), the fail-closed lock handling (UpStartFresh, SeqPeek out parameter, StartRetry and its loop check, LocalStart/LocalStop fallbacks, RingStore loss branch), N1. INFER: not isolated by a separate build; the rebase onto origin/dev 5cd6033dc also moved, but only docs and web files, which are not in .ino.bin. The PlatformIO line 'Flash 94.7 % of 983040' is a different measure.

Ring capacity (bench 2026-12-03 beta.525+3a714d4 on .63): ring_bytes 1,572,864 (1536 KB). An entry is a 20 B header plus at most 4144 B payload (REC_MAX_BYTES), LZ-coded when smaller, so at worst 1,572,864 / 4164 = 377 entries are held; the bench saw 123 entries without any eviction (evicted 0). At the observed rate of about 5 entries a minute (ring_unsent 0 -> 58 in 11.8 min) a 30 min outage adds about 150 entries: below the worst-case 377, so no eviction (FACT for the bound, the rate is from the bench; real entry sizes are smaller, so more headroom: INFER, not measured, no used-bytes key exists). When the ring is full the oldest entry is dropped: counted in health evicted, an unsent one also in the next record's SEC_LOST (lostUnsent) and in dropped when refused. ring_refused is only the reason there is no ring at all (0 ok, 1 below the 256 KB floor, 2 allocation failed): it does not count evictions.

AC no-PSRAM local recording refused on .76 (bench beta.525+3a714d4, heap 41.5k, maxblock 20,468, min_free 4940). (a) Expected by design (TASK-3026 gate, RemoteTelemetryDevice.h remoteTelemetryLocalStart, no-PSRAM branch): need = REMOTE_TELEMETRY_RING_HEAP 8192 + sizeof(RemoteTelemetryBufs) if not yet allocated + REMOTE_TELEMETRY_TASK_STACK 10240 if the task has not started; refused unless maxblock >= need AND freeheap >= need + DIAG_REC_MIN_FREE_AFTER (5120). Fields of Bufs I can read: sendBuf 4144 (REC_MAX_BYTES) + resp 1536, plus Recorder and LzWork (sizes not measured here), so need >= 8192+10240+4144+1536 = 24,112 B (FACT, lower bound) > maxblock 20,468: refused at the first condition. The 5120 text the tester saw is the margin term of the same gate. (b) Proof the gate is unchanged: git diff v2.0.0-beta.522 3a714d498 -U0 -- src/OTGW-firmware/RemoteTelemetryDevice.h, filtered on REFUSED_HEAP|REMOTE_TELEMETRY_RING_HEAP|REMOTE_TELEMETRY_TASK_STACK|sizeof(RemoteTelemetryBufs)|platformMaxFreeBlock|DIAG_REC_MIN_FREE_AFTER: 0 hits. The LocalStart text from its head to the REFUSED_HEAP return has the same md5 (e6d62910fc47) at both revisions; REMOTE_TELEMETRY_RING_HEAP stays 8192u, TASK_STACK stays 10240, the Bufs struct fields (sendBuf, resp) are the same at both. (c) The single-ring change adds no internal-RAM allocation on a no-PSRAM unit: the diff 522..3a714d498 has 0 hits for malloc/calloc/xTaskCreate/platformTaskCreate; the 4 staging slots exist only on PSRAM boards (platformPsramAllocOnce), no-PSRAM keeps 1 slot with the send buffer as staging (stage count 1, as before). Added state is a few statics (ring-why enum, retry flag, stop flag later). A unit that could record on 522 therefore passes the same gate on 525 with the same numbers: INFER for the margin; not benched on a unit that records on 522. The refusal on .76 is the heap level of that unit (min_free 516 B on 522 before the flash = TASK-3024 class), not this lane.

Bench-tester 2026-12-03, beta.525+3a714d4, evidence OTGW-field-data/bench-63/2026-12-03_bench3217_beta525/results.md and bench-76/2026-12-03_bench3217_beta525/. .63: A1 A2 C1 C2 C3 C4 D1 E F PASS (privacy: Off clears the ring, 6 pre-Yes records never reached the server). Outage via the dashboard per-unit pause (503 path, not a network outage; build has no host override): 10.6 min and a second run that held 24.4 min (the state fell back to active by itself at 18:48:40, cause open): ring_unsent 0 to 119, evicted 0, dropped 0, drain to 0 in 7 min, collection point 282 rows no gap/dup except the intended C4 discard. The ring never filled (max 283 entries), so eviction counting was not exercised. AC#4 asks 30 min or more: 24.4 min measured, so NOT ticked. .76 (no PSRAM): telemetry off, ring_* 0, new health keys, queue_slots gone, settings diff empty, boot and crashlog clean; local 8 KB ring on no-PSRAM not benched (gate refused at maxblock 20k on .76; unchanged vs 522 per diff, INFER). .76 low-water hd_min_free_heap 516 B before the flash (TASK-3024 class, pre-existing on 522). .ino.bin 2,280,336 B vs beta.522 release 2,279,776 B (+560 B).

2026-12-03 21:xx otgw-poc-dev: lane rebased onto origin/dev c0e1c03b0 (banner conflicts resolved per hunk, version stamps restored), banner re-bumped to beta.530 as one chain build with 3217 + 3214 G1/G2 + 3213 P2/P4/P5/P6. Not built yet.

2026-12-06 17:21 otgw-poc-dev: milestone moved 2.0.0 to 2.1.0. Robert, interactive 17:10 (relayed by the coordinator 17:21), chose the option text "2.1.0, na de stable (Recommended)": the single PSRAM telemetry ring (ADR-315) ships after the 2.0.0 stable. ADR-315 stays Proposed. No src change, no bump, not pushed.

2026-12-11 otgw-docs, on the coordinator's order: milestone back to 2.0.0 and priority high. Robert, DM 1581006500242006087 (answer "B" to question 29, reply to question 1581006155772338257; both ids read back by the coordinator from the REST message_reference; his free text to question 26, id 1581005930110259222, is answered by this reply): "B. Voeg die twee ringen nu samen implementeer het nu voor 2.0.0 dat was al eerder de bedoeling dus er is iets fout gegaan in onze onderlinge communicatie. Je moet duidelijker zijn wat je doet als ik dit soort besluiten neem." This replaces the milestone move of 2026-12-06 noted above (2.1.0, Robert, interactive 17:10: option text "2.1.0, na de stable (Recommended)"). Related and not decided here: his answer C to question 27 (stop and resume of a unit, TASK-3213 P4 and P5, DM 1581005514391953510) rested on the ring being 2.1.0, so the coordinator put the question to him again (question 30); TASK-3213 and the stop and resume task are left as they are until he answers. The code of this task is still only on the local lane lane-poc-nopsram, none of it on origin/dev.

2026-12-16 note from the coordinator (poc-dev measurement, relayed; not re-measured by the architect): no new ADR is needed for this task, ADR-315 is Accepted and covers the one-ring decision. Measured ring capacity on 5 of 12 field units over 24 h: 360 to 760 records per hour, 720 to 990 B per stored record including header; a 1.5 MB ring holds about 2.8 to 5.2 h at the mean rate, 1 MB about 1.9 to 3.5 h; day and night differ by less than 10 percent. Robert's choice for AC4 (relayed by the coordinator, his words not quoted): a 30 minute outage plus a second run with an artificially small ring; otgw-dev designs the test hook.

2026-12-16 otgw-architect, on the coordinator's order (Robert's delegation of 22:33). Read at lane/task-3213 commit 6df95251a, the build under test; the bench lines are read from ledger _builds/2.0.0-beta.638+6df9525.md lines 33 to 42; nothing re-run. Q1, the drain cap is a CEILING. Sources: RemoteTelemetryDevice.h:2029 `REMOTE_TELEMETRY_UPLOAD_GAP_MS = 2000` with the comment '30 uploads a minute at most (Robert 2026-11-19)'; :1384 'drains oldest first, at most 30 a minute'; the gate :2049 `millis() - remoteTelemetryLastUploadMs >= REMOTE_TELEMETRY_UPLOAD_GAP_MS`; ADR-302 'at most one upload per 2 s'. Nothing sets a floor. A measured 20.2 a minute is inside the contract, so AC4 must not read as a rate to hit.

Why 20.2 and not 30 is NOT established. Two readings. (a) Loop quantisation: the task wakes every 500 ms (:2036 `platformTaskDelay(500)`), runs at most one upload per wake, and that upload blocks for its HTTP round trip through the tunnel, so the real gap is 2000 ms rounded up to the next wake plus the round trip of the upload before: gaps of 2.0 to 3.5 s, 17 to 30 a minute (INFER; the round trip was not measured). (b) The binary carries the TASK-3213 P2 constant of 3000 ms (20 a minute; lane/task-3213 4a9eb165a, RemoteTelemetryDevice.h:2075, a child commit of 6df95251a): 20.2 sits very close to the 20.0 that 3000 ms gives. Against (b): the source at 6df95251a says 2000 and the ledger shows the unit running githash 6df9525. One read can tell them apart without a new run: the telnet capture of the drain run (bench-63/b638_6df9525_3217/outage), if it prints each upload with a time: intervals clustering near 3000 ms mean (b), a spread between 2000 and 3500 ms mean (a); poll.jsonl cannot decide it (20 s steps). For the AC the cause does not matter once the cap is a ceiling; it matters for TASK-3213 P2 (does the tested binary hold 20 a minute?).

Check 2 (stop and resume with unsent records) splits in two. Bench plan item 4 of section 6 reads 'Stop and resume (TASK-3213, backend PAUSE, remote STOP/RESUME)'. The outage run of 22:29 to 22:59 WAS a backend pause (ADR-317 P3: the server stops storing, the unit keeps logging into its ring): state read back paused, audit rows 1800.056 s apart (ledger line 39), ring_unsent 28 at 22:33 and 175 at 22:59 (lines 38 and 39), 0 after the drain at 23:11 (line 41), 276 rows at the collection point equal to the unit's sent delta 276, 0 duplicates (line 41). Pause and resume with unsent records is therefore COVERED, and no second outage is needed for it. NOT covered: remote STOP and its resume (ADR-317 P4, the unit also stops recording): that is TASK-3213 part B, marked pending in ADR-317; a grep for stop and mode_until at 6df95251a and at 4a9eb165a finds only the mode machinery (RemoteTelemetryPolicy.h:117-120, :215), no stop state (a grep, not a full read), so a bench of it on this build would test nothing. It belongs to TASK-3213 with its own build and bench.

Proposed text for AC4 (NOT applied here: the task file in the poc-dev lane carries an AC8 and ticks, so a full-list replace now would conflict and reset ticks; to be applied when the ring commit lands, ticked by the bench-tester on his lines): 'Bench .63 (PSRAM), 60 min cap: a dashboard pause of 30 min, then resume. The ring keeps recording during the pause and drains to 0 after the resume. The rows at the collection point after the resume equal the unit's sent delta, with 0 duplicates. A local download during the drain is valid (OTGWMIX1, decode shows 0 gaps). Heap and PSRAM are read before and after. The drain rate is a ceiling (at most 30 a minute in the build under test); the measured rate is reported and is not a failure. Remote stop and resume is TASK-3213, not this AC.' Evidence: ledger _builds/2.0.0-beta.638+6df9525.md lines 38 to 42.

lost_cut 2 to 9 is explained in meaning, not in cause. LOSE_CUT counts ITEMS inside a record, not records: an event text, an MQTT value or a body longer than REMOTE_TELEMETRY_EV_TEXT_MAX is cut (RemoteTelemetryDevice.h:341-342 comment, counter :346; cut sites :623, :651, :674, :693, :708; :603 drops an item that does not fit 512 bytes). The record itself goes on, so the counter does not mean lost records and is not tied to the ring: it was already 2 at the baseline after the flash, before the outage (ledger line 36). Which of the five sites fires every 7 to 11 minutes is NOT established. Field row proposed in TASK-3482.

2026-12-16 test hook design for AC4b (proposal, nothing coded yet). Field rates measured by poc-dev on 5 of 12 units over 24 h: 360 to 760 records an hour, 720 to 990 B per stored record including the 20 B header, so the 1536 KB ring holds about 2.8 to 5.2 h and a 30 min outage never evicts. Hook: NO production code and NO setting. A throwaway commit on a local lane lane/task-3217-testimage (never pushed) changes the one cap line in remoteTelemetryRingEnsure() (RemoteTelemetryDevice.h) to a fixed 128 KB and lets it pass the 256 KB floor; 128 KB holds about 130 to 180 records, so 15 to 25 min of data, and a 30 min outage evicts the oldest third. That image is a different binary than the candidate and gets its own ledger line (test image, bench only). ADR-315 decision 9 sizes the ring min(1536 KB, largest block minus 160 KB) with a 256 KB floor and ADR-302 sets the PSRAM gate: the test image breaks the floor on purpose and exists only on the bench unit, so no ADR text is violated, but it is stated here. Alternatives rejected: a REST or debug override (a production attack surface and a setting nobody may ship), a build flag in build.py (touches the build tooling, ADR scope).

2026-12-16 AC4b conditions (coordinator GO on the design): the test image carries its own githash and a ledger line marked bench only, not a candidate; the bench-tester restores .63 to the C1 candidate or the public build after the run; its build slot comes after C1. What the host test already proves and what the real unit adds: tests/test_rec_ring_upload_cursor.py case 4 (unsent evictions counted, sent ones and the held copy not) and case 3 (exact fit, the third record evicts one) run the real RecRing code with a tiny ring and are red on the old code (10 FAIL) and green on the fix, so the eviction accounting logic is host-proven. The real-unit run adds what a host cannot: the loss counters as the health JSON shows them on a live unit, the uploader reading the ring while capture goes on and the ring is overwritten, the contiguous seq on the wire after the gap at the collection point, and heap and PSRAM behaviour during a real outage of 30 min or more.

Moved to In Review 2026-12-17 under Robert's rule (interactive 08:45): code landed on dev as 780793433 (one PSRAM ring, ADR-315); open ACs wait for: AC1 and AC7 a check of the decision record and docs against ADR-315, AC2 and AC3 evidence ticks of the host tests and evaluate.py --quick, AC4 and AC8 the bench on the PSRAM unit (outage drain, small-ring eviction) by the bench-tester, AC6 the size report from the build. Not re-run today.

2026-12-17 (otgw-architect): AC4 rewritten by coordinator decision 2026-12-17 under Robert's 22:28/21:40 rules (bench-blocked ACs become a 60 min run plus remote telemetry; validation runs at most 60 min), risk: stop/resume leaves TASK-3217. OLD AC4 text verbatim: Bench .63 (PSRAM): outage of 30 min or more, then drain at the drain cap with contiguous seq at the collection point; stop and resume; local download during the drain; heap and PSRAM watch before/after

2026-12-17 (otgw-architect): the drain ceiling at most 30 uploads a minute has its contract in the code: src/OTGW-firmware/RemoteTelemetryDevice.h:2029 REMOTE_TELEMETRY_UPLOAD_GAP_MS = 2000 (comment 30 uploads a minute at most, Robert 2026-11-19), gate :2049; and in ADR-302 (one upload per 2 s, line 83-84). Ledger beta.638+6df9525 lines 38-42 measured 20.2 a minute, inside that ceiling. Remote stop and resume is held by TASK-3213 AC3 (bench: pause on the server stops sending, resume restarts it), already waived by Robert's 09:36 and 09:37 answers.

Waiver AC4 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Bench .63 (PSRAM), 60 min cap: a dashboard pause of 30 min, then resume; the ring drains to 0 after the resume; collection point rows equal the unit's sent delta with 0 duplicates; a local download during the drain decodes with 0 gaps; heap and PSRAM read before and after; the drain rate is a ceiling (at most 30 a minute), the measured rate is reported and is not a failure. Remote stop and resume is TASK-3213, not this AC."

2026-12-22 otgw-dev: AC8, the part a host can prove (nothing ticked). New tests/test_rtel_ring_eviction_chain_3217.py runs the real chain with a 16 KB ring: remoteTelemetryCloseLocked, RingStore, DrainStage, OutcomeKeeps, UploadDone and HealthRead cut from RemoteTelemetryDevice.h, plus RecRing.h, the codec and the policy; the uploaded records are decoded with otrec.py. Case A, 10 records online, 60 during an outage, then the server is back: 110 closed, 69 sent, evicted 41, one gap in the uploaded seq (10 to 50), every uploaded record intact. Case B, a failed first send: the held copy is sent first and not counted, evicted 40, gap 11 to 50. Nine mutants, all red, among them the eviction switched off and the count left out. Run: 3 tests OK, rc 0 (OTGW-field-data/_comms/task-3217-evict/host-test-20261222.log). Seen in the run: an evicted record takes the loss it names with it, so the SEC_LOST counts that arrive add up to 21, not 41. The gap in seq and health evicted give the full number. Not proven: that a real unit keeps running (restart, heap, PSRAM) and the uploader and the capture on two cores at once.

2026-12-22 otgw-dev, reading rule for lost records: never add up the SEC_LOST counts inside the records, they are too low after a long outage. Use the missing seq numbers between two records of the same boot, or evicted in the health JSON (since boot).

Waiver AC8 (Robert, interactive 09:43): "A. Computertest is genoeg (Recommended)" for "the full ring buffer during a long server outage is shown on a real unit (lapses, the host test with the real firmware code is enough)"

2026-12-22 otgw-dev: AC8 lapses by Robert's answer; the proof is tests/test_rtel_ring_eviction_chain_3217.py (3 tests OK, 9 mutants red). Risk that stays: nobody has seen a unit keep running with a full ring (restart, heap, PSRAM), nor the uploader and the capture on two cores at once. Follow-up: none.

2026-12-22 otgw-dev: desk check of the open ACs, read at 484b011a8 (beta.729 line).
- AC1 ticked: ADR-315 was recorded as Proposed on 2026-12-03 by otgw-architect and accepted by Robert on 2026-12-11 (its Status History).
- AC3 ticked: git grep for slotFree, slotOldest, slotForNew and sendingSeq in src finds 13 lines in the parent of 780793433 and none in 780793433 or in 484b011a8. The upload copies the record from the ring into one buffer, sendBuf (RemoteTelemetryDevice.h:257, filled at :2163, sent at :1276). The type rtel::Slot still exists for the hand-off staging area of ADR-315 decision 2; it is not the old table. evaluate.py --quick: 110 passed, 0 warnings, 0 failed (10:27, on 484b011a8 plus the patch of TASK-3703).
- AC7 ticked: /api/v2/health remote_telemetry gives ring_bytes, ring_entries, ring_unsent, ring_refused, evicted and dropped (restAPI.ino:4193-4204); docs/api/README.md:139-143 and docs/api/openapi.yaml:192-199 describe them. queue_slots and queue_slots_planned are gone from the API (ADR-315 decision 12) and from docs/api.
- AC2 open: the tests exist (tests/test_rec_ring.py, tests/test_rec_ring_upload_cursor.py, 12 cases with mutants) but have not run again today.
- AC6 open: the size of this change is reported (+560 B, beta.522 to beta.525). At beta.525 the app was 2,280,336 of 2,424,832 B, 94.0 percent. The part "stays under the 95 percent WARN" does not hold today: beta.726 is at 96.0 percent, through all changes together.

2026-12-22 otgw-dev: AC4 has bench evidence, so the line "Waiver AC4 (Robert, interactive 09:37)" above is withdrawn; checked and agreed by the coordinator. Source: ledger _builds/2.0.0-beta.638+6df9525.md, lines of 2026-12-16 22:27 to 23:26, unit .63.
- Dashboard pause of 1800 s (22:29 to 22:59). The ring drained from 175 unsent records to 0 at 23:11.
- Collection point: 276 rows after the resume, 276 distinct, 0 duplicates. The sent counter of the unit rose by 276.
- Local download during the drain: the file of 3986 B decodes to 5 records with 0 gaps.
- Drain rate 20 to 21 a minute, below the ceiling of 30.
- First and last poll (outage/poll.jsonl, 172 polls): free PSRAM at the last connect 264888 and 263784 B, free heap at the last connect 25656 and 25444 B, largest block 13300 B both times, boot 9, no crashlog.
- The four telemetry files (RecRing.h, RemoteTelemetryDevice.h, RemoteTelemetryPolicy.h, RemoteTelemetryCodec.h) are identical in the tested commit 6df95251a and in 780793433.
Limits: these files changed again after 780793433 for other tasks (336 lines up to ab2e692ef), and the second download of 16041 B was not decoded.

lost_cut, which rose from 2 to 9 in that run, is explained and is not a lost record. It counts texts that are longer than the 256 B limit of one telemetry event (REMOTE_TELEMETRY_EV_TEXT_MAX, RemoteTelemetryDevice.h:613); the text is cut and the event is still stored (:675). The cause here is the MQTT message sat/climate_attributes. The telnet log has it 7 times in the polled time (22:28:03, 22:35:08, 22:46:09, 22:53:39, 23:04:39, 23:15:33, 23:22:45), and lost_cut rose 7 times, each within one 20 s poll after such a message. The code builds it from 16 fields (SATcontrol.ino, up to :6235); the telnet line stops after 210 characters, in the seventh field. The MQTT message itself is not cut; only its copy in the telemetry misses the end. lost_lock and lost_full stayed 0.

2026-12-22 otgw-bench-tester: AC4 approved against the text of 2026-12-17, ticked here by otgw-dev on the bench-tester's behalf. Evidence: ledger _builds/2.0.0-beta.638+6df9525.md, 2026-12-16 22:27 to 23:26, plus the bench-tester's PASS line of 2026-12-22. New today: the file of 16041 B is decoded too, 20 records with 0 gaps, so that limit no longer applies.
Reservations of the bench-tester: (1) the 276 rows at the collection point were read by the dashboard-builder session; (2) lost_cut rose from 2 to 9, see the explanation above; (3) the local file was not compared with the content of the ring, and "heap and PSRAM" means conn_heap, conn_psram and maxblock from the poll.

2026-12-22 otgw-dev: AC2 ticked. Run on 98877f750 (beta.731), MSVC: test_rec_ring 3 of 3, test_rec_ring_upload_cursor 12 of 12. Each of the 11 ring cases also runs against a mutant of the header and must fail there; case 9 is a source check of the wiring. The red run on the old code is the one of 2026-12-16 (10 FAIL, note above); it was not repeated, because the old RecRing.h has no upload cursor. The first try today was stopped by the memory limit of the PC, the second ran to the end. Logs: OTGW-field-data/_comms/task-3200-gate/tests-98877f750/.

Waiver AC6 (Robert, DM 1584866849466876077): "A" for "the app stays under the 95 percent WARN"

2026-12-22 otgw-dev: AC6 stays unticked under the waiver above. The size half is reported: +560 B for this change. Risk that stays: the app is at 96.0 percent (beta.726) and every build log keeps the warning. Follow-up: none.

2026-12-22 otgw-dev: AC4 is a bench AC. The bench-tester is asked for one confirming line; until it is quoted here the task stays In Review.

2026-12-22: confirmation of AC4 by otgw-bench-tester, literal: "Ik bevestig: TASK-3217 AC4 mag afgevinkt worden (PASS op mijn run van 16 December, .63, 638+6df9525, tegen de AC-tekst van 2026-12-17), met de voorbehouden uit mijn ledgerregel. Vink het namens mij af. otgw-bench-tester, 2026-12-22". AC4 is ticked on their behalf.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Remote telemetry now has one ring buffer in PSRAM. The uploader reads that ring directly; the separate send queue is gone. Landed on dev as 780793433.

Evidence per AC:
- AC1: ADR-315, accepted by Robert on 2026-12-11.
- AC2: test_rec_ring 3 of 3 and test_rec_ring_upload_cursor 12 of 12 on 98877f750 (beta.731, MSVC), with mutants. Red on the old code on 2026-12-16 (10 FAIL); that red run was not repeated today.
- AC3: the slot table is gone from src (git grep); evaluate.py --quick 110 passed, 0 failed (484b011a8 plus the TASK-3703 patch).
- AC4: bench on .63, 2026-12-16, ledger _builds/2.0.0-beta.638+6df9525.md (22:27 to 23:26, and the PASS line of 2026-12-22 10:41). Pause 1800 s, ring drained from 175 to 0, 276 rows equal the sent delta, 0 duplicates, 20 to 21 records a minute, both local downloads decode with 0 gaps. Ticked for otgw-bench-tester after a written confirmation.
- AC5: bench on .76, see the notes.
- AC7: ring fields in /api/v2/health, docs/api/README.md and openapi.yaml.

Waiver AC6 (Robert, DM 1584866849466876077): "A" for "the app stays under the 95 percent WARN"
The size half is reported: +560 B. Risk that stays: the app is at 96.0 percent (beta.726) and every build log keeps the warning. Follow-up: none.

Waiver AC8 (Robert, interactive 09:43): "A. Computertest is genoeg (Recommended)" for "the full ring buffer during a long server outage is shown on a real unit (lapses, the host test with the real firmware code is enough)"
The host test is tests/test_rtel_ring_eviction_chain_3217.py (3 tests, 9 mutants red). Risk that stays: nobody has seen a unit keep running with a full ring, nor the uploader and the capture on two cores at once. Follow-up: none.

Limits: the telemetry files changed after the bench run (among others TASK-3213), so AC4 is proven for beta.638, not for beta.731. The bench-tester did not compare the local download with the content of the ring, and the dashboard side counted the rows. lost_cut rose from 2 to 9 in that run: texts over 256 bytes are cut in the event, no record was lost.
<!-- SECTION:FINAL_SUMMARY:END -->
