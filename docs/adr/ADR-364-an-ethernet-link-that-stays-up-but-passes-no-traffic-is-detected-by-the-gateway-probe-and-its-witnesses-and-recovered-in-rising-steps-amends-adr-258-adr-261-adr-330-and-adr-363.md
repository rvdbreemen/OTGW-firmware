---
id: "ADR-364"
title: "An Ethernet link that stays up but passes no traffic is detected by the gateway probe and its witnesses and recovered in rising steps (amends ADR-258, ADR-261, ADR-330 and ADR-363)"
status: "Proposed"
date: "2026-12-21"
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

Proposed, 2026-12-21.

## Status History

```yaml
status_history:
  - date: 2026-12-21
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
```

## Context

An OTGW32 that runs on wired Ethernet can lose all network traffic while the cable link stays up, and today nothing in the firmware notices it. Terms used below: ICMP (the ping protocol), MQTT (the message protocol to the home automation broker), REST (the HTTP interface of the web UI), DHCP (automatic address assignment), LWT (the "offline" message a broker sends for a client that went silent), RTC (memory that survives a software restart), SPI (the bus to the W5500 Ethernet chip), SAT (the Smart Autotune Thermostat function), lwIP (the network stack of the firmware), pcb (an lwIP connection record), netif (an lwIP network interface).

**What happened (TASK-3628).** A tester capture of 2026-12-21, firmware 2.0.0-beta.642, an OTGW32 on Ethernet. The architect read the task description, not the capture itself. The telnet stream ends at 08:28:11.7, the broker reports LWT offline about 90 s later, and every REST snapshot after that times out. The health snapshots before the hang are flat (free heap 75 to 79 kB, largest block 31732 B, largest loop gap 1429 ms). The tester reports that SAT kept running and that the unit did not reboot; that is their observation and is not in the capture. An earlier hang came after about 14 h 40 min of uptime, this one after about 11 h 20 min. **The cause of the hang is unknown.** This ADR does not explain or fix it; TASK-3628 acceptance criterion 2 (localise the hang to one layer) stays open.

**Why nothing noticed it** (read at origin/dev 655e1b6f9):

- `loopWifi()` returns at once while Ethernet is the active transport and resets the dead-link check, with the comment "The dead-link check is WiFi-only" (`networkStuff.ino:981-982`).
- `loopEthernet()` runs on a 5 s timer and reads only `Ethernet.linkStatus()` (`Ethernet.ino:203-215` at that commit; since TASK-3641 a fall back to WiFi needs two down samples in a row, `Ethernet.ino:285-312`). A link that is up while no traffic passes is seen by nothing.
- ADR-363 point 2 (wire lost for longer than 5 s) and point 3 (the flap rule) are about a link that drops. They do not cover a link that stays up.

**What exists for WiFi.** The WiFi dead-link supervisor (TASK-1450, `networkStuff.ino:606-967`; ADR-211, ADR-258 and ADR-261 are in the code, `:848` and `:937`; ADR-330 is accepted and not built: no line of `src/OTGW-firmware` carries it at origin/dev 2587be629, and its task TASK-2038 is To Do for 2.1.0) sends 3 ICMP echo requests 2 s apart to the default gateway every 60 s (`:642-644`), through one raw ICMP pcb that exists only during the probe (`platform_esp32.h:737-800`). It is armed only after the gateway has answered once (`networkStuff.ino:776-782`, `:800`). After 8 unanswered probes in a row (`:646`, `:807`) it looks at the witnesses: MQTT connected, a REST request within 60 s, or a byte on port 25238 within 60 s (`:729-734`, `:648`); a witness means no action (`:810-816`). Without a witness it forces a reconnect (`:830-833`), and after 8 more dead probes it restarts (`:835-838`), at most 3 times, counted in RTC memory (`:649`, `:685`, `:818-828`).

**What can be measured on the wire** (prebuilt libraries 5.5.0+sha.9bb7aa84fe, read by the architect):

