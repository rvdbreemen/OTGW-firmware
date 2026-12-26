---
id: "ADR-315"
title: "One PSRAM ring is the only remote telemetry outage buffer: the uploader and the local download read it (amends ADR-268 and ADR-302)"
status: "Accepted"
date: "2026-12-11"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-317"
  - "ADR-353"
  - "ADR-417"
  - "ADR-418"
  - "ADR-419"
topics:
  - "remote-telemetry"
  - "recorder"
  - "psram"
  - "diagnostics"
  - "privacy"
aliases:
  - "single remote telemetry buffer"
  - "one outage buffer"
  - "upload cursor on the ring"
  - "send queue removal"
  - "TASK-3217"
components:
  - "Remote telemetry outage buffer (the PSRAM RecRing read by the uploader and the local download)"
  - "Upload cursor and copy-out send buffer"
  - "Close hand-off staging area"
symbols:
  - "RecRing"
  - "remoteTelemetryRing"
  - "remoteTelemetryCloseLocked"
  - "remoteTelemetryStoreLocal"
  - "remoteTelemetryDropCaptured"
  - "remoteTelemetryLocalStart"
  - "remoteTelemetryRingEnsure"
  - "remoteTelemetryOutcomeKeeps"
  - "slotForNew"
  - "remoteTelemetrySendingSeq"
  - "REMOTE_TELEMETRY_RING_PSRAM"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-315 One PSRAM ring is the only remote telemetry outage buffer: the uploader and the local download read it (amends ADR-268 and ADR-302)

## Status

Accepted, 2026-12-11. Guideline-level (ADR-080) until its host test exists: the gate is `tests/test_rec_ring_upload_cursor.py` (see Verification), written by the implementation task TASK-3217.

Amended by ADR-418 (Accepted 2026-12-26): decision 4: a 200 releases a record only with the id of the stored record, and the waits between the three refusals before a drop are about 5 and 10 minutes.

Amended by ADR-417 (Accepted 2026-12-26): decision 2: a small task of its own moves the records from staging into the ring, also while an upload runs, and a slot is freed only when its record is stored or discarded on purpose.

Robert's answer of 2026-12-04: "A" (DM 1578511948255989963, 2026-12-04T20:42:55Z, 21:42 local), to the BlueFlame question in DM 1578448022818398299. Option A of that question: the decision goes ahead; the code lands after TASK-3129, the web bundle and a bench; that bench decides the last open question (staging 1 or 4 records), and then this ADR goes to Accepted. Replaced on 2026-12-11: Robert wrote "Accepteer ADR 315" (DM 1581006620354420807, a reply to his answer 1581006500242006087, read back from the REST API and relayed by the coordinator). Acceptance therefore no longer waits for that bench; the bench still sets the staging constant within decision 2 (see Open Questions).

Release scope: Robert, interactive 2026-12-06 17:10 (relayed by the coordinator 17:10), chosen option: "2.1.0, na de stable (Recommended)". Replaced on 2026-12-11: Robert answered question 29 with "B. Voeg die twee ringen nu samen implementeer het nu voor 2.0.0 dat was al eerder de bedoeling ..." (DM answer 1581006500242006087, a reply to 1581006155772338257, relayed by the coordinator). TASK-3217 is implemented in 2.0.0, and the slot queue does not ship in 2.0.0.

