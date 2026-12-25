---
id: "ADR-364"
title: "An Ethernet link that stays up but passes no traffic is detected by the gateway probe and its witnesses and recovered in rising steps (amends ADR-258, ADR-261, ADR-330 and ADR-363)"
status: "Accepted"
date: "2026-12-22"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-211"
  - "ADR-258"
  - "ADR-261"
  - "ADR-330"
  - "ADR-363"
  - "ADR-372"
  - "ADR-382"
  - "ADR-386"
  - "ADR-399"
  - "ADR-400"
topics:
  - "ethernet"
  - "dead-link-supervisor"
  - "network-recovery"
  - "gateway-probe"
  - "otgw32"
aliases:
  - "ethernet dead link"
  - "link up but no traffic"
  - "wired supervisor"
components:
  - "Dead-link supervisor of the active transport: Ethernet detection, record and recovery steps"
symbols:
  - "loopEthernet"
  - "handleWifiProbeVerdict"
  - "wifiLanTrafficSeen"
  - "platformGatewayProbeBegin"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-364 An Ethernet link that stays up but passes no traffic is detected by the gateway probe and its witnesses and recovered in rising steps (amends ADR-258, ADR-261, ADR-330 and ADR-363)

## Status

Accepted, 2026-12-22.

## Status History

```yaml
status_history:
  - date: 2026-12-21
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-22
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive, 12:35 on 2026-12-22, in the coordinator session (relayed by the coordinator): \"A. Eerst wifi, anders herstart (Recommended)\". The question said that A also accepts this ADR."
    changed_via: adr-kit lifecycle
```

## Context

An OTGW32 that runs on wired Ethernet can lose all network traffic while the cable link stays up, and today nothing in the firmware notices it. Terms used below: ICMP (the ping protocol), MQTT (the message protocol to the home automation broker), REST (the HTTP interface of the web UI), DHCP (automatic address assignment), LWT (the "offline" message a broker sends for a client that went silent), RTC (memory that survives a software restart), SPI (the bus to the W5500 Ethernet chip), SAT (the Smart Autotune Thermostat function), lwIP (the network stack of the firmware), pcb (an lwIP connection record), netif (an lwIP network interface), PID (the control loop of SAT that computes the setpoint), MAC (the part of the Ethernet chip that sends and receives frames), PHY (the part that drives the cable).

**What happened (TASK-3628).** A tester capture of 2026-12-21, firmware 2.0.0-beta.642, an OTGW32 on Ethernet. The architect read the task description, not the capture itself. The telnet stream ends at 08:28:11.7, the broker reports LWT offline about 90 s later, and every REST snapshot after that times out. The health snapshots before the hang are flat (free heap 75 to 79 kB, largest block 31732 B, largest loop gap 1429 ms). The tester reports that SAT kept running and that the unit did not reboot; that is their observation and is not in the capture. An earlier hang came after about 14 h 40 min of uptime, this one after about 11 h 20 min. **The cause of the hang is unknown.** This ADR does not explain or fix it; TASK-3628 acceptance criterion 2 (localise the hang to one layer) stays open.

**What the later sightings showed (rewritten 2026-12-22 from the notes of TASK-3628).** All hangs are reported by one tester, on one OTGW32 on the wire:

| Hang | Firmware | Uptime at the hang | Remark |
|---|---|---|---|
| 20 Dec, 14:05 | not named here | about 14 h 40 min | |
| 21 Dec, 08:28 | beta.642 | about 11 h 20 min | capture |
| 21 Dec, 15:18 | beta.697 | about 1 h | |
| 21 Dec | beta.702 | 27 min, the shortest | |
| 21 Dec, 20:17 | beta.702 | about 1 h 53 min | |
| 21 Dec, 21:48 | beta.702 | about 1 h 08 min | gateway mode; a REST request was answered 2 s before |

On 2026-12-22 the tester wrote that the unit stops answering "in less than half a day every time". What the facts say:

- Nothing left the unit. The DHCP server log of the tester covers three hangs and shows no packet at all from it, not even the lease renew that is due every 2000 s. Ping, MQTT, telnet and the web UI were dead. So a lost lease (TASK-3641) is ruled out for these hangs.
- The link stayed: the lights of the Ethernet port were on.
- The main loop kept running: the PID state file was saved 12 minutes into a hang (`SATcontrol.ino:9366-9368`), and the loop takes the lwIP core lock every second (`helperStuff.ino:745`, `platform_esp32.h:560-568`).
- Memory was not short: 81 to 83 kB free and a largest block of 31732 B just before the last hang.
- The operating mode is no condition: it happened in gateway mode as well.
- Every hang ended with a power cycle. A replug of the cable or the reset button was not tried as far as the notes say, so nobody knows whether less than a power cycle is enough.

