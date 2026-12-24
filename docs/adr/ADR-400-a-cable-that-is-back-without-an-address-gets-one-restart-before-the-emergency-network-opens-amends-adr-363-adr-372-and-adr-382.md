---
id: "ADR-400"
title: "A cable that is back without an address gets one restart before the emergency network opens (amends ADR-363, ADR-372 and ADR-382)"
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
  - "ADR-372"
  - "ADR-382"
  - "ADR-386"
topics:
  - "ethernet"
  - "restart"
  - "setup-portal"
  - "dead-link-supervisor"
aliases:
  - "restart before the emergency network"
  - "cable back without address"
components:
  - "Recovery of the cable while it is not in use"
symbols:
  - "ethAwayPoll"
  - "ethAwayEnded"
  - "ethAwayMayRestart"
  - "wifiStartPortalInstead"
  - "startAPFallback"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-400 A cable that is back without an address gets one restart before the emergency network opens (amends ADR-363, ADR-372 and ADR-382)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert typed the order on 2026-12-24 at 19:31, in the coordinator session; this record writes it down"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, 2026-12-24 20:06 (2026-12-24T19:06:33Z): 'Ja, zo bouwen (Recommended)'. The question named the order (chip reset after 1 minute, restart after 2 to 3 minutes, then the emergency network), that the gateway is often out of reach until the restart, and one needless restart when a router needs more than 2 minutes; the option said that a cable that is really out gets no restart. Point 1 to 6, the exception and the times were put to Robert at 19:45. The coordinator read the text in full at 84df28079."
    changed_via: adr-kit lifecycle
