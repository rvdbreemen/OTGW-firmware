---
id: "ADR-397"
title: "Three repairs in AsyncTCP so a connection is always cleaned up (amends ADR-232 and ADR-393)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: "tests/test_asynctcp_accept_patch.py"
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-232"
  - "ADR-295"
  - "ADR-301"
  - "ADR-393"
  - "ADR-394"
topics:
  - "memory"
  - "web-server"
  - "asynctcp"
  - "library-patch"
aliases:
  - "error event reserve"
  - "connection broken event"
  - "AsyncTCP use after free after abort"
components:
  - "Build-time patch of the AsyncTCP library copy in .pio/libdeps (scripts/patch_pio_libs.py)"
symbols:
  - "AsyncTCP_detail::tcp_error"
  - "AsyncTCP_detail::tcp_accept"
  - "AsyncClient::~AsyncClient"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-397 Three repairs in AsyncTCP so a connection is always cleaned up (amends ADR-232 and ADR-393)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3235, on the patch and the findings of the Heap session"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They gave this in advance and did not read this text; the coordinator read it in full and approved it, 2026-12-24 19:00. After that only the first bench run was added."
    changed_via: adr-kit lifecycle
```

## Context

AsyncTCP is the library that connects our web server, telnet and MQTT (Message Queuing Telemetry Transport) to lwIP, the network code of the framework. lwIP reports a fact about a connection, for example "new connection" or "connection broken". AsyncTCP puts it in a queue as a small object, an event, and the task `async_tcp` handles the events one by one. The object for one connection is called a client here (`AsyncClient`).

We use AsyncTCP 3.4.10 with one repair from upstream (ADR-232). ADR-393 lets the web server refuse a new connection when there is no memory. Reading the library for that change showed three faults. Line numbers are those of `src/AsyncTCP.cpp` 3.4.10 with the repair of ADR-232.

1. **A refused connection leaves an event that points at a deleted object.** To refuse, the web server calls `abort()` and then deletes the client (`WebServer.cpp:51-54`). `abort()` makes lwIP call `tcp_error()` at once (`tcp_abandon()` in lwIP). That sets the pointer to the connection to null and puts "connection broken" in the queue. The destructor of the client cleans up only when that pointer is not null, so the event stays. The task handles it later and uses memory that has been freed. **So ADR-393 alone is not safe.** Without ADR-393 this code never runs, because the normal `new` never returns null.
2. **A connection that breaks early stays in memory.** When the other side breaks the connection before the task has handled "new connection", `tcp_error()` removes that event as well (`_remove_events_for_client()`). The web server never sees the client, so nobody deletes it. Each time 196 B stays behind until a restart (calculated from the class for our 32-bit chip), plus what the allocator adds. A loss of that size has been measured on our bench, see Verification.
3. **"Connection broken" can be lost when there is no memory.** `tcp_error()` asks for memory for the event at that moment. Without it the web server never hears that the connection is gone, and what the connection held is not given back. ADR-393 lists this as "not repaired": 4 places for REST requests and 2 for page files. When all are taken, the gateway refuses new requests until a restart.

Upstream knows the first two. Report 118 is about the first one, in another place that calls `abort()`, with crashes on a board; it is repaired in 3.5.0. Report 128 is about the second one: on a board, 33 of 80 connections that were broken at once stayed behind. It is repaired in 3.6.0. The third one is not repaired in the main branch (commit 3f34da9c5).

## Decision

We carry one more patch of our own on AsyncTCP 3.4.10, on top of the repair of ADR-232, so that every accepted connection is cleaned up exactly once, also without free memory.

1. **Reserve the event early.** `tcp_accept()` also makes the "connection broken" event of that connection. No memory for it: the connection is refused there, where lwIP still allows it. `tcp_error()` uses the reserved event. An outgoing connection has no reserve and works as before.
2. **Clean up in the destructor.** When the connection is already gone, the destructor of the client removes the events that still point at it. It does that under the lock of lwIP, so a `tcp_error()` that is running has finished first. It does not call the disconnect callback again. A reserve that was not used is freed.
3. **Keep the event "new connection".** `tcp_error()` leaves it in the queue. The web server then gets a client whose connection is gone, and the "connection broken" event right behind it cleans everything up in the normal way.

**This amends ADR-232.** Its rule "edit no other part of AsyncTCP under this record" stays for the upstream repair. This patch has its own file and falls under this record. The build applies both in a fixed order and checks the content after each step.

**This amends ADR-393.** The two changes go into one build, never ADR-393 alone.

**What a user notices.** Nothing in normal use. After a period with too little memory the web page works again without a restart.

## Decision Contract

### Must

- Put this patch and the patch of ADR-393 in the same commit and the same build.
- Check the content of `AsyncTCP.cpp` before and after each of the two patches. Another content stops the build.
- Guard the list of reserved events with the lock of the event queue.
- Keep the host test that compiles the real library file and lets each allocation fail in turn.

### Must Not

- Delete an `AsyncClient` in code that already holds the lock of lwIP. That lock cannot be taken twice by the same task, so the gateway would hang. This already held for a client with an open connection; now it holds for every client that was used.
- Call the disconnect callback from the destructor. The web server deletes the client inside that callback.
- Change another part of AsyncTCP under this record.

### Exceptions

- The outgoing connection of MQTT has no reserve. At that moment "connection broken" can still be lost. What the MQTT library then does was not examined.

### Verification

State on 2026-12-24: the host test and the early break test on the bench have run, both with a good result. The bench test without free memory has not run yet.

The old build (beta.855) has had the early break test twice, on 2026-12-24, both reported by a bench tester:

- **With the gateway at rest:** 0 B lost after 80 broken connections. The task was idle, so it probably handled "new connection" before the break arrived.
- **With normal requests at the same time: the loss is there.** 80 connections that were closed in the ordinary way cost 0 B. 80 broken connections then cost 14440 B, on average 180.5 B per attempt, in four steps of 3208, 3604, 4024 and 3604 B. After 130 s nothing had come back; a restart gave it back. The largest free block went from 31732 to 17396 B. The limits were written down before the first broken connection.

The average is below 196 B because not every attempt has to hit the short moment in which the fault occurs. The run does not show which object stays behind; that it is this one is read in the code.

**The new build (beta.861, a71e7f471) had the same test on the same gateway on 2026-12-24, with the same script and load.** The limits were written down before the run: less than 500 B lost, and at least 15 attempts while the web server task was busy.

| | beta.855 | beta.861 |
|---|---|---|
| Free memory lost after 80 broken connections | 14440 B | 44 B |
| Attempts while the web server task was busy (estimate from the laptop) | 52 | 39 |
| Largest free block at the end | 17396 B | 31732 B |

The gateway did not restart and the crash log stayed empty. The free memory moves by about 2300 B between two readings, so 44 B is no measurable loss.

What this does not show: it is one run on one gateway with extra memory (PSRAM) and without OpenTherm traffic. It shows the repair of the early break, not what the gateway does when there is no free memory.

The host test passed on the same build: 21 of 21, as reported by the developer session.

**Added on 2026-12-30:** the runs without free memory were done after the text above, under TASK-3235, on an OTGW32 without PSRAM. With test images that refuse the memory on purpose, the old code restarted the gateway 3 of 3 times and the new code 0 of 3 (2026-12-24 and 2026-12-25). The load test on beta.861 went over its limit for free memory (2026-12-25); nothing stayed lost 10 minutes after the last load. The repeat on 2.0.0-beta.999 (RC3, 2026-12-26 and 2026-12-27) was good: three runs, no restart, and the free memory came back to its value at rest. The lowest free memory there was 11160 B, so that load did not use up the memory.

- Host test `tests/test_espasyncws_accept_patch.py`, on the whole real `AsyncTCP.cpp`. It runs three versions: the old one, the old one with only ADR-393, and both patches. The second one must show the event for a deleted client, the client that stays behind and the lost place. The third one must leave nothing behind and must not call a callback twice.
- `tests/test_asynctcp_accept_patch.py`: the steps of the patch and the check on the content.
- The host test has no real tasks, so it cannot prove the order of the lwIP task and `async_tcp`. That part was read in the source; the bench is the check.
- Bench, OTGW32 (OpenTherm Gateway with an ESP32-S3) without extra memory: the load of TASK-3230 and the recovery test of ADR-393.
- Bench, early break: 80 connections that are broken at once (the script in report 128), before and after this change, with the free memory after a quiet period. First write down the normal spread of free memory. The old build must lose memory here; if it does not, the test shows nothing.
- Measure the size of the event and the free memory with the page and telnet open, before and after.

## Alternatives Considered

### A. Update AsyncTCP to 3.6.1

This repairs the first two faults with code that upstream maintains. Not chosen now, for four reasons:

- The third fault stays.
- 3.6.0 is a large rebuild of 2026-11-13, and 3.6.1 followed a day later.
- It makes the client of a new connection with `std::make_shared` (`AsyncTCP.cpp:2292` in 3.6.1). Without memory that raises the error that restarts the gateway, in the task of lwIP. That is the kind of restart that ADR-393 repairs. The main branch has repaired this after 3.6.1 (pull request 137, merged 2026-12-21), but no release has it yet.
- ESPAsyncWebServer has to move with it, which is too much just before 2.0.0.

After 2.0.0 the update can replace repairs 2 and 3. It then needs its own task and a look at the third point above. The section "When this patch can go" says what stays.

### B. Take only the new `abort()` of 3.5.0

It repairs the first fault by running the callbacks inside `abort()`. Rejected: they then run in the task that calls `abort()`. Our main loop does that when memory is nearly gone (`emergencyHeapRecovery()`), and the callbacks belong to `async_tcp`.

### C. Delete the client in `tcp_error()` when it was never handled

It avoids making a request object for a connection that is already gone. Rejected: `tcp_error()` runs under the lock of lwIP, and the destructor needs that lock.

### D. Only ADR-393

Rejected: it exchanges a restart for the use of freed memory.

### E. Do nothing, also not ADR-393

Rejected: one new connection can restart the gateway, and early breaks use up memory until a restart.

## Consequences

**Benefits**

- A refused connection no longer leaves an event for a deleted object.
- A connection that breaks early no longer costs memory until a restart (196 B by calculation; 14440 B was measured for 80 attempts on the old build).
- The places of a broken connection always come back.

**Trade-offs**

- One extra event per accepted connection: 40 B by calculation, plus what the allocator adds. It is freed with the connection.
- A connection is also refused when only the reserve does not fit.
- For a connection that broke early the web server briefly makes a request object and deletes it again.
- More code of our own in a library. An update needs a new check.

**Risks and mitigations**

- *A callback now sees a client without a connection more often.* That was already possible when a connection broke while its event was being handled. The places in our web server and telnet code that run on a new connection were read on 2026-12-24. They only store the client and set callbacks, or ask for an address, which is then empty.
- *A mistake in the order of the two tasks.* `tcp_error()`, `tcp_accept()` and the cleanup in the destructor all run under the lock of lwIP, so they cannot overlap. The queue and the list of reserves have one lock, always taken after that of lwIP.

## When this patch can go

The parts end at different versions, so an update does not remove the whole patch.

| Part | Can go at |
|---|---|
| 1. The reserved event "connection broken" | Not yet in a release. 3.6.1 and the main branch (read 2026-12-24) still only write a log line when there is no memory. Pull request 138, an open draft, reports a broken connection without asking for memory. This part can go with the first release that contains it or something equal. |
| 2. The cleanup in the destructor | AsyncTCP 3.5.0 or later, which removes the waiting events in its own way |
| 3. The event "new connection" stays in the queue | AsyncTCP 3.6.0 or later |

At an update to 3.6.0 or later parts 2 and 3 go. Part 1 is written again for the new code, unless upstream has repaired it by then.

## Can this explain things we have seen?

Possible, not shown. The second fault takes memory away without a crash, and a browser that reloads a page can cause it. No measurement on our units connects it to a case.

## Related Decisions

- ADR-232: the way to patch AsyncTCP and the upstream repair below this one. Amended.
- ADR-393: refuses a connection without memory. Amended: not without this record.
- ADR-295: breaks connections off when memory is nearly gone. Their "connection broken" events now always arrive.
- ADR-301: another patch, in the web server library.
- ADR-394: another change on the side of lwIP, for a new request on a port that was just closed.

## References

- TASK-3235, TASK-3230 (the load test).
- `scripts/patches/asynctcp-3.4.10-error-event-reserve.patch`, `scripts/asynctcp_patch.py`.
- AsyncTCP 3.4.10 with 7befe25, `src/AsyncTCP.cpp`: `_remove_events_for_client()`, `tcp_error()`, `_tcp_close_api()`, `_tcp_abort_api()`, `~AsyncClient()`, `tcp_accept()`.
- lwIP `src/core/tcp.c`, `tcp_abandon()`.
- <https://github.com/ESP32Async/AsyncTCP/pull/118> and <https://github.com/ESP32Async/AsyncTCP/issues/128>.
