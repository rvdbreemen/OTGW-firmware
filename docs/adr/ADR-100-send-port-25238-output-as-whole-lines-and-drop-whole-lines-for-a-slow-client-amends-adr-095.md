---
id: "ADR-100"
title: "Send port 25238 output as whole lines and drop whole lines for a slow client (amends ADR-095)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: true
verified_in:
  - "tests/test_simpletelnet_whole_lines.py"
supersedes: []
superseded_by: null
related:
  - "ADR-095"
  - "ADR-097"
  - "ADR-101"
topics:
  - "port-25238"
  - "serial-bridge"
  - "slow-client"
aliases:
  - "glued lines"
  - "half lines on port 25238"
  - "pyotgw parse error"
components:
  - "PIC-to-client direction of the port 25238 serial bridge"
symbols:
  - "writeWholeLines"
  - "OTGW_PASSTHRU_CHUNK"
context_scope: "selective"
format: "madr"
---

<!-- markdownlint-disable MD025 -->

# ADR-100 Send port 25238 output as whole lines and drop whole lines for a slow client (amends ADR-095)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (lane-1x)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 2026-12-25 about 09:36, passed on by The Boss: 'Ja, na de architect (Recommended)'; otgw-architect read e411c54d3 and advised to accept"
    changed_via: adr-kit lifecycle
```

## Context and Problem Statement

Port 25238 passes the serial output of the PIC (the microcontroller on the
gateway board) to network clients such as OTmonitor and pyotgw. ADR-095 decided
that every byte is forwarded as it is read, that collected bytes are flushed
before the serial reader returns, and that no byte waits for a line end.

A slow client breaks that. When its TCP send buffer is full, the network stack
takes only a part of a chunk. The rest was dropped, so the client got half a line
with the next line glued to it. GH #715 reports such lines with pyotgw. In the
host test the old path gives `MM:CH: 1`. A line also arrives from the serial port
in several pieces, so cutting each chunk at a line end was not enough: a client
could still take the first piece and miss the second.

ADR-095 does not say what may be lost when a client cannot keep up.

## Decision Drivers

* A client that parses lines must never see two half lines as one line.
* A prompt or binary answer without a line end must still reach the client.
* The main loop must not wait long for one slow client.
* RAM on the ESP8266 is scarce, so no send queue per client.

## Considered Options

* **Option A: collect one line, send it in one write, drop whole lines.**
* **Option B: keep ADR-095 as it is** and accept half lines for a slow client.
* **Option C: a send queue per client.**

## Decision Outcome

Chosen option: **Option A**, because it removes the glued lines with one shared
buffer of 130 bytes. Robert chose it on 2026-12-18 at 20:17 UTC: "3. Alleen
pauzeren en hele regels laten vallen in 1.7.12", and moved it to 1.8.0 at 20:26
UTC ("Ik wil alles in 1.8.0").

This amends ADR-095 for the PIC-to-client direction only:

1. Bytes are collected in SimpleTelnet up to a line feed and sent in one write.
   They may outlive one call of the serial reader.
2. The wait is bounded. Text without a line end goes out when 20 ms passed
   without a new byte (`SIMPLETELNET_LINE_IDLE_MS`). A line longer than 128 bytes
   goes out in parts (`SIMPLETELNET_TX_LINE_LEN`).
3. A client that cannot take a line loses that whole line. The other client is
   not affected by the loss.
4. When a client already holds the first part of a line and cannot take the rest,
   the line is cut and closed with CR LF before the next line. This happens with a
   line longer than 128 bytes, and when the TCP stack takes only a part of a line.
   It is the only case in which the firmware adds bytes.
5. A client that takes nothing for 10 seconds is disconnected
   (`SIMPLETELNET_STALL_MS`).

These lines of the ADR-095 contract no longer hold as written:

* Must: "Flush any coalescing buffer before the serial reader returns". Replaced by
  the limit of 20 ms without a new byte.
* Must Not: "Gate a forwarded byte on the arrival of a line terminator". A byte may
  now wait for one, within that limit.
* Must Not: "Hold coalesced bytes in state that survives the serial reader". The
  line buffer in SimpleTelnet does.
* The field check that reads arrive in the middle of a line.

The rest of ADR-095 stands: no byte that is sent is changed, a line that the
parser rejects still goes to the client, and parsing stays separate from
transport. The client-to-PIC direction (ADR-097) does not change.

### Confirmation

`tests/test_simpletelnet_whole_lines.py` compiles the real SimpleTelnet with a
stub client: the old write path gives glued lines, the new one only whole lines.
On a gateway, port 25238 ran for 10 minutes with one normal client and one that
had stopped reading: the normal client got no broken line and the other one was
disconnected. The pyotgw error of GH #715 itself was not reproduced on our
gateway, not on 1.7.11 either.

## Decision Contract

### Must

* Send PIC output to port 25238 through `writeWholeLines()`.
* Call `OTGWstream.loop()` after `handleOTGW()` in the main loop, so that waiting
  serial bytes are added before the idle time is checked.

### Must Not

* Wait for a line end without the idle limit.
* Change, translate or remove a byte that is sent.

### Exceptions

* The CR LF that closes a cut line (point 4).

### Verification

* `tests/test_simpletelnet_whole_lines.py` and the Enforcement block below.

## Consequences

### Positive

* A slow client loses whole lines, which a line parser can handle.
* Fewer, larger TCP segments: one per line instead of one per piece.

### Negative

* Text without a line end arrives about 20 ms later than before.
* Binary data: a byte 0x0A counts as a line end. A slow client could lose bytes
  before this change too. New is that after a loss the CR LF of point 4 can end up
  in a binary stream, when the next bytes come within 20 ms. That client then gets
  two bytes the PIC never sent. A client that keeps up gets every byte unchanged.

## Pros and Cons of the Options

### Option A

* Good, because the client never sees two half lines as one line.
* Bad, because bytes can wait about 20 ms.

### Option B

* Good, because nothing changes.
* Bad, because the fault of GH #715 stays.

### Option C

* Good, because a short delay of a client loses nothing.
* Bad, because it costs RAM per client, and a client that stays slow still loses
  data once the queue is full.

## Open Questions

None.

## Related Decisions

* ADR-095: byte-transparent bridge. This ADR amends its rules on coalescing.
* ADR-097: two writers on port 25238, the other direction. Not changed.

## References

* TASK-3444, GH #715.
* `src/libraries/SimpleTelnet/src/SimpleTelnet_impl.tpp:272` (`writeWholeLines`)
  and `:286` (`_sendCollected`).
* `src/OTGW-firmware/OTGW-Core.ino:5102` and `:5154`,
  `src/OTGW-firmware/OTGW-firmware.ino:492`.

## Enforcement

```json
{
  "forbid_pattern": [],
  "forbid_import": [],
  "require_pattern": [
    {
      "pattern": "OTGWstream\\.writeWholeLines",
      "path_glob": "src/OTGW-firmware/OTGW-Core.ino",
      "message": "PIC output to port 25238 goes out as whole lines through writeWholeLines() (ADR-100)."
    }
  ],
  "llm_judge": false,
  "llm_judge_reason": "The named symbol is the whole gate; the semantic pass is off in this project (docs/adr/.adr-kit.json)."
}
```