- No ready receive counter: `# CONFIG_LWIP_STATS is not set` (`sdkconfig:2695`). The Ethernet command list has no statistics command (`esp_eth_driver.h:163-183`). The per-interface counters are off as well: `lwipopts.h:1061-1072` and `opt.h:2323-2324`, read by otgw-docs as second reader, not by the architect.
- Two count-it-yourself hooks exist: `esp_netif_tx_rx_event_enable()` (`esp_netif.h:119`, `CONFIG_ESP_NETIF_REPORT_DATA_TRAFFIC=y` at `sdkconfig:2136`) and `esp_eth_update_input_path()` (`esp_eth_driver.h:276`, handle through `getEthHandle()`, EthernetESP32 1.0.2 `Ethernet.h:70`).
- The gateway address and the interface of the wire are available: `EthernetClass` is a `NetworkInterface` (`Ethernet.h:36`) with `gatewayIP()` and `netif()` (`NetworkInterface.h:71`, `:83`). The WiFi supervisor reads its gateway from the WiFi station (`platformWifiGatewayV4()`, `platform_esp32.h:157-159`), which is not the gateway of the wire.

**Three facts that shape the decision:**

1. The probe pcb is created with `raw_new(IP_PROTO_ICMP)` and is bound to no interface (`platform_esp32.h:745`); lwIP routing picks the interface. While the wire is active the radio is off (`WiFi.mode(WIFI_OFF)`, `Ethernet.ino:126`), so the wire should be the only route. The lwIP routing source is not in the prebuilt package and was not read. `raw_bind_netif()` exists (`raw.h:108`), and `esp_netif_get_netif_impl()` gives the lwIP interface (`esp_netif_net_stack.h:38`).
2. `EthernetClass::begin(mac, timeout)` waits in a `delay(10)` loop until an address arrives or the timeout ends (EthernetESP32 `Ethernet.cpp:50-63`), and `EthernetClass::end()` waits in a `delay(10)` loop without a time limit until the interface reports stopped (`Ethernet.cpp:104-116`). The OT engine runs from `loop()`, so a recovery step that calls these as they are can stall it (ADR-363, clarification of 2026-12-21; TASK-3634).
3. Every probe call takes the lwIP core lock from the loop task (`platform_esp32.h:740`, `:762`, `:791`). If the hang is a network task that holds that lock, the loop blocks there. That risk exists today as well: the loop task already takes the same lock, for instance for the snapshot at a new heap minimum (`platformTcpHoldSnapshot()`, `platform_esp32.h:507-520`; its comment says it is called when the loop task sees a new free-heap minimum). Whether the loop kept running in the tester's hang is not in the capture.

**No hardware proof is possible on our bench:** there is no bench unit with a cable. Proof is by host test only; the tester's cabled unit and remote telemetry (TASK-3482) give the field proof.

## Decision

