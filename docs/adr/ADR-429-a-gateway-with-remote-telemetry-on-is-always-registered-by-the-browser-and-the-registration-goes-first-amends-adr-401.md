---
id: "ADR-429"
title: "A gateway with remote telemetry on is always registered by the browser, and the registration goes first (amends ADR-401)"
status: "Accepted"
date: "2026-12-27"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-299"
  - "ADR-302"
  - "ADR-401"
  - "ADR-415"
  - "ADR-431"
  - "ADR-442"
topics:
  - "web-ui"
  - "privacy"
  - "remote-telemetry"
  - "registration"
aliases:
  - "telemetry on means registered"
components:
  - "Web UI registration"
  - "Web UI remote telemetry"
symbols:
  - "regByTel"
  - "telOnFirst"
  - "regNoteAdd"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-429 A gateway with remote telemetry on is always registered by the browser, and the registration goes first (amends ADR-401)

## Status

Accepted, 2026-12-27.

## Status History

```yaml
status_history:
  - date: 2026-12-27
    status: Proposed
    changed_by: "Agent: Claude (otgw-webui)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-27
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert accepted it, interactive in the coordinator session on 2026-12-27 at 13:06 (2026-12-27T12:06:10Z): 'Accepteren (Recommended)'. The question named four disadvantages: who said no earlier reads only afterwards what was sent, and the privacy law has not been assessed; a new Yes is needed when the server does not answer and the page is closed within 12 s; the server learns later that telemetry is off; and its answer stays yes when the page is closed before a correction. After a correction of the third, that the server never learns it when the own choice is off as well, at 13:13 (2026-12-27T12:13:45Z): 'Ja, blijft staan (Recommended)'. The other option, one last report when telemetry goes off, was not chosen. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
```

## Context

Registration (ADR-401) and remote telemetry (ADR-299) are two switches that never change each other. A gateway in use registers only after the user answers a card. So a gateway can send recordings while nobody knows that it exists, or with which hardware.

Robert decided on 2026-12-27, in the coordinator session, interactive unless the table says typed:

| Time | His words | What it decides |
|---|---|---|
| 10:39 | Typed (dictated): "Nee, de Younes moet altijd via de browser registreren, ongeacht wat er vervolgens met Remote wordt ingesteld dus registratie gaat via de browser Remote deletie. Als dat aangezet wordt dan doet de fee nog wat registratie en uploaden van data." We read "Younes" as "units" and "Remote deletie" as "remote telemetry". | Only the browser registers, never the gateway |
| 10:39 | "Telemetry aan = registreren (Recommended)" | Telemetry on means registered |
| 10:54 | "Doorgaan, registratie bij bezoek (Recommended)" | A gateway that had telemetry on keeps uploading; it registers when somebody opens the page |
| 11:05 | "Toch registreren" | Also after the user had turned the registration off; the option said that this goes against an earlier no |
| 11:05 | "Nee, upload blijft" | A missing registration never stops the upload |
| 11:05 | "Automatisch, zoals besproken" | Without a button, with the rounded location and the board details |
| 11:12 | "Ja, telkens weer" | At every later visit as well; the option said that the switch then has no effect and must be hidden or locked |
| 11:16 | "Ja, éénmalig melden (Recommended)" | After an automatic registration the page says once what was sent and how to stop it |

## Decision

While remote telemetry is on, the browser registers the gateway by itself, whatever the user's own choice for the registration is; turning telemetry on in the page sends the registration first.

**Decision Maker:** Robert van den Breemen, 2026-12-27, with the words above. Points 3, 5 and 6 are worked out by otgw-webui from those words.

1. **Telemetry on means registered.** The page sends the registration at the next visit and after each firmware update, also when the user never answered or had turned it off. The upload of recordings does not wait for it.
2. **Registration first.** A Yes to telemetry, in the setup wizard, at the question on top of the page and in Settings, sends the registration and then turns telemetry on. The line beside the answers says so before the user chooses. This report also goes out when this firmware version was registered before, because the answer about telemetry has changed.
3. **The server may be away.** The page waits at most 12 seconds for the registration. Then it turns telemetry on anyway, says that the registration has not been sent yet, and keeps trying as ADR-415 says. When the gateway refuses telemetry after a sent registration, the page says that only the registration worked, and one more report corrects the answer about telemetry on the server, also when the own choice is off.
4. **The switch is locked** and shows on while telemetry is on. Its text says why, and that turning telemetry off gives the choice back.
5. **The own choice is not changed.** It stays on the gateway as the user left it. With telemetry off it counts again: off stays off. In the wizard no choice is stored when telemetry is on, because there was none.
6. **One message.** After a registration that nobody pressed a button for, a message on the page lists what was sent and how to stop it. It stays until the user presses OK, and comes once per gateway ID in a browser. There is no message when the user had just said Yes, because the text was beside the button.

