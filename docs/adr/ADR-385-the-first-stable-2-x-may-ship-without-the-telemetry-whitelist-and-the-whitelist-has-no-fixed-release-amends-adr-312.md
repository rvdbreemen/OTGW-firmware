---
id: "ADR-385"
title: "The first stable 2.x may ship without the telemetry whitelist, and the whitelist has no fixed release (amends ADR-312)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-302"
  - "ADR-312"
  - "ADR-326"
  - "ADR-367"
topics:
  - "remote telemetry"
  - "privacy"
  - "consent text"
  - "debug text"
aliases:
  - "stable without the whitelist"
  - "telemetry whitelist term"
components:
  - "diagScrubAll"
  - "telemetry consent text"
symbols:
  - "diagScrubAll"
  - "diagScrubWord"
  - "diagScrubHostnames"
  - "CONSENT_VER_CURRENT"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-385 The first stable 2.x may ship without the telemetry whitelist, and the whitelist has no fixed release (amends ADR-312)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Robert chose the direction (three interactive answers, see Context), not this text"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 in the otgw-architect session: 'Accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: MQTT (Message Queuing Telemetry Transport); SAT (Smart Autotune Thermostat); IP (Internet Protocol); MAC (the hardware address of a network device); BLE (Bluetooth Low Energy).

Remote telemetry is off until the user says Yes. After a Yes the gateway also sends its diagnostic text. The firmware removes from that text what it knows: addresses, e-mail addresses, known names. Everything else passes. A whitelist would work the other way round: only known text leaves the gateway.

ADR-312 accepted the present filter for the beta releases only. Its condition 3 says that the whitelist "must be done before the first stable 2.x release". That work is TASK-3280 with TASK-3280.2; both are To Do.

Robert answered three questions about this, interactive:

| Answered (UTC) | Question | Answer |
|---|---|---|
| 2026-12-23 23:08 | May stable 2.0.0 ship without the list? Advice: list first | "Stable zonder lijst" |
| 2026-12-23 23:15 | Which release brings the list? Advice: 2.1.0 | "Geen vaste versie" |
| 2026-12-23 23:15 | A new consent text that names more of what can pass? Advice: yes | "Huidige tekst houden" |

The first option said that the consent text must be honest about the remaining risk. The third question then showed Robert which names still pass and what a new text would cost: everyone who said Yes is asked again and sends nothing until they answer. He kept the present text.

### What the filter does

Line numbers are at origin/dev 42fbf684a, in `src/OTGW-firmware/`. "Run" means: an invented line went through the real `diagScrubAll()` (`localRecording.h:506`), compiled for the computer on 2026-12-24. Nothing was run on a gateway, and no recording was searched.

| Text in a diagnostic line | Result | Source |
|---|---|---|
| IPv4, IPv6 and MAC address, e-mail address | removed | run; `localRecording.h:153`, `:193`, `:244` |
| Host name with an ending from a list of 25, such as `.com`, `.de`, `.local` | removed | run; `:290-303` |
| Wi-Fi name in use, MQTT broker, MQTT user, own topic prefix, time server, own host name | removed when 3 characters or longer | run for three of them; `RemoteTelemetryDevice.h:419`, `localRecording.h:223` |
| Host name with another ending, for example `.it`, or without a dot | **stays**, unless it is one of the names above | run |
| MQTT user name of one or two characters | **stays** | run; `localRecording.h:225` |
| Label the user gave a BLE sensor | **stays** | run; the line is `MQTTstuff.ino:4224` |
| Sensor serial number of 12 or 16 characters with only digits | **stays**; with a letter a to f it is removed | run; `localRecording.h:265` |
| Any other free text, such as a personal name or a phone number | **stays** | run |

The last row shows what the filter does with such text. It does not show that the firmware prints it.

The setting values are safer than the diagnostic text: a text value is sent only as "set" or "empty" (`localRecording.h:436`).

### What the consent text says today

`dlg_kept` in `data/v2.js:239`: "the diagnostic text is cleaned by pattern matching, which is not perfect. A name that the cleaning does not recognise, such as a host name with an unusual ending or a one- or two-letter MQTT user name, can still appear in a diagnostic line."

The text says that names can remain, and gives two examples. It does not name a sensor label or a host name without a dot. One statement in `dlg_masked` (`:241`) goes too far: it says that "the serial numbers of connected sensors" are removed, and one with only digits is not.

## Decision

