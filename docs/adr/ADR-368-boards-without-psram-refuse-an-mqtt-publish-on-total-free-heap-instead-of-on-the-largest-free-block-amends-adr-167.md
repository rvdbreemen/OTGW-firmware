---
id: "ADR-368"
title: "Boards without PSRAM refuse an MQTT publish on total free heap instead of on the largest free block (amends ADR-167)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-167"
  - "ADR-403"
topics:
  - "mqtt"
  - "heap"
  - "heap-fragmentation"
  - "backpressure"
  - "keepalive"
aliases:
  - "MQTT free heap floor"
  - "MQTT publish gate"
  - "EMC_MIN_FREE_MEMORY"
  - "question 16"
components:
  - "mqttPublishRaw memory check (MQTTstuff.ino)"
  - "espMqttClient memory limit (platformio.ini)"
symbols:
  - "mqttPublishRaw"
  - "PUBLISH_FREE_FLOOR"
  - "PUBLISH_BLOCK_ROOM"
  - "EMC_MIN_FREE_MEMORY"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-368 Boards without PSRAM refuse an MQTT publish on total free heap instead of on the largest free block (amends ADR-167)

## Status

Accepted, 2026-12-23. Guideline-level per ADR-080: guarded by a host test, no `evaluate.py` gate (`binding: false`).

**What happened before acceptance.** On 2026-12-22 Robert chose "A. Fix nu, in B2 (Recommended)" for the new rule (interactive, 09:48, relayed by the coordinator), and answered "A" to the question about this ADR (DM 1584865286996365377): accepted on condition that the bench run stays within `ADR-368-acceptance-limits.md`. It did not on two rows, 4a and 8 (see Verification), so that condition was not met. He then decided again on 2026-12-23, with both rows named to him.

**Corrected after the answer of 2026-12-22** (second read of patch v4); the rule and the limits did not change. (1) Discovery configs are not always tried again. (2) The list of what a refusal costs was incomplete. (3) The floor was presented as measured, which holds for only part of it. (4) `hd_mqtt_drops` counts refused attempts, not lost messages. (5) In a boot with a small block a discovery id can now end half done: a first config passes, a dip refuses the rest, and the id is marked done. A separate patch reduces this: a refused config is tried 5 times. After five refusals an entity can still be missing in Home Assistant for up to about a day. A restart of Home Assistant does not bring it back.

**Decision Maker:** Robert van den Breemen. Accepted 2026-12-23 16:02 with "3. ja, meer naar rc2" (DM 1585311756740460626), the answer to question 3 of DM 1585309948227752098. That question named row 8 of the limits (broker away for 5 minutes: lowest free heap 1292 and 572 B with the new rule, 520 B with the old one) and offered: accepted and into RC2, or it stays a proposal. "meer" is read as "mee" (interpretation of the coordinator and otgw-architect). Before that he chose acceptance, interactive, 2026-12-23 15:25, in the session of otgw-dev-2 (relayed by otgw-dev-2): "Nu accepteren, in RC2". The question named the 1160 B dip against the 1600 B limit and the state of RC1 (largest block 19444 B or more in 61 minutes, MQTT never dropped, page load right after a restart not measured), with three options: measure first, accept now in RC2, or drop it. The option he chose read: "ADR-368 wordt Accepted. Ik zet de code op de huidige dev, met een eigen build en benchronde. MQTT beslist dan op totaal vrij geheugen in plaats van op het grootste blok; dat wijkt af van ADR-167. Het risico is dat het vrije geheugen bij een paginalading dieper zakt." That question did not name row 8, so the coordinator put row 8 to him before the status changed. Drafted by Agent: Claude (otgw-architect); the rule and the patch are by otgw-dev.

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, DM 1585311756740460626, 2026-12-23 16:02: \"3. ja, meer naar rc2\""
    changed_via: adr-kit lifecycle
