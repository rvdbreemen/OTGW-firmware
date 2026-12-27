---
id: "ADR-406"
title: "The body of a web request is kept with that request on the heap, at most 2560 bytes (amends ADR-053 and ADR-132)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-053"
  - "ADR-132"
  - "ADR-411"
topics:
  - "web-server"
  - "memory"
  - "rest-api"
aliases:
  - "TASK-3859"
  - "request body"
components:
  - "Capture of the request body"
symbols:
  - "webCaptureBody"
  - "bodyCompat"
  - "hasBodyCompat"
  - "WEB_BODY_MAX_LEN"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-406 The body of a web request is kept with that request on the heap, at most 2560 bytes (amends ADR-053 and ADR-132)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' He gave this in advance and did not read this text; the coordinator read it and had no objection, 2026-12-25 15:34"
    changed_via: adr-kit lifecycle
```

## Context

The browser and other clients send settings and commands to the gateway as the body of a web request (POST or PUT). The network delivers a body in pieces. Until now all requests shared one static buffer of 2560 bytes for it, `g_requestBody` (ADR-132, point 4).

ADR-132 calls one shared set of variables safe because the web server runs one handler at a time. That holds for the handlers. It does not hold for the pieces of a body: between two pieces of one body, the server can deliver a piece of another body. The old code added such a piece to the shared buffer without a check whose it was. The bodies were then mixed (TASK-3859). A save could get lost. In a test with a stand-in of the shared buffer, the value of one request was stored under the setting of another, and the gateway answered 200. This was not seen on a gateway.

ADR-053 stands in the way of a simple repair: it forbids `new` and `malloc` for working buffers, also when they are allocated only once.

## Decision

Each request keeps its own body in one block on the heap, at most 2560 bytes, and the web server library frees that block together with the request.

1. **One block per request.** `webCaptureBody()` allocates it at the first piece, with the size that Content-Length gives plus one byte for the closing zero, and never more than `WEB_BODY_MAX_LEN` (2560 bytes). The rest of a longer body is dropped, as before.
2. **The library owns the block.** The pointer is in `_tempObject` of the request. ESPAsyncWebServer 3.11.2 frees it in the destructor of the request and uses it in the same way for its own JSON handler. So the firmware has no code that can forget to free it.
3. **No memory means no action.** When the allocation fails, the connection is broken off, and `processAPI()` stops before it does anything. A command never runs as if it had no body.
4. **Only `/api` takes a body.** The general hook for all other addresses is removed, because nothing there reads a body.

This is an exception to ADR-053 for this one buffer. It replaces the storage named in points 1 and 4 of ADR-132. The functions with which the handlers read the body stay the same.

**What a user notices.** Two saves at the same moment no longer disturb each other. When memory is nearly full, a save can fail with a broken connection; saving again can help.

## Decision Contract

### Must

- Allocate the body once per request, at its first piece, with `calloc` or `malloc`, because the library uses `free`.
- Limit the block to `WEB_BODY_MAX_LEN`, whatever Content-Length says.
- Check for null. Without memory: break the connection off and do nothing else for that request.
- Check `isSent()` in every handler that has this capture, before it does any work. The library does not free an answer that is sent after the connection was broken off.

### Must Not

- Share one buffer between requests for data that arrives in pieces.
- Free or replace `_tempObject` in firmware code.
- Use this exception for other buffers. ADR-053 stays the rule.

### Exceptions

- None.

### Verification

- `test/host/test_rest_body_stale.py`: two bodies that arrive in turns, a small one in between, a request that ends halfway, a body that is too long, a very large Content-Length, no memory, and no block left behind. The cases with mixed bodies must fail on the old code. The same test refuses a source in which another address than `/api` captures a body.
- After the build: the static RAM is lower by about 2568 bytes. This is calculated from the size of the struct, not measured yet.

## Alternatives Considered

- **Keep one buffer and refuse a piece of another request.** This needs no heap. But the second request then fails although there is memory enough, and the page does send requests at the same time.
- **A fixed set of static buffers, one for each request in flight.** Four requests may run at once (ADR-300), so this costs about 10 KB of static RAM all the time, for bodies that are mostly a few dozen bytes. Boards without PSRAM (extra memory) cannot spare that.
- **Change nothing.** A setting can then get a value that was meant for another one, with an answer that says all is well.

## Consequences

**Positive:**

- Bodies cannot mix, and a body cannot reach a later request that happens to get the same address.
- About 2568 bytes of static RAM come free, on every board and all the time.

**Negative:**

- The body takes heap before the memory rule of ADR-300 looks at the request. Several clients that each send a large body at the same moment take up to 2560 bytes each. Most bodies are a few dozen bytes, and the block is gone when the request ends.
- A save can fail when memory is nearly full. That is no new kind of failure: below 4096 bytes in one block the REST gate also closes the connection without an answer (`REST_BUSY_MIN_MAXBLOCK`).
- When even the small message about the broken connection gets no memory, the request can stay in memory. ADR-397 repairs that weakness of the network library; this decision does not depend on it.

## Related Decisions

- **ADR-053**: static working buffers. This is an exception to it, as ADR-263 is for other buffers.
- **ADR-132**: the web server. Points 1 and 4 change in where the body is kept.
- **ADR-300**: admits requests by free memory. Unchanged.
- **ADR-397**: cleans up broken connections in the network library.

## References

- TASK-3859.
- `src/OTGW-firmware/webServerCompat.h` (`webCaptureBody`, `hasBodyCompat`, `bodyCompat`), `src/OTGW-firmware/restAPI.ino` (`processAPI`), `src/OTGW-firmware/FSexplorer.ino` (the `/api` route).
- ESPAsyncWebServer 3.11.2: `WebRequest.cpp` (destructor, `abort()`, `send()`, `_onData()`), `AsyncJson.cpp` (the same use of `_tempObject`), `WebServer.cpp` (`AsyncURIMatcher::matches()`).

## Enforcement

```json
{
  "forbid_pattern": [
    {
      "pattern": "\\bg_requestBody\\b",
      "path_glob": "src/OTGW-firmware/*.{ino,h}",
      "message": "No shared buffer for request bodies (ADR-406). Each request keeps its own body, see webCaptureBody()."
    },
    {
      "pattern": "server\\.onRequestBody\\s*\\(",
      "path_glob": "src/OTGW-firmware/*.{ino,h}",
      "message": "Only the /api route captures a body (ADR-406)."
    }
  ],
  "forbid_import": [],
  "require_pattern": []
}
```