What is sent, the ID, how long it is kept and the server do not change (ADR-401).

## What this changes in ADR-401

Only for a gateway with remote telemetry on:

- Point 1 and the rule "Send nothing before the user has pressed the button of the step or the card" no longer hold. The user has pressed Yes for telemetry, but for a gateway that had it on before, that Yes did not name the registration.
- Point 4, "The two switches never change each other", no longer holds for the effect. The stored choices still do not change each other.
- "Off stays off" no longer holds.

For a gateway with telemetry off ADR-401 stays as it is.

## Decision Contract

### Must

- Send the registration before the request that turns telemetry on, or first wait 12 seconds for it.
- Say beside every Yes to telemetry that it also registers, and what is sent.
- Keep the stored choice for the registration as it is when telemetry goes on or off.

### Must Not

- Send the registration from the gateway.
- Register a gateway that has telemetry off without the user's own choice.
- Stop the upload because a registration is missing, or hold it back longer than the 12 seconds of point 3.
- Treat the answer about telemetry on the server as the current consent.

### Exceptions

- A board without PSRAM has no remote telemetry, so ADR-401 holds there without a change.

### Verification

Guideline-level (ADR-080): no gate of its own. `tests/webui/registration-telemetry-3913.test.mjs` tests all points in a browser against a fake gateway and a fake server.

## Alternatives Considered

- **Leave the two switches apart (ADR-401).** Every report follows a choice for that report. Replaced by Robert's decision: the maker must know which gateways send recordings.
- **Ask a gateway that already has telemetry on.** Respects an earlier no. Not chosen by Robert ("Automatisch, zoals besproken"); the message afterwards takes its place.
- **Turn the stored registration choice on together with telemetry.** One flag to look at. Not chosen: after telemetry goes off, the earlier no would be lost and the browser would keep reporting.
- **One last report when telemetry goes off.** The answer on the server would then be right. Not chosen by Robert: something would be sent after the user chose off.
- **Let the gateway register.** It would also reach gateways whose page nobody opens. Not chosen by Robert.

## Consequences

**Benefits**

- Every gateway that sends recordings is known, with its board and firmware, as soon as somebody opens its page.
- One choice instead of two for who wants to help.

**Trade-offs**

- A user who had turned the registration off on purpose is registered anyway while telemetry is on. The rounded location and the board details go out before that user reads the message. The release notes must say this.
- Who wants telemetry without a registration can no longer have that.
- A gateway whose page nobody opens is still not registered.
- When the server does not answer and the user closes the page within those 12 seconds, telemetry stays off and the user has to say Yes again.
- Turning telemetry off is not reported by itself: as in ADR-401 the server gets the new answer with the next report. When the user's own choice for the registration is off, no next report follows, so the server keeps the answer that telemetry is on. Nothing may therefore treat that field as the current consent; the setting on the gateway decides whether recordings are sent.
- The correction of point 3 goes out only while the page is open. When the user closes the page before that, the server keeps the answer that telemetry is on until the next report; with the own choice off there is none, unless telemetry goes on again.
- Whether this fits the privacy law has not been assessed.

**Risks and mitigations**

- *Risk:* a user turns off only the registration and thinks that nothing is sent. *Mitigation:* the switch is locked, and the texts about off and about removal name both switches.
- *Risk:* the message is missed, or shown again in another browser. *Mitigation:* it stays until OK; a second browser shows it only when that browser sends a report itself.

## Open Questions

None.

## Related Decisions

- **ADR-401**: amended, see above.
- **ADR-299**: the question about telemetry and its versioned text do not change; the line about the registration stands beside that text.
- **ADR-415**: its attempts after a failure hold here too.

## References

- TASK-3913.
- `src/OTGW-firmware/data/v2.js`: `regByTel()`, `telOnFirst()`, `regNoteAdd()`, `telRegLine()`.
