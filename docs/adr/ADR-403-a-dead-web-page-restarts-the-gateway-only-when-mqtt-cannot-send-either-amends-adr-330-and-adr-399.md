---
id: "ADR-403"
title: "A dead web page restarts the gateway only when MQTT cannot send either (amends ADR-330 and ADR-399)"
status: "Accepted"
date: "2026-12-25"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-330"
  - "ADR-368"
  - "ADR-393"
  - "ADR-399"
topics:
  - "memory"
  - "restart"
  - "mqtt"
  - "dead-link-supervisor"
aliases:
  - "page and MQTT dead"
  - "refused web request"
  - "TASK-2038"
components:
  - "Dead-link supervisor of the active transport"
symbols:
  - "linkAppJudged"
  - "ethAppJudged"
  - "mqttHasRoom"
  - "otgw_asyncws_parse_refused"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-403 A dead web page restarts the gateway only when MQTT cannot send either (amends ADR-330 and ADR-399)

## Status

Accepted, 2026-12-25.

## Status History

```yaml
status_history:
  - date: 2026-12-25
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive in the coordinator session, 2026-12-25 07:35 (2026-12-25T06:35:10Z), on when a gateway without memory must restart: 'Pagina én MQTT kapot (Recommended)', and 07:42 (2026-12-25T06:42:05Z): 'Voor elk onbeantwoord verzoek (Recommended)'. For the text itself: typed 2026-12-24 02:37 (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' They did not read this text; the coordinator asked for the acceptance on 2026-12-25 07:43."
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Point 2 and the table corrected after otgw-dev read the code, status and rule unchanged: values also stop below 3072 B of free internal memory, and without PSRAM below 2048 B in one piece."
    changed_via: "edit by otgw-architect"
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Known limit added under Trade-offs, rule unchanged: free memory around 3072 B can give a new WiFi connection about every 8 minutes, never a restart. From the host test of TASK-2038."
    changed_via: "edit by otgw-architect"
```

## Context

When a gateway has almost no memory left, its web page can stay dead while the router still answers ping. ADR-330 then restarts the gateway on WiFi and ADR-399 on the network cable. Both do that when web requests come in, nothing is answered for 120 s, and this holds for 8 checks in a row (16 on WiFi, with a new WiFi connection after the first 8). A check comes once a minute.

**Two gaps showed up while building it (TASK-2038).**

1. *A refused request is not seen.* Below 2048 B in one piece the web server closes a connection while it reads the request (TASK-3285). Our code notes a request only after that. So the rule thinks nobody is asking, exactly when memory is lowest.
2. *A dead page does not mean a dead gateway.* Two runs of 30 minutes on 2026-12-25 held the memory of an Original OTGW (OpenTherm Gateway) with PSRAM (extra memory on the ESP32 module) at 4 to 6 kB. The web page answered 0 of 120 requests. In the same time the PIC (Peripheral Interface Controller, the chip that talks to the boiler) answered every setpoint command, and values reached the MQTT (Message Queuing Telemetry Transport) broker in 21 and 25 of 29 full minutes.

Counting every refused request would close the first gap, and would also restart the gateway of the second one, for a page that perhaps only a forgotten browser tab asks for.

**On a board without PSRAM** the firmware sends no values below 23808 B of free memory (`mqttHasRoom()`, ADR-368). With this little memory both the page and the values are then gone. This is from reading; no such board was measured.

## Decision

A web request without an answer, refused or not, counts against the gateway only when the gateway cannot send values over MQTT at that check.

**Decision Maker:** Robert van den Breemen, interactive in the coordinator session, 2026-12-25 07:35 (2026-12-25T06:35:10Z). The question began: with too little memory the web page can be dead while the gateway keeps controlling and sending values (measured: 0 of 120 page requests answered); when must the gateway restart itself? The answer: "Pagina én MQTT kapot (Recommended)" (page and MQTT both dead).

A second question at 07:42 (2026-12-25T06:42:05Z) named what follows for point 4: with 2 to 4 kB free in one piece the gateway restarts today while MQTT sends values, and it then no longer does. The answer: "Voor elk onbeantwoord verzoek (Recommended)" (for every request without an answer).

The details below are choices by Agent: Claude (otgw-architect).

1. **Asked for.** A web request came in during the last 120 s. A request that the web server refused for lack of memory counts too. The firmware reads the counter of the web server (`otgw_asyncws_parse_refused`) at the start of every pass of `loopWifi()`. A change is a request at that moment.
2. **MQTT cannot send.** At the check, one of these is true: MQTT is switched off, MQTT is not connected, or there is no memory for a value. There is no memory for a value when:
   - less than 3072 B of internal memory is free (`HEAP_CRITICAL`), with and without PSRAM: `canPublishMQTT()` then holds back the values;
   - or `mqttHasRoom(256, false)` says no. That is only possible without PSRAM. It now also says no when the largest piece is below 2048 B (`EMC_MIN_FREE_MEMORY`), because the MQTT library refuses every value there. So nothing is refused that went out before.
3. **Both are needed.** Only when 1 and 2 are both true does the rule of ADR-330 or ADR-399 look at this check. Otherwise the check is treated as one without web requests.
4. **It holds for every web request, not only for a refused one.** So the answer is the same at 1900 B and at 3000 B in one piece. Between 2048 and 4096 B, ADR-330 until now also restarted a gateway that was still sending.
5. **The rest stays.** The limit of 4096 B, the window of 120 s, 8 checks, the new WiFi connection first on WiFi, the restart at once on the cable, and at most 3 restarts. A web request that is answered, an MQTT message that comes in, or a byte on port 25238 in the last 120 s still counts as life and prevents the restart.

