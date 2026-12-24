---
id: "ADR-391"
title: "OpenTherm lines wait in a 2 KB ring instead of 16 slots of 520 bytes (amends ADR-129)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-129"
  - "ADR-130"
  - "ADR-392"
topics:
  - "memory"
  - "opentherm"
components:
  - "OpenTherm frame queue"
symbols:
  - "otFrameQueue"
  - "OTFrameMsg"
  - "enqueueOTFrame"
  - "drainOTFrameQueue"
  - "otFrameQueueDrops"
  - "setupOTConcurrency"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-391 OpenTherm lines wait in a 2 KB ring instead of 16 slots of 520 bytes (amends ADR-129)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3744 (RAM 4 of the audit of build 767)"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' He gave this in advance and did not read this text; the coordinator read it in full and agreed, 2026-12-24 02:58"
    changed_via: adr-kit lifecycle
```

## Context

Every line from the OpenTherm side of the OTGW (OpenTherm Gateway) waits in a queue until the main loop handles it. ADR-129 gave that queue 16 slots, and every slot has room for the longest line, 512 characters. One slot takes 520 B, so the queue takes 8,320 B of internal memory on every board. A normal OpenTherm line has 9 characters.

The full length is needed. The PIC (Peripheral Interface Controller, the chip that does the OpenTherm work on a Classic) also sends version texts, answers and long summary lines (more than 256 characters), and they must arrive complete.

When the queue is full, a line is lost. The firmware counts that in `otFrameQueueDrops` (`OTGW-Core.ino:458`), but nothing shows the number.

This is part 4 of the memory list in the audit of build 767. Robert, interactive 2026-12-23 14:12: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3" (in the notes of TASK-3744).

## Decision

The queue becomes a ring of 2,048 B in which every line takes only the room it needs.

- We use the ring buffer of the Espressif framework (`xRingbuffer`, type NOSPLIT: a line always stays in one piece). It is in the image already, because the drivers for the serial link and the USB (Universal Serial Bus) port use it.
- A line takes 8 B for the ring, 8 B for our own fields, its characters and a closing zero, rounded up to 4 B.
- The writer reserves the room in the ring and writes the line there directly (`xRingbufferSendAcquire`, `xRingbufferSendComplete`). The reader handles the line in place and then gives the room back.
- The lost lines become visible as `hd_otframe_drops` in the device information, next to the other counters.

This replaces the depth of 16 and the fixed `OTFrameMsg` slot in decision 1 of ADR-129. The rest of ADR-129 stays: the order of lines, one place that reads them, writers only in the two known files, no direct handling when the queue is full.

**How much fits** (calculated from `ringbuf.c`; the serial link carries 960 characters per second):

| Line | Room in the ring | Ring of 2 KB holds | 16 slots hold |
|---|---|---|---|
| OpenTherm line, 9 characters | 28 B | about 72 lines, 0.8 s | 16 lines, 0.2 s |
| Answer, 20 characters | 40 B | about 51 lines, 1.2 s | 16 lines, 0.4 s |
| Long line, 200 characters | 220 B | 8 to 9 lines, at least 1.7 s | 16 lines, 3.4 s |
| Longest line, 511 characters | 528 B | 2 to 3 lines, at least 1.1 s | 16 lines, 8.5 s |

A line stays in one piece, so some room at the end of the ring can stay empty. The lowest number is the worst start position, calculated for all positions.

So normal lines get four times more time when the main loop is busy. Only a long series of very long lines gets less, and the PIC sends a summary line only once per request.

**What a user notices.** Nothing, except about 6 KB more free memory.

## Decision Contract

### Must

- Keep the order of the lines, and keep every line complete up to 511 characters.
- Give the room back to the ring on every path, also when a line is skipped.
- Count a line that does not fit, and show the count in the device information in the same change.
- Reach the ring through functions of the Platform library (`platformXxx()`), as ADR-129 decision 4 asks, and create it once in `setupOTConcurrency()`.

### Must Not

- Handle a line directly when the ring is full: that changes the order.
- Make the ring smaller than 2,048 B without a new measurement. The ring only accepts items up to half its size.
- Put this ring in external memory: the OTGW32 has none, and both boards should behave the same.

### Exceptions

- None.

### Verification

- Host test with the real functions: order, a full ring, the longest line, a line that ends exactly at the end of the ring, two longest lines from a start position near byte 1,000 (one before the end, one after it), and all room returned at the end. It must turn red when one path does not give the room back.
- `tests/test_replay_timing.py` adapted to the ring and green.
- Bench on an OTGW Classic with PIC and on an OTGW32: `hd_otframe_drops` stays 0, and free memory before and after on the same base (about 6,240 B more expected, calculated).

## Alternatives Considered

- **A. Fewer slots, for example 4.** Rejected: 4 short lines are 46 ms of serial data, and the main loop is sometimes busy for longer.
- **B. Two queues, one for short and one for long lines.** Rejected: the order between the two queues has to be restored, which is more code than the ring.
- **C. The message buffer of FreeRTOS.** Costs 4 B per line less, but allows only one writer and one reader without a lock of our own. The serial task and the replay both write.
- **D. Do nothing.** Rejected: 8 KB for lines of 9 characters, on a board where memory is the tightest limit.

## Consequences

**Positive:**

- About 6,240 B more free internal memory on every board (calculated by the audit).
- More room for normal lines, and lost lines are visible for the first time.
- The serial task and the main loop no longer need a copy of 520 B on their stacks.

**Negative:**

- The reader must give the room back. A forgotten path fills the ring for good. The host test is there for that.

**Risks and mitigations**

- *Risk*: several very long lines in a row while the main loop is busy for more than 1.1 s. *Mitigation*: the counter shows it. If a unit in the field reports drops, the ring gets larger.

## Open Questions

- [x] Is there another open decision or lane on this queue? **Answered 2026-12-24 by otgw-architect:** no. Searched the ADR files of 337 branches and all work folders, and the changes that are not on dev in 285 lanes, for `OTFrameMsg`, `otFrameQueue`, `enqueueOTFrame`, `platformQueue` and `xRingbuffer`: no hits.

## Related Decisions

- **ADR-129 (queue and lock for OpenTherm lines):** decision 1 is changed here in depth and slot form.
- **ADR-130 (the serial task of the PIC):** the task that writes most lines. Its own send queue does not change.
- **ADR-392 (ring buffer code from flash):** moves the code of this ring to flash. Both can land in any order.

## Enforcement

- The host test above, and `evaluate.py::check_ot_frame_queue_producer_region`, which must name the ring instead of the queue.

## References

- TASK-3744.
- `src/OTGW-firmware/OTGW-Core.h:579-596`, `src/OTGW-firmware/OTGW-Core.ino:465-503, 585-609, 4726-4742`, `src/OTGW-firmware/OTDirect.ino:1655`.
- ESP-IDF 5.5.1, `esp_ringbuf/ringbuf.c:233, 285` and `include/freertos/ringbuf.h:24-34, 199`.
