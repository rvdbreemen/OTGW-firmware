---
id: "ADR-382"
title: "The W5500 is also reset when a cable has a link but no address while WiFi is in use, and a low heap no longer stops the check of the wire (amends ADR-372)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-258"
  - "ADR-364"
  - "ADR-372"
  - "ADR-386"
  - "ADR-400"
topics:
  - "ethernet"
  - "network recovery"
aliases:
  - "link up without address"
components:
  - "network"
  - "W5500"
symbols:
  - "ethResetBegin"
  - "loopEthernet"
  - "wifiLinkProbeTick"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-382 The W5500 is also reset when a cable has a link but no address while WiFi is in use, and a low heap no longer stops the check of the wire (amends ADR-372)

## Status

Accepted, 2026-12-23.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's scope decision of 2026-12-23 at 19:42; gaps found by otgw-dev"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 19:58 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Addition of section 4 (ARP), before the first publication. Robert, interactive 20:24 on 2026-12-23: 'Ja, toevoegen (Recommended)'. The sentence on a driver that does not start (section 1 point 7) is a clarification by Agent: Claude (otgw-architect), asked by otgw-dev"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Section 1 point 7: the restart depends on 'WiFi not connected now', no longer on 'no WiFi stored'. Robert, interactive 20:50 on 2026-12-23: 'Ja, ook dan herstarten (Recommended)'. The limits stay: at most 3 restarts, and not while somebody is on the access point"
    changed_via: adr-kit