**What the Ethernet driver does about it** (the architect read a local esp-idf v5.5 tree at 8c750b08 and quotes its line numbers; otgw-dev-2 read the build's own commit 9bb7aa84fe and confirmed each point except where noted):

- The link poll reads only PHYCFGR every 2000 ms and acts only on a change of the link bit (`esp_eth_phy_w5500.c:70-91`, `esp_eth.c:187-191`). The driver's sanity check tests only the link bit, although its comment also names the reset bit (`esp_eth_mac_w5500.c:626-634`; otgw-dev-2 at the build commit). A chip that lost its setup while the link stays up fires no event.
- Link up restarts only the MAC: it opens socket 0 and sets the interrupt mask (`esp_eth_mac_w5500.c:372-381`, `:516-526`). The socket mode and the hardware address are written once at install (`:338-362`, `:285`). A chip that lost its setup therefore comes back as a dead wire that the driver reports as up.
- Sending waits a bounded time for "sent" and then returns a failure without a trace (`:659-668`; at the build commit a 100 ms command poll after a time-based wait). No error counter exists on the path; errors go to the log console only.
- Receiving: the task waits at most 1000 ms for a notification and reads nothing while the interrupt line stays high (`:826-831`). It looks alive while the chip is deaf.
- Through the driver handle only PHYCFGR can be read: there is no custom ioctl, the PHY register read refuses other registers, and the hardware-address query returns a cached copy (otgw-dev-2, build commit). **Corrected 2026-12-22:** the other registers can be read without a library change. EthernetESP32 1.0.2 does not use the private SPI device of the driver; it installs a custom SPI driver (`utility/EthDriver.cpp`, `utility/W5500Driver.cpp`), and `W5500Driver::read()` and `write()` are public. They take the lock of the Arduino SPI class, the same one the driver itself takes for each transfer, so a read of our own does not cut through a transfer. Two limits: that lock waits without a time limit (`SPI.cpp`, `SPI_PARAM_LOCK`), and the custom `read()` returns false every time, also when it worked (a `bool` that returns `ESP_OK`), so the caller ignores the result and judges the data. A silent chip gives 0x00 or 0xFF.
- The chip's reset pin is pulsed once at install and then left high, with no owner. A reset pulse alone does not repair a chip that lost its setup, because the setup is not written again; that takes a full uninstall and install of the driver (otgw-dev-2).
- That pulse is 100 us (`esp_eth_phy_w5500.c:160`, build commit). The datasheet asks at least 500 us and up to 1 ms for the clock to lock (W5500 datasheet v1.1.0 p. 60, opened by otgw-dev-2); the upstream driver uses 500 us since c3eb0b34f (issue 178). The install also does a software reset over SPI (`w5500_reset()`), which needs a chip that still answers on SPI. So a restart resets the chip in two ways, and the first of the two may be too short.
- A short link loss can leave the wire dead for good. At link down the driver masks the interrupt and closes the socket (`esp_eth_mac_w5500.c:370-382`). If a step after the first one fails, or the event queue is full (`esp_eth.c`, `eth_on_state_changed()`, a post with a wait of 0), the driver keeps its old "up" (`esp_eth_phy_w5500.c`, `w5500_update_link_duplex_speed()`: the new state is stored only after success). Is the link back at the next poll, then nothing opens the socket again. The same weakness is open upstream as esp-eth-drivers issue 201, measured there on another board. It needs a second fault next to the short link loss (a failed step or a full queue) and a cable that is back within the 2 s poll, so otgw-dev-2 rates it unlikely for hangs that repeat this often.

**Which fault fits (judged 2026-12-22; none is proven).**

| Candidate | Nothing leaves the unit | Loop keeps running | Fits |
|---|---|---|---|
| The chip lost its setup (for example a supply dip); "case 2" elsewhere in this text | yes | yes | yes |
| The chip or the SPI bus no longer answers | yes | yes, transfers still end | yes |
| A short link loss left the socket closed | yes, when the close itself went through | yes | yes, but unlikely: two faults at the same moment |
| The receive task loops on a corrupt frame length (esp-eth-drivers issue 151, fixed in ESP-IDF v5.5.6; our build is older) | no: sending goes on, so the renew would show | yes | not alone |
| A sent frame is reported as failed (esp-eth-drivers issue 198) | not shown: that frame is sent, but its old "sent" flag stays set (`esp_eth_mac_w5500.c:652-653`), so a later send can start before the one before it is done | yes | not shown to explain it alone; whether overlapping sends can block the chip is in no source |
| A task holds the SPI lock for ever | yes | no, see below | no |

The last row: the lwIP thread holds the core lock at all times except while it waits for its next message (`tcpip.c:127-150`, esp-lwip fd432e4e), and it sends frames itself. A send that waits for ever on the SPI lock would keep the core lock, and the loop, which takes that lock every second, would stop until the watchdog of 30 s restarts the unit. That did not happen. This is a conclusion from source, not a measurement.

**Why nothing noticed it** (read at origin/dev 655e1b6f9):

- `loopWifi()` returns at once while Ethernet is the active transport and resets the dead-link check, with the comment "The dead-link check is WiFi-only" (`networkStuff.ino:981-982`).
- `loopEthernet()` runs on a 5 s timer and reads only `Ethernet.linkStatus()` (`Ethernet.ino:203-215` at that commit; since TASK-3641 a fall back to WiFi needs two down samples in a row, `Ethernet.ino:285-312`). A link that is up while no traffic passes is seen by nothing.
- ADR-363 point 2 (wire lost for longer than 5 s) and point 3 (the flap rule) are about a link that drops. They do not cover a link that stays up.

**What exists for WiFi.** (All `networkStuff.ino` line numbers in this ADR are those of origin/dev 655e1b6f9. Since ac9702012 the dead-link rules are one block of pure functions, `[link-dead-rule:start]` to `[link-dead-rule:end]`, and the lines after it moved.) The WiFi dead-link supervisor (TASK-1450, `networkStuff.ino:606-967`; ADR-211, ADR-258 and ADR-261 are in the code, `:848` and `:937`; ADR-330 is accepted and not built: no line of `src/OTGW-firmware` carries it at origin/dev 2587be629, and its task TASK-2038 is To Do for 2.1.0) sends 3 ICMP echo requests 2 s apart to the default gateway every 60 s (`:642-644`), through one raw ICMP pcb that exists only during the probe (`platform_esp32.h:737-800`). It is armed only after the gateway has answered once (`networkStuff.ino:776-782`, `:800`). After 8 unanswered probes in a row (`:646`, `:807`) it looks at the witnesses: MQTT connected, a REST request within 60 s, or a byte on port 25238 within 60 s (`:729-734`, `:648`); a witness means no action (`:810-816`). Without a witness it forces a reconnect (`:830-833`), and after 8 more dead probes it restarts (`:835-838`), at most 3 times, counted in RTC memory (`:649`, `:685`, `:818-828`).

**What can be measured on the wire** (prebuilt libraries 5.5.0+sha.9bb7aa84fe, read by the architect):

- No ready receive counter: `# CONFIG_LWIP_STATS is not set` (`sdkconfig:2695`). The Ethernet command list has no statistics command (`esp_eth_driver.h:163-183`). The per-interface counters are off as well: `lwipopts.h:1061-1072` and `opt.h:2323-2324`, read by otgw-docs as second reader, not by the architect.
- Two count-it-yourself hooks exist: `esp_netif_tx_rx_event_enable()` (`esp_netif.h:119`, `CONFIG_ESP_NETIF_REPORT_DATA_TRAFFIC=y` at `sdkconfig:2136`) and `esp_eth_update_input_path()` (`esp_eth_driver.h:276`, handle through `getEthHandle()`, EthernetESP32 1.0.2 `Ethernet.h:70`).
- The gateway address and the interface of the wire are available: `EthernetClass` is a `NetworkInterface` (`Ethernet.h:36`) with `gatewayIP()` and `netif()` (`NetworkInterface.h:71`, `:83`). The WiFi supervisor reads its gateway from the WiFi station (`platformWifiGatewayV4()`, `platform_esp32.h:157-159`), which is not the gateway of the wire.

**Three facts that shape the decision:**

1. The probe pcb is created with `raw_new(IP_PROTO_ICMP)` and is bound to no interface (`platform_esp32.h:745`); lwIP routing picks the interface. While the wire is active the radio is off (`WiFi.mode(WIFI_OFF)`, `Ethernet.ino:126`), so the wire should be the only route. The lwIP routing source is not in the prebuilt package and was not read. `raw_bind_netif()` exists (`raw.h:108`), and `esp_netif_get_netif_impl()` gives the lwIP interface (`esp_netif_net_stack.h:38`).
2. `EthernetClass::begin(mac, timeout)` waits in a `delay(10)` loop until an address arrives or the timeout ends (EthernetESP32 `Ethernet.cpp:50-63`), and `EthernetClass::end()` waits in a `delay(10)` loop without a time limit until the interface reports stopped (`Ethernet.cpp:104-116`). The OT engine runs from `loop()`, so a recovery step that calls these as they are can stall it (ADR-363, clarification of 2026-12-21; TASK-3634).
3. Every probe call takes the lwIP core lock from the loop task (`platform_esp32.h:740`, `:762`, `:791`). If a hang holds that lock, the loop blocks there and the task watchdog restarts the unit after 30 s (`OTGW-Core.ino`, `timeout_ms = 30000`). That risk exists today as well: the loop task already takes the same lock every second. In the hang of which this was checked the loop kept running.

**No hardware proof with a cable is possible on our bench:** there is no bench unit with a cable. Proof is by host test; the tester's unit in a named public beta gives the field proof (see "What the record must show").

## Decision

While Ethernet is the active transport, the existing dead-link rules judge the wire through a gateway probe over the Ethernet interface plus the existing witnesses, a dead verdict writes a record, and recovery then switches to the stored WiFi, or restarts the gateway when that is not possible.

**Amended by ADR-399 (2026-12-24).** For a gateway on the cable that has almost no memory and answers no web request, the rule of ADR-330 (point 2) does not lead to the steps of point 5. It has its own count and leads straight to the counted restart: no chip reset and no switch to WiFi.

**Decision Maker:** Robert chose this form on 2026-12-22 (interactive, 12:35), verbatim: "A. Eerst wifi, anders herstart (Recommended)". The question said that A also accepts this ADR. The technical details are choices by Agent: Claude (otgw-architect).

1. **Scope.** Only while `state.net.eMode == NET_ETHERNET` on a board with a W5500. The WiFi supervisor is unchanged while WiFi is the active transport.
2. **Detection, same rules as WiFi.** The gateway of the Ethernet interface gets 3 ICMP echo requests 2 s apart every 60 s. The check is armed only after that gateway has answered once since the wire became active; a new gateway address disarms it. Dead means: 8 probes in a row unanswered and no witness (MQTT connected, a REST request within 60 s, a byte on port 25238 within 60 s). The starved-heap rules of ADR-258 and ADR-261, which are in the code, apply to the wire in the same way. One pure decision function serves both transports, so there is one rule set and one test set. ADR-330 is accepted and unbuilt: its rule enters that function with TASK-2038, for both transports at once, and until then neither WiFi nor the wire has it (coordinator, 2026-12-21).
3. **The probe leaves over the wire.** The probe pcb is bound to the Ethernet interface with `raw_bind_netif()` while Ethernet is the active transport. It costs one call and removes the doubt of fact 1, also for a later state in which both interfaces are up.
4. **A record at every dead verdict,** written before any recovery step, from the loop task only (changed 2026-12-21, evening, after the third hang: a power cycle clears RTC memory, so the record goes to flash).
   - *Place.* Non-volatile storage through the existing `platformRtcWrite()` and `platformRtcRead()` shim (`platform_esp32.h:946-967`; it is storage in flash, in spite of the name), in slot 97; slot 96 is the portal state. Chosen over a file because the update server's keep list drops files at low heap (`OTGW-ModUpdateServer-esp32.h:1034`). As built on lane/boot-path (5a3972c15, `LinkDeadRecord.h`): version byte, 92 bytes, two entries of 44 bytes (the first dead verdict of the boot and the latest), at most 3 writes per boot.
   - *Read.* Lazily, when the device info is asked, never in the boot path: an early flash access has hung `setup()` before (`OTGW-firmware.ino:262-269`).
   - *Fields, state.* The boot count (added 2026-12-22, relayed by the coordinator: otgw-dev-2 adds it to the record), so that a reader can tell which boot wrote the record; uptime and, when the clock is set, the wall-clock time; link state; the active transport (wire or WiFi); whether the wired interface has an address; the Ethernet counters that exist since TASK-3641 (library begin calls, lease renew tries, DNS lost at the switch, link blips: `Ethernet.ino:65-72`); the age of each witness; the dead-probe count; free heap and largest block; the step that follows.
   - *Fields, stamps of the last advance.* A stamp that stands still for 60 s while the link is up is the finding. Two stamps: the lwIP thread (a heartbeat once a second through a non-blocking call; a blocking post would stop the loop in exactly the case measured) and the driver task (its run-time counter, read once a second for the task named `w5500_tsk`; run-time statistics are on in the build, `sdkconfig:2538`, and the loop already looks tasks up by name, `platform_esp32.h:1385`). The call names are otgw-dev-2's proposal and not checked by the architect. The driver task wakes at least every 1000 ms, so its stamp proves "not blocked for ever" and nothing more: in case 2 it keeps advancing.
   - *Fields, chip state at detection.* Decided by the coordinator 2026-12-22 (replaces option C of the question below): read the chip after the record is stored, then store the record once more with the result. Three registers separate the candidates (set by otgw-dev-2): VERSIONR not 0x04 means the chip or the bus is silent; VERSIONR 0x04 with the low 4 bits of Sn_MR not 4 means a lost setup; both good with Sn_SR 0x00 means a closed socket; Sn_SR 0x42 means the socket is open and the fault is elsewhere. For that last case Sn_CR, Sn_IR and Sn_TX_FSR are read as well. Only at the first dead verdict of a boot, so at most 4 writes per boot instead of 3. The read is skipped when the driver task has not run for 5 s (a fresh limit, not the 60 s of the stamp) or when its run time rises abnormally fast, because in both cases it could keep the SPI lock. The fields do not fit the 2 reserved bytes of an entry, so the record gets a new size and version 2.
   - *Left out.* No hardware address, no network address, no host name. No frame counter in this step (see Alternatives).
   - *Order.* The record comes before every recovery step. A recovery step that fits only one open case (point 8) is released only after a field record has named that case.
5. **Recovery in rising steps.** A dead verdict (8 unanswered probes in a row without a witness, about 8 to 9 minutes after the hang) starts step 2, or step 3 at once when no WiFi is stored:
   1. *Restart the Ethernet interface: dropped on 2026-12-21, not part of this proposal.* The library's `end()` waits without a time limit for the interface to report stopped (EthernetESP32 1.0.2 `Ethernet.cpp:104-116`, read by the architect and by otgw-dev-2), the loop task would be the caller, and a stuck driver is the case in which that wait is least likely to end. A stop of our own through the driver handle would skip the library's teardown, and a later start on a half-stopped object cannot be shown to work without a cabled unit. The step numbers below are kept. A bounded Ethernet restart can come back as its own task when the records of point 4 show cases for which a restart is too heavy.
   2. *Switch to the stored WiFi,* at the first dead verdict. The wire is then held, because this link never dropped. While the wire is held nothing switches back to it: not the existing return in `loopEthernet()` (`Ethernet.ino:303-306` since plan A of TASK-3641: every 5 s while WiFi is active and the link is up, it calls `switchToEthernet()` as soon as the interface has an address; before plan A it called `startEthernet(2000)` and could block a loop pass for 2 s in every 5 s, TASK-3634; without the hold the unit would be back on the dead wire within about 5 s), and not the 30 s return of ADR-363 point 4, wherever that lands. The hold blocks the switch only, not DHCP (changed 2026-12-21 after the second read of TASK-3641): since plan A of TASK-3641 the firmware starts the wired interface once and no longer starts DHCP itself; the network stack starts the DHCP client at every link-up (by reading a local esp-idf v5.5 tree at 8c750b08, not the build's commit: `esp_eth_netif_glue.c:119`, `esp_netif_handlers.c:48-49`). So a held wire can keep an address while the unit runs on WiFi. The WiFi station has route priority 100 and Ethernet 50 (`esp_netif_defaults.h:54`, `:94`, same tree), so WiFi is the default route when both are up. Not read: the lwIP routing source, so this ADR does not claim that no reply leaves by the held wire. The hold ends when the link goes down and comes up again (the cable was replugged) or at a restart. The new try after 60 minutes that stood here is dropped (2026-12-22): nothing repairs the chip while the unit runs on WiFi, so with an address that is still valid every such try would cost about 8 minutes without a network, every hour. The armed state of the wire is kept across the hold and across every software restart (also one by the user, an update or the WiFi supervisor), with the gateway address it belongs to, and counts again while the wire has the same gateway (made explicit after the second read of 2026-12-22). Without that a unit with a static address would never be judged again: it returns to the wire on link plus address alone (`Ethernet.ino:108-110`), the change of transport resets the check (`networkStuff.ino:888-893` on lane/boot-path), and a dead wire never arms it. So a wire that is still dead after the return is judged again after 8 probes. The return itself never waits for an answer of the gateway, so a router that does not answer ping keeps no unit off the wire. The state is kept only after a dead verdict, which needs a gateway that answered before; it is stored in RTC memory at the dead verdict, before the switch, in a copy of its own that the WiFi check cannot clear, and accepted only after a software restart, the rule of `captureWifiDeadRestarts()`. It is dropped when the gateway answers over the wire, when the gateway address changes, and at any other reset. Accepted rest: after a watchdog or panic reset a unit with a static address and a wire that is still dead is not judged again. A replug repairs only a closed socket, not a lost setup. Without stored WiFi this step is skipped.
   3. *Restart the gateway.* Two cases, no other: (a) no WiFi is stored: at the first dead verdict, so after about 8 minutes; (b) WiFi is stored but step 2 gave no connection: at the moment the existing WiFi code gives up after two failed attempts, about 60 s after the switch (`networkStuff.ino:664-665`; today the AP fallback starts there), so after about 9 minutes. That moment is not a new dead verdict. In case (b) the restart runs instead of the AP fallback: no AP is started first. It runs at that same moment (two failed attempts) in the two variants of that code as well (`networkStuff.ino:669-677`): with the no-portal setting (TASK-1645), where the WiFi code would keep retrying without a restart, and on a starved heap (TASK-2923), where it would skip the AP and restart only after 10 attempts. The no-portal setting forbids a portal and an AP, and the restart opens neither. Once the cap is reached each variant behaves as it does today. When step 2 did give a WiFi connection there is no restart by this ADR: from then on the WiFi supervisor judges the WiFi link by its own rules. Counted toward a cap of 3 in RTC memory, cleared after an hour of a live link, as for WiFi, but in a count of its own: a live wire says nothing about WiFi restarts and the other way round. What the cap means in practice (made explicit 2026-12-22): it stops a fourth restart only when each hang came within an hour of a live wire. A wire that recovers and hangs again after more than an hour gets a restart every time, without an end. A restart that does not bring the wire back: with DHCP no address arrives and the boot goes on as in step 4, without a second restart; with a static address the check stays armed, so a restart follows every 8 to 9 minutes until the cap of 3. At the cap: no more restarts. Without stored WiFi the unit then takes no further action on the wire and stays silent until the network returns or the power is cycled (the WiFi supervisor at its cap still forces one reconnect per 15 minutes, `networkStuff.ino:818-828`; the wire has no such lighter action since step 1 was dropped). With stored WiFi the existing WiFi path continues at the cap (AP fallback and retries, as today). The record of point 4 is still written.
   4. *The boot after a restart of step 3* (traced in the code, `networkStuff.ino:573-580`, `:596-604`): in case (b) the restart runs while WiFi is the active transport, so it sets the skip-portal mark of ADR-211 like the two existing supervisor restarts (`:837`, `:1063`), and the next boot opens neither the portal nor the AP fallback. In case (a) the mark is not set (it does nothing while Ethernet is active, `:575-577`) and would not apply (it needs stored WiFi, `:603`). That boot follows ADR-363: the wire first; with the link up and no address after the DHCP wait it opens the setup portal, which since TASK-3618 does not block the OT engine. This ADR does not change that rule; see Open Questions.
      When the W5500 is not found at all in that boot, it takes the WiFi path at once (ADR-369) and `loopEthernet()` returns at once (`Ethernet.ino:332` on lane/boot-path), so this ladder does not run in that boot.
      The firmware gives the reset pulse itself, at least 500 us low and then 1 ms of rest, right before the library starts the W5500, in the part of `startEthernet()` that runs once per boot and only on a confirmed OTGW32. The driver object then gets no reset pin (`rst` = -1, its default), so the driver skips its own pulse (`esp_eth_phy_w5500.c:156`); otherwise the short pulse without rest would still be the last one the chip sees. No library change. It matters only for a chip that does not answer.
   5. *Which step can bring the wire back* (judged from source 2026-12-22, not measured):

      | Step | Chip lost its setup | Socket left closed | Chip or bus does not answer | Cost |
      |---|---|---|---|---|
      | Switch to WiFi (step 2) | wire stays dead, unit reachable | wire stays dead, unit reachable | wire stays dead, unit reachable | none for OpenTherm and SAT; needs working stored WiFi |
      | Restart (step 3) | yes: pin pulse, software reset and full setup | yes | maybe: only if the pin pulse is enough, otherwise it needs the power off | OpenTherm stops for one boot, SAT sends nothing for the first 60 s |
      | Driver uninstall and install (point 8, not in this proposal) | yes, the same install as in a boot | yes | maybe, as above | can block the loop or leave a half stopped driver |
      | Reset pulse alone | no | no | no | |
6. **What the user notices.**
   - *With working stored WiFi:* the unit is unreachable for about 9 to 10 minutes and then answers on WiFi, on another address. OpenTherm and SAT keep running all the time. It stays on WiFi until the cable is replugged or the unit restarts.
   - *Without stored WiFi:* unreachable for about 8 to 9 minutes plus one boot. In the restart the OT engine stops, for 2 s of shutdown (`helperStuff.ino:1046`) plus the boot until its first frame. That gap has not been measured for this path; it can be measured on the bench without a cable. Restarts on the bench answered on the network again after 13.5 s and after 21 s (task notes of other work, different boards). SAT then sends nothing for its first 60 s after the boot (`SATcontrol.ino`, `SAT_BOOT_SILENCE_MS`) and goes on from its saved state when that is still valid.
   - *With stored WiFi whose network is gone:* two connection attempts of 30 s fail first, so about 1 minute more than without stored WiFi, and then the restart (step 3 case (b)). After that restart no portal and no access point is opened.
   - *The reporting tester:* wrote on 2026-12-21 that the unit is cable only since the first setup and that the WiFi network was removed from the access point (#beta-testing message 1584578130234974219). The old WiFi data is probably still stored in the unit; that was not checked. Either way this unit gets a restart at every hang, so for this unit the ladder gives the same as a restart at once, at most about 1 minute later.
   - *It repeats at every hang.* This is a safety net and no repair: for this tester a unit that is dead until somebody walks to it becomes a unit that is away for about 10 minutes, at every hang.
7. **Scope split.** Points 1 to 4 change no behaviour (a detector and a record) and may land in 2.0.0 before acceptance (coordinator, 2026-12-21); they are written on lane/boot-path (5a3972c15, 16d5222a9). Point 5 is accepted by Robert (2026-12-22) and goes into 2.0.0 (his direction of the same day).
8. **Not part of this proposal: re-initialise the Ethernet driver at runtime** (added 2026-12-21, judged 2026-12-22). The facts name it: a full uninstall and install writes the setup again, and OpenTherm and SAT would keep running. It is left out for three reasons, all read in the source. (a) The library's `end()` returns without a teardown when the driver stop fails; the driver has then already left its running state, so every later `end()` fails too and `begin()` logs "already started", reports success and does nothing. (b) Otherwise `end()` waits without a time limit for a stop event. (c) The uninstall deletes the receive task, and a task that is deleted while it holds the SPI lock leaves that lock taken for ever. Bounding (b) needs a helper task and a guard on every use of the Ethernet object, without a cable to test it on. A restart runs the same install and has none of these risks. It comes back as its own task when a field record shows a lost setup or a closed socket and the restarts turn out to be too heavy.
9. **What the record must show for "recovered"** (field proof on the tester's unit in a named public beta). All of these, from one hang, without a power cycle:
   - `eth_dead_latest` names boot N and the step that was taken (`step` is not 0);
   - after a restart: the current boot is N+1, the last reset reason is a software restart and the restart reason in the reboot log is that of this supervisor, not a power-on;
   - the wire is active again and the check is armed, so the gateway has answered in this boot; or, after step 2, the unit runs on WiFi with the wire held;
   - MQTT is connected, and the DHCP server log or the broker shows traffic from the unit after the verdict;
   - the tester confirms that nobody touched the power or the cable.

   The step works as a net when this holds for three hangs in a row. The record keeps one boot, so repeats are read from the reboot log. A restart followed by a silent wire is just as clear an answer: then only removing the power helps, and the restart step does not help this unit.

**Amendments:** ADR-258, ADR-261 and ADR-330 keep their rules (ADR-330's is not built yet, TASK-2038); their scope widens from "the WiFi supervisor" to "the dead-link supervisor of the active transport". The existing return to the wire in `loopEthernet()` (`Ethernet.ino:303-306`) and ADR-363 point 4 get one exception: no automatic return to a wire that is held after a dead verdict (point 5.2).

**Consequence for a user setting (not named in the question that Robert answered; the architect passed it to the coordinator on 2026-12-22, to be reported to him):** with the no-portal setting (TASK-1645) the WiFi code today never restarts the gateway; it keeps retrying. Under this ADR a unit with that setting, a wire that was judged dead and stored WiFi that does not connect does restart (step 3 case (b)), at most 3 times. The setting keeps its meaning: no portal and no AP are opened, also not on the boot after that restart. Without this the unit would stay silent for ever.

## Decision Contract

### Must

- Judge the wire only while Ethernet is the active transport, with the gateway of the Ethernet interface as the probe target.
- Bind the probe pcb to the Ethernet interface while Ethernet is the active transport.
- Use one decision function for WiFi and Ethernet, pure enough for a host test on the real code.
- Write the record before any recovery step, from the loop task, in its own slot, with a version byte, a fixed size and a cap on writes per boot, without hardware address, network address or host name.
- Read the record only when the device info is asked, never in the boot path.
- Post the lwIP heartbeat without blocking the loop.
- Keep the OT engine and SAT running in every step except the restart.
- While the wire is held after a dead verdict, block every return to it (the switch; DHCP on the wire is started by the network stack and is not blocked): the existing path in `loopEthernet()` (`Ethernet.ino:303-306`) and the 30 s return of ADR-363 point 4.
- Set the ADR-211 skip-portal mark before the restart of step 3 case (b).
- Count restarts of the wire in a count of their own, toward the cap of 3, and stop restarting at the cap.
- Give the restart a reason text of its own, so that the reboot log tells it from a user restart and from a WiFi supervisor restart.
- Store the record before the chip is read, and skip the chip read when the driver task has not run for 5 s or runs abnormally much.
- Keep the armed state of the wire, with its gateway address, across the hold and across every software restart, in a copy that the WiFi check cannot clear.
- Give one reset pulse per boot, ours of at least 500 us with 1 ms of rest after it, and none by the driver.
- Mark a WiFi attempt that started from a held wire, so that its failure leads to the restart of step 3 case (b) and not to the access point.

### Must Not

- No recovery step (point 5) on dev before the detector and the record (points 1 to 4) are there.
- No per-frame hook and no rebuild of the prebuilt network libraries for a counter.
- No access to non-volatile storage in `setup()` or in the boot path for this record.
- No stop, uninstall or new begin of the Ethernet driver at runtime (point 8).
- No timed return to a held wire.
- No call that waits without a bound in `setup()` or in a loop pass. One exception: the chip read of point 4 waits for the SPI lock. The record is already stored then, and the worst case is the restart by the 30 s watchdog.
- No action while a witness shows traffic, and none before the gateway has answered once.
- No recovery step opens the setup portal. (The boot after a restart follows ADR-211 and ADR-363, Decision point 5 step 4.)

### Exceptions

- A router that drops ICMP, or a static address without a gateway, never arms the check: such a unit keeps today's behaviour.
- A gateway that answers while the broker is dead is not caught. That equals today's WiFi behaviour. ADR-330 will catch part of it under a starved heap (a REST request without a completed response counts as dead even when the gateway answers), on both transports, once TASK-2038 builds it; today no code does.

### Verification

- Host test on the real decision function: armed and not armed, 7 and 8 unanswered probes, each witness alone, a changed gateway address, the starved-heap cases of ADR-258 and ADR-261, WiFi and Ethernet. No ADR-330 case: that rule and its tests come with TASK-2038. Each rule has a red mutant; red on origin/dev first where the rule is new.
- Host test of the record: fields, version byte, fixed size, own slot, the cap on writes per boot, and no address or name in it. Whether `scripts/check_rtc_layout.py` covers a record in non-volatile storage is not known (the architect did not open it); the size and slot are checked by the host test in any case.
- Host test or source gate: the heartbeat post does not block, the record is not read in the boot path.
- A bench proof of a lost setup is possible in principle: pulse the chip's reset pin on a running unit and see whether the wire stays dead with the link reported up. It needs a cable, so not on our bench today; it is a job for the bench-tester on the coordinator's order and not a condition of the acceptance.
- Bench, no cable needed: the length of the OpenTherm gap in a restart of step 3, and that the W5500 is still found with our own reset pulse.
- Host test or source gate: the probe pcb is bound while Ethernet is active.
- Recovery (after acceptance): host test of the step order, the hold of the wire, the skip without stored WiFi, the cap in its own count with its own clear after an hour, and a static address whose wire is still dead after a restart and after a replug (red without the kept armed state).
- Not possible on our bench: any run with a cable. Field proof is the tester's cabled unit in a named public beta, judged by Decision point 9, and a remote telemetry field row (TASK-3482).

## Alternatives Considered

- **Count received frames with `esp_netif_tx_rx_event_enable()`.** Not chosen (coordinator, 2026-12-21): it posts an event per frame, and the cost on a busy network was not measured.
- **Count frames by replacing the driver input path (`esp_eth_update_input_path()`).** Not chosen (coordinator, 2026-12-21): it rests on how the glue between driver and stack forwards frames, and that source is not in the prebuilt package.
- **A frame counter as the alarm.** Not chosen (2026-12-21, evening): a frame count stands still on a quiet network too, so only the failed gateway probe can be the trigger; the stamps of point 4 are content of the record, not alarms.
- **Keep the record in RTC memory.** Not chosen: all three hangs ended with a power cycle, which clears it.
- **Reset the chip over its reset pin.** Not chosen: the setup is not written again after a pulse (see Context); a full driver install is point 8.
- **Turn on lwIP statistics.** Not chosen: it needs our own build of the prebuilt libraries, a new build dependency for one counter.
- **Witnesses only, no probe.** Not chosen: a quiet unit (no REST client, MQTT off) would be judged dead while its network is fine.
- **Probe the broker instead of the gateway.** Not chosen: it would close the blind spot of a dead broker, but a broker that is down or outside the local network would make a healthy wire look dead.
- **Restart only the Ethernet interface as the first step.** Not chosen (2026-12-21): it cannot be bounded from our side, see Decision point 5 step 1.
- **Restart at once at the first dead verdict.** Not chosen: a restart interrupts the OT engine and SAT; the cheaper steps come first.
- **Restart always, also with stored WiFi.** Not chosen: it is simpler and it brings the wire back, but it stops OpenTherm at every hang, and on this tester's unit that can be several times a day. With stored WiFi the unit can be reachable without that.
- **A newer Ethernet driver instead of recovery.** Not instead: ESP-IDF v5.5.6 has the fix for the receive loop (b37764cd1), but that fault does not explain a unit that sends nothing, and the weakness at a short link loss is still open upstream (esp-eth-drivers issue 201). Useful next to recovery; it is a platform change and belongs in its own task.
- **Do nothing until the cause is known.** Not chosen: the tester's unit stayed unreachable until a manual power cycle at every hang, and the cause may stay unknown for a long time. The record of point 4 also helps to find it.

## Consequences

**Positive:**

- A wired unit that goes silent is noticed after about 8 minutes and gets a recovery path; today it stays unreachable until someone cycles the power.
- One rule set for both transports: less code to trust, one set of host tests.
- The record gives the first data from inside a hang, which TASK-3628 needs.

**Negative:**

- The recovery may not help. The cause is unknown and every hang so far ended with a power cycle, so no step is proven to bring the wire back. The WiFi fallback helps only when working WiFi is stored; otherwise only the restart is left. Mitigation: a restart that does not help is not repeated, and the record shows which step ended the hang.
- A wire that hangs, recovers and hangs again gets a restart at every hang, without an end when more than an hour lies between them. Each one stops OpenTherm for one boot. Mitigation: the reboot log shows it; the cause still has to be found.
- With stored WiFi a real fault of the wire becomes less visible: the unit just runs on WiFi. Mitigation: device info shows the record and the active transport.
- A false dead verdict costs a switch to WiFi or a restart. Mitigation: armed only after an answer, 8 probes, three witnesses, the cap of 3.
- A unit that falls back to WiFi stays there although its cable is plugged in, until a replug or a restart. That is an exception to "the wire wins" of ADR-363.
- A unit without stored WiFi at the cap of 3 stays silent on a dead wire until the network returns or the power is cycled. That is today's behaviour from the first minute; the cap only bounds the restarts.
- The probe takes the lwIP core lock from the loop task (fact 3). If a hang holds that lock the loop stops with it. Not new, but this ADR adds callers on the wire.
- More cases in the network state machine next to ADR-363 (wire first, 5 s loss, flap rule, return).
- Without the chip read of point 4 the record cannot tell a chip that lost its setup from an unknown fault.
- The record is a flash write at every dead verdict. The cap per boot bounds the wear; one more user of the shim that was written for rare writes.
- Nothing here is proven on hardware before a tester runs it.

## Open Questions

- [x] **Robert, the time before a silent wire counts as dead and the restart step. DECIDED 2026-12-21: A.** Robert, DM 1584541320339525734 (REST 2026-12-21T12:01Z), verbatim: "A", a reply to the coordinator's DM 1584541116194357279 that listed A, B and C. Option A as put to him: the WiFi values, 8 probes of 60 s, so about 8 minutes per step, restart allowed, at most 3 times. His answer settles this question only; he did not accept the ADR with it, so the status stays Proposed. The options as asked:
  - **A) The WiFi values:** about 8 minutes per step, restart allowed with the cap of 3. Consequence: a silent unit is reachable again after 8 to 24 minutes; the OT engine is interrupted only by the restart, for one boot, as with WiFi today. Architect's advice.
  - **B) The same times, no restart.** Consequence: the OT engine is never interrupted, but a unit without working WiFi stays unreachable until a power cycle.
  - **C) Shorter, about 4 minutes per step, restart allowed.** Consequence: faster recovery, but a router reboot of a few minutes can trigger a step.
  - **The consequence of A as the Decision stands now** (changed after his answer; his choice stands; the acceptance question of 2026-12-22 described the new order): the Ethernet restart step was dropped, so the options above, written for three steps, no longer describe the ladder. Now: after about 8 minutes without an answer and without a witness the unit switches to the stored WiFi and holds the wire; if that WiFi does not connect it restarts about a minute later, so after about 9 minutes. A unit without stored WiFi restarts as its first step, after about 8 minutes. At most 3 restarts; after that a unit without stored WiFi takes no further action on the wire, while on WiFi the supervisor at its cap still forces one reconnect per 15 minutes.
- [x] **Technical: can the Ethernet interface be stopped and started again at runtime without a call that waits without a bound? ANSWERED 2026-12-21: no, step 5.1 is dropped.** otgw-dev-2 read EthernetESP32 1.0.2 `Ethernet.cpp:50-125`: `end()` waits without a time limit (`:114-116`) and returns without teardown when the stop call fails (`:109-111`); `begin(mac, timeout)` is bounded by its argument (`:50-63`). Not read: what the driver stop does on a chip that no longer answers (source not in the prebuilt package).
- [x] Technical: the size of the record (point 4). Named by the implementation: slot 97, 92 bytes, version 1 (5a3972c15).
- [x] **DECIDED 2026-12-22 by the coordinator: the chip read is in, record version 2, detection and record only. Technical: how does detection read the chip state (version register, socket mode, socket status, hardware address register)?** This replaces option C of 2026-12-21, which rested on a wrong fact: the text of option B said that the library does not expose the SPI device or lock. It has a public read that takes the lock (see Context). Built is B in the form of point 4, supported by otgw-dev-2 after reading the source. The read is safe next to the driver task (one transaction under the lock, and reading changes nothing) and does not block on a silent chip, because the ESP32 drives the clock. The options as they were put:
  - **A) Only what the driver already exposes:** the link bit, our counters and the two stamps. Cost: nothing new on the SPI bus, no race, no new code near a hang. Limit: a stopped driver task shows in its stamp, but a chip without setup does not; "everything alive, nothing leaves" is case 2 by elimination only.
  - **B) A transaction of our own on the SPI bus** under the driver's SPI lock: version register, socket mode and status, hardware address register. Cost: the library does not expose the driver's SPI device or lock, and how to reach them without changing a library is not checked; a read while the driver sits in a transfer could wait without a bound unless the lock has a time limit (not checked); new bus code in the supervisor at the moment of a hang. Gain: proves case 2 directly and separates a dead bus from a chip without setup.
  - **C) A first, B only after a field record shows "everything alive, nothing leaves".** Cost: one more hang may be needed. Gain: no new bus code before 2.0.0.
  - **Architect's recommendation: C.** A already separates what it can; B adds bus code to the supervisor at the worst moment without hardware proof. A bench proof (a reset pulse on a running unit) can show first whether case 2 behaves as read, so that B is written against known behaviour. The coordinator decides; Robert only if B enters 2.0.0.
