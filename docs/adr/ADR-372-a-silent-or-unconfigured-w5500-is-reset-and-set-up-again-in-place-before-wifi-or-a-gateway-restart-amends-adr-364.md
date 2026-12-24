---
id: "ADR-372"
title: "A silent or unconfigured W5500 is reset and set up again in place before WiFi or a gateway restart (amends ADR-364 and ADR-363)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-363"
  - "ADR-364"
  - "ADR-382"
  - "ADR-386"
  - "ADR-399"
  - "ADR-400"
topics:
  - "ethernet"
  - "w5500"
  - "network-recovery"
  - "dead-link-supervisor"
  - "otgw32"
aliases:
  - "w5500 reset"
  - "silent wire"
  - "lost chip setup"
  - "chip reset in place"
components:
  - "Dead-link supervisor of the active transport: Ethernet detection, record and recovery steps"
symbols:
  - "loopEthernet"
  - "handleWifiProbeVerdict"
  - "wifiLinkProbeTick"
  - "linkChipMayRead"
  - "esp_eth_stop"
  - "esp_eth_start"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-372 A silent or unconfigured W5500 is reset and set up again in place before WiFi or a gateway restart (amends ADR-364 and ADR-363)

## Status

Accepted, 2026-12-23.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal, on the coordinator's order
    changed_via: manual draft, adr-kit format
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 14:33 on 2026-12-23, in the coordinator session (relayed by the coordinator): \"ja, accoord, accepteer adr 372\". The question named the chip reset only, the silent and registers triggers, the limits, the recovery after a failed reset, the ADR-363 exception with choice B, and that nothing is proven on hardware."
    changed_via: adr-kit lifecycle