```

## Context

ADR-372 resets the W5500, the Ethernet chip of the OTGW32, in place when the wire fails. It does that only "while Ethernet is the active transport". otgw-dev found two gaps by reading the code, and the architect found a third. Nothing here was measured. The code is lane/task-3740 at 685b23053, not on `dev` yet; paths are in `src/OTGW-firmware/`.

**Gap 1: a link without an address, after the firmware has left the wire.** When a cable is pulled, the firmware goes to WiFi, or to its own access point when no WiFi is stored. It goes back when the link is up and the wire has an address (`Ethernet.ino:511-517`). If the link comes back and no address does, nothing happens any more: the check of the chip (`Ethernet.ino:504`), the reset (`networkStuff.ino:1178`) and the gateway check (`networkStuff.ino:1634`) all need the wire to be the active transport. That stays so until a restart, also when the chip is the cause. A unit with only a cable is then reachable through its access point only.

**Gap 2: a fixed address.** The wire then always has an address, so the firmware goes back to it as soon as the link is up, and switches WiFi off. But every change of transport forgets the gateway that answered before (`wifiLinkProbeReset()`), and the 8 minute check and the silent trigger work only after a gateway has answered. A chip that stays silent after the replug, with good registers, is therefore watched by nobody.

**Gap 3: low memory on the wire.** The gateway check skips its ping when free heap is below 8192 B (`networkStuff.ino:1568`, `helperStuff.ino:1255`). A skipped ping counts as unanswered only when the largest free block is below 4096 B (ADR-258). Between those two limits the check never comes to a verdict, however long it lasts.

Robert decided the scope on 2026-12-23, interactive 19:42: "Ja, in RC2 (Recommended)" (relayed by the coordinator). RC2 is the second release candidate of 2.0.0. The times below are choices by Agent: Claude (otgw-architect) and otgw-dev.

DHCP (Dynamic Host Configuration Protocol) gives a unit its address. "Held wire" is a wire that was judged dead and is left alone until the cable is replugged (ADR-364 point 5.2).

## Decision

The firmware also resets the W5500 when the wire is not in use, its link is up and it has no address for 60 s; it remembers the gateway of the wire over a pulled cable; on the wire the gateway check also runs when memory is low; and there an ARP answer of the gateway counts next to the ping.

### 1. Link up, no address, wire not in use

1. **When.** Link up and no address, at every 5 s check, for 60 s in a row, while WiFi or the access point is in use. A check with the link down, or with an address, starts the 60 s again.
2. **What.** The reset sequence of ADR-372 section 2, once. After it has ended, the next one starts at the earliest 15 minutes later, for as long as the situation lasts.
3. **Not when:**
   - the wire is held. Our own reset drops the link, which would look like a replug and end the hold;
   - the chip may not be read or the network thread is slow, the gates of ADR-372;
   - memory is low (`getHeapHealth()` not healthy): a reset does not give memory back.
4. **WiFi stays untouched.** While this reset runs, the WiFi connection, MQTT (Message Queuing Telemetry Transport), the access point and the setup portal go on. The rule of ADR-372 that MQTT makes no connect attempt during a reset does not apply, and MQTT is not started again at the end.
   **Name lookups too.** The network stack has one table of DNS (Domain Name System) servers for all interfaces, and it empties that table when the address request on the wire starts, so at every link-up of the wire (read by otgw-dev in `esp_netif_lwip.c:1619`, not measured). While WiFi is in use, the firmware therefore keeps the DNS server of the present WiFi connection and puts it back when the table is empty at a 5 s check. That also repairs a plain replug onto a network without DHCP, which has the same effect today.
5. **Success** is link, address and good registers. Then the firmware goes back to the wire by the existing rule.
6. **It failed, registers good:** nothing more. No restart and no change of transport. A cable to a network without DHCP looks exactly like this.
7. **It failed, registers bad or the driver does not start again:**

   | Situation | What follows |
   |---|---|
   | WiFi connected | WiFi goes on; a new try after 15 minutes |
   | WiFi not connected, under the restart cap of ADR-364 | the counted restart, at most 3, in the same count |
   | WiFi not connected, cap reached | a new try after 15 minutes |

   "Not connected" is the state at that moment, whether a WiFi network is stored or not. The first version of this table asked for "no WiFi stored". A unit with a stored network that is out of reach then had no cable, no WiFi and no restart. Robert decided on 2026-12-23, interactive 20:50: "Ja, ook dan herstarten (Recommended)".

   The restart does not run while a device is connected to the access point or the setup portal is open: somebody may be typing the WiFi password. It then waits until that has ended, and the registers are read again first.
   A driver that does not start again counts as failed, whatever the registers say. Its link always reads "down", so the new try after 15 minutes does not wait for "link up" in that case.
8. **Counts.** These resets do not add to the 3 failed resets or the 4 silent resets per hour of ADR-372, and those limits do not stop them. The 15 minutes are their limit. The record of ADR-364 gets at most one write per boot for them, inside its existing cap.

### 2. The gateway is remembered over a pulled cable

When the firmware leaves the wire because the link was lost, it keeps the gateway address that had answered. Back on the wire with the same gateway address, the check is armed at once, as it already is for a wire that was judged dead (`ethDeadRestoreArmed()`). Another gateway address starts unarmed, as today. It is kept in working memory, so a restart forgets it.

### 3. Low memory on the wire

On the wire the gateway check runs its ping also when free heap is below 8192 B, as long as the largest free block is at least 4096 B. Its result counts as always. When neither the ping nor the ARP question of section 4 can be sent for lack of memory, that minute counts as unanswered. The witnesses of ADR-364 still stop a verdict. For WiFi nothing changes.

### 4. An ARP answer counts next to the ping

ARP (Address Resolution Protocol) is the question "who has this IP address?". A device must answer it before another device on the network can send it anything. A router or firewall that drops ping therefore still answers ARP. Until now the check was armed only by an answered ping, so on such a network it stayed off. That has been seen in the field.

On the wire the gateway has answered when it replies to the ping, or to an ARP question sent with each ping of the same probe. Either answer arms the check. A probe counts as failed only when both stay silent. The number of pings, the 60 s, the 8 failed probes, the witnesses and the steps stay as they are. On WiFi only the ping counts.

Robert accepted this addition on 2026-12-23, interactive 20:24: "Ja, toevoegen (Recommended)". The question said that it was read in the code only and not tested on a real router.

## Decision Contract

### Must

- Run the sequence from a place in the loop that also runs while WiFi, the access point or the portal is in use.
- Keep the clocks behind the gates ("chip may be read", "network thread slow") running from that same place. Today they run only on the wire (`networkStuff.ino:1635-1636`), so off the wire the gates would say no for ever.
- Forget the kept DNS server when WiFi connects again, and take the new one.
- Keep the 60 s, the 15 minutes and the three gates in one pure function that a host test can run.
- Count in device info: these resets with a trigger value of their own.
- Read the registers again right before a restart, and look again whether WiFi is connected.
- Count only an ARP reply from the gateway address, addressed to the MAC (hardware address) and the IP address of this unit, and received during the probe.
- Look at the received frame itself: for the length of a probe the input function of the wired interface looks at the frame and passes every frame on unchanged. Put the normal function back at the end of the probe, and before the interface is stopped for a reset.

### Must Not

- No restart while the driver runs and the registers are good.
- The ARP table is no evidence. An entry stays valid for 300 s without an answer, and an ARP broadcast of the gateway refreshes it and also completes an entry that still waits for its answer (`etharp.c`, `etharp_find_entry()` and `etharp_update_arp_entry()`). A chip that receives but no longer sends would look healthy.
- No arming by traffic of MQTT, the web page or port 25238.
- No change of the WiFi connection, the access point or the portal by this reset.
- No reset of a held wire by this rule.
- No early (silent) trigger while memory is low: that one stays as ADR-372 has it.
- No change of the WiFi rules of ADR-258, ADR-261 and ADR-330.

### Exceptions

- **A chip that reads 0x00 everywhere** also reads "link down", which looks like no cable. While the wire is not in use that is not covered. Before the firmware leaves the wire it is (ADR-372).
- **A board that hangs after a software restart** (`restartNeedsPowerCut()`) never gets the restart; it tries again after 15 minutes.

### Verification

Guideline-level (ADR-080): no gate of its own; the host tests are the check. None has run yet. Each rule gets a red mutant.

- Cable out, WiFi, cable in, no address: a reset at 60 to 65 s, the next at least 15 minutes later. Red on 685b23053.
- The same with the link going down at 50 s; with an address at 50 s; with a held wire; with low memory: no reset.
- WiFi in use, wire without DHCP: the DNS server of WiFi is back within 5 s after each reset and after a plain replug. Red on 685b23053.
- During the reset: no MQTT restart, no WiFi call, the access point stays.
- Registers bad after the reset, no WiFi stored: restart 1 to 3, then none. The same with a stored WiFi network that is not connected; red on a version that tests "no WiFi stored". With a connected device on the access point: no restart until it has gone. With WiFi connected: no restart, also when it connects just before the restart.
- Registers good after the reset: never a restart, over 24 simulated hours.
- Fixed address: cable out and in, the gateway silent: the check is armed and the silent trigger fires. Red on 685b23053. Another gateway address: unarmed.
- Wire, free heap 6000 B, largest block 4500 B: 8 unanswered pings and no witness give a verdict; an answered ping gives none; a witness gives none. Red on 685b23053. The same on WiFi: no verdict, as today.
- Wire, a gateway that never answers ping but does answer ARP, then silence: a verdict after 8 failed probes. Ping dropped later while ARP still answers: no verdict. Red on 685b23053.
- Wire, the chip receives ARP broadcasts of the gateway, also requests for our address, but sends nothing: still a verdict. Red on a version that reads the ARP table.
- The input function is the normal one again after each probe, and after a reset that starts during a probe.
- WiFi, a gateway that never answers ping: not armed, as today.
- The driver does not start again while the registers read good, WiFi not connected: the counted restart; at the cap a new try after 15 minutes.
- Not possible on our bench: any run with a cable. Field proof as in ADR-372.

## Alternatives Considered

- **A. Switch to the wire as soon as the link is up, so that ADR-372 applies.** Rejected: it switches off a WiFi that works, for a wire without an address.
- **B. Restart the gateway in place of a reset.** Rejected: a cable to a network without DHCP would restart the gateway again and again, and heating control stops each time.
- **C. Only for units without stored WiFi.** Rejected: the same rule for all is simpler, and a wired unit that stays on WiFi without a reason is also a fault.
- **D. Low memory: count skipped pings after 8 in a row, without a ping** (the proposal of otgw-dev). Rejected: on a quiet unit without MQTT it calls a working wire dead, because nothing ever asked the gateway. A ping needs one small control block and three small buffers and gives a real answer.
- **E. Low memory: lower the 8192 B limit for everything.** Rejected: it changes WiFi too, which ADR-258 settled.
- **F. ARP: read the ARP table, with or without first forgetting the entry.** Rejected: see Must Not.
- **G. ARP: let traffic of MQTT or the web page arm the check.** Rejected: a broker or a browser that goes away is no dead wire.
- **H. Do nothing.** Rejected: a wired unit can stay away until somebody restarts it.

## Consequences

**Positive:**

- A cable that comes back on a chip that hangs gets a repair try after a minute, without a restart.
- A unit with a fixed address is watched again after a replug.
- Low memory no longer hides a dead wire.
- The check also works behind a gateway that drops ping, and a gateway that starts to drop ping later is no longer taken for a dead wire.

**Negative:**

- **It may not help.** No reset has been shown to end a field hang (ADR-372).
- A cable to a network without DHCP gets a chip reset every 15 minutes, for ever. Each holds the loop for tens of ms (estimate; 0.4 s at worst). The heating control goes on. A name lookup on WiFi can fail in the 5 s after it.
- A unit with a dead chip and without a WiFi connection restarts up to 3 times. That can also happen when WiFi is away for a short time only. Each restart interrupts OpenTherm for one boot.
- A unit with a fixed address that is moved to another network with the same gateway address, where that gateway answers neither ping nor ARP, is judged dead after 8 minutes unless a witness shows traffic.
- More units get a check that can act, so also a reset or a restart by mistake. The 8 failed probes, the witnesses and the cap of 3 limit that.
- A gateway that answers ARP but forwards nothing is not seen. A reset would not help there.
- When memory is low, an answer can get lost for lack of memory. Eight of those in a row without a witness lead to a verdict on a wire that works. The unit is hardly reachable then anyway.
- A verdict at low memory may lead to WiFi that cannot start for lack of memory. Then the counted restart of ADR-364 follows after about a minute.

## Open Questions

- [x] Robert: accept the whole text. - **Answered 2026-12-23 by User: Robert van den Breemen:** Accepted by Robert, interactive 19:58 on 2026-12-23 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named the 60 seconds, the 15 minutes, at most 3 restarts, low memory, the reset without end on a network without DHCP, and that no reset has been shown to cure a hang.

## Related Decisions

- ADR-372: amended. "While Ethernet is the active transport" gets the exception of section 1. Its silent trigger and "the gateway answers over the wire" follow section 4.
- ADR-364: amended. The armed check outlives a pulled cable (section 2); the cases for a counted restart get one more (section 1 point 7). "Armed only after the gateway has answered a ping" becomes "a ping or an ARP question" (section 4), so a router that drops ping is no longer a limit.
- ADR-258: amended for the wire only (section 3). Its Must Not on skipped pings stays: no skipped ping is counted there, the ping is made.
- ADR-261 and ADR-330: unchanged. Both work only below 4096 B largest block.
- ADR-363: unchanged. The return to the wire still needs link and address.

## References

- TASK-3740 (the work), TASK-3628.
- lwIP in ESP-IDF v5.5.1, `src/core/ipv4/etharp.c`, read, not measured.
- `src/OTGW-firmware/Ethernet.ino`, `networkStuff.ino`, `EthChipReset.h` at 685b23053.