**What a user notices.** The gateway restarts by itself when the web page and MQTT both no longer work. When MQTT still sends, the page can stay away until memory comes back or somebody restarts the gateway.

| Gateway with almost no memory, page asked for and dead | Result |
|---|---|
| With PSRAM, MQTT connected, 3072 B or more free | No restart, values go on |
| With PSRAM, MQTT connected, less than 3072 B free | Restart |
| With PSRAM, MQTT off or not connected | Restart |
| Without PSRAM, MQTT connected, under 23808 B plus 256 B free | Restart |
| Without PSRAM, MQTT connected, enough free but in pieces of 2048 to 4095 B | No restart, there is still room for values |
| Without PSRAM, MQTT connected, enough free but in pieces below 2048 B | Restart |
| Any, an MQTT message comes in at least every 2 minutes | No restart |

## Decision Contract

### Must

- Keep one place that says "asked for, and MQTT cannot send", used for WiFi and for the cable.
- Give a refused request the time at which the change of the counter was seen, not the time of the check.
- Put the question "can MQTT send" in one function next to `mqttHasRoom()`. It uses the limits that exist and adds no new one. It does not call `canPublishMQTT()`, which counts a dropped value at every call.
- Say in the manual, in English and Dutch, that the page can stay dead while MQTT works.

### Must Not

- Count "MQTT is connected" as life. It only says that this rule has nothing to judge while values can go out.
- Change what counts as life (ADR-330 point 2).
- Restart because of a refused request when nobody asked in the last 120 s.

### Exceptions

- A connection that the web server refuses before it reads anything (ADR-393) is not in the counter. When that happens to every request, this rule still sees none.
- The counter also counts refused pages and pictures, not only REST requests. That is intended: somebody wants the page.
- "Connected" can be up to 2 minutes old. The MQTT client closes a silent connection after 120 s, and the count starts after that.

### Verification

None of this is built yet. Host tests on the real code, each with a changed version that must fail, for WiFi and for the cable:

- Only refused requests, MQTT off: action after the usual number of checks. Red on the code before this change.
- The same with MQTT connected and room to send: nothing, for 60 minutes.
- The same with MQTT connected and no room (no PSRAM): action. Also with 40000 B free in pieces of 1500 B.
- The same with PSRAM, MQTT connected and less than 3072 B free: action.
- Unanswered requests at 3000 B in one piece, MQTT connected and room to send: nothing. This turns the present test `test_only_connected_to_mqtt_is_no_progress` around for that case.
- MQTT comes back at check 7: the count on the cable starts again.
- Refused requests that stop after check 7, and one refused request every 110 s.
- Refused requests with an MQTT message every minute: nothing.
- No requests at all: nothing changes.

Test bench: memory held on a gateway with PSRAM and a client that asks for the page, once with MQTT connected and once with MQTT off. The first keeps running, the second restarts. The cable cannot be tested on our bench.

## Alternatives Considered

### A. Count every refused request

Offered to Robert, not chosen. It also restarts a gateway that still sends its values and controls the boiler.

### B. Change nothing

Offered to Robert, not chosen. Below 2048 B a dead page alone never leads to a restart, also when the values are gone.

### C. Use this rule only for refused requests

Not chosen by Robert (07:42). Then a gateway with 3000 B in one piece restarts while it sends its values, and one with 1900 B does not. Nobody can explain that to a user.

### D. Without PSRAM, no longer count an incoming MQTT message as life

Not chosen. Such a gateway can still get its room temperature for SAT (Smart Autotune Thermostat) over MQTT, so a restart would interrupt the heating control. Not measured.

## Consequences

**Benefits**

- A gateway that still does its main work is not restarted for a web page.
- A gateway that can do neither is restarted, also when all its requests are refused.
- One sentence explains it to a user.

**Trade-offs**

- With PSRAM and working MQTT the page can stay dead for as long as the shortage lasts. A user who only looks at the page sees a gateway that seems broken.
- The rule needs the state of MQTT at every check.
- On WiFi, free memory that goes back and forth around 3072 B can give a new WiFi connection although MQTT still sends now and then: when the eighth check in a row falls on a moment without room. In a simulation of one hour that switched at every check, the worst case, this came about every 8 minutes, or never when the eighth check fell on the other moment. It never gave a restart.

**Risks and mitigations**

- *Risk:* MQTT is connected, but the values do not arrive. *Mitigation:* a dead connection closes after 2 minutes. In the two runs values were missing for at most about 4 minutes at a time.
- *Risk:* a user without MQTT leaves a browser tab open and the memory stays short. *Mitigation:* at most 3 restarts in a row, as before.

## Related Decisions

- ADR-330: amended in points 1 and 3 to 6. A request counts only when MQTT cannot send, and a refused request counts too.
- ADR-399: amended in point 1, in the same way. Its exception about a request that is refused too early now holds only for connections refused before anything is read.
- ADR-368: the memory that a value needs on a board without PSRAM.
- ADR-393: refuses a connection when there is no memory for it.
- ADR-258: the limit of 4096 B. Unchanged.

## References

- TASK-2038 and TASK-3838.
- `src/OTGW-firmware/networkStuff.ino`: `linkAppJudged()`, `ethAppJudged()`, `handleWifiProbeVerdict()`, `wifiLanTrafficSeen()`.
- `src/OTGW-firmware/MQTTstuff.ino`: `mqttHasRoom()`.
- `src/OTGW-firmware/helperStuff.ino`: `canPublishMQTT()`, `getHeapHealth()`.
- `src/libraries/espMqttClient/src/Packets/Packet.cpp:315`: the limit of the library.
- `scripts/patches/espasyncwebserver-3.11.2-parse-heap-floor.patch`: the refusal and its counter.

## Enforcement

Guideline-level (ADR-080): no gate of its own. The host tests above check the rule.
