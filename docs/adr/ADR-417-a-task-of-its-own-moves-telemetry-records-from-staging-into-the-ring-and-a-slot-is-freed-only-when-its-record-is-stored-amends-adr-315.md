---
id: "ADR-417"
title: "A task of its own moves telemetry records from staging into the ring, and a slot is freed only when its record is stored (amends ADR-315)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-263"
  - "ADR-302"
  - "ADR-315"
  - "ADR-353"
  - "ADR-418"
topics:
  - "remote-telemetry"
  - "recorder"
  - "psram"
  - "freertos"
aliases:
  - "staging area of the telemetry recorder"
  - "store task for telemetry records"
  - "records lost during a slow upload"
components:
  - "Close hand-off staging area"
  - "Remote telemetry outage buffer (the PSRAM RecRing)"
symbols:
  - "remoteTelemetryDrainStage"
  - "remoteTelemetryRingStore"
  - "remoteTelemetryStage"
  - "remoteTelemetryDropCaptured"
  - "platformTaskCreatePinnedPsramStack"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-417 A task of its own moves telemetry records from staging into the ring, and a slot is freed only when its record is stored (amends ADR-315)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "The coordinator read the text on 2026-12-26 and agreed. Accepted on Robert's advance approval, typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' (all ADRs you still want to put to me, I agree with in advance). The coordinator read the text on 2026-12-26; Robert did not read it"
    changed_via: adr-kit lifecycle
