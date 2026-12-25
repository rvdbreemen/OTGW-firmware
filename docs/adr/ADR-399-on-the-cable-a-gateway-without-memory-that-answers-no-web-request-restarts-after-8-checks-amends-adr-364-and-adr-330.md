---
id: "ADR-399"
title: "On the cable, a gateway without memory that answers no web request restarts after 8 checks (amends ADR-364 and ADR-330)"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-330"
  - "ADR-364"
  - "ADR-372"
  - "ADR-403"
topics:
  - "ethernet"
  - "memory"
  - "restart"
  - "dead-link-supervisor"
aliases:
  - "app starved on the wire"
  - "cable out of memory"
components:
  - "Dead-link supervisor of the active transport"
symbols:
  - "wifiLinkProbeTick"
  - "linkAppJudged"
  - "ethDeadRestart"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-399 On the cable, a gateway without memory that answers no web request restarts after 8 checks (amends ADR-364 and ADR-330)

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Robert chose the restart for the cable, interactive, 2026-12-24 18:54; this record writes it down"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, 2026-12-24 18:54 (2026-12-24T17:54:55Z), on what a gateway on the cable must do when it is out of memory: 'Herstart na 8 minuten (Recommended)'. For the text itself: typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator read it in full at 201417c6a and approved it, 2026-12-24 19:11."
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Text only: a note that ADR-403 amends this record, after Robert's choice of 2026-12-25 07:35"
    changed_via: "edit by otgw-architect"
