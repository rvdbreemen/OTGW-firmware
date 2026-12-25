---
id: "ADR-387"
title: "Unused parts of libraries are left out of the image with small stubs or checked patches"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-225"
  - "ADR-232"
  - "ADR-301"
  - "ADR-370"
  - "ADR-390"
  - "ADR-392"
  - "ADR-393"
  - "ADR-402"
topics:
  - "firmware size"
  - "libraries"
  - "build"
components:
  - "Build"
symbols:
  - "ip4_napt"
  - "WiFiManager"
  - "SHA1Builder"
  - "functexcept"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-387 Unused parts of libraries are left out of the image with small stubs or checked patches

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
    reason: "Robert van den Breemen, interactive 2026-12-24 02:16 in the coordinator session: 'ADR-387 (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: PPP (Point-to-Point Protocol, for modems); NAPT (Network Address and Port Translation); USB (Universal Serial Bus); I2C (the bus for the display and the watchdog).

The firmware image is almost full: beta.783 has 2,342,640 B and the build fails above 2,376,335 B. A good part of it is library code that the gateway never uses. The linker keeps it because another part of the same library refers to it.

Most of these libraries come prebuilt, so a setting in our build does not reach them. Rebuilding them was rejected in ADR-225. That ADR replaced one library file by our own copy, tied to one library version. ADR-232 and ADR-301 patch libraries that are built from source, with a check on the exact file.

Robert, interactive, 2026-12-24 02:05 (2026-12-24T01:05:36Z), approved a list of 20 safe items, with the tasks TASK-3746, TASK-3748 and TASK-3749: "Ja, na RC2 in 2.0.0 (Recommended)". Seven of these items leave out library code.

## Decision

Library code that the firmware never uses may be left out of the image, in one of two ways.

1. **A stub, for prebuilt libraries and the Arduino core.** A stub is a small function of our own with the same name that does nothing or answers "not supported". The linker then no longer needs the original. All stubs stand in one file, each with a comment that says who calls it and why the answer is safe.
2. **A checked patch, for libraries that are built from source.** It goes through `scripts/patch_pio_libs.py` as in ADR-232.

| Part that goes | Way | Task |
|---|---|---|
| PPP, SmartConfig, network provisioning | stub | TASK-3746 |
| NAPT, sharing an internet connection through the access point | stub | TASK-3746 |
| I2C slave driver; the gateway is always the master | stub | TASK-3802 |
| Text and classes behind the C++ errors that nobody catches | own function that stops the program | TASK-3802 |
| Pages of the setup network that are in no menu: `/info`, `/param`, `/paramsave`, `/erase`, `/update`, `/u`, `/restart` | patch | TASK-3800 |
| A second SHA-1 for the WebSocket handshake; the one of mbedTLS stays | patch | TASK-3800 |

A later part needs its own task with the same proof, not a new ADR, as long as no user loses a function.

**What a user notices.** Nothing, with one exception. The setup network has an upload page and a restart page that are in no menu. They disappear. Robert was told this before he approved each of them. A restart still goes through the normal web page or by taking the power off. Leaving out the upload page also closes a way to upload firmware without a password: the setup network has none (`networkStuff.ino:540`). The access point that opens when the stored WiFi is out of reach is another network; it has a password (`networkStuff.ino:599`) and runs our own web server, not the pages of WiFiManager.

## Decision Contract

### Must

- Tie every stub and every patch to the exact library version. Another version stops the build.
- Show in the linker map that the part is gone, and put its symbol on the list of forbidden symbols of ADR-390.
- Give a stub an answer that its callers can handle, and name those callers in the comment.
- Keep `__throw_bad_alloc` and `__throw_bad_array_new_length` as real C++ errors: the WebSocket code catches them.

### Must Not

- Leave out code that the firmware uses, also when it is used rarely. The login code of the web page and the code for the password of our access point stay.
- Rebuild the prebuilt libraries (ADR-225).
- Edit files in the shared PlatformIO folder.

### Exceptions

- None.

### Verification

- The size of the image before and after, on the same commit.
- WiFi connect and reconnect, the setup portal, Ethernet, the display and the external watchdog on the bench.
- An error that nobody catches still ends in a restart, and prints one line first.

## Alternatives Considered

- **A. Rebuild the libraries without these parts.** Rejected in ADR-225: a separate toolchain folder and a new source of differences between computers.
- **B. Replace WiFiManager by our own portal.** Saves more, but it is the only way in for a new user. Not in this round.
- **C. Do nothing.** Rejected: there is 33.7 KB left, and the image grew 59.9 KB between beta.521 and beta.777.

## Consequences

**Benefits**

- About 59 KB less, calculated (24.8 + 3.5 + 4.5 + 7.8 + 13.0 + 5.4). The real number will be lower and is measured per task.
- Fewer pages on the open setup network. ADR-370 names pages here from which a DIYLESS board may not come back; they go too.

**Trade-offs**

- Every update of a library asks for a new look at the stubs and patches.
- After an error that nobody catches, the text on USB no longer names the kind of error.

**Risks and mitigations**

- *Risk*: a library calls a stub in a case that nobody saw. *Mitigation*: the callers are looked up in the linker map and the source, and one stub per part can go back.

## Open Questions

- [x] 1. Robert: accept this text? Answered interactive, 2026-12-24 01:16 UTC: "ADR-387 (Recommended)". On `/restart`, the same dialog: "Ja, ook weg (Recommended)".

## Related Decisions

- **ADR-225**: the same idea for one file; its version check is the example.
- **ADR-232 and ADR-301**: the way of patching.
- **ADR-370**: its list of hidden pages becomes shorter.
- **ADR-390**: keeps the parts out.

## Enforcement

Guideline-level (ADR-080) until the tasks land. The version check stops the build, and the forbidden symbols of ADR-390 stop a part that comes back.

## References

- `OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md` (local), items A2, A4, A6, A7 and A8.
- `WiFiManager.cpp:648-659`, `AsyncWebSocket.cpp:1476`, `webSocketStuff.ino:547`.
- TASK-3746, TASK-3800, TASK-3802.