```

## Context

Terms: PSRAM, the extra memory chip on some boards; the ring, the one buffer in PSRAM that holds telemetry records until they are sent (ADR-315); staging, four slots of 4144 bytes in which a finished record waits until it is in the ring; seq, the rising number of a record.

ADR-315 decision 2 lets the telemetry task move the records from staging into the ring. That same task also sends them. It empties staging only between two bursts of uploads (`RemoteTelemetryDevice.h:2245`). Two things go wrong:

1. **A slow upload costs new records.** While an upload hangs, nothing empties staging. A connection can wait 10 seconds or more on a time-out. At the busiest known household, about 19 records a minute, four slots are full after about 12 seconds (calculated). The next record is then lost (`:362-365`), also when the ring itself is empty.
2. **A slot is freed although its record was not stored.** `remoteTelemetryDrainStage()` frees the slot after every attempt (`:1583`). The attempt can fail: the lock of the ring is not free within 200 ms, or a download holds the oldest entry of a full ring. The record is then lost while it could have waited.

Measured on the collection point on 2026-12-26, over 17 households: 163 of 263 gaps in the numbering (62 %) fall together with a pause of 30 seconds or more in the storing; of random moments 2 %. Firmware from before this staging has 1.8 gaps per 100,000 records, firmware with it 27.6. Those are other households and other hours, so it is no clean comparison. On the bench the loss was seen on 2026-12-26, on an Original OTGW with an ESP32-S3 module and PSRAM, with 2.0.0-beta.923 and a made-up load of 19 records a minute. In a failure of about 3 minutes 5 records were lost (`dropped` went from 0 to 5) while the ring evicted nothing. That fits point 1. The moment each slot was full was not recorded, point 2 was found by reading only, and **it is not proven that this explains all gaps in the field**.

Robert asked for this on 2026-12-26, typed in the coordinator session (11:16): "Het gaat mij er meer om dat als de verbinding op een of andere manier wegvalt of traag is, of mislukt, dat je dan herdraait. Dus opnieuw probeert. Zodat het robuust wordt en dat je zo minimaal mogelijk dataverlies hebt." (What matters to me is that if the connection drops, is slow or fails, you try again, so that it becomes robust and you lose as little data as possible.) In the same message Robert accepts that a power cut or a restart loses something. At 11:42 Robert answered "3. JA." (yes) to the plan to repair the staging before release candidate 3.

Line numbers are at origin/dev, in `src/OTGW-firmware/`.

## Decision

A small task of its own moves finished telemetry records from staging into the ring, also while an upload runs, and a slot becomes free only when its record is in the ring or is discarded on purpose.

**Decision Maker:** Robert van den Breemen for the aim and the release, 2026-12-26 11:16 and 11:42. The technique is a proposal of Agent: Claude (otgw-heap), worked out by Agent: Claude (otgw-architect).

1. **A slot is freed only when its record is stored or discarded on purpose.** On purpose means: the user switched the upload off, there is no consent, or neither the upload nor a local recording uses the ring. A busy lock or a refused write is not a reason: the record stays in its slot and is tried again.
2. **A failure stops the round.** The task does not go on with the next slot. Records reach the ring in the order of their seq. A record that enters after a higher number would never be sent, because the upload reads forward only.
3. **A task of its own.** The store task does only this: take the oldest staged record, code it, write it into the ring. It opens no connection, writes no flash and waits for nothing but the two locks. Its stack is in PSRAM. It is made once, together with the telemetry task, and runs at the same priority on the same core.
4. **One task empties staging, never two.** If the store task cannot be made with its stack in PSRAM, it is not made at all, and the telemetry task empties staging between uploads as today, with rules 1 and 2. There is no fallback to a stack in internal memory: that memory is scarce, and `platformTaskCreatePinnedPsramStack()` falls back without a word (`platform_esp32.h:1551-1553`). The Platform library gets a form that gives an error instead.
5. **A slot in use is not taken away.** The store task reads a slot without holding the recorder lock. Off and Start now free all slots at any moment (`:1991`), and a new record could then be written into a slot that is still being read. So Off and Start only mark a slot that is in use as discarded, and the store task frees it. Every change of the state of a slot happens under the recorder lock.
6. **A loss is counted once, when it happens.** A failed attempt that will be repeated is not a loss. A record is counted lost only when it is given up: no free slot at its close, or evicted from the ring unsent.
7. **Without PSRAM nothing changes.** There is no upload, no ring and no store task on such a board.

## Decision Contract

### Must

- Keep at most four slots, and keep the ring the one outage buffer (ADR-315).
- Keep the ring lock off the capture path, so that a capture point waits at most 10 ms (ADR-302 decision 7).
- Never hold the recorder lock while waiting for the ring lock.
- Use the coding buffer `remoteTelemetryLz` in one task only.
- Show in `/api/v2/health` whether the store task runs, so that a fallback is seen.
- Measure on a unit with PSRAM before release: the lowest free stack of the store task, the time to code and store one record, internal free memory before and after.

### Must Not

- Give the store task a stack in internal memory.
- Let static internal memory grow: there is no room left, so new state goes into PSRAM.
- Let the store task write to flash, open a connection or call code that does.
- Store a record with a lower seq after one with a higher seq.
- Store or send a record from before a consent, or from before the user's Off.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080) until the host test exists. Host tests on the real code, each red on the code before or on a named variant:

- An upload that hangs for 30 seconds with a new record every 3.1 seconds: no record lost.
- The ring lock is busy, or a download holds the oldest entry of a full ring: the slot stays taken, the next slot is not touched, and after that all records are in the ring in order.
- Off, and Off followed by Start, while a slot is being stored: the slot is freed once, no new record is damaged, and nothing from before is sent.
- No stack in PSRAM: no store task, staging is emptied between uploads, and health says so.
- A failed attempt that succeeds later adds nothing to `dropped`.

On a unit: `dropped` stays 0 while the collection point does not answer for 30 seconds. In the field: `dropped` and the gaps in the numbering on a named public beta.

## Alternatives Considered

- **Empty staging from the main loop.** That saves a task. Not chosen: coding one record of 4 kB was never measured, and it would run between the heating work. If the measurement above shows about 2 ms or less, this is a good later simplification.
- **More slots, for example twelve.** The smallest change: one number, about 33 kB more PSRAM. Not chosen: it only moves the limit. A burst can send five records in a row and each can be slow, and a probe or a new login also stops the emptying. It does not solve point 2 of the context either.
- **Empty staging inside the waits of the upload.** Not chosen: the wait for a connection is inside the library, where our code does not run.
- **Leave it.** Not chosen: Robert asks for as little loss as possible, and this loss happens while there is room in the ring.

## Consequences

**Benefits**

- A slow or failing upload no longer costs new records, as long as the ring has room.
- The upload can later wait longer or keep a connection open without costing records.

**Trade-offs**

- One more task: its stack in PSRAM and a task block of a few hundred bytes in internal memory (estimated).
- The room that ADR-315 decision 9 leaves for other users of PSRAM, 64 kB, has to hold this stack too. That has to be checked, not assumed.
- The state of a slot gets one more value, and with it one more thing to test.

**What this does not solve**

- A record that is not sent because the household makes more than it can send. The ring fills and the oldest record goes.
- When a sent record may be ticked off: that is ADR-418. The reuse of a connection and the waiting times are not part of this record either.
- What is in memory at a restart or a power cut.
- About 100 small gaps in the measurement have no explanation yet.

## Related Decisions

- **ADR-315**: amended. Decision 2: the store task moves the records, no longer the telemetry task, and a slot is freed only when the record is stored or discarded on purpose. The four slots, the ring and the other decisions stay.
- **ADR-302**: decision 7, the limit of 10 ms for a capture point, stays.
- **ADR-263**: buffers in PSRAM are allocated once. The stack of this task follows that: it is never freed.
- **ADR-353**: the waiting times and the bursts of the upload stay.

## References

- `src/OTGW-firmware/RemoteTelemetryDevice.h`: `remoteTelemetryCloseLocked()`, `remoteTelemetryRingStore()`, `remoteTelemetryDrainStage()`, `remoteTelemetryDropCaptured()`, `remoteTelemetryTask()`.
- `src/OTGW-firmware/RemoteTelemetryPolicy.h:186-206`: the slots.
- `src/libraries/Platform/src/platform_esp32.h:1540`: `platformTaskCreatePinnedPsramStack()`.
