---
id: "ADR-330"
title: "Under a starved heap the WiFi supervisor counts app-level progress: a REST request with no completed response in 120 s counts as dead even when the gateway answers ping; a quiet unit is never affected (amends ADR-258 and ADR-261)"
status: "Accepted"
date: "2026-12-12"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-354"
  - "ADR-364"
  - "ADR-393"
  - "ADR-399"
  - "ADR-403"
topics:
  - "wifi"
  - "supervisor"
  - "heap"
  - "dead-link"
aliases:
  - "stack alive, app starved"
  - "app-level progress"
  - "TASK-2038"
components:
  - "WiFi dead-link supervisor decision point (handleWifiProbeVerdict)"
symbols:
  - "handleWifiProbeVerdict"
  - "wifiLanTrafficSeen"
  - "restRequestWithin"
  - "WIFI_STARVED_MAXBLOCK"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-330 Under a starved heap the WiFi supervisor counts app-level progress: a REST request with no completed response in 120 s counts as dead even when the gateway answers ping; a quiet unit is never affected (amends ADR-258 and ADR-261)

## Status

Accepted, 2026-12-12. Guideline-level (ADR-080) until the host test named under Verification exists; then it is gated by `tests/test_wifi_deadlink.py`.

Decision maker: Robert van den Breemen (maintainer), interactive 2026-12-06 23:41 (picked option label in the question dialog, relayed by the coordinator at 00:03, no DM id), verbatim: "A: ja, met guard tegen rustige units". The coordinator's order text of 23:41: the supervisor counts app-level progress (REST answer or MQTT ack) with a guard so a quiet healthy unit (MQTT off, no REST) never restarts. Earlier plan decisions (OTGW Coordinator, maintainer-delegated, 2026-12-04 22:3x, TASK-2038 notes): progress window 120 s; "MQTT connected" alone does not count as progress.

Robert, interactive 2026-12-12 (items 7 and 8, option labels A; record `OTGW-field-data/_comms/robert_dm_answers_2026-12-12.md`): the rule applies only to a unit with REST traffic in the window, and an MQTT-only unit keeps today's ADR-258 rule (item 7); the espMqttClient fork change is deferred to TASK-3431 (item 8). "Quiet unit" in this ADR has one meaning, the one of Decision 6 (no REST request in the window, whatever MQTT and port 25238 do); it replaces the parenthesis "(MQTT off, no REST)" of the order text quoted above.

## Status History

```yaml
status_history:
  - date: 2026-12-07
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Coordinator order 2026-12-06 23:41: TASK-2038, Robert interactive 23:41 'A: ja, met guard tegen rustige units'; draft the amending ADR, quiet-unit scenario first in the plan"
    changed_via: adr-kit
  - date: 2026-12-12
    status: Accepted
    changed_by: Robert
    reason: "Robert, interactive 2026-12-12, sixth batch: yes after the text change (OTGW-field-data/_comms/robert_dm_answers_2026-12-12.md), accepted by the coordinator 07:58 laptop clock"
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Text only: a note that ADR-403 amends this record, after Robert's choice of 2026-12-25 07:35"
    changed_via: "edit by otgw-architect"
```

## Context

The WiFi dead-link supervisor (`networkStuff.ino`) sends one ICMP (Internet Control Message Protocol) echo to the gateway per minute (`WIFI_PROBE_INTERVAL_SEC` 60, `:637`). After `WIFI_PROBE_FAILS_TO_ACT` (8, `:641`) dead probes in a row it forces a reconnect, then restarts, capped at 3 restarts (ADR-258). ADR-258 counts a probe that cannot run for lack of memory as dead while the largest free block is under `WIFI_STARVED_MAXBLOCK` (4096 B, `:647`). ADR-261 keeps the streak across a re-association while the heap is starved.

FACT (origin/dev 74ce2bad9, opened 2026-12-07):

- An answered probe resets the streak at once: `handleWifiProbeVerdict(true)` sets `wifiDeadProbes = 0` and returns (`networkStuff.ino:768-793`). It does not look at the heap.
- At a decision point the witness rule `wifiLanTrafficSeen()` (`:724-729`) takes no action when MQTT is enabled and `state.mqtt.bConnected` is true, when a REST request *arrived* within `WIFI_WITNESS_WINDOW_MS` (60 s, `:643`; `restRequestWithin`, `restAPI.ino:3010`, stamped on arrival at `:3040`), or when a port 25238 byte arrived (`otgwStreamRxWithin`, `OTGW-Core.ino:6857`).
- The ICMP echo runs through an lwIP raw pcb (TASK-2038 description, `platform_esp32.h:676-705`). It proves association, the driver, lwIP and the access point (AP), not a TCP (Transmission Control Protocol) round trip through async_tcp, the web server or MQTT.
- MQTT publishes are QoS 0 (`MQTTstuff.ino:345`), so a healthy unit receives no publish acknowledgement. The client's last server activity (`_lastServerActivity`, `src/libraries/espMqttClient/src/MqttClient.cpp:403`) is private, and the library is a vendored fork copy that changes only through ADR-264.