```

## Context

Terms: MQTT (Message Queuing Telemetry Transport), RAM (Random Access Memory), PSRAM (Pseudo-Static RAM, extra memory outside the chip), HA (Home Assistant), TCP (Transmission Control Protocol), lwIP (the TCP/IP stack), RTC (Real-Time Clock) memory, SAT (Smart Autotune Thermostat), BLE (Bluetooth Low Energy), PIC (Peripheral Interface Controller, the gateway chip), MSVC (Microsoft Visual C++), largest block (the largest contiguous piece of free heap). Code is cited at 35c76280a (beta.723), the state before the change; the change itself goes onto a later `dev` (b344a6977 or newer), so line numbers there differ.

**The problem.** On a board without PSRAM, MQTT can be out of service for minutes, up to a whole boot, while 30 kB or more of heap is free. The espMqttClient library refuses a packet when the largest block is below `EMC_MIN_FREE_MEMORY`, by default 16384 B (`Config.h:31-32`, `Packets/Packet.cpp:315`). That covers PUBLISH, SUBSCRIBE, UNSUBSCRIBE, PINGREQ, DISCONNECT and the acks; only CONNECT is exempt (`Packet.cpp:111`). The library takes the larger of the heap block and the PSRAM block (`Helpers.h:18`), so a board with PSRAM never meets the limit.

**Measured on unit .76** (no PSRAM, beta.723, 2026-12-22, `OTGW-field-data/bench-76/gate726/steps.log`). S: normal page load right after the restart. D: the same load 15 s later.

| Boot | Largest block at the end of `setup()` | Largest block afterwards, 10 s samples | Refused packets | Failed SUBSCRIBE | MQTT connections lost | Lowest free heap |
|---|---|---|---|---|---|---|
| S b1 | 7668 | 8180 | 1710 | 181 | 2 | 2772 |
| S b2 | 7668 | 7668 to 10740 | 1697 | 182 | 2 | 3632 |
| S b3 | 7668 | 7668 to 8692 | 1696 | 181 | 2 | 5540 |
| S b4 | 7668 | 7668 to 8180 | 1690 | 180 | 3 | 2048 |
| S b5 | 7668 | 9716 to 14324 | 172 | 17 | 0 | 7128 |
| D b1 | 31732 | 7668 to 15348 | 1160 | 91 | 2 | 1872 |
| D b2 | 31732 | 12276 to 18420 | 10 | 0 | 0 | 2632 |
| D b3 | 29684 | 7668 to 14836 | 1679 | 90 | 2 | 3988 |

The connection is lost about 90 s after each connect. That is 1.5 times the keepalive of 60 s (`MQTTstuff.ino:1686`), so the refused PINGREQ is the likely cause. This is an inference: the broker log was not read.

**The limit protects against the wrong thing.** One packet of ours is about 1165 B at most (largest discovery config seen on 7 December; `design-gate-value.md`, section 1), so it does not need a block of 16384 B. What a burst or a broker that stops reading uses up is the total free heap.

**Relation to the July evidence of ADR-167.** ADR-167 retired heap gating per consumer because two soak runs showed zero drops. Its counter `mqtt_drops` is only raised in `canPublishMQTT()` (`helperStuff.ino:1378`; in the soak build a82bfda also only in that file), so it could not show a refusal by the library. The same soak reports a largest block down to 10740 B. Whether packets were refused then is unknown.

**Earlier decision.** Robert dropped the first fix (TASK-3200, ADR-314, a Proposed draft that is not on `dev`) on 2026-12-16 with "Fix laten vallen (Won't do)" (interactive, 20:58), because the fault was not reproduced. It is reproduced now, on the bench.

## Decision

On boards without PSRAM, `mqttPublishRaw()` decides whether there is memory for a publish, by the total free heap and by the size of the packet itself. The library limit goes down to a small safety value that lets the control packets through.

With `need` = topic length + payload length, a publish is refused when one of these is true:

- total free heap < 23808 B + `need`;
- largest block < `need` + 512 B.

Since ADR-403 `mqttHasRoom()` also says no below a block of 2048 B, where the library refuses anyway (see below).

The birth message "online" is exempt from the first condition (free heap), not from the block condition. The library refuses below a block of 2048 B anyway. If it is refused, HA can show every entity as unavailable for up to 300 s while the connection works, and it is one packet of a few dozen bytes.

Refusals are counted in the existing counter `hd_mqtt_drops` (device/info; over MQTT `otgw-firmware/stats/mqtt_drops`). In patch v4 it counts four things: the heap was critical in `canPublishMQTT()` (as before), free heap below the floor, no block for the packet, and a refusal by the library while connected. Refusals without a connection do not count. The number counts refused attempts, not lost messages: a retry that is refused again counts again, and one discovery tick can add dozens. So it is an upper limit for the refusals of this rule alone, and it says nothing exact about lost values.

`EMC_MIN_FREE_MEMORY` is set to 2048 in the global `[env]` of `platformio.ini`. PINGREQ, SUBSCRIBE, UNSUBSCRIBE, DISCONNECT and the acks do not pass through `mqttPublishRaw()`; they go out while the largest block is at least 2048 B. In a dip below that they are still refused: S b4 reached 1780 B.

With PSRAM the new check is skipped and nothing changes.

**Why 23808 B:**

| Part | Bytes | Basis |
|---|---|---|
| One web request, which is always admitted when none is running | 14336 | `REST_RMAX` (`restGateDiag.h`), measured on a unit with PSRAM. ADR-300 (Open Question 2) says boards without PSRAM were not measured; there large buffers come from this same heap, so the real value can be higher |
| The CRITICAL line of the firmware | 3072 | `HEAP_CRITICAL_THRESHOLD` (`helperStuff.ino`) |
| One full TCP send buffer of the broker connection, 4 segments of about 1600 B | 6400 | calculated from the 5744 B send buffer; the lwIP part only. ADR-266 measured drops of up to 13.5 KB inside one MQTT loop, on another unit and with the cause only partly explained |

So the floor is a reasoned choice, not a measured minimum. The bench limits for the lowest free heap decide whether it is enough.

**What this amends.** ADR-167 stays: no tier machine, no ladder, no separate WebSocket limit. The amendment is one exception: for boards without PSRAM there is one stateless send condition for MQTT publishes. ADR-265 used the same distinction for its pacer.

## Decision Contract

### Must

- Every publish goes through `mqttPublishRaw()`. The only exception is the retained "offline" message in `doMqttDisconnect()` (`MQTTstuff.ino:593`).
- The floor is written as the sum of its three parts, so that a test can compare the first two with `REST_RMAX` and `HEAP_CRITICAL_THRESHOLD`.
- `EMC_MIN_FREE_MEMORY` is set once, in `[env]`. The library source is not edited (ADR-264).
- A refused publish returns false, so that callers that can retry do so, and raises `hd_mqtt_drops`.
- The birth message "online" passes the free heap condition without a check; the block condition stays.

### Must Not

- No tiers, hysteresis or limits per kind of publisher in this check.
- No outbox-depth limit in this check (ADR-265 forbids a new one outside the pacer).
- The pacer constants `MQTT_PACE_MIN_BLOCK` (17408) and `CONN_STAGE_MIN_BLOCK` (20480) do not change with this ADR.

### Exceptions

- Boards with PSRAM.

### Verification

- `tests/test_mqtt_publish_room_3703.py` builds the real `mqttPublishRaw()` with the real `Packet.cpp`. Reported by otgw-dev for the final patch v4: 13 of 13 green with the patch, on MSVC and g++; 8 of 13 red without it, on both. Not run by otgw-architect. The code part of the patch was read by otgw-architect and agrees with this text.
- The limits for the bench run were written down before the first boot: `OTGW-field-data/_comms/task-3200-gate/ADR-368-acceptance-limits.md`.

**Bench results on 2026-12-22** (beta.731+98877f7; build ledger `_builds/2.0.0-beta.731+98877f7.md`; units without PSRAM and one with):

| Run | Result against the limits |
|---|---|
| S, page load right after a restart, 5 boots | no crash, no lost connection, 723 refused about 1700 packets a boot and 731 2 to 8. **Row 4a hit:** lowest free heap 1160 B in one boot |
| D, load 15 s later, 3 boots | within the limits, lowest 2468 B |
| T, broker stops reading for 300 s, 2 boots | **Row 8 hit:** lowest free heap 1292 and 572 B, during a page load in the stall. Recovered, no crash. One silence of 160 s, cause unknown |
| The same stall test on beta.723, 3 boots | lowest 3300, 520 and 5656 B: the old rule goes as low |
| 20 boots of 731 against 20 of 723 | no drop of 1600 B or more: 731 lowest 2100 B, 723 lowest 784 B (does not cover the stall) |
| P, board with PSRAM, 1 boot | nothing refused; the boot did not count because the laptop was too busy |

Several boots ran on a heavily loaded laptop. A bad result stands, a good one from such a boot does not count.

**Still to do:** the code lands on `dev` with its own build and bench round.

## Alternatives Considered

- **Open the web server only at the end of `setup()`.** Not chosen as a replacement; it may be a useful second change. In the three D boots the block at the end of `setup()` was 29684 to 31732 B, against 7668 B in the five S boots, so load during `setup()` does split the memory. But after the load came, D b1 and D b3 still refused 1160 and 1679 packets and each lost the connection twice. A later start therefore does not remove the need for this check. It also has a price: the web page appears about 3.5 s later, and a unit that hangs or restarts late in `setup()` can no longer be reached over the web for an update. Limits of this comparison: three boots, the load was delayed but `server.begin()` was not moved, and a browser tab of its own had connections during the start.
- **A lower fixed limit on the largest block (12276, 9204, 8692).** Rejected. In S b1 and S b4 the block stayed below 8692 B in all samples, so MQTT would still be out of service. A value low enough for those boots looks at nothing that a stalled broker uses up.
- **Exempt only the control packets and keep 16384 B for publishes (ADR-314, a Proposed draft that is not on `dev`).** Rejected. The connection and the commands survive, but the values for HA are still refused, and it needs a change in our fork of the library. ADR-314 rejected a lower limit because the burst would lose its only brake. Here the brake is not removed: it moves to the total free heap. The connect-burst test that ADR-314 asked for is still owed.
- **A limit on the number of queued packets.** Rejected. It conflicts with ADR-265 and counts packets, while memory is used in bytes. It would also not lift the library's refusals: in S b1 to b3 the queue never held more than 1 packet (read by otgw-dev).
- **Only cure the split (TASK-3687, a smaller WebSocket client, and ADR-365 and ADR-366, both Proposed drafts on `lane/heap-pressure`, not on `dev`).** Not a replacement: the gains are calculated, not measured, and one unlucky allocation can still split the block. It stays worth doing.
- **Do nothing.** Rejected: in 6 of the 8 boots above more than 1100 packets were refused and the connection was lost at least twice, and commands do not arrive for as long as the SUBSCRIBE is refused.

## Consequences

**Positive:**

- MQTT works with a small largest block. Recalculated on the refusal lines of the eight boots, 98.6 to 100 % of the refused packets would have been let through (packet taken as 1200 B).
- The keepalive and the command subscription no longer depend on a block of 16384 B.
- No library change and no new setting.

The percentages are an estimate. They use the free heap in the telnet prefix, which can be up to 1 s old, and in a boot where packets do flow the heap looks different.

**Negative:**

- **Under heavy load it still refuses.** In the four heavy boots 55 to 88 % of the refused packets would pass, so 12 to 45 % would not.
- **The web page goes first.** A second web request is admitted from 22528 B free and a block of 8192 B (ADR-300). Between 22528 and 23808 B, MQTT values are refused while web requests are still accepted.
- **A publish can now be refused where it passed before:** a large block with less than 23808 B free. otgw-dev found no such case in 20 logs, and the second read found none in 3738 lines of the unit without PSRAM; these are samples of log lines, from an image where MQTT was mostly refused. By calculation it cannot occur while the RTC memory is unused: free heap is then at least 25160 B, which leaves room for 1352 B of topic plus payload.
- **The floor may be up to about 7.7 kB too optimistic.** Total free heap includes the RTC memory (7764 B), which was completely free in the seven maps that were read. WiFi buffers cannot use it (general knowledge of the chip, not verified in the source).
- **Discovery can end half done in a boot with a small block.** With the old limit every config was refused there and the whole id stayed pending. Now a first config can pass, and a dip below the floor in the same id then skips the rest, while the id is marked done. More arrives than before, but the missing part is not offered again soon. The discovery patch for beta.731 waits for room before each config and tries a refused one 5 times. After that the entity is missing for up to about a day: until the daily re-announce (after 1 hour uptime, with network time and enough free memory; it can be switched off), a restart of the unit, more than 5 minutes without the broker, or a manual rediscovery. A restart of Home Assistant leaves discovery alone. The wait for room has no end by design: a board without PSRAM that stays below 26880 B free, or below a largest block of 3584 B, announces nothing. In the logs of .76 (1.58 million lines, about 19 hours, many builds; count by otgw-dev) the median is 40324 B, 1.2 % of the lines are below the limit and the longest stretch is 10 s; the first seconds of a boot can be missing there. The wait can be seen in the log line `[HEAP] drip id=N ok=0` and in the number of pending ids in the discovery API. The other values and configs that are not offered again stay in TASK-3705.
- **It promises no minimum.** With the old limit, and MQTT mostly silent, the lowest free heap was already 1872 to 7128 B. More MQTT traffic can make that lower. The bench decides.
- **Bulk traffic stays slow in a boot with a small block.** The pacer keeps 17408 B on the block: SAT values at most 2 per second, discovery one config per about 6 s. That is about 43 minutes for the 427 configs of .76.

What a refusal costs depends on the sender. Except for the birth message, what happens after a refusal is the same as with today's limit; this ADR changes when a refusal happens:

| Sender | After a refusal |
|---|---|
| OpenTherm values | the time slot is not used up, so the next frame with that value tries again (ADR-104) |
| Discovery configs | an id with one config, and ids 244 and 255, stay pending and are tried again. For any other id the refused config is skipped, and the id is marked done when at least one of its configs went out (`discNote()`, `MQTTstuff.ino:3336` at 484b011a8). The skipped config is then missing until a later full discovery round. With the discovery patch for beta.731 it is first tried 5 times, for every id |
| SAT and BLE values | lost: `publishIfChanged...()` marks the value as sent before it sends (`SATmqttPublish.cpp`), so it comes back at the next change or after 7 to 11 minutes |
| Hourly statistics | lost until the next hour |
| A changed PIC setting, the list of unsupported ids | lost until the next change or the next MQTT connection |
| Dallas sensor configs, removal of retired entities | marked done although refused; comes back only with a later discovery round |
| Topology cleanup after a change of the legacy mode | the refused removal is dropped and the cleanup is stored as finished, so an old entity can stay on the broker |
| One-time messages: `event_report`, `command_dropped`, the SAT preset topic | lost; the preset comes back at the next preset change |
| Birth message "online" | not refused for free heap; refused when no block of its size + 512 B is free. The library can still refuse it below a block of 2048 B; then it is tried again after 300 s |

## Open Questions

- [x] 1. Should the birth message be exempt? Yes. `publishBirthOnline()` already skips the heap check of `sendMQTTData()` on purpose (`MQTTstuff.ino:2697-2703`). Technical choice, agreed with the coordinator on 2026-12-22; in patch v4.
- [x] 2. How do we see refusals in the field? With the existing counter `hd_mqtt_drops`, now also raised in `mqttPublishRaw()`. Before, the refusals of the library never reached a counter. Technical choice, agreed with the coordinator on 2026-12-22; in patch v4.
- [x] 3. Do the bench runs stay within the limits fixed beforehand? **No:** rows 4a and 8 were hit. See Verification.
- [x] 4. Does Robert accept this amendment of ADR-167? Yes, 2026-12-23 16:02, after row 8 was named to him: "3. ja, meer naar rc2" (DM 1585311756740460626). This replaces the conditional answer of 2026-12-22.

## Related Decisions

- **ADR-167** (Accepted, heap tiers and per-consumer gating retired): amended with the one exception above.
- **ADR-265** (Accepted, shared pacer): no conflict in the letter. Its Must Not forbids the pacer to hold or drop per-frame messages; this check is not the pacer. It can drop them, as the library does today. The reason for `MQTT_PACE_MIN_BLOCK` changes: 17408 was the library limit plus 1024 B, and from now on it only slows bulk traffic while the memory is split.
- **ADR-314** (Proposed, exists only on the unlanded TASK-3200 branches): its goal, control packets that pass, is met without a library change. Its Must Not ("`EMC_MIN_FREE_MEMORY` stays 16384") contradicts this ADR. Recommendation: do not land it, and do not reuse its number.
- **ADR-303** (Accepted, BLE sensors expire in HA after 1260 s): applies indirectly and is not amended. It assumes at least one value per 660 s. When one unchanged heartbeat is refused, the gap can grow to two heartbeats, 1320 s at most, so a working sensor can show as unavailable for a short time. With today's limit this lasts as long as the block stays small; this ADR makes it rarer. The cure is to mark a value as sent only after it was accepted, which is a separate change.
- **ADR-300** (REST admission): source of the 14336 B. A change of `REST_RMAX` changes this floor.
- **ADR-266** (Nagle on the MQTT socket): basis of the 6400 B part.
- **ADR-264** (library from our fork): respected; only a build flag changes.
- **ADR-104** (time slots for OpenTherm values) and **ADR-131** (one function for all publishes): this ADR relies on both.

## References

- TASK-3200 (Done, dropped on 2026-12-16; stays closed). The bug task for this change is TASK-3703. The network outage after a page load is a separate fault, TASK-3704; this rule does not claim to solve it.
- `OTGW-field-data/_comms/task-3200-gate/advice-size-and-free-0916.md` (the corrections at the top count), `gate-free-heap-v4-on-484b011a8.patch` (sha256 a0b70f64eb45..., replaces v3), `ADR-368-acceptance-limits.md`, `design-gate-value.md`, `limits-8692.md`.
- `OTGW-field-data/bench-76/gate726/steps.log`: S723 b1 to b5, D723 b1 to b3. Heavy boots: A723 b1 to b4.
- `src/OTGW-firmware/MQTTstuff.ino:353` (`mqttPublishRaw`), `:593`, `:1630`, `:1686`, `:2703`; `src/OTGW-firmware/helperStuff.ino:1374`; `src/OTGW-firmware/restGateDiag.h`.
- `src/libraries/espMqttClient/src/Config.h:31-32`, `src/Helpers.h:18`, `src/Packets/Packet.cpp:111`, `:301`, `:315`.
- MQTT 3.1.1, the section about Keep Alive: https://docs.oasis-open.org/mqtt/mqtt/v3.1.1/os/mqtt-v3.1.1-os.html
