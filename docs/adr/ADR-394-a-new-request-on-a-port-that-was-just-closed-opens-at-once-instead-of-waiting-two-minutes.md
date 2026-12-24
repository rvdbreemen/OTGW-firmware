---
id: "ADR-394"
title: "A new request on a port that was just closed opens at once instead of waiting two minutes"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-149"
  - "ADR-188"
  - "ADR-189"
  - "ADR-225"
  - "ADR-240"
  - "ADR-397"
topics:
  - "network"
  - "web-server"
aliases:
  - "TIME-WAIT"
  - "reused source port"
  - "page request hangs"
components:
  - "web server accept path"
  - "Platform library"
symbols:
  - "raw_new_ip_type"
  - "tcp_tw_pcbs"
  - "tcp_next_iss"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-394 A new request on a port that was just closed opens at once instead of waiting two minutes

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3812"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' He gave this in advance and did not read this text. For the repair in 2.0.0 he answered 'Ja, in 2.0.0 (Recommended)', interactive about 09:04; that question described alternative A, the technique changed after it. The coordinator read this text in full and agreed, 2026-12-24 09:22"
    changed_via: adr-kit lifecycle
```

## Context

A request to the web page of the gateway sometimes gets no connection and hangs, 12 s in our test. This happens when the computer uses a port number that it used shortly before.

**Why.** The gateway closes a web connection first. The side that closes first remembers the pair of addresses and ports for a while, a state called TIME-WAIT. In our build that takes 120 s. The standard for TCP (Transmission Control Protocol), RFC 9293, asks for this wait, so that late packets of the old connection cannot disturb a new one. When a new request arrives on the same pair in that time, lwIP, the network code of the framework, only confirms it and opens nothing (`tcp_in.c:755-790`). The computer keeps waiting.

**Evidence.** On 2026-12-24 a test unit with beta.813 got requests on a port chosen on purpose:

| Test | Result |
|---|---|
| Same port again after 5, 30 or 90 s | 4 of 4 without a connection, each time |
| Same port again after 150 s | 4 of 4 good |
| 4, 8 or 12 other connections in between | 5 of 5 without a connection, each time |
| 15 or more other connections in between | 5 of 5 good, each time |
| New ports at the same moments | 65 of 65 good |

The number of connections matters because the gateway holds at most 16, the remembered ones included. A new one then pushes out the oldest.

**How often.** Under heavy load 8 of 11,396 requests failed this way or in a way that looks the same. Without load it was 5 of 3,600 on one unit and 0 of 3,600 on another. So it is rare, but a user sees a page that does not load.

**What the standard allows.** RFC 9293, section 3.6.1 (MAY-2), lets a new request open the connection again at once, under two conditions about the sequence numbers. lwIP does not do this, and the framework contains lwIP as a prebuilt library.

## Decision

The firmware sees each TCP packet just before lwIP handles it, and forgets the finished connection when a really new request arrives for the same pair.

lwIP has a public way to do this: a raw listener for one protocol (`raw_new_ip_type`). lwIP calls it before its own TCP code, for IPv4 (`ip4.c:767`) and for IPv6 (`ip6.c:1075`). The gateway probe already uses such a listener for ping (`platform_esp32.h`). Our function removes the finished connection and hands the packet back, and lwIP then answers it like any other new request.

**What a user notices.** A page request on a port that was just used connects at once. Nothing else changes.

## Decision Contract

### Must

- Remove a finished connection only when all of these are true:
  1. The packet asks for a new connection: the flag SYN (synchronise) is set, and the flags ACK (acknowledge), RST (reset) and FIN (finish) are not.
  2. A connection in `tcp_tw_pcbs` has the same two addresses and the same two ports.
  3. The gateway listens on that local port.
  4. The sequence number of the packet is above the last one received (`rcv_nxt`), compared with `TCP_SEQ_GT` so that wrapping goes well.
  5. Our own next start number (`tcp_next_iss()`) is above the last one we sent (`snd_nxt`).
- In every other case change nothing, so lwIP does what it does today.
- Check that the first buffer holds the whole IP header and TCP header before reading them.
- Return 0, so that lwIP always handles the packet itself.
- Remove with `tcp_abort()`. For a finished connection it only takes the entry off the list and frees it. lwIP does the same when it needs room (`tcp_kill_timewait()`).
- Register the listener once, after the network has started, under the lwIP core lock. When that fails, the gateway works as it does today.
- Count three things: opened again, refused because of the number of the client, and refused because of our own number.

### Must Not

- Take the lwIP core lock in the function. It runs in the lwIP task, which already holds that lock.
- Write a log line or ask for memory in the function.
- Move `p->payload` or change the packet.
- Shorten the wait for connections that get no new request.

### Exceptions

- None.

### Verification

- Host test on the real function. A higher number opens; a lower number, a packet without SYN, a SYN with ACK, a port without a listener and an own number that is too low all change nothing. Also a header split over two buffers, numbers that wrap, and IPv6.
- Test bench with the port chosen on purpose, waits from 0.3 to 90 s, and 0 to 12 connections in between: red without the change. With it, every reuse with a higher number connects.
- In that run at most 5 % of the reuses may have a lower number. Above that the work stops, and this decision is looked at again.
- During that run the connection to MQTT (Message Queuing Telemetry Transport) and the one on port 25238 stay up.

## Does a computer use a higher number?

The repair works only when it does. Measured on 2026-12-24 with a small server that closes first, and 12 ports that were used again after 0.3 to 30 s:

| Client | Used again | Higher | Lower |
|---|---|---|---|
| Windows 11 | 72 | 72 | 0 |
| Linux 6.6 | 72 | 72 | 0 |

**Longer waits, by calculation.** In that run the number of Linux rose by about 15.6 million per second. A number counts as higher as long as it is less than 2,147 million ahead. Linux gets there after about 137 s, and the gateway remembers a connection for 120 s. So it fits, with little room to spare. Windows rose by about 0.26 million per second, so it stays far below that limit.

**Not measured:** macOS, iPhone, Android, and several devices behind one address, such as a proxy. In that last group a lower number is possible. Such a request then hangs as it does today, and the counter shows it.

## Alternatives Considered

### A. Forget finished connections sooner

Once per second, drop the connections on port 80 that finished more than a few seconds ago. About 10 lines, and up to 3,840 B of memory comes back sooner. Rejected: the standard asks for the wait (MUST-13), and a request within those seconds still hangs until the computer tries again. In the data 6 of the 7 failures with few connections in between came within 0.3 to 2.1 s.

### B. Put our own function in front of `tcp_input()` with a linker option

`--wrap=tcp_input` reaches the same place. It would work with the library of today. Rejected: after an update of the library it can stop working without any error, so it needs its own check in every build. The raw listener is a public part of lwIP.

### C. Change lwIP itself

An own copy of `tcp_in.c`, in the way ADR-225 does it for a small file. Rejected: that file has 2,230 lines and changes with every update of the framework. A shorter wait for all connections is a setting of the prebuilt library, which we do not rebuild, and it has the drawback of A.

### D. Do nothing

Rejected: the cause is known and proven, and the repair is small.

## Consequences

**Benefits**

- A request on a port that was just used no longer hangs, for clients that use a higher number.
- No patch on a library and no linker option.

**Trade-offs**

- Our function runs for every incoming TCP packet. For a packet that is not a new request it only checks lengths and flags.
- One listener object in memory, less than 100 B (estimate).

**Risks and mitigations**

- *An old, delayed request opens a connection.* RFC 9293 asks to go back to TIME-WAIT in that case. We cannot, because the entry is gone. The computer then answers with a reset, and the new entry goes away. Rule 4 already refuses an old request with a lower number.
- *A late packet of the old connection arrives.* It falls outside the numbers of the new connection, by rules 4 and 5, and lwIP does not accept its data.
- *A damaged or forged request removes an entry.* Our function runs before lwIP checks the TCP checksum. The only effect is that one finished connection is forgotten sooner. lwIP still drops a damaged packet.
- *An update of the framework changes the order in lwIP.* The run on the test bench shows it, and the counter "opened again" stays at 0.

## What this does not explain

- One failure had 267 connections in between, so this cause does not fit there.
- Requests to the health page that stopped after 3 s.
- Why a test unit stopped answering altogether (TASK-3704).

## Conflict check, 2026-12-24

No conflict found with an Accepted decision.

- ADR-149 accepts the limit of 16 connections, and that limit stays.
- ADR-188 and ADR-240 count connections in `tcp_active_pcbs`. A finished connection is not in that list, so the count does not change.
- ADR-189 and ADR-295 break off connections that are still active. This decision touches only finished ones.
- No file in `docs/adr` has another rule about TIME-WAIT.
- Open branches: all were searched for changes in this area (`tcp_tw_pcbs`, `tcp_input`, raw listeners, the length of the wait). Only the 1.x line has a ping listener of its own, for another chip.

## Related Decisions

- ADR-149: the limit of 16 connections.
- ADR-188 and ADR-240: which web connections count.
- ADR-189: when the firmware breaks off a web connection.
- ADR-225: why the framework is not rebuilt.

## References

- TASK-3812 (this change) and TASK-3704 (the silence that led to it).
- RFC 9293, section 3.6.1: MUST-13 and MAY-2. RFC 1337: the risks of ending TIME-WAIT early.
- esp-lwip at commit `fd432e4e`, the version in our framework (ESP-IDF `9bb7aa84fe`): `tcp_in.c`, `tcp.c`, `raw.c`, `ip4.c`, `ip6.c`.
- `src/libraries/Platform/src/platform_esp32.h`: the ping listener of the gateway probe, with its lock rules.