Field basis (TASK-2026 run 3, .63, beta.381, 2026-11-19, heap held starved 30 min, TASK-2038 description): REST and telnet were unreachable the whole time, yet probes were answered in between, so the streak never reached 8 (wifi_outages 7). ADR-258 and ADR-261 recover the case where lwIP itself is starved. They do not cover "stack alive, app starved": ICMP answers while no request is served.

The risk named in TASK-2038: a false restart of a quiet but healthy unit (Decision 6: no REST request in the window), which has nothing to prove progress with.

## Decision

While the heap is starved, a decision point counts as dead when the app shows demand without progress, even if the gateway answered ping; a quiet unit (Decision 6) keeps today's rules: ICMP, ADR-258 and its witness.

**Amended by ADR-399 (2026-12-24).** On the network cable this rule has its own count and goes straight to the restart, without a first step. For WiFi nothing changes.

**Amended by ADR-403 (2026-12-25).** A web request counts only when the gateway cannot send values over MQTT at that check, and a request that the web server refused for lack of memory counts too.

1. **Hard gate.** The new rule applies only while `platformMaxFreeBlock() < WIFI_STARVED_MAXBLOCK` (the same 4096 B gate as ADR-258 and ADR-261), only when the check is armed (`wifiArmedGateway != 0`), and only for a unit with demand (point 3). With a heap that is not starved, or for a quiet unit, nothing changes.
2. **Progress.** Within a window of 120 s, progress is any of: a completed REST response (the response was sent, not just the request received); a handled inbound MQTT message (`onMqttMessage`); a byte received on port 25238. "MQTT connected" alone is not progress (decision 2026-12-04).
3. **Demand.** Demand exists when a REST request arrived within the window. MQTT and port 25238 create no demand on their own: QoS 0 gives no acknowledgement to wait for, and a bridge client may be idle.
4. **Dead by app.** Under the gate, a probe tick with demand and no progress in the window counts as a dead probe (it feeds `wifiDeadProbes` like ADR-258's starved skip), and an answered ICMP probe at that tick does not reset the streak. The existing path does the rest unchanged: 8 dead ticks, a forced reconnect, 8 more, a restart with a new reason text ("WiFi: app starved, no progress"), and the cap of 3.
5. **Witness under the gate.** While the gate holds and the unit has demand (point 3), `wifiLanTrafficSeen()` accepts only progress (point 2), not "MQTT connected" or a REST request that only arrived. Outside the gate, and for a quiet unit under the gate, the witness rule stays as it is, "MQTT connected" included (`networkStuff.ino:724-729`).
6. **Quiet unit.** A quiet unit is a unit with no demand: no REST request arrived in the window, whatever MQTT and port 25238 do. An MQTT-only unit is a quiet unit. This rule never counts a quiet unit dead and never changes its witness: it is judged by ICMP and ADR-258/261 only, as today (Robert, item 7 A).

## Decision Contract

### Must

- Apply points 4 and 5 only while the largest free block is under `WIFI_STARVED_MAXBLOCK`, the check is armed and the unit has demand (point 3).
- Stamp REST progress when the response is complete, separately from the existing arrival stamp `g_lastRestRequestMs`.
- Reach the reconnect and the restart only through `handleWifiProbeVerdict()`: its 8-tick threshold, the reconnect first, the cap of 3.
- Make the quiet-unit scenario the first test written (TASK-2038 AC3; coordinator order 23:41).

### Must Not

- Count "MQTT connected" as progress under the gate.
- Restart a unit that had no REST request in the window because of this rule.
- Change the witness rule for a quiet unit (Decision 6), also under the gate.
- Change the vendored espMqttClient to read its server activity (ADR-264 fork process; deferred to TASK-3431, Open Question 1).
- Change thresholds, the cap or the ADR-261 re-association rule.

### Exceptions

- None.

### Verification

- `tests/test_wifi_deadlink.py` on the real state machine (host):
  1. quiet unit: heap starved, MQTT off, no REST, ICMP answers, 60 min: no reconnect, no restart (green before and after);
  2. MQTT-only quiet unit: heap starved, every ICMP probe skipped for lack of memory and counted dead (`wifiProbeStarvedDead()`, `networkStuff.ino:842-858` at d6fb20767), MQTT connected, no REST: no action at the decision point, the "MQTT connected" witness holds (`:805-811`) (green before and after);
  3. app starved: heap starved, REST requests arriving without a completed response, ICMP answering: a forced reconnect after 8 ticks and a restart after 16 (red on 74ce2bad9, green on the change; TASK-2038 AC1 and AC3);
  4. busy healthy: heap starved, REST requests answered: no action;
  5. not starved: the same as scenario 3 with a large free block: no action (ADR-258 unchanged);
  6. the existing scenarios of the file stay green.
- Bench (otgw-bench-tester): the prerelease telnet key `H` (heap hold, `handleDebug.ino`) with a REST poller running and one without; expected telnet lines and the reboot reason per scenario 3 and 1 (and 2 for an MQTT-only unit).

## Alternatives Considered

- **Count "MQTT connected" or a received REST request as progress (today's witness).** In run 3 these could hold while nothing was served. Rejected (coordinator decision 2026-12-04).
- **Ignore ICMP under a starved heap and require progress from every unit.** Covers MQTT-only units, but a quiet healthy unit has no progress to show and would restart: the risk TASK-2038 names. Rejected by Robert's guard.
- **Use the MQTT keepalive (PINGRESP every 60 s) as progress.** A strong heartbeat for MQTT-only units, but it needs a getter in the vendored library. Deferred by Robert 2026-12-12 (item 8 A) to TASK-3431; Open Question 1.
- **Do nothing.** "Stack alive, app starved" stays unrecovered until the heap frees on its own or the user power-cycles. Rejected by Robert's YES.

## Consequences

**Positive:**

- A unit that receives REST requests but answers none for 8 minutes under a starved heap recovers: a reconnect first, a restart after about 16 minutes (8 + 8 ticks at one per minute), as ADR-258 already does for a dead link.
- A quiet unit is untouched by construction: no demand, no verdict.

**Negative:**

- An MQTT-only unit (no REST client) in "stack alive, app starved" is still not recovered by this rule: it is a quiet unit and keeps today's ADR-258 rule (Decision 6). Mitigation: the fork change that would cover it is deferred to TASK-3431 (Open Question 1); the MQTT client itself disconnects after 2 x keepalive (120 s) without server activity (`MqttClient.cpp:469`), which ends "connected" but proves nothing about recovery.
- A browser tab that keeps polling a unit whose responses are slow but complete within 120 s never trips the rule (intended); one that times out every request does.
- One more timestamp written on the async_tcp task and read on the loop task (a 32-bit aligned store, the same pattern as `g_lastRestRequestMs`, `restAPI.ino:3005-3008`).

## Open Questions

- [x] Robert: should MQTT-only units be covered later through a fork change of espMqttClient that exposes the last server activity (ADR-264 process), making the 60 s keepalive answer count as progress and MQTT enabled count as demand? -- **Answered 2026-12-12 by Agent: Claude (otgw-architect):** Robert, interactive 2026-12-12 (item 8, option A): defer. No espMqttClient fork change now; an MQTT-only unit is a quiet unit and keeps the ADR-258 rule (item 7 A, Decision 6). The fork getter is TASK-3431.
- [x] Robert: accept this ADR. -- **Answered 2026-12-12 by Robert:** Robert, interactive 2026-12-12 (sixth batch): yes, accept after the text change

## Related Decisions

- **ADR-258** (Accepted): amended. A dead decision point can now also come from demand without progress under a starved heap; the escalation path stays.
- **ADR-261** (Accepted): amended. Under the gate an answered probe no longer resets the streak while the app shows demand without progress.
- **ADR-264** (Accepted): the vendored espMqttClient fork; no library change here, the server-activity getter is deferred to TASK-3431.
- TASK-2916 (the supervisor does not run while associated without keys or IP) touches the same `loopWifi()` path; it is a different state and keeps its own decision. Order: TASK-2916 first, this change after it, one design for the decision point. **Corrected 2026-12-24:** TASK-2038 may go first. Without keys or an address `WiFi.status()` is not `WL_CONNECTED`, so `loopWifi()` is not in `WIFI_IDLE`, and only there does the check of this record run. The two states cannot be there at the same time. The one design stays: TASK-2916 uses `handleWifiProbeVerdict()` or says why not.

## References

- `src/OTGW-firmware/networkStuff.ino:637-647`, `:724-729`, `:768-835` (origin/dev 74ce2bad9).
- `src/OTGW-firmware/restAPI.ino:3005-3010`, `:3040`; `src/OTGW-firmware/OTGW-Core.ino:6850-6860`; `src/OTGW-firmware/MQTTstuff.ino:345`, `:602`, `:1643`.
- `src/libraries/espMqttClient/src/MqttClient.cpp:403`, `:462-485`.
- TASK-2038, TASK-2026 (run 3 field basis), TASK-2916.
- lwIP raw API (the ICMP probe path): https://www.nongnu.org/lwip/2_1_x/raw_api.html