Proposal (Proposed, not accepted; the coordinator chose the direction on 2026-12-21, his words, not Robert's; Robert decided the times and the restart step on 2026-12-21, see Open Questions): while Ethernet is the active transport, the existing dead-link rules judge the wire through a gateway probe over the Ethernet interface plus the existing witnesses, a dead verdict writes a record, and recovery goes in rising steps that leave the OT engine and SAT running until the last one.

1. **Scope.** Only while `state.net.eMode == NET_ETHERNET` on a board with a W5500. The WiFi supervisor is unchanged while WiFi is the active transport.
2. **Detection, same rules as WiFi.** The gateway of the Ethernet interface gets 3 ICMP echo requests 2 s apart every 60 s. The check is armed only after that gateway has answered once since the wire became active; a new gateway address disarms it. Dead means: 8 probes in a row unanswered AND no witness (MQTT connected, a REST request within 60 s, a byte on port 25238 within 60 s). The starved-heap rules of ADR-258 and ADR-261, which are in the code, apply to the wire in the same way. One pure decision function serves both transports, so there is one rule set and one test set. ADR-330 is accepted and unbuilt: its rule enters that function with TASK-2038, for both transports at once, and until then neither WiFi nor the wire has it (coordinator, 2026-12-21).
3. **The probe leaves over the wire.** The probe pcb is bound to the Ethernet interface with `raw_bind_netif()` while Ethernet is the active transport. It costs one call and removes the doubt of fact 1, also for a later state in which both interfaces are up.
4. **A record at every dead verdict,** written before any recovery step: uptime, link state, the age of each witness, the dead-probe count, free heap and largest block, and the step that follows. No hardware address, no network address and no host name. It fits the existing crash log and RTC budget; the implementation names the bytes and `scripts/check_rtc_layout.py` passes.
5. **Recovery in rising steps.** A dead verdict (8 unanswered probes in a row without a witness, about 8 minutes) starts step 2, or step 3 at once when no WiFi is stored:
   1. *Restart the Ethernet interface: dropped on 2026-12-21, not part of this proposal.* The library's `end()` waits without a time limit for the interface to report stopped (EthernetESP32 1.0.2 `Ethernet.cpp:104-116`, read by the architect and by otgw-dev-2), the loop task would be the caller, and a stuck driver is the case in which that wait is least likely to end. A stop of our own through the driver handle would skip the library's teardown, and a later start on a half-stopped object cannot be shown to work without a cabled unit. The step numbers below are kept. A bounded Ethernet restart can come back as its own task when the records of point 4 show cases for which a restart is too heavy.
   2. *Switch to the stored WiFi,* at the first dead verdict. The wire is then held, because this link never dropped. While the wire is held nothing switches back to it: not the existing return in `loopEthernet()` (`Ethernet.ino:303-306` since plan A of TASK-3641: every 5 s while WiFi is active and the link is up, it calls `switchToEthernet()` as soon as the interface has an address; before plan A it called `startEthernet(2000)` and could block a loop pass for 2 s in every 5 s, TASK-3634; without the hold the unit would be back on the dead wire within about 5 s), and not the 30 s return of ADR-363 point 4, wherever that lands. The hold blocks the switch only, not DHCP (changed 2026-12-21 after the second read of TASK-3641): since plan A of TASK-3641 the firmware starts the wired interface once and no longer starts DHCP itself; the network stack starts the DHCP client at every link-up (by reading a local esp-idf v5.5 tree at 8c750b08, not the build's commit: `esp_eth_netif_glue.c:119`, `esp_netif_handlers.c:48-49`). So a held wire can keep an address while the unit runs on WiFi. The WiFi station has route priority 100 and Ethernet 50 (`esp_netif_defaults.h:54`, `:94`, same tree), so WiFi is the default route when both are up. Not read: the lwIP routing source, so this ADR does not claim that no reply leaves by the held wire. The hold ends when the link goes down and comes up again (the cable was replugged), after 60 minutes for one new try, or at a restart. The new try does not wait in a loop pass (ADR-363, clarification of 2026-12-21). The armed state of the wire is kept across the hold while the gateway address is the same, so a wire that is still dead after the return is judged again after 8 probes. Without stored WiFi this step is skipped.
   3. *Restart the gateway.* Two cases, no other: (a) no WiFi is stored: at the first dead verdict, so after about 8 minutes; (b) WiFi is stored but step 2 gave no connection: at the moment the existing WiFi code gives up after two failed attempts, about 60 s after the switch (`networkStuff.ino:664-665`; today the AP fallback starts there), so after about 9 minutes. That moment is not a new dead verdict. In case (b) the restart runs instead of the AP fallback: no AP is started first. It runs at that same moment (two failed attempts) in the two variants of that code as well (`networkStuff.ino:669-677`): with the no-portal setting (TASK-1645), where the WiFi code would keep retrying without a restart, and on a starved heap (TASK-2923), where it would skip the AP and restart only after 10 attempts. The no-portal setting forbids a portal and an AP, and the restart opens neither. Once the cap is reached each variant behaves as it does today. When step 2 did give a WiFi connection there is no restart by this ADR: from then on the WiFi supervisor judges the WiFi link by its own rules. Counted toward a cap of 3 in RTC memory, cleared after an hour of a live link, as for WiFi. At the cap: no more restarts. Without stored WiFi the unit then takes no further action on the wire and stays silent until the network returns or the power is cycled (the WiFi supervisor at its cap still forces one reconnect per 15 minutes, `networkStuff.ino:818-828`; the wire has no such lighter action since step 1 was dropped). With stored WiFi the existing WiFi path continues at the cap (AP fallback and retries, as today). The record of point 4 is still written.
   4. *The boot after a restart of step 3* (traced in the code, `networkStuff.ino:573-580`, `:596-604`): in case (b) the restart runs while WiFi is the active transport, so it sets the skip-portal mark of ADR-211 like the two existing supervisor restarts (`:837`, `:1063`), and the next boot opens neither the portal nor the AP fallback. In case (a) the mark is not set (it does nothing while Ethernet is active, `:575-577`) and would not apply (it needs stored WiFi, `:603`). That boot follows ADR-363: the wire first; with the link up and no address after the DHCP wait it opens the setup portal, which since TASK-3618 does not block the OT engine. This ADR does not change that rule; see Open Questions.
6. **The OT engine and SAT keep running** in step 2. Step 3 interrupts them for one boot, as a WiFi supervisor restart does today.
7. **Scope split (coordinator, 2026-12-21).** Points 1 to 4 change no behaviour (a detector and a record) and may land in 2.0.0 before acceptance. Point 5 waits for Robert's acceptance of this ADR.

**Amendments this ADR proposes:** ADR-258, ADR-261 and ADR-330 keep their rules (ADR-330's is not built yet, TASK-2038); their scope widens from "the WiFi supervisor" to "the dead-link supervisor of the active transport". The existing return to the wire in `loopEthernet()` (`Ethernet.ino:303-306`) and ADR-363 point 4 get one exception: no automatic return to a wire that is held after a dead verdict (point 5.2).

**Consequence for a user setting (named in the acceptance question):** with the no-portal setting (TASK-1645) the WiFi code today never restarts the gateway; it keeps retrying. Under this ADR a unit with that setting, a wire that was judged dead and stored WiFi that does not connect does restart (step 3 case (b)), at most 3 times. The setting keeps its meaning: no portal and no AP are opened, also not on the boot after that restart. Without this the unit would stay silent for ever.

## Decision Contract

### Must

- Judge the wire only while Ethernet is the active transport, with the gateway of the Ethernet interface as the probe target.
- Bind the probe pcb to the Ethernet interface while Ethernet is the active transport.
- Use one decision function for WiFi and Ethernet, pure enough for a host test on the real code.
- Write the record before any recovery step, without hardware address, network address or host name.
- Keep the OT engine and SAT running in every step except the restart.
- While the wire is held after a dead verdict, block every return to it (the switch; DHCP on the wire is started by the network stack and is not blocked): the existing path in `loopEthernet()` (`Ethernet.ino:303-306`) and the 30 s return of ADR-363 point 4.
- Set the ADR-211 skip-portal mark before the restart of step 3 case (b).
- Count restarts toward the cap of 3 and stop restarting at the cap.

### Must Not

- No recovery step (point 5) on dev before Robert has accepted this ADR.
- No per-frame hook and no rebuild of the prebuilt network libraries for a counter.
- No call that waits without a bound in `setup()` or in a loop pass.
- No action while a witness shows traffic, and none before the gateway has answered once.
- No recovery step opens the setup portal. (The boot after a restart follows ADR-211 and ADR-363, Decision point 5 step 4.)

### Exceptions

- A router that drops ICMP, or a static address without a gateway, never arms the check: such a unit keeps today's behaviour.
- A gateway that answers while the broker is dead is not caught. That equals today's WiFi behaviour. ADR-330 will catch part of it under a starved heap (a REST request without a completed response counts as dead even when the gateway answers), on both transports, once TASK-2038 builds it; today no code does.

### Verification

- Host test on the real decision function: armed and not armed, 7 and 8 unanswered probes, each witness alone, a changed gateway address, the starved-heap cases of ADR-258 and ADR-261, WiFi and Ethernet. No ADR-330 case: that rule and its tests come with TASK-2038. Each rule has a red mutant; red on origin/dev first where the rule is new.
- Host test of the record: fields, size, and no address or name in it; `python scripts/check_rtc_layout.py` on the built ELF.
- Host test or source gate: the probe pcb is bound while Ethernet is active.
- Recovery (after acceptance): host test of the step order, the hold of the wire, the skip without stored WiFi and the cap.
- Not possible on our bench: any run with a cable. Field proof is the tester's cabled unit with a capture, and a remote telemetry field row (TASK-3482).

## Alternatives Considered

- **Count received frames with `esp_netif_tx_rx_event_enable()`.** Not chosen (coordinator, 2026-12-21): it posts an event per frame, and the cost on a busy network was not measured.
- **Count frames by replacing the driver input path (`esp_eth_update_input_path()`).** Not chosen (coordinator, 2026-12-21): it rests on how the glue between driver and stack forwards frames, and that source is not in the prebuilt package.
- **Turn on lwIP statistics.** Not chosen: it needs our own build of the prebuilt libraries, a new build dependency for one counter.
- **Witnesses only, no probe.** Not chosen: a quiet unit (no REST client, MQTT off) would be judged dead while its network is fine.
- **Probe the broker instead of the gateway.** Not chosen: it would close the blind spot of a dead broker, but a broker that is down or outside the local network would make a healthy wire look dead.
- **Restart only the Ethernet interface as the first step.** Not chosen (2026-12-21): it cannot be bounded from our side, see Decision point 5 step 1.
- **Restart at once at the first dead verdict.** Not chosen: a restart interrupts the OT engine and SAT; the cheaper steps come first.
- **Do nothing until the cause is known.** Not chosen: the tester's unit stayed unreachable until a manual power cycle, twice, and the cause may stay unknown for a long time. The record of point 4 also helps to find it.

## Consequences

**Positive:**

- A wired unit that goes silent is noticed after about 8 minutes and gets a recovery path; today it stays unreachable until someone cycles the power.
- One rule set for both transports: less code to trust, one set of host tests.
- The record gives the first data from inside a hang, which TASK-3628 needs.

**Negative:**

- The recovery may not help. The cause is unknown. The WiFi fallback helps only when working WiFi is stored; otherwise only the restart step is left, and it interrupts the OT engine for one boot. Mitigation: the cap of 3, and the record shows which step ended the hang.
- A false dead verdict costs a switch to WiFi or a restart. Mitigation: armed only after an answer, 8 probes, three witnesses, the cap of 3.
- A unit that falls back to WiFi stays there for up to 60 minutes although its cable is plugged in. Mitigation: a replug ends the hold at once.
- A unit without stored WiFi at the cap of 3 stays silent on a dead wire until the network returns or the power is cycled. That is today's behaviour from the first minute; the cap only bounds the restarts.
- The probe takes the lwIP core lock from the loop task (fact 3). If a hang holds that lock the loop stops with it. Not new, but this ADR adds callers on the wire.
- More cases in the network state machine next to ADR-363 (wire first, 5 s loss, flap rule, return).
- Nothing here is proven on hardware before a tester runs it.

## Open Questions

- [x] **Robert, the time before a silent wire counts as dead and the restart step. DECIDED 2026-12-21: A.** Robert, DM 1584541320339525734 (REST 2026-12-21T12:01Z), verbatim: "A", a reply to the coordinator's DM 1584541116194357279 that listed A, B and C. Option A as put to him: the WiFi values, 8 probes of 60 s, so about 8 minutes per step, restart allowed, at most 3 times. His answer settles this question only; he did not accept the ADR with it, so the status stays Proposed. The options as asked:
  - **A) The WiFi values:** about 8 minutes per step, restart allowed with the cap of 3. Consequence: a silent unit is reachable again after 8 to 24 minutes; the OT engine is interrupted only by the restart, for one boot, as with WiFi today. Architect's advice.
  - **B) The same times, no restart.** Consequence: the OT engine is never interrupted, but a unit without working WiFi stays unreachable until a power cycle.
  - **C) Shorter, about 4 minutes per step, restart allowed.** Consequence: faster recovery, but a router reboot of a few minutes can trigger a step.
  - **The consequence of A as the Decision stands now** (changed after his answer; his choice stands; the acceptance question shows him this line): the Ethernet restart step was dropped, so the options above, written for three steps, no longer describe the ladder. Now: after about 8 minutes without an answer and without a witness the unit switches to the stored WiFi and holds the wire; if that WiFi does not connect it restarts about a minute later, so after about 9 minutes. A unit without stored WiFi restarts as its first step, after about 8 minutes. At most 3 restarts; after that a unit without stored WiFi takes no further action on the wire, while on WiFi the supervisor at its cap still forces one reconnect per 15 minutes.
