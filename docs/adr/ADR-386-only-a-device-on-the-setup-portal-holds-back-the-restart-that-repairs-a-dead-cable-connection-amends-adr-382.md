---
id: "ADR-386"
title: "Only a device on the setup portal holds back the restart that repairs a dead cable connection (amends ADR-382)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-363"
  - "ADR-364"
  - "ADR-369"
  - "ADR-372"
  - "ADR-382"
  - "ADR-400"
topics:
  - "ethernet"
  - "setup portal"
  - "restart"
aliases:
  - "portal blocks restart"
components:
  - "Network"
symbols:
  - "ethAwayPoll"
  - "ethAwayMayRestart"
  - "loopWifiPortal"
  - "switchToWiFi"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-386 Only a device on the setup portal holds back the restart that repairs a dead cable connection (amends ADR-382)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Robert chose the direction (2026-12-23T23:43:18Z, see Context), not this text"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-24 in the coordinator session (2026-12-23T23:59:35Z): 'Accepteren, met 60 s (Recommended)'. Given on the text of commit b4e5a49b2. Added after it, without a change of the decision: the line about looking every 5 s and the wording of what is logged"
    changed_via: adr-kit lifecycle
```

## Context

This is about an OTGW32 on a network cable without a stored WiFi network.

The setup portal is the WiFi network that the gateway opens itself, with a page on which the user picks a WiFi network. When the cable goes away and no WiFi is stored, ADR-363 point 2 asks for that portal. The code does not do that yet: it opens nothing at run time until its own access point follows (TASK-3485 criterion 3).

ADR-382 section 1 point 7 gives a gateway whose network chip does not come back a counted restart, at most three. That restart waits while a device is connected to the access point "or the setup portal is open: somebody may be typing the WiFi password". The code does the same (`networkStuff.ino:1485`).

These two rules clash. The portal has no time limit (`networkStuff.ino`, `setConfigPortalTimeout(0)`), so without a stored WiFi it stays open for as long as the cable does not work. The restart that could repair the chip would then never come, also when nobody is there.

Robert decided on 2026-12-24, interactive at 00:43 (2026-12-23T23:43:18Z), on the question whether a gateway with a dead cable may restart itself while the portal is open: "Alleen bij verbonden apparaat (Recommended)". The option said that the gateway heals itself when nobody uses the portal, at most three times.

Line numbers are at 192fc9d45, in `src/OTGW-firmware/`. Everything here was read in the code. Nothing was run on a gateway.

## Decision

An open setup portal no longer holds back the counted restart. Only a device that is connected to the portal or the access point does.

1. **The new sentence in ADR-382 section 1 point 7.**
   - Old: "The restart does not run while a device is connected to the access point or the setup portal is open: somebody may be typing the WiFi password. It then waits until that has ended, and the registers are read again first."
   - New: "The restart does not run while a device is connected to the access point or the setup portal, or was connected in the last 60 seconds: somebody may be typing the WiFi password. It then waits until that has ended, and the registers are read again first."
2. **Why 60 seconds.** A phone can leave a network without internet for a moment, and it can lose the portal while the gateway tries the new password. Without this time the gateway would restart at that very moment. The architect proposed the 60 s as an estimate; it was not measured. Robert accepted it with this text.
3. **It holds for every portal**, also one that the user opened on purpose. The limit of three restarts and the other conditions of ADR-382 do not change.

### Clarifications of other decisions

These lines say how existing text is meant. They change no behaviour that was decided.

- **ADR-369, Must Not "Open the portal after our own web server has taken port 80".** This is about the start of the gateway. While it runs, the portal may open when the cable is lost, on one condition: our web server is closed first, so that port 80 is free.
- **ADR-372, section 3 and clarifications 1 and 3.** "The access point ADR-363 opens today" was the behaviour of the code at that time. As soon as criterion 3 of TASK-3485 is built, a gateway without a stored WiFi opens the setup portal there.
- **ADR-364 and the setting `wifinoportal`.** ADR-364 says that this setting opens no portal and no access point. That is about a gateway with a stored WiFi network. Without one the portal opens anyway, as it already does at the start (`startWiFi()`); otherwise nobody could reach the gateway. ADR-364 needs no change.
- **ADR-363 point 2, "after 5 s".** The cable is checked every 5 s and must be gone at two checks in a row. So the portal opens 5 to 10 s after the cable is lost.

## Decision Contract

### Must

- Ask the number of connected devices, not whether the portal is open.
- Start the 60 s again each time a connected device is seen.
- Close our own web server before the portal opens while the gateway runs, and log whether our web server has closed. The web server of the portal does not report whether it got port 80.
- Say in the manual that a gateway with a broken cable connection can restart up to three times while its portal is open and nobody uses it.

### Must Not

- Restart while a device is connected to the portal or the access point.
- Restart for a pulled cable while the network chip is good (ADR-372, ADR-382).
- Erase a stored WiFi network to open the portal.

### Exceptions

- A phone that joins the portal by itself and stays connected holds the restart back for as long as it stays. The gateway cannot see whether somebody is typing.
- The gateway looks for connected devices every 5 s, and not during a reset of the network chip. A device that joins and leaves between two looks is not seen.

### Verification

- Host test on the real code: portal open and no device for 60 s gives the restart; with a device it waits; a device that leaves and comes back within 60 s still holds it back; after three restarts no further one. The first case is red on the code of 192fc9d45.
- Host test: with a lost cable and no stored WiFi our web server closes before the portal opens.
- On a unit with a cable: pull it, open the portal page, save a network. The test bench has no such unit, so this needs a tester.

## Alternatives Considered

- **A. Keep the rule: an open portal always holds the restart back.** Rejected by Robert's choice: a gateway in an empty house would never repair itself.
- **B. Restart whether or not somebody is connected.** Rejected: it can throw a user out while they type the password, up to three times.
- **C. Give the portal a time limit.** Rejected: TASK-3618 removed that limit, because the gateway then kept restarting while nobody set it up.

## Consequences

**Benefits**

- A gateway without a stored WiFi can repair its network chip when nobody is there.
- One rule for the portal and the access point.

**Trade-offs**

- The portal can disappear for the length of a restart while a user is on the way to it. OpenTherm also stops for that time.
- The restart comes up to 60 s later than without the waiting time.

**Risks and mitigations**

- *Risk*: a user reads or types for longer than 60 s while the phone has left the network. *Mitigation*: at most three restarts, and the portal opens again after each one when the cable still does not work.
- *Risk*: the restart does not repair the chip. *Mitigation*: the limit of three, as in ADR-382.

## Open Questions

- [x] 1. Robert: accept this text, with the 60 seconds? Answered interactive, 2026-12-23 23:59 UTC: "Accepteren, met 60 s (Recommended)".

## Related Decisions

- ADR-382: section 1 point 7 is amended, the rest stays.
- ADR-363, ADR-364, ADR-369 and ADR-372: clarified as above.

## Enforcement

Guideline-level (ADR-080): the rule is about timing, which a text search cannot check. The host tests of TASK-3485 guard it.

## References

- TASK-3485 (criterion 3), TASK-3740 (the restart rule), TASK-3618 (the portal without a time limit), TASK-3339.
- `networkStuff.ino:1485`, `ethAwayPoll()`, `loopWifiPortal()`, `startWiFi()`; `Ethernet.ino:312`, `:547`; `EthChipReset.h:370-378`.
