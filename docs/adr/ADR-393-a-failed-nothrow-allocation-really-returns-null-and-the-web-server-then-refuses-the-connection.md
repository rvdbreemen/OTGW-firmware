---
id: "ADR-393"
title: "A failed nothrow allocation really returns null, and the web server then refuses the connection"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-232"
  - "ADR-258"
  - "ADR-300"
  - "ADR-301"
  - "ADR-330"
  - "ADR-387"
  - "ADR-397"
  - "ADR-403"
topics:
  - "memory"
  - "web-server"
  - "dependency-patch"
aliases:
  - "nothrow new"
  - "bad_alloc in async_tcp"
  - "accept lambda"
components:
  - "nothrow allocation"
  - "web server accept path"
symbols:
  - "std::nothrow"
  - "operator new"
  - "AsyncWebServerRequest"
  - "AsyncServer::_accepted"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-393 A failed nothrow allocation really returns null, and the web server then refuses the connection

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3235. Replaces the unpublished draft of 2026-12-04, which had number 348 on its own branch"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' He gave this in advance and did not read this text; the coordinator read it in full and agreed, 2026-12-24 03:10, after the recovery test and the section on dropped events were added"
    changed_via: adr-kit lifecycle
  - date: 2026-12-24
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Correction, the decision does not change. Three rows of the table on dropped events were wrong or incomplete (data was sent, connection broken, change of the network), and the recovery test also checks the counters of running requests. Agreed by the coordinator, 2026-12-24 03:20"
    changed_via: adr-kit
