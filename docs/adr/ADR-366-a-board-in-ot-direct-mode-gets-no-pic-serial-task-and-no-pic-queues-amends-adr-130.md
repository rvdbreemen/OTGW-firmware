---
id: "ADR-366"
title: "A board in OT-Direct mode gets no PIC serial task and no PIC queues (amends ADR-130)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-060"
  - "ADR-127"
  - "ADR-130"
topics:
  - "ot-direct"
  - "heap"
  - "pic-serial"
aliases:
  - "no picSerial task on OTGW32"
components:
  - "PIC serial task and queues (OTGW-Core)"
  - "Boot order (OTGW-firmware)"
symbols:
  - "setupPICQueues"
  - "startPICSerialTask"
  - "setupOTConcurrency"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-366 A board in OT-Direct mode gets no PIC serial task and no PIC queues (amends ADR-130)

## Status

Accepted, 2026-12-23.

Guideline-level per ADR-080: guarded by a host test on the real source, no `evaluate.py` gate (`binding: false`).

**Decision Maker:** User: Robert van den Breemen. Robert accepted this ADR on 2026-12-23, interactive, 19:29, in the coordinator session: "Ja, accepteren (Recommended)". The question was put to Robert by the coordinator, who passed on the answer word for word. Robert ordered the work on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit." The technical design is a proposal by Agent: Claude (otgw-heap).

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (heap lane)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 19:29 on 2026-12-23, in the coordinator session, passed on by the coordinator: \"Ja, accepteren (Recommended)\". The question as sent to the coordinator named about 10 kB on every OTGW32 (calculated, not measured), and that a Classic keeps the task and queues."
    changed_via: adr-kit lifecycle
```

## Context

ADR-130 gave the serial link to the PIC (the gateway chip of the OpenTherm Gateway (OTGW) Classic) over the UART (serial port) its own FreeRTOS task and queue. Its edge 3 creates that task on every board and lets it park at once on a board in OT-Direct mode, where the ESP32 drives the OpenTherm bus itself and there is no PIC link. A parked task still holds its stack, and the transmit queue (32 entries) and raw receive queue (16 entries) still hold their storage. Together that is about 10 kB of internal heap (calculated from the sizes in the source, not measured), on boards that mostly have no PSRAM (extra memory on the module): the OTGW32 with the standard module. An OTGW32 with an N8R2 module and a DIYLESS board on an S3 Mini run OT-Direct with PSRAM; they save the same amount.

## Decision

A board in OT-Direct mode creates neither the PIC serial task nor the two PIC queues; every other board creates them as before.

1. The gate is `isOTDirectEnabled()`, not `isPICEnabled()`. A Classic whose PIC did not answer at boot keeps the task and queues, because the later `PR=A` probe needs them to find the PIC (ADR-060).
2. The queues are created in `setupPICQueues()`. With a stored board mode of a Classic that happens before WiFi, as today; otherwise right after the hardware is detected, before the web server, MQTT (the message link to Home Assistant) and the task can use them.
3. `setupPICQueues()` can be called twice without a second allocation.
4. A PIC firmware banner that is still pending when the board has chosen OT-Direct is dropped (`reportPendingPICRxErrors()`). Applying it would set the running mode to PIC on a board whose UART is closed and which has no PIC task or queues. With this guard no code path switches a running board from OT-Direct to PIC. A Classic that missed its PIC at boot still gets it back through the banner.

## Decision Contract

### Must

- Create the queues before anything can call `enqueuePICTx()` on a board with a PIC link.
- Keep the task and queues on a Classic without a PIC answer.

### Must Not

- Gate the task or the queues on `isPICEnabled()`.
- Change who may touch the UART (ADR-130, sole owner).

### Exceptions

- None.

### Verification

- `tests/test_pic_tasks_not_in_otdirect.py` compiles the real functions and the real boot block for each board kind, and runs the real `reportPendingPICRxErrors()` with a late banner in OT-Direct, degraded and PIC mode.
- Bench: .76 (OTGW32) shows no `picSerial` task and at least 9,000 B more idle heap than a build of the parent commit, so that the other heap changes do not count; .63 (Classic) finds its PIC, passes a command, and finds a PIC that answers late.

## Alternatives Considered

### Alternative A: keep creating and parking the task

Simple and proven, but it costs about 10 kB on the boards with the least memory, for nothing. Rejected.

### Alternative B: make the stack and the queues smaller on every board

Saves less on OT-Direct boards and takes margin from the Classic, where the queue depth absorbs a burst while a PIC upgrade parks the task. Rejected.

### Alternative C: delete the task when OT-Direct is detected

The memory returns only after it has been taken during boot, in the middle of the heap, and FreeRTOS frees the stack later in its idle task. Not creating it is simpler. Rejected.

## Consequences

**Benefits**

- About 10 kB more free internal heap on every OT-Direct board (calculated).

**Trade-offs**

- A change of board mode needs a restart before the PIC link works. That is already so today: the mode is resolved once at boot.

**Risks and mitigations**

- *Risk*: a caller uses a queue that does not exist. *Mitigation*: the queue shims and callers handle a null queue, and the creation order is pinned by the test.
- *Risk*: the saving is smaller than calculated. *Mitigation*: the bench criterion of at least 9,000 B. The items alone are 4096 + 32 x 134 + 16 x 65 = 9,424 B, without the overhead of the heap.

## Related Decisions

- ADR-130 (PIC UART task): amended, only the sentence of edge 3 that the task is created on every board and parks in OT-Direct mode.
- ADR-127 (one image, board found at run time) and ADR-060 (late PIC): unchanged and respected.

## References

- `src/OTGW-firmware/OTGW-Core.ino`: `setupPICQueues()`, `startPICSerialTask()`; `src/OTGW-firmware/OTGW-Core.h`: queue depths.
- `src/OTGW-firmware/OTGW-firmware.ino`: block `[boot-net-order]`.
- TASK-3688.