- [x] Technical: can the driver be uninstalled and installed again at runtime without a call that waits without a bound (point 8)? ANSWERED 2026-12-22 from the source at the build commit: not through the library, see point 8.
- [x] **Technical, DECIDED 2026-12-22 by the architect: as written, the portal may open.** Should the boot after a restart of step 3 case (a) (no stored WiFi, link up, no address) open the setup portal? As written it does, by ADR-363's own rule. The other way is a new mark that keeps the portal closed on that boot and keeps trying the wire. Architect's advice: keep it as written. The portal does not stop the OT engine, it closes when the wire gets an address, it is what any boot of such a unit does when DHCP is dead, and it gives a local way in to a unit that is otherwise unreachable; a new mark is more RTC state for no gain in reachability.
- [x] **Robert, how the unit recovers, and the acceptance. DECIDED 2026-12-22: A.** His choice, interactive, 12:35, in the coordinator session, verbatim: "A. Eerst wifi, anders herstart (Recommended)" (relayed by the coordinator; the question was also sent as DM 1584892214364872887). The options as asked:
  - **A) The stored WiFi first, otherwise a restart.** The unit stays on WiFi until the cable is replugged or it restarts, an exception to "the wire wins" (ADR-363).
  - **B) Always a restart.** The wire gets a new chance at once, but OpenTherm stops for a moment at every hang and SAT sends nothing for 60 s after it.
  - **C) Record only.** The unit stays unreachable until the power is cycled.
  - The question also said: with A or B the network chip gets a longer reset pulse at every start; it is not proven that a restart is enough; the reporting tester gets a restart at every hang with A as well; and there is no test with a cable on our side.