Stable 2.x releases may ship with the present filter. The whitelist stays wanted work without a fixed release.

1. **Condition 3 of ADR-312 changes.**
   - Old: "A whitelist for the debug text stream (only known format strings and argument types leave the unit; free text never) is a follow-up task that must be done before the first stable 2.x release, and so before any rollout wider than the beta releases."
   - New: "A whitelist for the debug text stream (only known format strings and argument types leave the unit; free text never) is a follow-up task without a fixed release. No release waits for it."
2. **The accepted risk now also holds for stable releases.** Everywhere ADR-312 accepts it "for the beta releases" or "until the first stable 2.x", read: until the whitelist ships. This includes its Must and Must Not about a wider rollout.
3. **The answer to a port 25238 command** stays in the recording until the whitelist ships, as ADR-326 says. That can now be a long time.
4. **The consent text stays as it is**, with version 1. Nobody is asked again.
5. **Point 4 of ADR-367 ends.** It said that the term of the whitelist does not change.

The other conditions stay: telemetry is off until a Yes, a No in the dialog is final, data is deleted after 30 days or on request, and the text is shown before every Yes.

## Decision Contract

### Must

- Name the remaining risk in the known issues of the first stable 2.x release, with the rows marked "stays" above.
- Name the same rows in `docs/telemetry/field-list.md` and `docs/guides/remote-telemetry.md`.
- Raise the consent version when the consent text changes, or when a new kind of data is sent.

### Must Not

- Say in a release note, guide or support answer that all names are removed from the data.
- Add a diagnostic line that prints text typed by a user, unless that text is removed first.

### Exceptions

- None.

### Verification

- `tests/test_remote_telemetry_consent_scrub_drift.py` and `tests/test_remote_telemetry_scrub_vectors.py` keep guarding the present filter and text. They do not cover a sensor label or a serial number with only digits.
- The known issues of the release are read against this ADR in `/release-2x`.

## Alternatives Considered

- **A. Whitelist first.** The advice given to Robert, because ADR-312 promised it and it protects user data. Not chosen: stable would wait for large work that has not started.
- **B. No telemetry in stable until the whitelist exists.** No remaining risk, but no field data from stable users. Not chosen.
- **C. Fix the whitelist to 2.1.0 or 2.0.1.** Advice was 2.1.0. Not chosen. Without a release the work can keep moving back.
- **D. A consent text with more examples.** Advice was yes. Not chosen: everyone who said Yes would be asked again, and data would stop until they answer.

## Consequences

**Benefits**

- Stable 2.0.0 does not wait for TASK-3280 and TASK-3280.2.
- Users who said Yes keep sending data without a new question.

**Trade-offs**

- More people can say Yes while names can still pass the filter.
- The consent text gives fewer examples than we know of. The release notes and the guide have to fill that gap, and not every user reads them.

**Risks and mitigations**

- *Risk*: a name reaches the server. *Mitigation*: deletion after 30 days, or within 7 days on request. This limits the harm; it does not prevent it.
- *Risk*: the whitelist is never built. *Mitigation*: none in this ADR. Robert chose no term.
- *Risk*: the sentence about serial numbers is not fully true. *Mitigation*: the filter can be changed to match the sentence, without a new consent version. Robert approved a task for that in 2.0.0 (interactive, 2026-12-23 23:26 UTC): "Ja, in 2.0.0 (Recommended)".

## Open Questions

- [x] 1. Robert: accept this text? Answered interactive, 2026-12-23 23:26 UTC: "Accepteren (Recommended)".

## Related Decisions

- ADR-312: amended (condition 3 and every term tied to the first stable 2.x).
- ADR-302: decision 3 (what is never collected) and decision 8 (port 25238) keep the exceptions of ADR-312 and ADR-326, now also in stable releases.
- ADR-326: its end condition stays the whitelist.
- ADR-367: point 4 ends; the rest stays.
- ADR-299: off by default and a final No do not change.

## Enforcement

Guideline-level (ADR-080): whether a text is honest cannot be checked by a pattern. The two tests under Verification guard the link between the filter and the text.

## References

- TASK-3280 and TASK-3280.2 (the whitelist), TASK-3793 (serial numbers with only digits).
- `localRecording.h:153-303`, `:436`, `:506`; `RemoteTelemetryDevice.h:419`; `MQTTstuff.ino:32`, `:4224`; `RemoteTelemetryPolicy.h:368`; `data/v2.js:237-241`.
