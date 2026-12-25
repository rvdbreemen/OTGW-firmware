---
id: "ADR-404"
title: "A cable that is put back after it was judged dead also gets the restart before the emergency network (amends ADR-400)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-364"
  - "ADR-400"
topics:
  - "ethernet"
  - "restart"
  - "setup-portal"
  - "dead-link-supervisor"
aliases:
  - "cable replugged after a dead verdict"
  - "TASK-3851"
components:
  - "Recovery of the cable while it is not in use"
symbols:
  - "ethHoldUpdate"
  - "ethRestartFirst"
  - "ethHeldAttemptGivesUp"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-404 A cable that is put back after it was judged dead also gets the restart before the emergency network (amends ADR-400)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert chose the repair for 2.0.0 on 2026-12-25 at 08:19 (Taak voor 2.0.0), in the coordinator session; this record writes it down"
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, 2026-12-25 08:19 (2026-12-25T07:19:59Z), on this gap in the restart rules: 'Taak voor 2.0.0'. For the text itself: typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' The coordinator read the text in full at 44ca7626e."
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Side effect added under Benefits, rule unchanged: the emergency network no longer opens for a few seconds when the cable gets an address. From the host test of TASK-3851."
    changed_via: "edit by otgw-architect"
```

## Context

The OTGW32 (OpenTherm Gateway with an ESP32-S3) can use a network cable. When that cable has a link but carries no traffic for several checks, the gateway judges it dead. With a stored WiFi network it then leaves the cable, tries WiFi, and does not go back to the cable until somebody pulls it out and puts it back (ADR-364). When two WiFi attempts fail, about 60 s later, it restarts.

ADR-400 has a second rule for a cable that was out for a moment and comes back without an address: reset of the network chip, one restart, and only then the emergency network (the setup portal or the access point of the gateway). Point 1 of ADR-400 leaves out a cable that was judged dead, because ADR-364 has its own steps for that.

**The gap.** Agent otgw-dev found it by reading. Somebody pulls the cable and puts it back within that minute, the stored WiFi network cannot be reached, and the cable gets no address:

- putting it back ends the steps of ADR-364, so its restart no longer comes;
- the gateway still remembers that it left the cable as dead, so ADR-400 does not apply either.

The emergency network opens and the chip is reset after 60 s, then every 15 minutes. When the reset does not help and the chip looks good, no restart follows. The cable stays unused until somebody restarts the gateway or WiFi comes back. The boiler and the thermostat go on.

It is rare. But pulling the cable and putting it back is exactly what a person does when the network is gone.

## Decision

A cable that was judged dead and is put back counts from that moment as any other cable that was out, so ADR-400 applies to it.

**Decision Maker:** Robert van den Breemen, interactive in the coordinator session, 2026-12-25 08:19 (2026-12-25T07:19:59Z), to the question about this gap in the restart rules: "Taak voor 2.0.0" (task for 2.0.0). How it is repaired is a choice by Agent: Claude (otgw-architect).

Point 1 of ADR-400 said: the gateway has left the cable, and not because the cable was judged dead. It now says: the gateway has left the cable, and when the cable was judged dead, it was put back since then.

Everything else in ADR-400 stays: the other conditions of point 1, the order, the times, the limit of 3 restarts, and no second restart without a cable that worked in between.

## Decision Contract

### Must

- End the exception in the same place where the hold on the cable ends, so that one of the two rules always applies.
- Start the 2 and the 3 minutes of ADR-400 at that moment, also when the cable was out so shortly that no check saw it.
- Keep the restart of ADR-364 for a cable that nobody touched.

### Must Not

- Restart twice for one verdict: when the cable was put back, only ADR-400 may restart.
- Restart a gateway that has WiFi, or a cable that has an address.

### Exceptions

- A plug that makes bad contact looks the same as a cable that is put back. Then ADR-400 applies too, with its limit of 3.

## Alternatives Considered

### A. Change nothing

Offered to Robert, not chosen. The gateway can then stay off the cable until somebody restarts it.

### B. Let the restart of ADR-364 go on after the cable was put back

Not chosen. It would restart about 60 s after the verdict, perhaps seconds after the cable came back, when a working cable has had no time to get an address.

### C. Drop the exception for a dead cable altogether

Not chosen. Two rules would then ask for a restart for the same cable, each with its own clock.

## Consequences

**Benefits**

- After a dead verdict there is always one rule that leads to a restart, as long as the limit allows it.
- A cable that is put back and does get an address no longer opens the emergency network for a few seconds first. In the simulation the old code opened it for 5 s.
- No new timer, setting or text for the user.

**Trade-offs**

- The restart comes about 2 to 3 minutes after the cable was put back, not 60 s after the verdict.
- The emergency network opens later in this case, as ADR-400 accepted for the others.
- A router that needs more than about 2 minutes to hand out an address costs one needless restart, as in ADR-400.

**Risks and mitigations**

- *Risk:* the restart does not help. That it repairs a silent cable is not proven. *Mitigation:* the emergency network opens after it.
- *Risk:* the case is only tested on a simulation, because the test bench has no cable. *Mitigation:* the test runs the functions of the firmware itself, on the old and the new code.

## Related Decisions

- ADR-400: point 1 is amended, the rest stays.
- ADR-364: its steps for a dead cable stay. They end when the cable is put back, as before.
- ADR-382 and ADR-386: the chip reset without an address, and a device on the emergency network that holds the restart back. Unchanged.

## References

- TASK-3851.
- `src/OTGW-firmware/Ethernet.ino`: `ethHoldUpdate()`, `ethHoldWireAndUseWiFi()`, `loopEthernet()`.
- `src/OTGW-firmware/networkStuff.ino`: `linkProbeFollowTransport()`, `ethHeldAttemptGivesUp()`, `ethRestartFirst()`.
- `src/OTGW-firmware/EthChipReset.h`: `EthAwayWatch`, `ethAwayTrack()`.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The host test of TASK-3851 checks the rule.