- [x] The release of the recovery steps (point 5): 2.0.0, Robert's direction of 2026-12-22, "A. Herstel in 2.0.0 (Recommended)" (relayed by the coordinator). Point 8 has no release.
- [x] **Not a decision; a field check that stays open in TASK-3628.** Does less than a power cycle end a hang? At the next hang, on a build with the record after a wait of at least 10 minutes: replug the cable, then press the reset button, then cycle the power, and note which one brought the unit back. A replug points to a closed socket; the reset button says that a restart can work; only the power says that step 3 does not help this unit.

**Before the recovery steps land on dev** (rewritten 2026-12-22; it was a list before acceptance, which asked for code on dev that waits for the same bundle):

1. Done 2026-12-22: Robert has accepted this ADR in form A. The question named the hold of point 5.2 as an exception to "the wire wins" (ADR-363).
2. The detector and the record (points 1 to 4) are on dev with their host tests green.
3. The host tests of the recovery steps have shown red on the old code and green on the new.

Reading status: otgw-docs opened every citation at origin/dev ef11545af on 2026-12-21 and closed its points. otgw-dev-2 tried to refute the text of 2026-12-22 at the driver source of the build commit and the datasheet; every correction is taken in. Not read by anyone: the lwIP routing source. The captures themselves were not opened by the architect.

