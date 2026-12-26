---
id: "ADR-421"
title: "The line buffer of the OpenTherm replay lives on the heap only while a replay runs (amends ADR-247 and ADR-053)"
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
  - "ADR-247"
topics:
  - "replay"
  - "simulation"
  - "static-ram"
  - "heap"
aliases:
  - "replay line buffer on the heap"
  - "sReplay"
components:
  - "OpenTherm replay"
symbols:
  - "handleOTReplay"
  - "handlePICSerialSimulation"
  - "replayNextOTGWSimulationLine"
  - "otgwFixtureFree"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-421 The line buffer of the OpenTherm replay lives on the heap only while a replay runs (amends ADR-247 and ADR-053)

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

The gateway can replay a recorded OpenTherm log, for testing. Each line goes through a buffer of 512 bytes (`sReplay`). That buffer is static in internal RAM (random-access memory), in every image (`src/OTGW-firmware/OTGW-Core.ino:7030`). A household never starts a replay, so for them those bytes are never used.

ADR-053 forbids heap for work buffers: they must be static. ADR-247 made one exception for the same replay: the built-in recording is unpacked into a heap buffer that lives only while the replay runs. The line buffer has the same lifetime.

Robert put the work of TASK-3767 in release candidate 3 on 2026-12-26 at 15:18 (typed in the coordinator session).

Line numbers are at df0f5c2e5. The size follows from the source code; nothing was built or measured for this text.

## Decision

The line buffer of the OpenTherm replay is allocated on the heap when a replay starts and freed when that replay ends.

**Decision Maker:** Robert van den Breemen, through the approval in advance for decisions and ADRs, typed 2026-12-26 12:52. The shape is a proposal of Agent: Claude (otgw-heap), worked out by Agent: Claude (otgw-architect). Robert has not read this text.

1. The buffer keeps its size of 512 bytes and its content. It is taken once per replay, not per line.
2. When there is no memory for it, the replay does not start. The log says so in one line, and the replay switch goes off, so that the task that reads the PIC (the OpenTherm microcontroller) does not stay paused.
3. During a replay nothing is saved. The saving is there in normal use.

This amends ADR-247 (a second heap buffer with the lifetime of the replay) and adds one exception to ADR-053, for this buffer only.

## Decision Contract

### Must

- Free the buffer only where the replay ends, after the last use of a line.
- Allocate it before the first line is read. A line that waits for its time stays in it between two passes of the loop.
- Use it on the loop task only.
- Switch the replay off when the allocation fails, and tell the web pages, as for a normal stop.

### Must Not

- Free it inside `otgwFixtureFree()`. That function also runs when an uploaded recording is opened again at its end (`src/OTGW-firmware/OTGW-Core.ino:4909`). The replay goes on then, and the same call still writes into the line buffer.
- Allocate per line.
- Use this exception for another buffer.

### Exceptions

- None.

### Verification

Guideline-level (ADR-080) until the host tests exist.

- Host test: the built-in replay gives the same bytes as `tests/fixtures/otgw_simulation.builtin.log`.
- Host test with an uploaded recording that ends and starts again, with a check on use after free (AddressSanitizer or a test allocator).
- Host test: the allocation fails. The replay is off, there is one log line, and the PIC task runs on.
- Start and stop a replay a number of times: the free heap comes back to the same value.

## Alternatives Considered

- **Leave it static.** Costs nothing, but every household pays 512 bytes for a test function. Rejected, because Robert put this saving in release candidate 3.
- **Share an existing static buffer.** No heap needed, but a waiting line stays in the buffer between two passes of the loop, and another user would overwrite it. Rejected.
- **Put it in the block of the unpacked recording.** One allocation, but an uploaded recording does not use that block. Rejected.

## Consequences

**Benefits**

- 512 bytes more free internal RAM in normal use, on every board.

**Trade-offs**

- A replay can now fail to start because of too little memory, also with an uploaded recording. Until now only the built-in recording could.

**Risks and mitigations**

- *Risk*: the buffer is freed while the replay still uses it. *Mitigation*: the first rule under Must Not and the second host test.
- *Risk*: heap fragmentation. *Mitigation*: one block per replay, and a replay runs only when somebody starts it for a test.

## Related Decisions

- **ADR-247 (The settings help and the built-in replay fixture may be stored deflated in firmware flash)**: amended, see above. The rest stands.
- **ADR-053 (Large Feature Buffer Static Allocation)**: one more exception, for this buffer only.

## References

- TASK-3767, criteria 1, 3 and 4.
- `src/OTGW-firmware/OTGW-Core.ino:4786-4916`, `:5021-5157`, `:7023-7047`; `src/OTGW-firmware/OTGW-Core.h:45`.
