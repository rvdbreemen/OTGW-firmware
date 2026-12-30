---
id: "ADR-389"
title: "The image leaves out the error lines of the Arduino core and prints its own board lines directly (amends ADR-127, ADR-158 and ADR-201)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-127"
  - "ADR-158"
  - "ADR-159"
  - "ADR-168"
  - "ADR-201"
topics:
  - "firmware size"
  - "logging"
  - "usb console"
components:
  - "Build"
  - "Boot"
symbols:
  - "CORE_DEBUG_LEVEL"
  - "log_e"
  - "esp_rom_printf"
  - "__wrap_log_printf"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-389 The image leaves out the error lines of the Arduino core and prints its own board lines directly (amends ADR-127, ADR-158 and ADR-201)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Robert approved the work (see Context), not this text"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 02:16 in the coordinator session: 'ADR-389 (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: USB (Universal Serial Bus); MQTT (Message Queuing Telemetry Transport); PIC (the processor on the OTGW Classic that talks to the boiler); ESP-IDF (the base software of the chip maker).

The Arduino core holds 283 error texts with the code to print them on the USB console. Together they take about 30 KB of the image, calculated. It is the largest single item. A user sees them only with a USB cable and a terminal program.

`CORE_DEBUG_LEVEL=0` leaves them all out. The recovery program, safeboot, is already built that way.

Two useful lines of our own use the same function, `log_e`, and would disappear too:

- the result of the board detection (`OTGW-firmware.ino:425`). ADR-127, ADR-158 and ADR-201 name it as a way to see a wrong detection;
- "no display on the Classic I2C pins, found one on ..." (`OLED.ino:567`).

Robert, interactive, 2026-12-24 02:05 (2026-12-24T01:05:36Z): "Ja, weglaten (Recommended)". The question said what goes, what stays, and that we first print the board line ourselves.

## Decision

The normal image is built with `CORE_DEBUG_LEVEL=0`, and our own two lines are printed with `esp_rom_printf()`.

1. **Why that function.** `log_e` already ends in the same function in the chip (`esp32-hal-uart.c:1463`). The lines therefore take the same way as today: to USB, and not to the PIC on UART0 (ADR-168).
2. **The three ADRs.** Where ADR-127, ADR-158 and ADR-201 say that the detection result goes to the USB console with `log_e`, read `esp_rom_printf`. The text of the line stays, without the `[E]` part before it. `/bootdetect.log` does not change.
3. **The logging of ESP Insights.** The build adds a hook of that service around the print function, although we do not use the service. The flag alone removes that hook, so we add no function of our own and there is no separate size for it. *Changed on 2026-12-30:* this point first said that a small function of our own takes its place. In the image of 2.0.2-beta.11 (13bb59f) neither the hook (`__wrap_log_printf`) nor its library is left. Robert agreed in direct message 1587883635376263340 ("Q8. A.").

**What a user notices.** Lines such as "[E][Wire.cpp:...] ..." no longer appear on USB. Telnet, the web page, MQTT, our own messages, the text of a crash and the errors of the ESP-IDF libraries stay.

## Decision Contract

### Must

- Print the two lines ourselves in a commit before the flag.
- Use `esp_rom_printf()` for them, after the console has been moved away from UART0 as today.
- Say in the hardware page and the manual what USB still shows.

### Must Not

- Use `log_e` and the like for a message of our own that a user or a tester needs. It is silently left out.
- Write to UART0.

### Exceptions

- A bench build may set a higher level to look for a fault. It is not published.

### Verification

- Both lines on USB, on a Classic with an S3 module and on an OTGW32.
- No text of the form `[%6u][E]` in the image.
- An ESP-IDF error and a crash text still show on USB.
- The size before and after, for the flag and for the hook apart.

## Correction 2026-12-30 (TASK-3799)

The Decision text above is unchanged. Robert van den Breemen agreed on 2026-12-30 (DM 1587883635376263340, option A) to correct point 3.

- **Point 3 needs no code of our own.** With `CORE_DEBUG_LEVEL=0` nothing calls the print function of the core any more, so the linker leaves out the hook of ESP Insights and the rest of that library by itself. Measured on 2.0.2-beta.11+13bb59f: `__wrap_log_printf` and `esp_diag` are absent from the program file. A function of our own would only add code. The build that would have carried it, beta.12, was not made.
- **Measured size.** The flag makes the image 50,240 B smaller: 2,372,224 B for 2.0.2-beta.10+025e373 and 2,321,984 B for 2.0.2-beta.11+13bb59f, which is the same source plus this change. The calculated 29 KB counted the texts well, but too little of the code around them. The hook cannot be measured apart, because it leaves together with the flag.
- **When this changes.** A bench build with a higher level brings the hook back. That is harmless.

## Alternatives Considered

- **A. Shorten the texts and keep them.** Saves about 6 KB instead of 30.
- **B. Leave them out of stable versions only.** Rejected: the betas and release candidates have the larger image and reach the limit first.
- **C. Send them to telnet.** Rejected: it keeps the 30 KB.

## Consequences

**Benefits**

- About 29 KB less, calculated.

**Trade-offs**

- A fault in WiFi, I2C or the update code of the Arduino core, or in a library that uses the same function (our MQTT client is one), leaves no line on USB any more. For such a fault we need a bench build. ADR-159 already warned that a lower level hides every core error.

**Risks and mitigations**

- *Risk*: somebody uses `log_e` again for an important line. *Mitigation*: the Must Not above, and a check in `evaluate.py` that finds `log_e(` in our own source.

## Open Questions

- [x] 1. Robert: accept this text? Answered interactive, 2026-12-24 01:16 UTC: "ADR-389 (Recommended)".

## Related Decisions

- **ADR-127, ADR-158, ADR-201**: the function that prints the detection line is amended, nothing else.
- **ADR-159**: named the level as the switch for these lines; its own decision stays.
- **ADR-168**: the route of the console does not change.

## Enforcement

Guideline-level (ADR-080). TASK-3799 adds the check on `log_e(` to `evaluate.py`.

## References

- `OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md` (local), first row of group C and item A16.
- TASK-3799.