## Related Decisions

- ADR-363 (wired Ethernet first at every boot): amended by point 5.2, one exception to its point 4. Its points 2 and 3 cover a link that drops; this ADR covers a link that stays up.
- ADR-258, ADR-261, ADR-330 (starved-heap rules of the WiFi supervisor): scope widened to the active transport, rules unchanged. ADR-258 and ADR-261 are built and move into the shared decision function with TASK-3628; ADR-330 is accepted and unbuilt (TASK-2038, 2.1.0).
- ADR-211 (no portal after a WiFi supervisor restart): applies as written. The restart of step 3 case (b) is a third supervisor restart that sets its mark; in case (a) the mark is not set and would not apply (Decision point 5 step 4).
- ADR-335 (Ethernet before the portal without stored WiFi) and its boot-loop guard: unchanged. Step 5.3 is a software restart with its own cap.
- ADR-356 (Proposed, relay supervisor for an OpenTherm stall): separate; this ADR never touches the OT bus.

## References

- TASK-3628 (the hangs, their captures and the DHCP server log; the notes on lane/boot-path), TASK-3641 (plan A of the wired interface and its counters, on dev: 0ca8236e1, 1a3a1a71c, 501f5734c), TASK-3634 (blocking DHCP attempt on hot-plug), TASK-3339 (wired-first wiring), TASK-3482 (field row).
- Driver source at the build commit 9bb7aa84fe, opened by the architect 2026-12-22: `esp_eth.c`, `esp_eth_mac_w5500.c`, `esp_eth_phy_w5500.c`. Upstream: esp-eth-drivers issues 151, 178, 198 and 201; ESP-IDF b37764cd1 (in v5.5.6, not in v5.5.4); esp-lwip fd432e4e `src/api/tcpip.c`.
- `src/OTGW-firmware/networkStuff.ino:606-967` (WiFi dead-link supervisor), `:981-982` (early return on Ethernet).
- `src/OTGW-firmware/Ethernet.ino:115-126` (switch to Ethernet, radio off), `:203-215` (link check at that commit; `:273-322` since TASK-3641, with the two-sample debounce).
- `src/libraries/Platform/src/platform_esp32.h:157-159` (gateway of the WiFi station), `:737-800` (probe shims).
- Prebuilt libraries 5.5.0+sha.9bb7aa84fe: `sdkconfig:2136`, `:2695`; `lwip/raw.h:108`; `esp_netif.h:119`; `esp_netif_net_stack.h:38`; `esp_eth_driver.h:163-183`, `:276`.
- Tester's summary of the three hangs and the DHCP server log: #beta-testing message 1584587199297364131 (relayed; not opened by the architect).
- Local esp-idf v5.5 tree at 8c750b08 (not the build's commit 9bb7aa84fe; otgw-dev-2 confirmed the points at the build commit): `esp_eth_phy_w5500.c:70-91`, `esp_eth.c:149-158`, `:187-191`, `esp_eth_mac_w5500.c:285`, `:338-362`, `:372-381`, `:516-526`, `:626-634`, `:659-668`, `:826-831`.
- `src/OTGW-firmware/SATcontrol.ino:9366-9368`, `helperStuff.ino:745`, `platform_esp32.h:560-568`, `:946-967`, `:1385`, `OTGW-ModUpdateServer-esp32.h:1034`, `OTGW-firmware.ino:71-75`, `:262-269` (all opened at origin/dev adf36e195 after the rebase). Prebuilt libraries `sdkconfig:2538`, `:2669`.
- EthernetESP32 1.0.2: `Ethernet.h:36`, `:70`; `Ethernet.cpp:50-63`, `:104-116`. arduino-esp32 `NetworkInterface.h:71`, `:83`.