```

## Context

The OTGW32 (OpenTherm Gateway with an ESP32-S3) can use a network cable. The gateway checks its network once a minute. After 8 failed checks in a row it starts a repair. ADR-364 describes this for the cable, ADR-330 adds a rule for a gateway that has almost no memory left: web requests come in, nothing is answered, and yet the router answers ping. Then the network is fine and the gateway itself is stuck.

ADR-364 point 2 says that the rule of ADR-330 will also hold for the cable, with the repair steps for a dead cable: first a reset of the network chip (ADR-372), then WiFi or a restart. Those steps do not fit here:

- The cable works, because the web requests arrive over it. A switch to WiFi leaves a cable that is fine.
- A reset of the chip closes connections, and that gives back only what they hold. It does not help when something else holds the memory. When the router answers after the reset, the count starts again at 0. The gateway can then repeat this every 8 minutes and never reach the restart.

TASK-2038 builds the rule of ADR-330 for WiFi only. On the cable nothing happens yet, so such a gateway stays unreachable until somebody restarts it.

All of this was found by reading the code. No report of this fault on a cable is known; the test behind ADR-330 was on WiFi.

## Decision

When the cable is in use, the gateway has almost no memory and 8 checks in a row show web requests without one answer, the gateway restarts, without a chip reset and without a switch to WiFi.

**Decision Maker:** Robert van den Breemen, interactive in the coordinator session, 2026-12-24 18:54. The question was what a gateway on the cable must do when its memory is so full that it answers no web request. The answer: "Herstart na 8 minuten (Recommended)" (restart after 8 minutes). The option said: at most 3 times in a row, reachable again after it, and about half a minute without a gateway. The details below are choices by Agent: Claude (otgw-architect).

**Amended by ADR-403 (2026-12-25).** In point 1 a web request counts only when the gateway cannot send values over MQTT at that check, and a request that the web server refused for lack of memory counts too.

1. **A stuck check.** Once a minute, at the moment of the normal check, all of these must be true:
   - the cable is the active network and the check is armed (the router has answered before, ADR-364 point 2);
   - the largest free block of memory is under 4096 B;
   - a web request (REST) came in during the last 120 s;
   - in those 120 s nothing was finished: no web request answered, no MQTT message handled, no byte received on port 25238.
2. **What counts as an answer.** The answer must have been sent and not be cut off by the time limit for its confirmation. Each connection keeps that for itself, so two connections that time out together both count as unanswered.
3. **A count of its own.** Every stuck check adds 1. Any other check sets the count to 0: a request was answered, there is memory again, or no request came in. So the count stops when the user closes the page. It is not the count of missed pings, because with little memory that one also rises while requests are answered.
4. **At 8: restart.** First the record of ADR-364 point 4 is written, with a step number of its own (4). Then the gateway restarts with the text "Ethernet: app starved, no progress".
5. **At most 3 times.** The restart counts in the existing count of the cable. That count goes back to 0 after an hour of a working cable, and a stuck check starts that hour again. After the third restart the gateway writes the record once, with step 0 (nothing), and does nothing more for this fault. A board that hangs after a software restart (`restartNeedsPowerCut()`) does the same from the first time: it never restarts by this rule.
6. **The ping rules wait.** While memory is that low and web requests come in, the check does not judge the cable by ping. So no chip reset or WiFi switch starts from the 8 missed pings, also not after the third restart. The count of missed pings is then 0. When the requests stop, the rules of ADR-364 and ADR-372 start again from 0. The two fast triggers of ADR-372 stay as they are: wrong chip registers, and a cable on which nothing comes in. The second does not fit this fault, because web requests are coming in.
7. **WiFi does not change.** There ADR-330 holds: connect again first, then a restart.

**When it happens.** The first stuck check comes 2 to 3 minutes after the last answer, and the eighth 7 minutes later. So the restart comes about 9 to 10 minutes after the last answer, and 8 checks after the first sign.

**What a user notices.** The page does not react for about 10 minutes and then works again (not in the cases under Exceptions). During the restart there is no gateway for about half a minute, and the thermostat and boiler do not talk through it. SAT (Smart Autotune Thermostat) sends nothing in the first 60 s after a start. A gateway that nobody asks for a page never restarts by this rule.

## Decision Contract

### Must

- Judge this in one place, once per minute that is due, before `wifiLinkProbeTick()` takes one of its exits (network thread slow, no router address, memory too low for a ping, normal ping). An answered extra probe and the end of a chip reset add nothing and clear nothing.
- Set the count to 0 when the active network changes and when the check is disarmed.
- Use the same test for "almost no memory" and "nothing finished" as WiFi, so there is one rule for both.
- Write the record before the restart.
- Change the text of `step` in `docs/api/openapi.yaml`: 4 is new, and 0 also covers point 5.

### Must Not

- Restart because of this rule when no web request came in during the last 120 s.
- Count "MQTT is connected" or a request that only arrived as an answer.
- Store the router address for the next boot (`g_rtcEthDead.gateway`). It marks a cable that was judged dead, and this cable works.
- Hold the cable, switch to WiFi or open the setup portal because of this rule.

### Exceptions

- A router that never answered ping or ARP does not arm the check. Such a gateway does nothing, as today.
- A gateway without memory that gets only MQTT is not covered, as in ADR-330.
- When MQTT messages are still handled, or bytes come in on port 25238, at least every 2 minutes, there is no restart, although the page stays dead. Also as in ADR-330: the gateway still does part of its work.
- **A request that is refused too early is not seen.** The time of a request is noted in `processAPI()`. With even less memory the web server refuses the connection before that (ADR-393), or the request breaks off while it is read. When that happens to every request for 2 minutes, this rule sees no requests and the count goes to 0. The ping rules then decide, so a reset of the chip and its repeat are still possible there. WiFi has the same gap in TASK-2038. The bench must show whether requests still get through at that point; this record does not widen what counts as a request.

### Verification

None of this has been built or run yet. The host tests use the real code, and each has a changed version that must fail.

- 8 stuck checks: one restart, no chip reset, no WiFi, with and without stored WiFi. 7 checks: nothing.
- Low memory all the time, an answer at check 7, then none: no restart at check 8, and a restart only after 8 new stuck checks.
- 7 stuck checks, then no more requests and unanswered pings: nothing at the next check; the ping rules start from 0.
- Two connections that time out together: neither counts as an answer.
- An answered extra probe, or a chip reset that ends, between two checks: the count stays the same.
- The third restart is the last. After it: one record, no chip reset, no WiFi. The hour does not run during stuck checks.
- Without requests, silent cable and low memory: the steps of ADR-364 and ADR-372 as today. With enough memory: nothing changes.
- WiFi: the tests of TASK-2038 stay green.
- At the limit, and on a board that may not restart: one record with step 0.
- Bench: a unit with a network cable, the key `H` that holds memory, once with a client that asks for a page and once without. The first restarts with the text of point 4, the second does not. Write down whether the requests still reach `processAPI()` with the memory held.

## Alternatives Considered

### A. First reset the network chip, restart 8 minutes later

Offered to Robert, not chosen. It takes twice as long, and the reset probably gives back too little memory. Its success would also have to be kept from clearing the count.

### B. Do nothing on the cable

Offered to Robert, not chosen. The gateway stays unreachable until somebody restarts it.

### C. Keep the steps of ADR-364

Not chosen: the endless repeat, or a switch away from a cable that works.

### D. Use the count of missed pings, as on WiFi

Not chosen. With little memory every check adds to that count, also when requests are answered. On WiFi the first step is only a new connection. Here it is a restart, and that could then come 2 minutes after a good answer.

## Consequences

**Benefits**

- A gateway on the cable that is stuck by a lack of memory comes back by itself.
- A cable that works is not left, and the chip is not reset without a reason.

**Trade-offs**

- A restart interrupts the heating control for a short time, also when only the web page was stuck.
- One more count and one more step number in the record.
- After the third restart within the hour the gateway stays stuck until memory comes back or somebody restarts it.

**Risks and mitigations**

- *Risk:* the memory runs out again after each restart. *Mitigation:* the limit of 3. When more than an hour of normal work lies in between, the count is 0 again and a restart follows every time, as in ADR-364.
- *Risk:* a program that keeps asking for data causes the restart while the heating works well. *Mitigation:* 8 checks in a row without one answer, and only under 4096 B. MQTT messages that are handled also stop it.

## Related Decisions

- ADR-364: the check and the steps for the cable. Amended in point 2 (the rule of ADR-330 gets its own step) and point 5 (no chip reset, no WiFi for this case).
- ADR-330: the rule for a gateway without memory. Amended: on the cable there is no first step before the restart, and the count is separate.
- ADR-372: the reset of the network chip. It does not start from this rule.
- ADR-258 and ADR-261: the limit of 4096 B.

## References

- TASK-2038 (the WiFi part), and the change on the cable that follows it.
- `src/OTGW-firmware/networkStuff.ino`: `wifiLinkProbeTick()`, `handleWifiProbeVerdict()`, `wifiProbeStarvedDead()`, `ethResetEnded()`, `ethDeadRestart()`.
- `src/OTGW-firmware/LinkDeadRecord.h`: the step numbers. `docs/api/openapi.yaml`: the text of `step`.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The host tests above check the rule.
