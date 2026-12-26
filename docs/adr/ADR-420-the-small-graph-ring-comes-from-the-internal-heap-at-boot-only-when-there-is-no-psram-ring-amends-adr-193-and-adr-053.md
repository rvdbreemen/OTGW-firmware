---
id: "ADR-420"
title: "The small graph ring comes from the internal heap at boot, only when there is no PSRAM ring (amends ADR-193 and ADR-053)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-053"
  - "ADR-193"
  - "ADR-245"
topics:
  - "graph"
  - "history"
  - "static-ram"
  - "heap"
aliases:
  - "small graph ring on the heap"
  - "graph history without PSRAM"
components:
  - "graph history ring buffer"
symbols:
  - "graphHistoryInit"
  - "graphHistoryTick"
  - "sendGraphHistory"
  - "graphHistSmallSlots"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-420 The small graph ring comes from the internal heap at boot, only when there is no PSRAM ring (amends ADR-193 and ADR-053)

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
    reason: "Robert van den Breemen gave approval in advance for decisions and ADRs, typed 2026-12-26 12:52 (2026-12-26T11:52:27Z): 'Je hebt mijn akkoord voor besluiten en ADRs.' Agent: Claude (The Boss) read the text and confirmed it on 2026-12-26. Robert has not read the text"
    changed_via: adr-kit lifecycle
```

## Context

The gateway keeps the history of the Monitor graph in a ring of slots of 18 bytes. ADR-193 (with ADR-245) gives it two sizes. A board with PSRAM (pseudo-static RAM, an external memory chip) keeps 7 days in one PSRAM block. A board without PSRAM keeps 1 hour in 126 slots.

Those 126 slots are a static array of 2268 bytes in internal RAM (random-access memory), in every image (`src/OTGW-firmware/graphHistoryStuff.ino:21`). One image serves all boards, so a board with PSRAM pays for the array too and never uses it. ADR-193 accepted that as the price of one binary, at 1764 bytes. Its contract also forbids a ring from the internal heap.

Robert put the work of TASK-3769 in release candidate 3 on 2026-12-26 at 15:18 (typed in the coordinator session).

`graphHistoryInit()` runs early in `setup()` (`src/OTGW-firmware/OTGW-firmware.ino:535`), before the settings are read and before WiFi starts. ADR-053 forbids heap for work buffers because blocks that come and go fragment a small heap. One block that is taken at that moment and never given back does not do that.

Line numbers are at df0f5c2e5. The sizes follow from the source code; nothing was built or measured for this text.

## Decision

On a boot where the large PSRAM ring cannot be allocated, `graphHistoryInit()` takes the small ring as one block of 2268 bytes from the internal heap, and never gives it back.

**Decision Maker:** Robert van den Breemen, through the approval in advance for decisions and ADRs, typed 2026-12-26 12:52. The shape is a proposal of Agent: Claude (otgw-dev), worked out by Agent: Claude (otgw-architect). Robert has not read this text.

1. **With PSRAM** the small block is never asked for, so 2268 bytes of internal RAM stay free.
2. **Without PSRAM, or when the PSRAM allocation fails**, the small block is asked for once, during `graphHistoryInit()`. The number of slots, the interval, the content and the answer stay the same. The memory use stays about the same: static memory becomes heap.
3. **When the small block fails too, there is no history in this boot.** Nothing is stored, and `GET /api/v2/graph/history` gives the existing answer for too little memory. The rest of the gateway works as normal. The log says it once.

This amends ADR-193 (its rule for the static array and its ban on a ring from the internal heap) and adds one exception to ADR-053, for this block only.

## Decision Contract

### Must

- Ask for the PSRAM block first, and for the internal block only when that fails.
- Allocate during `graphHistoryInit()`, before the web server and the every-second tick can use the ring.
- Check for a missing ring before every use: the tick, the snapshot and the request. A ring without slots has capacity 0 and interval 0, and the code divides by both.

### Must Not

- Free the block, change its size or ask for it again later in the same boot.
- Use this exception for another buffer.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080) until the host test exists.

- Host test: no ring at all. The tick stores nothing, the request gives the answer for too little memory, and nothing divides by zero. This test must be red on the code without the check.
- Host test: PSRAM present, PSRAM allocation fails, no PSRAM. Each gives the right size, and the small block is not asked for when the PSRAM block exists.
- `tests/test_graph_history.cpp` keeps the size of 2268 bytes for the small ring.
- Static RAM of the image is 2268 bytes lower. This replaces the check of ADR-193 that the small ring is in `.bss`.
- Bench on both boards: largest free block before and after, and the graph still shows data from before a reload of the page.

## Alternatives Considered

- **Leave the static array.** Costs nothing to build, but every board with PSRAM keeps losing 2268 bytes of internal RAM. Rejected, because Robert put this saving in release candidate 3.
- **No history when there is no PSRAM block.** The smallest code, but boards without PSRAM lose the hour of history they have today. Rejected.
- **Allocate at the first request.** Saves memory for a household that never opens the graph, but then there is nothing to show at that moment, and the heap is already in use. Rejected.

## Consequences

**Benefits**

- 2268 bytes more free internal RAM on a board with PSRAM.

**Trade-offs**

- The block no longer shows in the static RAM figure of the build. On a board without PSRAM that figure drops while the free heap stays about the same.
- One more state to handle: a gateway without history.

**Risks and mitigations**

- *Risk*: a missing check makes the gateway crash every second. *Mitigation*: the first host test above is mandatory.
- *Risk*: the block lies in the middle of a large free area and makes the largest free block smaller on a board without PSRAM. *Mitigation*: it is taken early in the boot, and the bench compares the largest free block.

## Related Decisions

- **ADR-193 (Keep a bounded 24 h Monitor graph history on the device)**: amended, see above. The rest stands.
- **ADR-053 (Large Feature Buffer Static Allocation)**: one more exception, for this block only.
- **ADR-245**: the size of the PSRAM ring; not changed.

## References

- TASK-3769, criteria 1, 3 and 4.
- `src/OTGW-firmware/graphHistoryStuff.ino:16-37`, `src/OTGW-firmware/graphHistoryStuff.h:158-230`.
- Memory audit of build 767, finding on `graphHistSmallSlots` (kept locally).