**Decision Maker:** User: Robert van den Breemen, direction by DM 1578017820548145245, relayed by the coordinator 2026-12-03 13:05: "After merge in dev of the poc results we should only have a single remote telemetry buffer. Could you plan is that way." The design is otgw-poc-dev's plan (`OTGW-field-data/_comms/single_buffer_plan_task3217_2026-12-03.md`, TASK-3217). The route rule (decision 6) starts from the coordinator's choice of 2026-12-03 13:30 (option (a) of the architect's fit notes), tightened here to the seq window of the last local recording. This ADR was written by Agent: Claude (otgw-architect).

## Status History

```yaml
status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Coordinator order 2026-12-03 13:05 and 13:30 after Robert's DM 1578017820548145245; design from poc-dev's TASK-3217 plan; fit notes OTGW-field-data/_comms/single_buffer_fit_notes_2026-12-03.md."
    changed_via: adr-kit
  - date: 2026-12-11
    status: Accepted
    changed_by: Robert
    reason: "Robert: Accepteer ADR 315 (DM 1581006620354420807); release rules confirmed by Robert, question 31 A (DM 1581033935905755187)"
    changed_via: adr-kit lifecycle
```

## Context

Terms:
- PSRAM (pseudo-static random-access memory): the external random-access memory (RAM) on the ESP32-S3 module.
- **Record**: one closed telemetry record of up to `REC_MAX_BYTES` = 4144 B. It is stored as fmt 4, or as fmt 5 when LZ-coding makes it smaller.
- **Collection point**: the self-hosted PocketBase.
- **Outage buffer**: the memory that keeps records while the collection point cannot take them.
- **Hand-off**: a short store between the capture path and the telemetry task.
- Abbreviations: API (application programming interface), DM (Discord direct message), FAQ (frequently asked
  questions), JSON (JavaScript Object Notation), LAN (local area network), LZ (the Lempel-Ziv coding of fmt 5),
  OTA (over-the-air update), RAM (random-access memory), TLS (Transport Layer Security), seq (the record sequence
  number), KB and MB (kilobyte, megabyte), OTGW (OpenTherm Gateway), TASK (a Backlog.md task id), UI (user
  interface). FACT (opened in the code), PLAN (poc-dev's plan) and INFER (not measured) are evidence labels, defined below.

Below, FACT = opened at origin/dev `ac3de5414` by otgw-architect. PLAN = poc-dev's TASK-3217 plan, read in wt-poc-nopsram; the architect did not open those line numbers. INFER = not measured.

On dev today the recorder keeps every closed record in two structures (FACT, `src/OTGW-firmware/RemoteTelemetryDevice.h`):

1. **The send queue.**
   - Slot 0 is a static send buffer. On a PSRAM board, slots 1..N-1 are one PSRAM block of 4144 B each, with N at most 128 (`:261-280`).
   - N is sized to the largest free PSRAM block minus a 160 KB spare kept for TLS (`:271-280`). The code comment puts that at about 45 slots on unit .63, which has 2 MB of PSRAM.
   - A full queue evicts its oldest record, but never the one on the wire (`rtel::slotForNew`, `:355`; `remoteTelemetrySendingSeq`, `:283`).
2. **The local ring** (`RecRing.h`, ADR-268).
   - Each entry is `0xA5 | fmt | len | seq u64 | t0 | payload`. It is stored exactly as it would be sent (`remoteTelemetryStoreLocal`, `:1367-1386`).
   - Size: 1536 KB of PSRAM allocated once (`:1250`, `:1406`). On a board without PSRAM it is 8 KB of heap, allocated only while a local recording runs. The start is refused before anything is allocated unless one free block holds the recorder buffers, its 10 KB task stack and the ring, with the ADR-030 5120 B margin left (`RemoteTelemetryDevice.h:1403-1411` at origin/dev `14ef11e05`, TASK-3026). In practice the ring is not available without PSRAM: on the no-PSRAM bench unit every start was refused (TASK-3026 bench, 2026-11-22). Since TASK-3350 (2026-12-10) the start is refused on every board without PSRAM (decision 10).
   - It is written only while local recording is on. A download pins the entry it is cutting, for at most 10 s (`RecRing.h`, `PIN_MS`).

The two structures compete for PSRAM:
- TASK-3031 allocates the ring first (`:1402-1405`), and the queue takes what is left.
- On a 2 MB board that leaves about 45 queue slots instead of 128 (code comment; PLAN section 2 notes that bench b579acc reported 128, so this is not resolved).
- Resolved 2026-12-11: both counts occur, and the start order decides. The TASK-3031 order holds only inside `remoteTelemetryLocalStart`. With the upload started at boot and local recording off, `remoteTelemetryStart` sizes the queue first, up to 128 slots of 4144 B (about 530 KB), and a later local start cannot get the 1,572,864 B ring (FACT at origin/dev `d5445c021`: `RemoteTelemetryDevice.h:1296-1308`, `:1416-1419`, `:1724`; `OTGW-firmware.ino:592`, `:629`). The bench-tester reported exactly that on .63 (2 MB, beta.605+d07792f): start refused with "allocation failed", `queue_slots` 128, `psram_free` 1,381,308 B (relayed by the coordinator; the architect has not read that log). So with two structures the upload and a local recording cannot both run on a 2 MB board.
- They hold the same records in two formats: the upload re-encodes each slot (PLAN section 0: `remoteTelemetryUpload`, two `lzEncode` passes).

Rules that bind any change here:
- ADR-268 (Accepted): one local recorder (this ring); `/api/v2/diag/recording*` paths, status keys and the "OTGWMIX1" download file stay; no-PSRAM 8 KB heap ring (gone since TASK-3350, decision 10).
- ADR-302 (Accepted): decision 1, no record sent before the consent version is current; decision 7, a capture point never waits more than 10 ms, and "a board without PSRAM gets ... no ring".
- ADR-263 (Accepted): PSRAM buffers allocated once.
- ADR-299 (Accepted): a blocked gateway pauses and stays opted in.
- The firmware's outcome rules (`RemoteTelemetryPolicy.h` classify):
  - 200 releases the record.
  - 400 releases it as if stored, so a 400 refusal loses it. Changed on dev since: TASK-3199 tells a duplicate 400 apart, and TASK-3363 keeps a plain 400 until the third refusal of the same seq (decision 4).
  - 503 and other failures keep it and back off.
  - 403 "otgw-blocked" pauses.
  - PLAN section 0 mapped 409 to released. The code of TASK-3217 (afb929b0a, `RemoteTelemetryPolicy.h:61-68`, `RemoteTelemetryDevice.h:1028`, `:1192-1202`) shows that a 409 on the upload path comes from the login (the uid is enrolled with another secret), so the record was never sent. A 409 therefore keeps the record (decision 4).

The M6 consent rule (FACT, `remoteTelemetryDropCaptured`, `:1696-1705`): at the upload's on and off, every busy send slot is freed and the open record restarts. Nothing captured before a Yes is uploaded after it.

## Decision

**The recorder keeps one outage buffer: the existing `RecRing` in PSRAM. The uploader and the local download both read it, and the PSRAM send queue is removed.**

1. **One outage buffer.**
   - Every closed record goes into the ring. The ring alone holds records while the collection point is unreachable, paused or blocked.
   - Removed: the slot queue (slots 1..N-1, its PSRAM block and slot table), `slotForNew`, `slotOldest`, `slotFree`, `remoteTelemetrySendingSeq` and the queue sizing.
2. **A hand-off staging area, not a second buffer.**
   - `remoteTelemetryCloseLocked` closes a record into a staging area of at most 4 records of 4144 B. The telemetry task moves the records into the ring within its 500 ms loop.
   - Staging is its own memory, separate from the upload copy in decision 3. Today slot 0 *is* `sendBuf` (`remoteTelemetryInitCore`, `remoteTelemetrySlots[0].buf = remoteTelemetrySendBuf`). A copy held across an outage would then block or overwrite staging. INFER: 4 to 16 KB of PSRAM for staging, plus the existing 4144 B `sendBuf`.
   - The capture path never takes the ring lock. That keeps the 10 ms capture wait of ADR-302 decision 7: LZ-coding up to 4 KB under the ring lock inside a capture call is the risk (PLAN section 1, not measured).
   - Staging never holds a record across a failed upload. When it is full, the new record is lost and counted under a `lost_*` reason, as a full one-slot queue is today.
   - Its size follows a bench measurement of encode plus ring write for a 4 KB record. If the worst case is at most about 2 ms, staging shrinks to 1 record. That needs no new ADR.
   - Text and docs call the ring "the one outage buffer", never "the only buffer".
3. **The upload reads the ring through its own cursor and sends a copy.**
   - `upSeq` is the next seq to send.
   - Each round, under the ring lock, the task finds the first entry with seq >= `upSeq` and copies its payload, fmt, seq and t0 into `sendBuf` (4144 B, exists today). It releases the lock and then sends the copy.
   - The payload is already fmt 4/5, so the upload no longer re-encodes it.
   - The ring may overwrite the source while the copy is on the wire. What is on the wire never changes. No ring pin is used: a pin makes `RecRing::begin` refuse the new record while a long TLS send runs (PLAN section 1).
   - The copy stays in `sendBuf` until an outcome releases it, and a retry sends the same copy. *This sharpens PLAN section 1, which re-finds the entry each round:* a held copy survives an eviction of its source during a long outage.
4. **This ADR does not change the release rules: they are the upload outcome rules on dev (TASK-3363, TASK-3199).** Robert confirmed these rules on 2026-12-11 with "A", his answer to question 31 (DM 1581033935905755187, relayed by the coordinator): the ADR describes the code as it is, which confirms TASK-3363 option B (Open Questions).
   - 200 (OUT_OK) and a duplicate 400 (OUT_DUPLICATE: the reply names the unique index on seq, so the collection point already holds the record) set `upSeq = seq + 1` and free the copy.
   - A plain 400 (OUT_REFUSED) keeps the copy and the cursor and backs off. The third refusal of the same seq releases the copy and counts the record lost, in health `refused_lost` and in the SEC_LOST section of the next record (`remoteTelemetryOutcomeKeeps`, TASK-3363).
   - 409 keeps the copy and the cursor and backs off ("uid enrolled with another secret"). On this path a 409 comes from the login, so nothing was stored. *Amended 2026-12-03 after poc-dev's code check: the first draft released on 409.*
   - 401/403 retry the login once. 403 "otgw-blocked" pauses and keeps the cursor and the copy. 503 and any other failure keep them and back off.
5. **Losses stay visible.**
   - An entry evicted from the ring with seq >= `upSeq` (unsent) counts as a loss, unless it is the held copy. The count enters the next record's SEC_LOST, as `remoteTelemetryEvictedRecords` does today (`:356-358`).
   - Entries with seq < `upSeq` (already sent) fall off silently.
   - A record refused because a download pin blocks a full ring is counted, as today.
6. **The local download route serves only the entries of the last local recording of this boot.**
   - This covers `/api/v2/diag/recording*`.
   - At local start the firmware stores `localFromSeq` (the next seq). At local stop it stores `localToSeq` (the last seq); while recording runs, the window is open-ended. The route and its status serve only ring entries with a seq inside that window. With no local recording this boot, the route answers as with no recording.
   - Why a window and not a since-boot flag: today `remoteTelemetryLocalStart` re-initialises the ring (`:1423`) and the ring is written only while local recording runs, so a download only ever holds the last local window. Decision 8 stops that re-init. A since-boot flag would then expose upload-only records from before and after the local window. Example: the upload runs all day, the user records 10:00 to 10:05 and downloads at 18:00.
   - The route is open on the LAN (ADR-213 decision 6, carried by ADR-268). This rule keeps today's visibility exactly: records that only the upload captured are never readable on the LAN.
   - This tightens the coordinator's option (a) ("on, or on since boot"); it does not reverse it.
   - Paths, status keys, the "OTGWMIX1" file, the download pin and `RingCursor` are unchanged (ADR-268).
7. **Consent, off and pause.**
   - **A Yes** sets `upSeq` to `remoteTelemetrySeqNext` (the newest seq + 1). It discards the open record and any held upload copy, as `remoteTelemetryDropCaptured` does today, so nothing captured before the Yes is sent (ADR-302 decision 1, M6). The ring is not cleared: a local recording the user started stays.
   - **The user's Off** stops the upload reader and discards the held upload copy. Without that, a copy left from Yes, then Off would be sent after a later Yes. The ring is cleared when no local recording ran this boot, which matches M6's "forget what was captured". Otherwise the ring stays, and only the local window (decision 6) is downloadable.
   - **A pause** keeps the ring, the cursor and the copy, and capture goes on. A pause is probe, back-off, blocked or a uid clash.
   - **A remote stop** (ADR-317 Part B) is not the user's Off. It keeps the ring, the cursor and the held copy, and the upload reader stays on, so decision 8 does not re-initialise the ring when a local recording starts during the stop. Capture for the upload stops; at the resume the cursor sends the kept pre-stop records and then skips the seq range captured during the stop.
8. **Starting a local recording does not re-initialise a ring that holds unsent records.**
   - Today `remoteTelemetryLocalStart` calls `init()` (`:1423`).
   - From now on the ring is initialised only at its first allocation, or when the upload reader is off.
9. **Size and allocation.**
   - The PSRAM ring is min(1536 KB, the largest free PSRAM block at allocation minus the 160 KB TLS spare minus 64 KB for the feature's other PSRAM users), with a floor of 256 KB (`REMOTE_TELEMETRY_PSRAM_SPARE`, `REMOTE_TELEMETRY_RING_OTHERS`, `REMOTE_TELEMETRY_RING_MIN`, `RemoteTelemetryDevice.h:274-276` and `remoteTelemetryRingEnsure`, `:1336-1356` at afb929b0a). poc-dev puts the 64 KB at about 22 KB recorder block, 16 KB staging and 10 KB task stack; that split is poc-dev's figure, and the architect has read the constant only.
   - The staging area is 4 slots in its own PSRAM block. A board without PSRAM gets no staging area: nothing starts there (decision 10).
   - Below the floor, the upload and the PSRAM ring are refused, with a reason in the health JSON.
   - It is allocated once (ADR-263), before TLS needs PSRAM (the TASK-3031 order). An 8 MB board gets the same 1536 KB cap.
10. **Without PSRAM there is no ring.** The upload and a local recording are both refused before anything is allocated (`remoteTelemetryStart`, `remoteTelemetryLocalStart`, `DIAG_REFUSED_NO_PSRAM`). Source, TASK-3350: Robert, DM 1580451409982136403 (answer A to DM 1580375207972044932: remote telemetry and the local recorder stay unavailable on a board without PSRAM), and Robert, interactive 2026-12-10 07:17, "Hard dicht in firmware" (the start refuses even when the heap would fit), both relayed by the coordinator and quoted in the TASK-3350 notes. This amends ADR-268 decision 4, which says the no-PSRAM heap ring "keeps working".
    - No upload runs there (ADR-218, ADR-299, ADR-302).
    - **History, before TASK-3350 (correction of ADR-268 decision 4, TASK-3026):** the start was refused unless one free block held recorder buffers + 10 KB task stack + 8 KB ring and 5120 B stayed free (`RemoteTelemetryDevice.h:1403-1411` at origin/dev `14ef11e05`). The bench on the no-PSRAM unit (dc2cd78, 2026-11-22) refused all 3 starts ('free heap would drop below 5120 B', maxblock 28660), so local recording without PSRAM was in practice not available, although ADR-268 decision 4 says it 'keeps working'.
    - Robert confirmed that this local ring stays: DM 1578016241732423691, answer A, as quoted in PLAN section 1 point 5. The architect has not read that DM. Replaced on 2026-12-11: Robert's TASK-3350 decision above (DM 1580451409982136403) closes the local recorder on a board without PSRAM.
    - **ADR-302 decision 7 and its Must Not, "no ring" and "allocate the ring", hold as written.** A board without PSRAM gets no ring, no upload buffer, no TLS handshake and no upload. *Amended 2026-12-11: the first draft read "ring" there as the upload buffer only, to keep the heap ring of ADR-268; TASK-3350 removed that ring.*
11. **One seq.**
    - The seq comes from `remoteTelemetrySeqNext` at close. The ring entry and the upload carry the same seq.
    - The collection point's unique index (device, stream, seq) keeps refusing a resend. That refusal is a 400 whose reply names the unique index on seq (OUT_DUPLICATE, TASK-3199), released as stored. *Amended 2026-12-03: the first draft called it a 409; the dashboard gate also keeps it at 400 (OTGW-dashboard ADR-001, safety notes). Amended 2026-12-11: this text called it OUT_REFUSED; since TASK-3199 the firmware tells the duplicate apart from a plain 400 (decision 4).*
12. **The health keys that describe the queue are renamed, not reused.**
    - In `/api/v2/health` `remote_telemetry`, `queue_slots` and `queue_slots_planned` (`restAPI.ino:3736-3737`) are replaced by ring keys: `ring_bytes` (capacity), `ring_entries` and `ring_unsent` (`restAPI.ino:3736-3738` at afb929b0a). The diagnostic recording status keeps its own `ring_bytes` field in another object (`restAPI.ino:3847`, ADR-268); the two keys sit in different JSON objects.
    - `evicted` keeps its name and meaning: unsent records given up to make room. `dropped` keeps its name and means records lost at the hand-off.
    - Why rename: no web UI file reads these keys, but tests and the bench-tester do. Checked 2026-12-03: git grep on origin/dev `ac3de5414` `src/OTGW-firmware/data`, and grep of `src/OTGW-firmware/data` in wt-poc-nopsram, which carries the TASK-3214 card work. PLAN section 5 says the card reads them; neither grep found that. A changed meaning under an old name would pass silently; a missing key fails loudly. `tests/test_remote_telemetry_no_addresses.py:93` moves with the rename.
13. **Out of scope.** The drain rate and the 15-minute backend poll belong to TASK-3213 and ADR-317. The drain rate is `REMOTE_TELEMETRY_UPLOAD_GAP_MS`: 2000 ms (30 a minute) on origin/dev; TASK-3213 P2 (commit 5d34836cf on lane-poc-nopsram, not on dev on 2026-12-03) makes it 3000 ms (20 a minute).

The field list, the never-collected list and the consent text are unchanged: nothing new is collected or sent. `consent_ver` therefore does not change (ADR-302 decision 2).

Checked 2026-12-03 on origin/dev `ac3de5414`:
- The approved consent text (`src/OTGW-firmware/data/v2.js:128-137`, `rtel.dlg_*`) speaks about the server only: what is sent, the 30-day deletion, and "sending stops at once". It says nothing about holding records on the gateway.
- `docs/telemetry/field-list.md` has no queue or on-device holding wording.
- Decision 6 keeps on-device LAN visibility as it is today.

## Decision Contract

### Must

- Keep exactly one outage buffer on a PSRAM board: the `RecRing`. A staging area may hold at most 4 records and never across a failed upload.
- On a PSRAM board, run the upload and a local recording at the same time on that one ring, in either start order, also on a 2 MB board. A local start reuses the allocated ring and never allocates a second one.
- Keep the ring lock off the capture path, so a capture point waits at most 10 ms (ADR-302 decision 7).
- Send a copy of the ring entry and keep it until an outcome releases it. Advance `upSeq` only when the release rules of decision 4 release the copy; a 409 keeps it.
- Count every unsent record that is evicted or refused, and report it in the next record's SEC_LOST.
- Set `upSeq` to the next seq at a consent Yes. Discard the open record and the held upload copy at a Yes and at the user's Off.
- Keep the staging area and the upload copy in separate memory.
- Serve `/api/v2/diag/recording*` only for ring entries inside the seq window of the last local recording of this boot.
- Keep the routes, status keys and the "OTGWMIX1" file of ADR-268.
- Use one seq source for the ring and the upload.
- Allocate the PSRAM ring once, before TLS, as min(1536 KB, largest block minus 160 KB minus 64 KB), floor 256 KB.

### Must Not

- Keep a second structure that holds records across an upload failure, beyond the one upload copy in `sendBuf` (decision 3). That includes a PSRAM send queue.
- Pin a ring entry for the upload.
- Re-initialise a ring that holds unsent records when a local recording starts.
- Clear the ring at a consent change while a local recording ran this boot.
- Allocate a ring or an upload buffer, or run TLS, an upload or a local recording, on a board without PSRAM (decision 10).
- Reuse `queue_slots` or `queue_slots_planned` with a new meaning.

### Exceptions

- None.

### Verification

Gate: `tests/test_rec_ring_upload_cursor.py`. It compiles `RecRing.h` as it is, in the style of `tests/test_rec_ring.py`. Each case fails on the code from before this ADR, or on the named mutant.
1. A copied-out entry equals its source after the ring wraps over it. Mutant: send in place.
2. The upload cursor and a download `RingCursor` move independently. A download pin does not block the copy-out.
3. An entry that wraps around the ring end, at payload sizes 1 and 4144 and at the exact-fit edge, is copied out intact.
4. Unsent evictions are counted and sent ones are not. Mutant: the floor is ignored.
5. A record begun but not committed is invisible to both readers.
6. With a pinned oldest entry and a full ring, `begin()` refuses and the loss is counted. After 10 s it succeeds.
7. After a consent Yes, `find(upSeq)` returns no older entry, and the ring content is untouched.
8. A released copy moves the cursor past it, a kept copy does not, and a retry sends the same held copy. Which outcome releases is tested in `tests/test_remote_telemetry_upload_outcome.py` (TASK-3363): 200 and a duplicate 400 release; a plain 400 releases only at the third refusal of the same seq, and is counted; 409, 401/403, 503 and no answer keep the copy.
9. Source check: `slotForNew`, `slotOldest` and `remoteTelemetrySlots` are gone from `RemoteTelemetry*.h`. The recording route filters on the local seq window. `queue_slots` is gone from `restAPI.ino`. The capture path takes no ring lock. This case lives in `tests/test_remote_telemetry_queue.py` (rewritten); cases 1-8, 10 and 11 live in `tests/test_rec_ring_upload_cursor.py`, each with a mutant (poc-dev, afb929b0a).
10. Local window: the upload writes entries 1..100, a local recording covers 40..45, and the upload writes on to 100. The download returns exactly 40..45. Mutant: a since-boot flag returns 1..100.
11. Held copy and consent: Yes, then a failed send (copy held), then Off, then Yes. The first send after the second Yes has seq >= that Yes. Mutant: the copy is kept at Off.
12. Both start orders on one ring on a 2 MB board, with a largest free PSRAM block of 1.38 MB as on .63. The cases: the upload first and then a local recording; a local recording first and then the upload; the first order again with 3.5 MB free as a control; and a local stop that leaves the upload and its unsent records. Each local start reuses the ring (no second PSRAM block), and the unsent records stay. Mutants: the decision 8 guard removed; the fixed 1536 KB ring from before TASK-3217. This case lives in `tests/test_rtel_two_mb_upload_and_local.py` (TASK-3217); it drives the real `remoteTelemetryRingEnsure`, `remoteTelemetryInitCore`, `remoteTelemetryUpStartFresh` and `remoteTelemetryLocalStart`.

`tests/test_remote_telemetry_queue.py` asserted the queue code (`:40`, `:89`); TASK-3217 rewrites it as the case 9 source check. `tests/test_remote_telemetry_queue_evict.py` is retired.

Lock order, read by the architect on 2026-12-11 at lane/poc-ring `189afb596`, before TASK-3217 landed: the ring lock, then the recorder lock (`remoteTelemetryUpStartFresh` and `remoteTelemetryLocalStart`, through `remoteTelemetrySeqPeek`). No function takes the ring lock while it holds the recorder lock: `remoteTelemetryDrainStage` releases the recorder lock before `remoteTelemetryRingStore` takes the ring lock. The capture path (`remoteTelemetryCloseLocked` into staging) never takes the ring lock.

Bench, by otgw-bench-tester (PLAN section 6):
- a 30-minute outage on .63 with the upload on and local recording off: no loss under the cap, and a contiguous seq at the collection point after the drain;
- an outage longer than the ring;
- a local download during a drain;
- on .63 (2 MB PSRAM), the upload on at boot, then a local recording started: not refused, both run, and the download works during the drain (the beta.605 refusal in Context);
- the route with local recording off;
- consent No to Yes with a local recording running;
- the close duration (decides the staging size);
- heap and PSRAM before and after;
- flash size before and after.

## Alternatives Considered

### Alternative A: keep two structures (the queue and the ring)

Today's code. Rejected:
- Robert asked for a single buffer.
- The two compete for PSRAM, which gives about 45 slots on a 2 MB board.
- They store the same records twice, and the upload re-encodes them.

### Alternative B: the ring as the only buffer, written straight from the capture path (no staging)

This would be one buffer in the literal sense. Rejected for now: the LZ-coding and the ring write would run under the ring lock inside a capture call, which risks the 10 ms rule of ADR-302 decision 7 (not measured). If the bench shows the worst case at about 2 ms or less, staging shrinks to one record. That is the closest this design gets to alternative B without the risk.

### Alternative C: pin the entry on the wire instead of copying it

Rejected. `RecRing::begin` refuses a new record while the oldest entry is pinned. A TLS connect plus send of 10 s or more would then lose new records during every slow upload, and the copy-out gives the same guarantee. The copy costs a 4144 B buffer, which already exists as `sendBuf`.

### Alternative D: the queue only (drop the local ring)

Rejected. It breaks ADR-268: the local ring is the one local diagnostic recorder.

### Alternative E: always serve the ring on the open LAN route

This would be the simplest code. Rejected: with only the upload on, up to 1.5 MB of already-sent records would become readable on the LAN without the user starting anything. That changes what ADR-213 decision 6 allowed. Choosing it is Robert's call; the coordinator and poc-dev chose decision 6 instead.

## Consequences

**Positive:**
- **PSRAM freed.** The queue block and its 4 KB slot table go: INFER, about 180 KB on a 2 MB board (45 slots) and up to 526 KB where the queue reached 127 slots. TLS and other PSRAM users get that room. The 45-or-128 question disappears with the queue.
- **A bigger outage buffer.** The ring has 1536 KB against about 45 x 4144 B.
  - FACT (bench .63, beta.525+3a714d4, 2026-12-03, `OTGW-field-data/bench-63/2026-12-03_bench3217_beta525/`): ring_bytes 1,572,864; the payload of 156 uploaded records (telnet log, one line per seq) was mean 704 B, min 51 B, max 1476 B, LZ-coded (fmt 5) 155 times. With the 20 B entry header that is about 724 B an entry.
  - INFER from that mean: the ring holds about 2,170 entries. At the bench rate of about 5 entries a minute (ring_unsent 0 to 58 in 11.8 min during a pause) that is about 7 h of outage before the first eviction. The worst case, 4164 B an entry, is 377 entries, about 75 min at that rate. The rate is from one pause of 11.8 min.
  - During a 10.6 min pause no record was lost: evicted 0, dropped 0, and the collection point holds the boot session's 106 records with 106 distinct seq, no gap and no duplicate (FACT, same bench).
- **One format.** The upload sends what the ring holds, with no re-encode. One structure and one seq.

**Negative:**
- **Privacy.** On a PSRAM board with the upload on, the ring keeps already-sent records in RAM until they are overwritten, the user turns the upload off, or the unit reboots. Today the queue drops a record once it is stored.
  - Mitigation: decision 6 keeps these records off the LAN route; only the local window is downloadable. Decision 7 clears them at the user's Off when no local recording ran this boot.
- **Docs go stale.** otgw-docs' guide and FAQ give the queue size (128 slots, about 45 on a 2 MB unit; architect review D2, `OTGW-field-data/_comms/remote_telemetry_docs_review_804dfd414_2026-12-03.md`). They change with TASK-3217, together with the release notes.
  - Nothing more leaves the gateway, so the consent text is unchanged.
- **A stalled download can block the ring.** A download that stalls while the ring is full blocks new records for up to 10 s (`PIN_MS`). That is existing behaviour, but it now also costs upload data. Mitigation: the loss is counted, and verification case 6 documents it.
- **A visible API change.** Health keys change (decision 12), so bench scripts and `tests/test_remote_telemetry_no_addresses.py` move with the code.
- **Flash:** FACT, `.ino.bin` 2,280,336 B at 3a714d4 against 2,279,776 B for the beta.522 release: +560 B, 94.0 % of the 2,424,832 B app slot (TASK-3217 notes; the +560 B includes the review fixes, not isolated per commit).
- **PSRAM after the change:** FACT (same bench) `psram_free` 256,392 to 302,560 B, moving by about 47 KB with other allocations; `conn_psram` flat at 263.8 to 265.4 KB over 25 min. The value before the consent Yes was not taken.
- **Unchanged loss:** an OTA reboot loses unsent records, as today. The ring is RAM and seq continues by wall clock (PLAN section 5).

## Open Questions

- [x] Staging size, 1 or 4 records (decision 2). This is the one open item, and the bench decides it: the worst-case close duration (encode plus ring write of a 4 KB record) on the build that lands TASK-3217 after TASK-3129 and the web bundle. At about 2 ms or less, staging is 1 record; above that it stays 4. Robert's answer A (DM 1578511948255989963) puts this bench before acceptance. Owner: otgw-bench-tester (measurement), otgw-poc-dev (the constant). — **Answered 2026-12-11 by Robert van den Breemen (DM 1581006620354420807, "Accepteer ADR 315", relayed by the coordinator), recorded by Agent: Claude (otgw-architect):** Accepted before the staging bench. Reading by otgw-architect: the staging size is no longer an acceptance condition. Decision 2 fixes the upper bound at 4 records and allows 1 without a new ADR, so the bench (worst-case close duration on the 2.0.0 build of TASK-3217) only sets the constant inside that bound. Until it reports, staging stays at 4 records, as built (`REMOTE_TELEMETRY_STAGE = 4`, `RemoteTelemetryDevice.h:266` on lane-poc-nopsram `ae239de0c`).
- [x] Decision 3's held copy differs from PLAN section 1, which re-finds the entry each round. poc-dev confirms, or the ADR moves back to re-finding with an eviction counted. Owner: otgw-poc-dev. — **Answered 2026-12-03 by Agent: Claude (otgw-architect):** Confirmed as built: a held copy. RecRing::upLoad returns the held copy when up.held is set and re-finds only after a release (3a714d4); host cases 1 and 11 with mutants; bench C4 (beta.525, .63): the held copy is discarded at Off and the first record after the next Yes has a higher seq, no duplicate. No eviction counting by re-find is needed
- [x] PLAN section 1 puts staging in "slot 0 plus up to 3 more", and slot 0 is `sendBuf` today. Decision 2 separates them. poc-dev confirms the memory split. Owner: otgw-poc-dev. — **Answered 2026-12-03 by Agent: Claude (otgw-architect):** Confirmed as built: staging has its own PSRAM block, platformPsramAllocOnce(REMOTE_TELEMETRY_STAGE * rtel::REC_MAX_BYTES), separate from remoteTelemetrySendBuf (tests/test_remote_telemetry_queue.py:68 at 3a714d4 asserts it)
- [x] Decision 6's seq window tightens the coordinator's option (a). The coordinator confirms that no question to Robert is needed. Owner: coordinator. — **Answered 2026-12-03 by Coordinator (2026-12-03 18:58), judged by Agent: Claude (otgw-architect):** No question to Robert. The coordinator confirmed this on the condition that the window adds no field or data category (ADR-302 decision 2). It adds none: the window only narrows which ring entries the existing LAN route serves; the routes, the status keys, the OTGWMIX1 file and every record field are unchanged (decision 6), and nothing new leaves the gateway, so consent_ver stays
- [x] The names of the new health keys (decision 12): poc-dev proposes them in TASK-3217, and the bench-tester's scripts follow. — **Answered 2026-12-03 by Agent: Claude (otgw-architect):** As built and used by the bench-tester: ring_bytes (capacity), ring_entries, ring_unsent, plus ring_refused (0 none, 1 below the 256 KB floor, 2 allocation failed; decision 9); queue_slots and queue_slots_planned are gone (restAPI.ino:3736-3738 at 3a714d4; .63 and .76 health on beta.525). Note: ring_refused is 0 on a board without PSRAM, where enabled and psram say why there is no ring
- [x] Measure the average ring entry size and the free PSRAM after the change on .63 before acceptance (Evidence gate). Until then, every figure under Consequences is INFER. — **Answered 2026-12-03 by Agent: Claude (otgw-architect):** Measured on .63, beta.525+3a714d4, 2026-12-03: mean payload 704 B (n=156 uploads, 51 to 1476 B, fmt 5 155 times), so about 724 B an entry with the header; psram_free 256,392 to 302,560 B after the change. The figures and their FACT/INFER labels are under Consequences
- [x] Release rule for a plain 400 (decision 4, the Must line on `upSeq`, Verification 8). The text follows the code on dev: the copy is kept until the third refusal of the same seq, then released and counted lost (TASK-3363). The coordinator chose that rule under the bug-fix mandate (TASK-3363 notes, its option B); no Robert DM confirms it. On 2026-12-11 the coordinator put it to Robert as question 31: A, as the code does; B, a plain 400 releases the copy at once; C, decide it apart from this ADR. The coordinator recommends A. If Robert picks B or C, decision 4, the Must line and Verification 8 change. Owner: Robert van den Breemen (answer), otgw-architect (wording). — **Answered 2026-12-11 by Robert van den Breemen (DM 1581033935905755187, "A", his answer to question 31, a reply to the coordinator's question 1581025751464157325, read back from the REST API and relayed by the coordinator), recorded by Agent: Claude (otgw-architect):** Option A: the ADR describes the code as it is. That confirms TASK-3363 option B: a plain 400 keeps the copy until the third refusal of the same seq, which releases it and counts it lost; a duplicate 400 (OUT_DUPLICATE) releases the copy at once. Decision 4, the Must line and Verification 8 stand as written

## Related Decisions

- **ADR-268 (Retire diagRec, the recorder's local ring becomes the one local diagnostic recorder)**: amended. The same ring is now also the upload's outage buffer, and a board without PSRAM has no ring (decision 10, TASK-3350), which replaces ADR-268 decision 4's no-PSRAM heap ring. Its routes, status keys, file format and redaction are unchanged. The route serves the ring only under decision 6.
- **ADR-302 (Remote telemetry in the normal build)**: amended in scope: the ring it names (`REMOTE_TELEMETRY_RING_PSRAM`) is now also the upload's outage buffer, sized by decision 9. Its decision 7 and Must Not, "no ring" without PSRAM, hold as written since TASK-3350 (decision 10). Consent, the field list and retention are unchanged.
  A wording note on ADR-302 decision 8 (no decision change): "rounded to 0.1 degree, so it is off by at most about 11 km" (ADR-302:120) describes the 11 km grid; the position error of rounding is at most half a cell, about 5.5 km in latitude and less in longitude (otgw-docs sweep, 2026-12-03).
- **ADR-263 (PSRAM buffers allocated once at init)**: complied with; not amended. The ring is still allocated once. The queue that ADR-263 lists among those buffers (`:59`) is gone.
- **ADR-213 (Superseded by ADR-268)**: no change. Decision 6 keeps its LAN-visibility limits.
- **ADR-299 (Opt-in and asked)** and **ADR-218 (outbound TLS on PSRAM boards)**: unchanged. A blocked gateway pauses and keeps its cursor; no TLS without PSRAM.
- **ADR-030 (heap thresholds)**: no longer applies to this ring: without PSRAM nothing is allocated (decision 10).
- **ADR-080**: guideline-level until the gate test exists.
- **ADR-317 (paused or blocked gateway backs off to at most 15 minutes; remote stop and resume)**: complements. It decides the poll and the remote stop; its resume reads this ring through the upload cursor of decision 3.

## References

- Robert, DM 1578511948255989963 ("A", 2026-12-04 21:42 local) to question DM 1578448022818398299: go ahead, staging decided by the bench, then Accepted.
- Robert, DM 1581033935905755187 ("A", 2026-12-11) to question 31 (DM 1581025751464157325), relayed by the coordinator: the release rules of decision 4 (TASK-3363 option B).
- Robert, DM 1578017820548145245 (relayed by the coordinator, 2026-12-03 13:05). Robert, DM 1578016241732423691 (A), as quoted in the plan.
- Plan: `OTGW-field-data/_comms/single_buffer_plan_task3217_2026-12-03.md` (otgw-poc-dev, TASK-3217). Fit notes: `OTGW-field-data/_comms/single_buffer_fit_notes_2026-12-03.md`.
- Code at origin/dev `ac3de5414`:
  - `src/OTGW-firmware/RemoteTelemetryDevice.h:261-283`, `:352-370`, `:1250-1252`, `:1367-1386`, `:1395-1437`, `:1696-1705`;
  - `src/OTGW-firmware/RecRing.h:1-60`;
  - `src/OTGW-firmware/restAPI.ino:3732-3737`.
- Tests: `tests/test_rec_ring.py`, `tests/test_remote_telemetry_queue.py:40,89`, `tests/test_remote_telemetry_no_addresses.py:93`.
- Lane commits: `afb929b0a` and `3a714d4` are lane-poc-nopsram commits from before that lane was rebased; on 2026-12-11 no branch holds them. The 2.0.0 implementation of TASK-3217 was checked against this text on 2026-12-11 at lane/poc-ring `189afb596` (local, on origin/dev `54987ca65`), by function name; line numbers follow when TASK-3217 lands on dev.
- Bench: `OTGW-field-data/bench-63/2026-12-03_bench3217_beta525/results.md` and `logs/telnet.raw`; acceptance pack `OTGW-field-data/_comms/adr315_acceptance_pack_2026-12-03.md`.
- ESP32-S3 external RAM (PSRAM) guide, ESP-IDF: https://docs.espressif.com/projects/esp-idf/en/latest/esp32s3/api-guides/external-ram.html
- Tasks: TASK-3217 (implementation), TASK-3213 (drain rate, poll), TASK-3214 (no-PSRAM), TASK-3350 (no ring without PSRAM, decision 10), TASK-3363 and TASK-3199 (release rules, decision 4), TASK-3031 (allocation order), TASK-1955 (size report).