```

## Context

On 2026-12-03 a test unit restarted while a browser opened a new connection to it. Its memory was nearly full: 4,060 B free, the largest block 980 B (TASK-3235). The unit was an OTGW32, the OpenTherm Gateway with an ESP32-S3 and without extra memory (PSRAM).

The web server library makes a request object for every new connection (`new AsyncWebServerRequest`, ESPAsyncWebServer 3.11.2, `WebServer.cpp:50`). That object takes 356 B (read from a build of beta.792). Without room for it, C++ raises an error, `std::bad_alloc`. Nothing catches that error, so the firmware restarts. The library does have code that refuses the connection, but it only runs when `new` returns null, and a normal `new` never does that.

**The planned repair was not enough.** The draft for TASK-3235 changed this line to `new (std::nothrow)`, which should return null. In our firmware that is only partly true. The version in the compiler's library (GCC 14.2) calls the normal `new`, lets it raise the error, and catches it. The error itself needs 100 B of memory. Without those 100 B the firmware still restarts, because the reserve for this case is set to 0 (`CONFIG_COMPILER_CXX_EXCEPTIONS_EMG_POOL_SIZE=0` in the prebuilt framework). This was read in the machine code of a build of beta.792.

A restart inside the making of that error has happened: on 2026-12-05, on a test unit with beta.563 (TASK-3285).

The same weakness is in every other place that uses `new (std::nothrow)`. The linker map of that build and the source code give 22 places in the image, and all of them check for null:

| Where | Places | With null |
|---|---|---|
| AsyncTCP | 8 | the event or the new connection is dropped |
| ESPAsyncWebServer | 2 | the message or the answer stops |
| MQTT library (Message Queuing Telemetry Transport), `Outbox.h` | 2 | the message is not stored |
| Our own code: a test answer and a file for the web page | 2 | the connection is closed |
| Arduino core, network events | 1 | the event is dropped |
| Arduino core, firmware update | 5 | the update stops with an error |
| Storage of the framework (NVS, non-volatile storage) | 2 | the error "no memory" |

One place in the Arduino core does not check: `NetworkUdp.cpp:352`. Our image does not contain that code; the symbol table has no `NetworkUDP`.

## Decision

We give the firmware its own `new (std::nothrow)` that asks for memory and returns null when there is none, and the web server uses it for a new connection.

1. **Two small functions of our own**, in one `.cpp` file in `src/OTGW-firmware`. C++ allows a program to replace them:

   ```cpp
   void *operator new(std::size_t n, const std::nothrow_t &) noexcept   { return std::malloc(n ? n : 1); }
   void *operator new[](std::size_t n, const std::nothrow_t &) noexcept { return std::malloc(n ? n : 1); }
   ```

2. **One changed line in ESPAsyncWebServer 3.11.2**, `src/WebServer.cpp:50`: `new` becomes `new (std::nothrow)`. The code of the library that refuses the connection then runs. The change goes through `scripts/patch_pio_libs.py` as a checked patch, as in ADR-232 and as the patch of TASK-3285 in the same library.

**What a user notices.** When the memory is nearly full, a new connection to the web page is refused instead of the gateway restarting. The browser may show an error, and loading the page again can help. Otherwise nothing changes.

This does not make memory free, and it does not repair every restart at low memory. A normal `new` in other places still raises the error.

**Amended by ADR-397 (2026-12-24): do not build this change alone.** The library code that refuses the connection calls `abort()` and then deletes the client. In AsyncTCP 3.4.10 `abort()` leaves an event in the queue that still points at that client, so the task later uses freed memory. ADR-397 repairs that, and it also makes sure that "connection broken" is no longer lost for an accepted connection. Both changes go into one build. This was found by reading the library, after this record was accepted.

## Decision Contract

### Must

- Use `malloc` in the two functions. The normal `new` also calls `malloc`, and every `delete` of the compiler's library calls `free`. So the memory comes from the same place and goes back the same way.
- Tie the patch to the exact content of `WebServer.cpp`. Another content stops the build.
- Check in every build, in the cross reference table of the linker map, that both functions do not come from `libstdc++.a`. Stop the build when they do, and also when the table is missing. A new toolchain can then not bring the old behaviour back unnoticed.
- Check for null at every new place that uses `new (std::nothrow)`.

### Must Not

- Replace the normal `new`. Code that catches `std::bad_alloc` needs it (`webServerCompat.h`, `webSocketStuff.ino`, ADR-387).
- Change another line of the library in this patch.
- Replace the limits on web requests of ADR-188 and ADR-300, or the memory check of TASK-3285. They work after the connection has been accepted.

### Exceptions

- None.

### Verification

- Host test on the real text of the library: when the request object gets no memory, the old text raises the error and the new text closes the connection once and deletes it once. With enough memory both do the same. This test exists on the branch of TASK-3235.
- That test uses its own `new (std::nothrow)`, so it cannot show the weakness above. The check of the linker map covers that part: it is red on the map of the beta.792 build, where both functions come from `libstdc++.a`.
- On a unit, with a test build that is never released: one function in the main loop takes all free memory until 100 B can no longer be had, calls `new (std::nothrow)` once, gives everything back and then writes the result to telnet. The old code restarts, the new code reports null. Other tasks have no memory during that moment, so this runs only on a test unit.
- Test bench: the load of TASK-3230 with two browsers on an OTGW32 without PSRAM, no restart by `std::bad_alloc` in the task `async_tcp`. Refused connections are allowed.
- Test bench, after that load stops: within 5 minutes the page loads, `ws_clients` is back at its value from before the load, and free memory is back at about its level from before. The counters of running REST requests and of page files are also back at their values from before, because the page can still load with one lost place. Write down the normal spread of free memory first. **A unit that stays up but does not answer is a fail**, because that is worse than a restart. The 5 minutes are an estimate by the architect.

## Alternatives Considered

### A. Only the changed line in the library

The draft of 2026-12-04. Rejected: it still restarts when less than 100 B is left, and the 22 other places stay weak.

### B. A reserve for the error

The framework has a setting for it. Rejected: the setting is in the prebuilt framework, which we do not rebuild (ADR-225), and the reserve takes memory all the time.

### C. Refuse a connection below a fixed amount of free memory

Not chosen now. It needs a measured limit, and a limit that is too high refuses connections that would work. TASK-3235 keeps this as a separate question.

### D. Make the request object with `malloc` in the patch of the library

This also avoids the error and needs no function of our own. Rejected: it repairs one place, and the other 22 stay weak.

### E. Do nothing

Rejected: one new connection can restart the gateway.

## Consequences

**Benefits**

- A new connection no longer restarts the gateway when there is no room for its request object.
- The 22 places above do what their code already expects.
- No extra memory. The change in image size is not measured; a few bytes are expected.

**Trade-offs**

- One more patch on a library. An update of the library needs a new check.
- The two functions hold for all code in the image, also for libraries we add later.
- The gateway keeps running where it restarted before. Most dropped events repair themselves, some do not. The next section says which.

**Risks and mitigations**

- *A place that uses `new (std::nothrow)` does not check for null.* That would be a fault today too, because null is already possible when 100 B is left. All 22 places were read on 2026-12-24 and check for it.
- *A later compiler or framework brings its own version.* The check of the linker map stops the build.

## What happens after a dropped event

Read in the code of AsyncTCP, of lwIP (the network code of the framework) and of our firmware; not tested.

| Dropped event | What follows |
|---|---|
| New connection | The connection is closed. The browser can try again. |
| Data received, or the other side closed | lwIP keeps it and offers it again (`tcp_in.c`: `refused_data`, `TF_CLOSEPEND`). |
| Regular check of a connection | The next check comes by itself. |
| Data was sent | The confirmation is lost, so an answer can stop halfway. After 5 s without any confirmation the firmware breaks the connection off (ADR-189), and a WebSocket also has a limit of 70 s (`webSocketStuff.ino`, `WS_RX_TIMEOUT_S`). When a later confirmation does arrive, the loss is hidden and an answer can stay open. |
| Connection broken | **Not repaired by this record; ADR-397 repairs it for accepted connections.** Without that: lwIP has already removed the connection, but its objects stay in memory until a restart. For a WebSocket this shows in `ws_clients` in the device information. The places that a REST request or a page file holds are not given back either. When all are taken (4 for REST, 2 for files), the firmware refuses new requests until a restart, also when memory is fine again. One broken connection at the front of the queue for files holds up the files after it. |
| Change of the network (WiFi or cable) | Cable: little harm, because the firmware asks the interface directly. WiFi: "connection lost" is corrected after about 2 minutes, "got an address" after about 12 minutes without MQTT. No repair was found when "got an address" is dropped while `wifinoportal` is on, or when with DHCP (an address from the router) both "connection lost" and the "address lost" that follows are dropped. |

**What the firmware does by itself today**

- Below 3,072 B of free memory it closes the WebSocket connections and starts port 25238 again, at most once per 30 s (`emergencyHeapRecovery()`). It does not free the objects of a connection that lwIP has already removed.
- While the memory is too low for the network check (ADR-258), it reconnects after about 8 minutes and restarts after about 8 more. It does not do that while MQTT is connected or while web requests still arrive, also when those requests get no answer.

ADR-330 closes that last gap: a web request without an answer in 120 s then counts as a fault. **It is Accepted but not built yet** (TASK-2038, planned for 2.1.0). It also works only while the memory is nearly full, and it does not free objects that stayed behind. So today a unit with MQTT connected can stay up without answering web requests. The test below must show that this does not happen here.

## Can this explain restarts we have seen?

Possible, not shown. Five decoded crashes at low memory were read (three of 2026-11-27, one of 2026-12-03 and one of 2026-12-05). In all five the normal `new` failed, not `new (std::nothrow)`. The one of 2026-12-05 does show that the error itself can fail to get its memory. So this decision repairs the crash of 2026-12-03 and a weakness that we found in the code, and it does not explain other open cases.

The aligned variants of `new` are not in the image (linker map of the same build), so they need nothing.

## Conflict check, 2026-12-24

- **Accepted decisions.** No conflict. ADR-387 keeps the normal error `std::bad_alloc`, and so does this decision. ADR-188 and ADR-300 stay as they are. ADR-301 patches another file of the same library and is not built yet (TASK-3231).
- **Open branches.** All 285 were searched for these functions and for the patch. Four things came up. TASK-3235: the older draft, replaced by this one. TASK-3231: another patch of the same library in another file; both add a step to `scripts/patch_pio_libs.py`. TASK-3740: one new place with `new (std::nothrow)`, which gains from this. TASK-3710: a host test with functions of its own, so no conflict. The 1.x branch is for another chip.

## Related Decisions

- ADR-232: the way to patch a library during the build.
- ADR-300 and ADR-188: limits on web requests, after the connection has been accepted.
- ADR-301: another patch in the same library.
- ADR-387: keeps `std::bad_alloc` as a real error.
- ADR-258 and ADR-330: what the firmware does when it stays unreachable at low memory.

## References

- TASK-3235 (this change), TASK-3230 (the load test), TASK-3285 (memory check while a request is read).
- ESPAsyncWebServer 3.11.2 `src/WebServer.cpp:44-56`; AsyncTCP 3.4.10 `src/AsyncTCP.cpp:1564` and `:1571`.
- Link test of 2026-12-24 with the compiler of the build, also with link-time optimisation as in our build: with the two functions, `new (std::nothrow)` calls only `malloc`; without them it calls the normal `new` and catches the error.