- [x] **Technical: can the Ethernet interface be stopped and started again at runtime without a call that waits without a bound? ANSWERED 2026-12-21: no, step 5.1 is dropped.** otgw-dev-2 read EthernetESP32 1.0.2 `Ethernet.cpp:50-125`: `end()` waits without a time limit (`:114-116`) and returns without teardown when the stop call fails (`:109-111`); `begin(mac, timeout)` is bounded by its argument (`:50-63`). Not read: what the driver stop does on a chip that no longer answers (source not in the prebuilt package).
- [ ] Technical: the size and place of the record (point 4) in the crash log and RTC budget.
- [ ] Should the boot after a restart of step 3 case (a) (no stored WiFi, link up, no address) open the setup portal? As written it does, by ADR-363's own rule. The other way is a new mark that keeps the portal closed on that boot and keeps trying the wire. Architect's advice: keep it as written. The portal does not stop the OT engine, it closes when the wire gets an address, it is what any boot of such a unit does when DHCP is dead, and it gives a local way in to a unit that is otherwise unreachable; a new mark is more RTC state for no gain in reachability.
- [ ] The release of the recovery steps (point 5) is not decided.

**Before acceptance** (each must be true, or the ADR text is changed first):

1. Done 2026-12-21: step 5.1 (restart the Ethernet interface) is removed from the Decision, see the answered question above.
2. The record of point 4 has a named size and place, and `scripts/check_rtc_layout.py` passes (U2).
3. The detector (U1) is on dev with its host tests green, and the note on how the bound probe leaves over the wire is cited.
4. Robert agrees with the hold of point 5.2, because it amends point 4 of ADR-363, which he accepted.
5. The release of the recovery steps is decided.
6. Done 2026-12-21: otgw-docs, as second reader, opened every citation at origin/dev ef11545af and tried to refute them (six findings and two follow-up points, all taken into the text), read the changed text and closed the point. Not read by anyone: the lwIP routing source and what the driver stop does on a chip that no longer answers; the capture itself was not opened.

