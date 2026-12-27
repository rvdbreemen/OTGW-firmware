---
id: "ADR-411"
title: "The body of a web request is kept only when 4096 bytes in one block stay free (amends ADR-406)"
status: "Accepted"
date: "2026-12-26"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-406"
  - "ADR-300"
topics:
  - "web-server"
  - "memory"
  - "rest-api"
aliases:
  - "TASK-3859"
  - "free memory for the answer"
components:
  - "The memory check before a request body is kept"
symbols:
  - "webCaptureBody"
  - "WEB_BODY_ROOM_LEFT"
  - "REST_BUSY_MIN_MAXBLOCK"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-411 The body of a web request is kept only when 4096 bytes in one block stay free (amends ADR-406)

## Status

Accepted, 2026-12-26.

## Status History

```yaml
status_history:
  - date: 2026-12-26
    status: Proposed
    changed_by: "Agent: Claude (otgw-dev-2)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-26
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They gave this in advance and did not read this text. otgw-architect read it and agreed, 2026-12-26 08:30; the coordinator allowed this acceptance, 2026-12-26 08:25"
    changed_via: adr-kit lifecycle
```

## Context

The gateway keeps the body of a web request in a block of memory that belongs to that request, at most 2560 bytes (ADR-406). The answer to a request needs memory as well. Below 4096 bytes in one free block, the web API (Application Programming Interface) sends no answer and closes the connection (`REST_BUSY_MIN_MAXBLOCK`, `src/OTGW-firmware/restAPI.ino`).

ADR-406 decides what happens when the allocation of the block fails. It does not say how much memory must stay free after an allocation that succeeds.

## Decision

The gateway keeps the body of a web request only when 4096 bytes in one block stay free after it; otherwise it breaks the connection off.

**Decision Maker:** Agent: Claude (otgw-dev-2 and otgw-architect), as a technical addition to ADR-406. The coordinator agreed with the content and the numbers on 2026-12-26 08:23.

1. **The check.** Before `webCaptureBody()` allocates the block, the largest free block must hold the body, one byte for the closing zero, and 4096 bytes more (`WEB_BODY_ROOM_LEFT`).
2. **Too little.** The gateway does the same as when the allocation fails (ADR-406, point 3): the connection is broken off and nothing of the request is carried out.
3. **No body.** A request without a body is never refused by this check.

The number is the limit below which the API sends no answer anyway, so both use the same 4096 bytes.

## Decision Contract

### Must

- Check the largest free block before the allocation, with the size of that allocation included.
- Break the connection off when the check fails, and do nothing else for that request.

### Must Not

- Refuse a request without a body in this check.

### Exceptions

- None.

### Verification

- `test/host/test_rest_body_stale.py`, cases M1 to M4: exactly enough memory, one byte less, a second body, and a request without a body.

## Alternatives Considered

- **Check that 4096 bytes are free before the allocation, without counting the body.** The largest body then leaves about 1.5 KB in that block, less than an answer needs.
- **Count the bodies instead of looking at the free memory.** That needs a counter that every end of a request must lower. The free memory says directly what matters.
- **Use the memory rule of ADR-300 here.** That rule needs about 8 KB in one block and counts requests in progress. It runs later, when the request is complete, and would refuse small settings that fit easily.

## Consequences

**Positive:**

- Memory for the answers stays free.
- No static memory is needed.

**Negative:**

- With memory almost full, a save fails a little earlier: a small one below about 4 KB in one block, the largest one below about 6.5 KB. The user sees a broken connection and can save again.
- Another task can take memory between the check and the allocation. The check on a failed allocation (ADR-406) stays for that reason.

## Related Decisions

- **ADR-406**: where the body is kept. This decision adds a condition; the rest stays.
- **ADR-300**: admits requests by free memory, after the body is complete. Unchanged.

## References

- TASK-3859.
- `src/OTGW-firmware/webServerCompat.h` (`webCaptureBody`, `WEB_BODY_ROOM_LEFT`), `src/OTGW-firmware/restAPI.ino` (`REST_BUSY_MIN_MAXBLOCK`, `sendApiBusy`).