```

## Context

An OTGW32 on the wire can stop passing traffic while the cable link stays up (TASK-3628). The W5500 is the Ethernet chip, on the SPI (Serial Peripheral Interface) bus. ADR-364 detects this with a ping of the gateway and recovers after about 8 minutes by switching to WiFi or restarting the gateway. It left out a reset of the chip at runtime (its point 8).

Since then three independent source readings showed that the chip can be pulsed and set up again while the driver stays installed, so OpenTherm and SAT (Smart Autotune Thermostat, the built-in thermostat) keep running. Robert ordered it for directly after the first release candidate.

**The code this builds on is not on `dev`.** The recovery ladder of ADR-364 point 5 is on `lane/task-3628-runtime-read` (6b7404298). Firmware line numbers below are of that commit. Driver line numbers are of the build's ESP-IDF commit 9bb7aa84fe.

**What the driver gives.**

- `esp_eth_start()` and `esp_eth_stop()` keep the driver, the network interface and the Arduino object alive (`esp_eth.c:300-345`).
- `mac->init` does the software reset, the version check and the default register setup (`esp_eth_mac_w5500.c:866-886`, `:320-353`). It does not write the MAC (the hardware address of the interface) address; `mac->set_addr` does (`:422-430`). Link-up opens the socket (`:500-512`, `:355-368`).
- `esp_eth_stop()` posts its `STOP` event only when every step before it succeeds (`esp_eth.c:331-342`). When stop failed and a later start runs, lwIP adds an interface that is still in its list and asserts "netif already added": the gateway restarts. This was read by three checks and by the coordinator; it has not been reproduced.
- Events are posted with a wait of 0, so a full event queue drops one (`esp_eth.c:154-158`, `:314`, `:341`).
- The SPI lock has no time limit (ADR-364).

**The point 8 reasons of ADR-364.** Its reasons (a) and (b) are about the library's `end()`. Reason (c), the deleted receive task, is also about `end()`: `esp_eth_driver_uninstall()` calls `mac->deinit` (`esp_eth.c:274-297`), which keeps the task (`esp_eth_mac_w5500.c:896-910`); `mac->del` deletes it (`:912-921`). The sequence here calls none of `end()`, uninstall or `del`.

**A silent wire can be seen sooner.** The driver writes the chip's receive read pointer Sn_RX_RD after every frame it takes or throws away (`esp_eth_mac_w5500.c:743`, `:776`). A frame the chip filters out never moves it. A pointer that stands still while the gateway does not answer means that nothing reaches the unit at all. "MQTT (Message Queuing Telemetry Transport) connected" cannot say that: a dead broker is noticed only after up to two keepalives of 60 s (`MQTTstuff.ino:1686`, `networkStuff.ino:700-703`).

**Not known.** The cause of the hangs in the field. All of them ended with a power cycle. It is **not shown that this reset ends any of them.** Nothing here was run on hardware, and our bench has no cabled unit.

## Decision

While Ethernet is the active transport, the firmware resets the W5500 and sets it up again in place, without uninstalling the driver and without restarting the gateway, as the first recovery step; the WiFi switch and the counted restart of ADR-364 stay as the safety net.

**Decision Maker:** Robert van den Breemen. He accepted this ADR, interactive, 14:33 on 2026-12-23: "ja, accoord, accepteer adr 372" (relayed by the coordinator). The question named: chip reset only; the silent trigger of about 45 s; the registers trigger of about 15 s; at most 4 silent resets per hour and 3 failed resets; then WiFi or a counted restart, else a new try every 15 minutes; the ADR-363 exception with choice "B"; and that nothing is proven on hardware. Before that he ordered the work on 2026-12-23, typed at 12:57: "Helemaal goed, als W5500-reset optie, met snelle dectectie van dode kabel verbinding mogelijk is, dan wil ik dat je dat zo snel mogelijk implementeerd na RC1." and agreed in advance to the change of ADR-364, typed at 12:58: "Ik zag zo wie zo akkoord met de aanpassing van ADR 364". At 13:06 he asked: "Kan je ook sneller ontdekken dat er al 8min geen dataverkeer meer is via de kabel?" (all three relayed by the coordinator). Asked about a cable-only unit whose chip stays dead after the reset (section 3), he chose, typed at 13:29: "B" (relayed by the coordinator). The agreement of 12:58 named ADR-364 only; the change of ADR-363 and the silent trigger are covered by the acceptance of 14:33. Times, counts and limits below are choices by Agent: Claude (otgw-architect) and are not measured.

### 1. Three triggers

| Trigger | Condition | Reset starts after | If the reset fails |
|---|---|---|---|
| **Registers** (lost chip setup) | two bad samples in a row | at most about 15 s | chip still bad: the ADR-364 step; chip good: the 8 minute check goes on |
| **Silent** (nothing comes in) | receive pointer still and pings unanswered | about 45 s | the same |
| **Verdict** (ADR-364, 8 probes and no witness) | as today | about 8 minutes | the ADR-364 step, at once |

**Registers.** Every 5 s, and at least 4 s apart by `millis()` (the 5 s timer catches up missed ticks):

| Register | Good value |
|---|---|
| VERSIONR (common 0x0039) | 0x04 |
| PHYCFGR (common 0x002E), bit 6 | 1 (the driver sets it at every start, `esp_eth_phy_w5500.c:182`; reset value 0) |
| MAC address (common 0x0009, 6 bytes) | the unit's own |
| Sn_MR (socket 0, 0x0000), low 4 bits | 4 |
| Sn_RXBUF_SIZE (socket 0, 0x001E) | 16 |
| SIMR (common 0x0018), only with the link up in both samples | 0x01 |
| Sn_SR (socket 0, **0x0003**; the driver header says 0x0004, which is wrong), same condition | 0x42 |

**A sample is bad when any one of these fails.** A chip that reads 0xFF everywhere fails at VERSIONR whatever the link says (its PHYCFGR bit 6 then reads 1). A chip that reads 0x00 everywhere also reads "link down", so `loopEthernet()` must ask the chip first: at the second down sample, a bad chip sample starts this sequence instead of the fall back to WiFi. A pulled cable leaves the registers good and falls back as before. This one case amends ADR-363. It is the registers trigger on a single bad sample, under the same gates and the same limits. When the gates say no, the limit is reached or the reset fails, the fall back of ADR-363 goes on as today (section 3), so a dead chip never keeps a unit with stored WiFi off the network.

"Link up" here is the driver's view (`Ethernet.linkStatus()`), not the raw PHY (the physical layer part of the chip) bit: the driver opens the socket on its own 2 s poll. Each bad sample is logged with the register values on telnet. Telnet on the wire is dead at that moment, so device info also keeps which registers failed (see Must).

**Silent.** Only while the gateway check is armed and the heap is healthy.

- Sn_RX_RD (socket 0, 0x0028) is read every 5 s.
- When it has not changed for 20 s, probes run back to back (3 pings, 2 s apart, 6 s each) instead of waiting for the next minute.
- Three probes without any reply, with the pointer unchanged the whole time, start the reset. Worst case: 5 s sampling, 20 s quiet, 18 s probes, so 43 s plus loop passes, about 45 s; the target is 60 s.
- One reply, or one change of the pointer, ends the attempt.
- MQTT, REST and port 25238 are no witnesses here: their bytes would have moved the pointer.
- These extra probes **do not count** toward the 8 of ADR-364, which stay the minute probes. A busy network gets no extra probe at all.

**Once per dead streak.** After a silent or verdict reset, no further one of these two happens until the gateway has answered again. A verdict that follows a silent reset goes to the ADR-364 step directly.

**Silent resets per hour.** At most 4 per hour, successful ones included: a needless reset succeeds, ends the dead streak and would otherwise repeat without a bound. Above that the silent trigger does nothing and the 8 minute check decides. The registers trigger has no such limit: it needs two samples of hard evidence, and every repair it makes is one that was needed.

**Limit for all triggers.** At most 3 resets that do not end in success; the count clears after an hour of a working wire, and a successful reset does not add to it. The count is in RAM (working memory), so a restart gives three new tries, bounded by the restart cap of ADR-364. At the limit no trigger starts a reset; while the driver runs, the ADR-364 rules apply as without this ADR. The 15 minute retry of section 3, for a stopped driver, is not counted against this limit.

**Gates.** A reset starts only when `linkChipMayRead()` and not `linkLwipSlow()`. When a gate says no, the verdict path takes the ADR-364 step, the two other triggers do nothing. The register and pointer reads use the same `linkChipMayRead()` gate.

**Record first.** The ADR-364 record is written before a reset, with a new step value "chip reset". The probe count tells the trigger apart: 0 registers, 3 silent, 8 verdict. No change of the record layout. The record allows 3 writes per boot: the registers and silent triggers together use **at most one** of them (their first reset of the boot), so that a later verdict and its fallback step can still be stored. The chip is read at the first record of the boot, whatever the trigger, because that is the chip before anything touched it.

### 2. The sequence

A state machine with its own tick in every loop pass, at most one driver call per pass, never a wait in a loop.

| State | Action | Exit | Limit |
|---|---|---|---|
| **Idle** | watch (section 1) | a trigger and the gates: Stop | none |
| **Stop** | mark the link drop as our own, pause `loopEthernet()` judgement and the probe, `esp_eth_stop()` | returned OK: Wait stop. Error: Repair | one pass |
| **Repair** | when no `STOP` event followed the last `START`: post `ETHERNET_EVENT_DISCONNECTED`, then `ETHERNET_EVENT_STOP`, each retried until the queue takes it | both posted: Wait stop | 1 s: Failed |
| **Wait stop** | post an event of our own behind `STOP` and wait until it is handled: then every `STOP` handler has run | handled: Settle | 5 s: Failed |
| **Settle** | wait 200 ms (a link poll, a transmit or the receive task still busy) | Set up | fixed |
| **Set up** | reset pulse (600 us low, 1.2 ms rest, `ethResetPulse()`), `mac->init`, `mac->set_addr` | OK: Start. Error: Failed | one pass, estimate under 0.4 s |
| **Start** | `esp_eth_start()` | OK: Wait up. Error: Failed | one pass |
| **Wait up** | wait for link and address, then probe at once and every 10 s | success: Idle | 60 s in total: Failed |
| **Failed** | see section 3 | | |

`esp_eth_start()` is called only when a `STOP` has been handled since the last `START`, and never after a failed `mac->init`.

No own multicast call: `mac->init` blocks IPv4 multicast, and every new join by lwIP unblocks it (`esp_eth_mac_w5500.c:342`, `:461-470`). This holds only when lwIP really leaves at `STOP` and joins again; two of the three checks read it that way, one asked for a restore by hand. Whether the `.local` name answers again is a verification item.

**Success.** If the check was armed: the gateway answers over the wire. If it never was (a router that drops ping, or no gateway): link, address and good registers. On success the probe state is cleared (dead count, "verdict reported", witness log), `ethLinkDownSamples` is 0, our own link drop is not counted as a replugged cable, and MQTT is started again.

**While not Idle:** `loopEthernet()` does not switch transports, no probe verdict is judged, and MQTT makes no connect attempt (a broker name lookup can block the loop for seconds).

### 3. When a reset fails

Two kinds of failure, never mixed.

**A. A failure before Wait up** (Repair, Wait stop, Set up or Start). The chip or the driver does not come back. One cleanup, so that no half-started driver is left: `esp_eth_stop()` once, and DISCONNECTED and `STOP` posted when the driver did not. A failure of the cleanup is logged and not followed by another. The driver is now stopped.

**B. A time-out in Wait up.** The driver runs; it is **not** stopped. The registers are sampled once. Bad registers count as a chip that does not come back. Good registers mean the chip is fine and the network is not answering, for example a router that is still booting.

| Situation | What follows |
|---|---|
| B with good registers, registers or silent trigger | back to Idle. The 8 minute clock keeps running; while the check is armed and there is no address, each minute counts as an unanswered probe. A link that reads down is handled by ADR-363 as today |
| B with good registers, verdict trigger | the ADR-364 step: the 8 minutes have passed |
| A, or B with bad registers, WiFi stored | ADR-364 step 2: switch to WiFi, hold the wire |
| A, or B with bad registers, no WiFi, under the restart cap | ADR-364 step 3: counted restart |
| A, or B with bad registers, no WiFi, restart cap reached | the sequence keeps the interface: no transport switch, no access point, a new try from Stop every 15 minutes |

**The sequence keeps ownership of the interface whenever it left the driver stopped** on a unit that stays on the wire, so `loopEthernet()` never sees that link as a pulled cable.

**Exception: the link read down when the trigger fired** (the ADR-363 case of section 1). The unit may simply have lost its cable, so a failed reset adds no wire hold and no 15 minute retry:

| Situation after the failed reset | What follows |
|---|---|
| WiFi stored | `loopEthernet()` falls back to WiFi as today; no restart |
| No WiFi, chip sample still bad, under the restart cap | the counted restart of ADR-364 first (Robert's "B") |
| No WiFi, chip sample still bad, restart cap reached | the fall back of ADR-363, which ends in its access point as today |
| Chip sample good | the fall back of ADR-363 as today; no restart |

A chip that is still dead after the restart is not found at boot, so no ladder runs there and the access point follows: usually one restart. Up to three happen only when the chip comes back at each boot and dies again. When the gates say no or the limit of section 1 is reached, no reset runs and ADR-363 applies as today, without a restart. After a failed sequence the driver is stopped, so on WiFi the wire comes back only after a restart.

**No step of this ADR opens the access point or the setup portal.** Where an access point follows in the exception above, it is the one ADR-363 opens today. The boot after a counted restart follows ADR-211 and ADR-363, as in ADR-364.

A time-out alone must not escalate an early reset: a supply dip can take the chip setup and reboot the router at once, and an early step to WiFi or a restart would undo the 8 minutes of ADR-364.

When the driver is left stopped on a held wire, no link events arrive, so a replug no longer ends the hold; only a restart does.

**Clarification 2026-12-23 (text by the architect; no change of the decision or the status).** Robert accepted adding it, interactive, 16:34 on 2026-12-23, in the coordinator session: "Ja, toevoegen (Recommended)". The question named point 1 (a good chip without a link does not restart the gateway; without stored WiFi it opens its own access point) and announced four small points: the count, the log, an unreadable chip and multicast.

1. *Verdict trigger, time-out in Wait up, registers good, link down.* The row "B with good registers, verdict trigger: the ADR-364 step" is about a link that is up. When the link reads down, the Must Not "No restart for a lost link while the registers are good" goes first: the fall back of ADR-363 follows as today, without a wire hold and without a counted restart. Consequence: a unit without stored WiFi whose chip is set up well but gets no link after the reset opens the access point of ADR-363 and does not restart. The firmware cannot tell that case from a pulled cable.
2. *Restart count.* ADR-364 clears its count after an hour of a live link. While the check is armed, that is an hour in which the gateway answers. When no gateway has ever answered, and no armed state was kept over a restart, it is an hour with link, address and good registers, the same measure as "success" in section 2. Consequence: such a unit can again get up to three restarts after a good hour, as ADR-364 already accepts for a wire that hangs again after more than an hour.
3. *A chip that may not be read.* When `linkChipMayRead()` says no at the check after a failed reset, the chip counts as not proven bad, so no row "bad registers" applies. An armed check with the link up still reaches the ADR-364 step through the 8 minutes. Consequence: with the link down and no stored WiFi, the access point follows and not the restart. When no gateway has ever answered, nothing further happens, as before this ADR.
4. *Log.* "Each bad sample is logged" is read as: a line when the set of wrong registers changes. A value that changes inside the same set is not logged. Device info keeps the bit mask.
5. *Multicast, correction.* Section 2 says that every new join by lwIP unblocks IPv4 multicast. The join of the all-systems group at interface start does not: `igmp_start()` runs inside `netif_add()` (lwIP `netif.c:444-445`), and the filter callback is set after that (`esp_netif_lwip.c:993`, ESP-IDF 5.5.1). Multicast stays blocked until a later join, in practice the one of mDNS. The first start at boot has the same order. That the `.local` name answers again after a reset stays a verification item, and it now depends on mDNS joining again.

### 4. What amends ADR-364 and ADR-363

| ADR-364 | Becomes |
|---|---|
| Point 4, "a step that fits only one open case is released only after a field record has named that case" | not applied to the chip reset (Robert's order of 2026-12-23) |
| Point 4, record only at a dead verdict | also before the first reset of the boot by the two other triggers |
| Point 4, chip read only at the first dead verdict of a boot | at the first record of the boot |
| Point 5 ladder | chip reset, then stored WiFi, then counted restart |
| Point 5 step 4 and Must, "one reset pulse per boot" | one at boot and one per runtime reset, none by the driver |
| Point 8 and Must Not, "No stop, uninstall or new begin of the Ethernet driver at runtime" | stop and start through the driver handle are allowed in this sequence only; `end()`, `begin()`, uninstall and install stay forbidden |
| Must Not, "no action while a witness shows traffic, and none before the gateway has answered once" | unchanged for WiFi and restart. The registers trigger needs neither. The silent trigger needs an armed check and uses the receive pointer as its only witness |
| Must Not, "no call that waits without a bound", one exception | the exception covers the register reads and the sequence |
| Point 9, what "recovered" looks like | a third form: record says "chip reset", same boot count, uptime goes on, gateway answering, MQTT connected |
| Alternatives, "reset the chip over its reset pin: not chosen" | chosen, with the setup written again |

| ADR | Becomes |
|---|---|
| ADR-363, a link that is lost falls back to WiFi | one exception: when the link reads down and a chip sample is bad, this sequence runs first. If it may not run, the fall back goes on as before. If it fails on a unit without stored WiFi and the chip still reads bad, the counted restart comes first (under its cap) |
| ADR-364, the two cases for a restart | a third: the case of the row above |

Point 7 of ADR-364 and the detection rules for WiFi do not change.

## Decision Contract

### Must

- Write the record before every reset.
- Call `esp_eth_start()` only after a handled `STOP`, and post DISCONNECTED and `STOP` ourselves when the driver did not, with the driver handle as event data, as the driver posts them.
- Run the sequence as a state machine over loop passes with the limits above.
- Keep OpenTherm and SAT running.
- Before `loopEthernet()` leaves the wire for a lost link, check the chip: bad registers start this sequence instead.
- Fall back to WiFi by ADR-363 when that sequence fails, hits a limit or is gated off; only on a unit without stored WiFi, with a chip still bad after the failed reset, the counted restart comes first.
- Keep in device info: chip resets, successful ones, the last trigger and a bit mask of the registers that failed, so that a tester's unit can be read remotely.
- Build only after the repair of TASK-3723 is on `dev` with its bench proof (see Open Questions).

### Must Not

- No step of this ADR opens the access point or the portal.
- No restart for a lost link while the registers are good.
- No `end()`, `begin()`, uninstall or install of the Ethernet driver at runtime.
- No `esp_eth_start()` after a failed `mac->init`.
- No switch to WiFi and no restart because an early reset timed out with a good chip.
- No stop of a started driver because Wait up timed out.

### Verification

- Host test on the real state machine and the two detectors, each rule with a red mutant: two samples under 4 s apart, one bad sample, a moving pointer, one ping reply, a chip that reads all 0xFF and one that reads all 0x00 (with the link down), a really pulled cable with good registers (falls back to WiFi at once, no reset and no restart), a failed reset with the link down and WiFi stored (falls back, no restart), the same without stored WiFi (one counted restart under the cap, the access point at the cap), probes that do not count toward 8, the limit of 3, the 4 silent resets per hour, the single write of the early triggers, every row of section 3.
- Bench, no cable: force `esp_eth_stop()` to fail; the plain sequence panics (red), the final code survives (green).
- Bench, no cable: the longest loop pass with a chip that answers and with one held in reset; no OpenTherm frame gap above 1.15 s because of it.
- Needs a cable (not on our bench): a pulse on a running unit is detected within 15 s; 20 provoked resets in a row each end with an answering gateway, MQTT connected and the `.local` name answering, without a restart; a healthy wire gives no detection and no reset in 60 minutes, also on a quiet network; DHCP (Dynamic Host Configuration Protocol) and static address both return; a router reboot with a separate switch ends without WiFi switch or restart.
- Field: a public beta carries the change and the record or counters of a wired tester are read back and quoted.

## Alternatives Considered

- **Uninstall and install the driver** (the precedent of esp-idf issue 15867). Not chosen: it frees the driver handle that the library object and the network glue hold; the start/stop sequence writes the same setup.
- **`Ethernet.end()` and `begin()`.** Not chosen: the reasons of ADR-364 point 8.
- **Stop and start only.** Not chosen: start opens the socket and writes no setup (`esp_eth_mac_w5500.c:355-368`), so a lost setup stays.
- **Reset pulse only.** Not chosen: the setup is not written again.
- **A shorter probe interval for everything.** Not chosen: WiFi and restart keep the 8 minutes so that a router reboot passes, and extra probes are only useful while nothing comes in.
- **"MQTT connected" as witness for the early trigger.** Not chosen: it stays true for up to 120 s after the wire died.
- **Keep ADR-364 as it is.** Not chosen: 8 minutes and an OpenTherm stop or a move to WiFi, for a fault a reset of seconds might end.

## Consequences

**Positive:**

- A lost chip setup is repaired in seconds and a silent wire is tried within a minute, without a restart and without leaving the wire.
- The counters and the record say which trigger fired and whether the reset helped. That narrows the cause of the field hangs.

**Negative:**

- **It may not help.** No reset is shown to end a field hang.
- **A needless reset on a healthy unit** happens when the gateway answers no ping for 18 s and not one frame, broadcast included, arrives for about 40 s: a router that reboots behind a separate switch on a quiet network. Cost: link down for a few seconds (estimate), telnet, web, port 25238 and MQTT connections cut (MQTT can take up to about 42 s longer to return), the loop held for tens of ms (estimate 0.4 s at worst), and a unit with DHCP has no address until the DHCP server answers again. OpenTherm and SAT go on. Needless resets are bounded by 4 silent resets per hour; only the counters show them.
- **A wire that receives but cannot send** is not seen early: frames still arrive. It takes the 8 minutes, as today.
- A quiet network gets up to one extra probe per 20 s of silence. Each creates and frees one raw ICMP (Internet Control Message Protocol) pcb and three small buffers and takes the lwIP core lock a few times; the loop takes that lock every second already. Heap and time cost are not measured.
- One 2-byte SPI read per 5 s, plus the register sample.
- A cable-only unit whose chip reads 0x00 gets a restart before the access point. A restart interrupts OpenTherm and gives the chip much the same reset pulse, so it may not help.
- A chip that keeps losing its setup and is repaired each time is not limited (registers trigger); only the counters show it.
- A second state machine in the network code, and a dependency on driver behaviour of one ESP-IDF version. A platform update must re-check the citations.
- Without a cable the recovery itself stays unproven: whether traffic returns, the time to link and address, multicast and mDNS, many repeats under load, and the receive task endless loop of esp-eth-drivers issue 200.

## Open Questions

- [x] **DEFERRED to the build, not a point of the decision.** The repair of TASK-3723 is on `dev` with its bench proof. Its cause is named: mDNS used a network interface object that the firmware had replaced, and a wired unit panicked after its link changed. This sequence drops and raises the link; it destroys no interface object itself.
- [x] **DECIDED 2026-12-23 by Robert: yes.** The silent trigger and the change of ADR-363 were named in the question he answered at 14:33: "ja, accoord, accepteer adr 372" (relayed by the coordinator).
- [x] **DECIDED 2026-12-23 by Robert: B.** A unit without stored WiFi whose chip still reads bad after the failed reset in the ADR-363 case. Typed at 13:29: "B" (relayed by the coordinator). The options: A, the access point of ADR-363 opens as today; B, first the counted restart of ADR-364 under its cap, then the access point. He was told that B usually costs one restart, and three only when the chip comes back and dies again. At that time this settled the question only; the acceptance followed at 14:33.

## Related Decisions

- **ADR-364**: amended by section 4.
- **ADR-363**: amended for one case, section 4.
- **ADR-211** and **ADR-369**: unchanged.

## References

- TASK-3628, TASK-3723.
- `esp_eth.c`, `esp_eth_mac_w5500.c`, `esp_eth_phy_w5500.c`, `w5500.h` at 9bb7aa84fe.
- `Ethernet.ino`, `networkStuff.ino`, `LinkDeadRecord.h`, `MQTTstuff.ino`, `platform_esp32.h:813-897` at 6b7404298.
- W5500 datasheet v1.1.0 (RSTn timing, register map).
- https://github.com/espressif/esp-idf/issues/15867, https://github.com/espressif/esp-eth-drivers/issues/200 (cited from the checks, not opened for this draft).