## Related Decisions

- ADR-363 (wired Ethernet first at every boot): amended by point 5.2, one exception to its point 4. Its points 2 and 3 cover a link that drops; this ADR covers a link that stays up.
- ADR-258, ADR-261, ADR-330 (starved-heap rules of the WiFi supervisor): scope widened to the active transport, rules unchanged. ADR-258 and ADR-261 are built and move into the shared decision function with TASK-3628; ADR-330 is accepted and unbuilt (TASK-2038, 2.1.0).
- ADR-211 (no portal after a WiFi supervisor restart): applies as written. The restart of step 3 case (b) is a third supervisor restart that sets its mark; in case (a) the mark is not set and would not apply (Decision point 5 step 4).
- ADR-335 (Ethernet before the portal without stored WiFi) and its boot-loop guard: unchanged. Step 5.3 is a software restart with its own cap.
- ADR-356 (Proposed, relay supervisor for an OpenTherm stall): separate; this ADR never touches the OT bus.

## References

- TASK-3628 (the hang, tester capture 2026-12-21, firmware 2.0.0-beta.642), TASK-3634 (blocking DHCP attempt on hot-plug), TASK-3339 (wired-first wiring), TASK-3482 (field row).
- `src/OTGW-firmware/networkStuff.ino:606-967` (WiFi dead-link supervisor), `:981-982` (early return on Ethernet).
- `src/OTGW-firmware/Ethernet.ino:115-126` (switch to Ethernet, radio off), `:203-215` (link check at that commit; `:273-318` since TASK-3641, with the two-sample debounce).
- `src/libraries/Platform/src/platform_esp32.h:157-159` (gateway of the WiFi station), `:737-800` (probe shims).
- Prebuilt libraries 5.5.0+sha.9bb7aa84fe: `sdkconfig:2136`, `:2695`; `lwip/raw.h:108`; `esp_netif.h:119`; `esp_netif_net_stack.h:38`; `esp_eth_driver.h:163-183`, `:276`.
- EthernetESP32 1.0.2: `Ethernet.h:36`, `:70`; `Ethernet.cpp:50-63`, `:104-116`. arduino-esp32 `NetworkInterface.h:71`, `:83`.