```

## Context

The OTGW32 (OpenTherm Gateway with an ESP32-S3) can use a network cable. When it has no network it opens a network of its own, so that a user can still reach it. In this record "emergency network" means both forms: the setup portal (no WiFi network stored) and the access point (a stored WiFi network that is out of reach).

A cable that goes silent while it is in use already gets a restart first (ADR-364, ADR-372). One case has the other order: the cable was out for a moment, is back in, and gets no address. The gateway has then left the cable. Today it does this:

- the emergency network opens, also when the cable is already back;
- after 60 s without an address the network chip is reset (ADR-382);
- when that does not help and the chip looks good, nothing more follows than a new try every 15 minutes. ADR-382 forbids a restart there.

A cable that stays silent after it was out for a moment has been seen in the field. The cause is not proven, and nobody has seen the steps of ADR-382 on hardware yet.

## Decision

When the cable has worked since the last start, is back in and gets no address, the gateway first resets the network chip, then restarts once, and only after that restart opens the emergency network.

**Decision Maker:** Robert van den Breemen, typed in the coordinator session on 2026-12-24. 19:27: "Als het netwerk stil valt, is een reboot niet een optie die we moeten proberen?" 19:28: "Ipv het noodnetwerk gelijk te starten." 19:31: "Ik wil dat je reboot voordat je het nood netwerk aanzet." (I want you to reboot before you switch on the emergency network.) The conditions, the times and the exceptions below are choices by Agent: Claude (otgw-architect). The coordinator put the order, the times, both drawbacks and the exception for a cable that is out to Robert, who answered, interactive, 20:06: "Ja, zo bouwen (Recommended)" (yes, build it like this).

**Two additions, 2026-12-24.** Agent otgw-dev found by reading that the first text restarts for nothing in two cases: a short WiFi drop hours after the cable came back, and a cable that keeps dropping for a moment. The rule for WiFi that was up for 60 s (Must) and the 60 s without an address before a restart without a reset (point 4) repair that. Robert approved both, with the price of one needless restart in a rare case, by Discord DM (direct message) 1585744993467760731, 20:44: "Ja op alle drie" (yes to all three; the third was a criterion of the task). The reason of its own and the rule about the mark of ADR-211 follow from the decision and are choices by Agent: Claude (otgw-architect).

1. **When.** All of these are true:
   - the gateway has left the cable, and not because the cable was judged dead (that case has its own steps in ADR-364);
   - the cable has had an address since the last start;
   - the link is up. While our own chip reset runs, after it left the driver stopped, and while the restart is due, the link counts as up, because the reset itself makes it drop;
   - WiFi is not connected;
   - a restart is allowed: fewer than 3 in the count of ADR-364, and not a board that hangs after a software restart (`restartNeedsPowerCut()`).
2. **The emergency network waits.** Right before it opens, the gateway looks at point 1. While that holds, the emergency network stays closed. A stored WiFi network is still tried all that time, as Robert chose for ADR-364. The wait ends in one of these ways:

   | What happens | What follows |
   |---|---|
   | The cable gets an address | back to the cable by the existing rule (30 s of steady link and an address). Not back after 3 minutes: the emergency network opens |
   | WiFi connects | the gateway uses WiFi |
   | The cable is out: two checks in a row without a link, not by our own reset | the emergency network opens |
   | No restart is possible any more | the emergency network opens |
   | Still no address | the restart of point 4 |
3. **Chip reset.** After 60 s with a link and without an address, as in ADR-382. Not shorter: some switches pass no traffic in the first 30 s after a cable is put in, and the address comes only after that. No reset starts later than 2 minutes after the link came back, counted as under Must.
4. **Restart.** As soon as the reset has failed, also when the chip looks good, but only when that reset began while point 1 held. When no reset could start, for whatever reason, the restart comes without it, after 3 minutes counted in the same way, and only when no address was seen in the last 60 s. If one was seen, the emergency network opens at 3 minutes; when the address then stays away for 60 s, the restart still comes, unless a device is on the emergency network. A reset that still runs at that moment ends first; it takes about 1 minute at most. Without an address only: with one, nothing restarts. The restart counts in the count of ADR-364.
5. **After the restart.** Still no address: the emergency network opens by the normal start rules, and no restart follows for this reason. Point 1 is then false, because the cable has had no address since that start. So this cannot repeat itself without a cable that worked in between, and then the limit of 3 still holds.
6. **A device on the emergency network** still holds the restart back, now or in the last 60 s (ADR-386).

### Named exception: a cable that is really out

No link means no restart. The emergency network opens as today: without a stored WiFi network 5 to 10 s after the loss (ADR-363 point 2), with one after about 1 minute of trying. A restart cannot repair a cable that is not there.

**What follows from it:** a cable that is out for 10 s or longer has already opened the setup portal when it comes back. The gateway leaves it open until the restart, about 2 minutes later. Closing it would only take away the one way to reach the gateway. Robert accepted this exception with the answer of 20:06.

### What the user can reach while it waits

| | From the return of the cable to the restart | After the restart, still no address |
|---|---|---|
| How long | about 2 minutes, at most a little over 3. Longer while a device is on the emergency network, or when the cable keeps dropping: then the emergency network opens at 3 minutes | the setup portal opens 5 to 15 s into the start; the access point about 1 minute later than that |
| Web page, MQTT, telnet, port 25238 | not reachable | not reachable over the cable |
| Emergency network | only when it was already open | reachable |
| Heating | thermostat, boiler and SAT (Smart Autotune Thermostat) go on; values that come in over MQTT stand still | the restart itself interrupts it for about half a minute |

The times are calculated from the code, not measured.

## Decision Contract

### Must

- Ask the conditions of point 1 in one function, used by both places that open the emergency network and by the restart. When they differ, the gateway can wait for a restart that never comes.
- Remember in working memory that the cable has had an address. A restart must clear it: point 5 depends on that.
- Count the 2 and the 3 minutes from the moment the link came back or, when that is later, from the end of the last WiFi connection that was up at every check for 60 s. A shorter WiFi connection does not start them again. The price: WiFi that has just connected and drops for a moment within its first 60 s, more than 3 minutes after the cable came back, costs one needless restart. A link that is down at one check, or by our own reset, does not start them again.
- Look again right before the restart whether there is an address or WiFi.
- Write the record of ADR-364 before the restart, inside its limit of writes per start.
- Give this restart its own reason, so that a field report shows which rule asked for it, and do not write the mark of ADR-211: the next start would then skip the emergency network.
- Write one log line when the emergency network waits, and one with the reason when it opens.

### Must Not

- Restart while the link is down and the registers of the chip are good (ADR-372 stays).
- Hold back the emergency network when no restart can follow.
- Restart for a cable that has had no address since the last start. A cable to a network without DHCP (Dynamic Host Configuration Protocol, which hands out addresses) looks exactly like that.
- Add a general check that restarts a silent gateway. That is not part of 2.0.0.

### Exceptions

- A cable that is really out: see above.
- A start without an address, for example after a power cut with a slow router: the emergency network opens as today. The gateway has just started, so another restart adds nothing.
- With a fixed address the cable always counts as having one. The gateway then goes back to the cable, and the rules of ADR-364 and ADR-372 hold.
- With the setting `wifinoportal` and a stored WiFi network no access point opens at all. The restart of point 4 does come.

### Verification

Nothing has been built or run yet. The host tests use the real code; the first four must fail on the code of 3ede088df.

- Cable out 40 s and back, no address, stored WiFi out of reach: no access point, a chip reset after 60 s, one restart, and the access point after that restart.
- Cable out 20 s and back, nothing stored: the portal opens while the cable is out, and the restart comes about 2 minutes after its return.
- The cable is judged unstable (three losses in 30 s) with the link up and no address: no portal before the restart.
- Low memory, so no chip reset: the restart comes at 3 minutes. Memory back at 2.5 minutes: no late reset, the same restart.
- After the restart no address for 24 simulated hours: no further restart.
- WiFi attempts run out while the chip reset runs, and after a reset that left the driver stopped: no access point before the restart. Red on a version that takes the link as it reads.
- The address comes back while the emergency network waits: it does not open, and the gateway is back on the cable. With a link that keeps dropping: it opens after 3 minutes.
- Cable stays out: emergency network at the times of today, no restart.
- Address or WiFi comes back during the wait, also just before the restart: no restart.
- WiFi drops for 5 s, hours after the cable came back without an address: no restart, also when a chip reset ends during that drop.
- WiFi that connects for 10 s every 2 minutes: the clocks go on, and the restart comes at the first check after 3 minutes at which WiFi is not connected.
- A link that keeps dropping, with an address in between, for some simulated hours: never more restarts than the count of ADR-364 allows, and the emergency network is open after that.
- Count at 3, or a board that may not restart: the emergency network opens at once.
- A device on the portal: the restart waits until 60 s after it has left.
- Field: a tester on a public beta with this change pulls the cable for 10 s and for 1 minute, and the counters are read back. Our test bench has no gateway with a cable.

## Alternatives Considered

### A. Keep the emergency network open and restart later

The first advice of the architect: open as today, restart after 5 minutes without an address. Not chosen: Robert wants the restart first. It would have spared most gateways a restart when only the router restarts. Waiting 5 minutes was offered to Robert again at 20:06 and not chosen.

### B. Restart at once, without the chip reset

Saves about a minute. Not chosen: the reset can repair the cable without stopping the heating control.

### C. Restart also for a cable that is out

Not chosen: it repairs nothing, and it interrupts the heating control for a loose plug. Offered to Robert at 20:06 ("Altijd herstarten") and not chosen.

### D. Change nothing

Not chosen: the gateway stays off the cable until somebody restarts it.

## Consequences

**Benefits**

- A gateway that does not get back on the cable tries a restart by itself, without a person.
- The emergency network opens only when a restart did not help, or when the cable is out.

**Trade-offs**

- **A router that restarts can now cause one needless restart of the gateway.** Its ports often come up before it hands out addresses. When that takes longer than about 2 minutes, the gateway restarts once and the heating control stops for about half a minute.
- For 2 to 3 minutes there may be no way to reach the gateway at all, where today the access point would open after 1 minute.

**Risks and mitigations**

- *Risk:* the restart does not help either. That it repairs this fault is not proven: the chip gets a reset but keeps its power, and in the field a gateway has come back after its power was off, without a plain restart being tried first. *Mitigation:* it comes once, and then the emergency network opens.
- *Risk:* the emergency network never opens because the gateway keeps waiting. *Mitigation:* it waits only while a restart can follow, and the wait ends a little over 3 minutes after the link came back at the latest. While a device holds the restart back, that device is already on the emergency network.
- *Risk:* a loose plug that makes contact now and then causes more restarts. *Mitigation:* the limit of 3, which clears only after an hour of a working cable.

## Related Decisions

- ADR-363: point 2 and point 3. The emergency network waits when the link is up again without an address.
- ADR-372: its rule against a restart after a failed reset with a good chip no longer holds when the gateway has left the cable and point 1 is true.
- ADR-382: section 1 point 6 ("nothing more. No restart") and the Must Not "No restart while the driver runs and the registers are good" get this one exception.
- ADR-364: the count and its limit do not change, and neither do its steps for a cable in use. Point 5 step 3 named two cases for a restart; ADR-372 and ADR-382 added cases, and this is one more. Point 5 step 4 says that with a stored WiFi network no access point opens after such a restart. In the code that is no longer so: since TASK-3618 the skip mark of ADR-211 is only cleared and logged (`wifiSkipPortalDecide()`), and the access point opens after two failed attempts. Point 5 of this record relies on that.
- ADR-386: a device on the emergency network holds the restart back, unchanged.
- ADR-399: a gateway without memory, another fault.

## References

- TASK-3740 (reset of the network chip and the field reports).
- `src/OTGW-firmware/networkStuff.ino`, lines of 3ede088df: 1781 (the portal opens), 1835 to 1838 (the access point opens), 1486 and 1537 (when a restart is allowed off the cable).
- `src/OTGW-firmware/EthChipReset.h`: `ethAwayWantsReset()`. `src/OTGW-firmware/Ethernet.ino`: `loopEthernet()`, `ethLeaveLostWire()`.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The host tests above check the rule.
