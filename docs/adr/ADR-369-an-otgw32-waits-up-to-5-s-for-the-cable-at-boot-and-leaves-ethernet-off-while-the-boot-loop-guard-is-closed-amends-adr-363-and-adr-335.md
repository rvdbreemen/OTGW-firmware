---
id: "ADR-369"
title: "An OTGW32 waits up to 5 s for the cable at boot and leaves Ethernet off while the boot-loop guard is closed (amends ADR-363 and ADR-335)"
status: "Accepted"
date: "2026-12-22"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-335"
  - "ADR-363"
  - "ADR-386"
topics:
  - "ethernet"
  - "boot-order"
  - "boot-loop-guard"
  - "otgw32"
aliases:
  - "Wait 5 s for the cable at boot"
  - "Ethernet off after repeated crashes"
components:
  - "Boot network choice: link wait before WiFi"
  - "Boot-loop guard: Ethernet stays off while closed"
symbols:
  - "bootLinkRule"
  - "bootNetworkChoice"
  - "bootGuardAllows"
  - "initEthernet"
  - "runOTDirectEngine"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-369 An OTGW32 waits up to 5 s for the cable at boot and leaves Ethernet off while the boot-loop guard is closed (amends ADR-363 and ADR-335)

## Status

Accepted, 2026-12-22.

Guideline-level per ADR-080: guarded by host tests, no `evaluate.py` gate (`binding: false`).

**Decision Maker:** Robert decided both behaviours on 2026-12-22 (quoted below) and accepted this ADR the same day. The rules that go further than those two answers are technical choices by Agent: Claude (otgw-architect).

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-22
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 10:09 on 2026-12-22, in the architect session, clicked: \"Ja, accepteren (Recommended)\". The same batch: Open Question 2 \"Nee, laten zoals het is\", and the new text of TASK-3339 AC2 \"Ja, nieuwe eis (Recommended)\"."
    changed_via: adr-kit lifecycle
```

## Context

Terms: Dynamic Host Configuration Protocol (DHCP) hands out the IP address; the physical-layer chip (PHY) of the Ethernet port reports whether a cable has link; OT (OpenTherm) is the bus to the boiler; DNS (Domain Name System) turns names into addresses; MQTT (Message Queuing Telemetry Transport) carries the values to the home automation; USB (Universal Serial Bus) is the service port; a DM (direct message) is a question to Robert on Discord; the portal is the WiFi setup page of the unit. W5500 is the Ethernet chip of the OTGW32. Code was read on 2026-12-22 at origin/dev 9ff40aad4; nothing was run.

ADR-363 says that an OTGW32 tries the cable first at every boot, and ADR-335 Decision 5 adds a guard against crash loops. Neither is wired into the boot yet: `BootEarlyPath.h` holds only the pure decisions (TASK-3339). Reading the code for that wiring showed two gaps.

**Gap 1: the cable is reported too late.** ADR-363 probes the link once, for a few milliseconds, and goes to WiFi at once without one. But the Ethernet library does not read the cable at that moment. `linkUp()` is a flag that the driver sets through an event (EthernetESP32 1.0.2, `Ethernet.cpp:141-146`, `:292-300`), and the driver reads the PHY about every 2 s (readings recorded in ADR-363 and TASK-3641; not measured by us). So a probe right after the start almost always says "no cable", also when one is plugged in, and the unit starts on WiFi.

**Gap 2: the guard does not keep Ethernet off.** After two crashed boots the guard opens the portal instead of the wired path. When ADR-335 was written the portal blocked `setup()`, so Ethernet did not start. Since TASK-3618 the portal does not block, and `initEthernet()` still runs at the end of the same `setup()` (`OTGW-firmware.ino:695`). When the crash is in the Ethernet driver, as in TASK-1730, the unit keeps crashing.

**Robert's answers** (interactive in the coordinator session, 09:35 and 09:38 on 2026-12-22, clicked labels as relayed by the coordinator; the text of the questions was read back in the DM channel):

- Question 10 (DM 1584750967507652610): "B. Ja, tot 5 seconden (Recommended)". The text of option B: "maximaal zo'n 5 seconden op de kabel wachten. De ketelaansturing loopt gewoon door. Zonder kabel komt een OTGW32 dan wel tot 5 seconden later op WiFi. De OTGW Classic verandert niet."
- Question 15 (DM 1584759315401539766): "A. Ja, overslaan (Recommended)". The text of option A: "ja, Ethernet overslaan tot de stroom eraf is geweest. WiFi en het portaal blijven bereikbaar. Nadeel: een unit met alleen een kabel krijgt pas na een stroomonderbreking weer netwerk. Het logboek meldt dat."

## Decision

At boot a confirmed OTGW32 waits at most 5 s for the cable before it starts WiFi or the portal, without holding up the boiler control, and it does not start Ethernet at all while the boot-loop guard is closed.

**1. The wait for the cable.**

| Seen after the start of the W5500 | What the unit does |
|---|---|
| no W5500 found | WiFi path at once, no wait |
| no link yet, less than 5 s | keep waiting |
| no link at 5 s | WiFi path |
| link, no address yet | wait for DHCP, at most 10 s from the first moment the link was seen (ADR-363) |
| link and address | run on the cable, no WiFi and no portal |
| link lost again while waiting | before 5 s: keep waiting until 5 s; after 5 s: WiFi path |

"WiFi path" is the order of today: a stored network connects, without one the portal opens. A cable that comes later is still picked up by `loopEthernet()`, as today.

The 5 s fits two readings of the PHY, at about 2 s and 4 s.

The wait stands in `setup()`, where `startWiFi()` is called today for this board (`OTGW-firmware.ino:643`): after the hardware is known and before the web server, MQTT and mDNS start. The wait loop calls the OT engine on every pass (`runOTDirectEngine()`, `:1240`), so the boiler control runs. Today the engine starts only in `loop()`, after all of `setup()`, so its first frame then goes out earlier than today, not later.

Standing at this place matters for two reasons. The portal needs port 80, and our own web server takes that port later in `setup()` (`:679`, `FSexplorer.ino:233`). And the services start once, on the network that was chosen, as ADR-335 Decision 3 asks.

**2. Ethernet while the guard is closed.** The W5500 is not started: not before the WiFi path, not at the end of `setup()`, and not when a cable is plugged in later. This holds until the guard clears its record at a power-on. The reset button does that too (ADR-335 Decision 5, class (a)). The unit takes the WiFi path, and one log line says that Ethernet is off, why, and that switching the power off and on brings it back.

**3. The guard counts every boot that starts the W5500** (technical choice, not in Robert's answers). ADR-335 sets the flag before the W5500 and OT-Direct start, on a boot that takes the wired path first. That stays. A boot with a forced portal also starts the W5500, later in `setup()`; that boot sets the flag too, so that a crash there counts.

## What this amends

ADR-363 and ADR-335 are Accepted and are not edited. This list takes effect with the acceptance of this ADR.

- **ADR-363, placement of the wired probe:** "link-only", "a few milliseconds" and "No link: `startWiFi()` as today" become the table above. The objection there, that a wait would delay the OT engine, is met because the engine runs during the wait.
- **ADR-363, Must Not** "Change the portal path of a unit without a cable": the portal itself does not change, but on an OTGW32 with a W5500 it opens up to 5 s later.
- **ADR-363, its amendment of ADR-335 Decision 3** ("the only wait is the DHCP wait"): there are now two waits, 5 s for the link and 10 s for the address.
- **ADR-335 Decision 5:** a closed guard also keeps Ethernet off, and the flag is set before every start of the W5500. The counting of crashes, the 120 s and the reset classes do not change.

## Decision Contract

### Must

- Start the W5500 only after `resolveHardwareMode()` returned and only when `isConfirmedOtgw32()` is true.
- Use one named constant for the link wait (5000 ms), next to `BOOT_ETH_DHCP_WAIT_MS`.
- Wait before `startWiFi()`, and before the web server, MQTT, mDNS and the WebSocket start. Start those services once.
- On every pass of the wait: run the OT engine, feed the watchdog, and read the link and the address. No single call in the wait may block.
- Before the engine runs that early: list what `loopOTDirect()` uses that `setup()` starts only later (telnet, MQTT, WebSocket, settings), and prove for each that calling it too early does no harm.
- Start Ethernet without a blocking wait, also with a static address. The library call for a static address waits up to 3 s for the link by itself (`Ethernet.cpp:86-89`).
- Set the flag of the guard before OT-Direct and the W5500 start (ADR-335), and also on a forced-portal boot that starts the W5500.
- Print the "Ethernet is off" line at boot and again in the telnet connect banner, because nobody is connected to telnet during the boot.

### Must Not

- Wait without running the OT engine.
- Open the portal after our own web server has taken port 80.
- Delay WiFi on a Classic, on a DIYLESS board or on an OTGW32 without a W5500 chip.
- Start the W5500 while the guard is closed, by any route.
- Clear the guard on a software restart, an update over the network or a USB reset.
- Erase the stored WiFi.

### Exceptions

- A forced portal (triple reset) does not wait for the cable; the portal opens at once. With a cable plugged in, Ethernet still starts later in that boot and the portal probably closes after a few seconds, as today (Open Question 2, decided by Robert). The manual must say that the cable has to be out while WiFi is set after a triple reset.

### Verification

Host tests on the real code, red before the change and green after it (TASK-3339):

- `bootLinkRule()` and `bootNetworkChoice()`: no link at 0 s and at 4.9 s waits, no link at 5 s goes on to WiFi, link at 2 s and at 4 s takes the cable. Red today: the rule answers "no link" at once (`BootEarlyPath.h`).
- The boot wiring: the OT engine runs on every pass of the wait, the portal opens before our web server starts, and each service starts once. Mutants: a wait without the engine, a portal after the web server, a second service start.
- A closed guard: the W5500 is not started before the WiFi path, at the end of `setup()` or after a cable is plugged in; the log line is there; a power-on brings Ethernet back.
- A Classic, a DIYLESS board and an OTGW32 without a W5500: no wait.

Bench unit .76 is an OTGW32 on which no W5500 was found, so it can only show "no wait, WiFi as before". The cable part needs a tester with a cable: the time from boot to link, to address and to the network, from a named beta. A crash on purpose cannot be made on a unit (ADR-335, Consequences), so the guard rests on the host tests.

## Alternatives Considered

- **Leave the link probe as it is (question 10, option A).** Not chosen by Robert. WiFi starts at once, but the cable is almost always used only later, after a switch from WiFi to the cable.
- **Wait in `setup()` without the engine.** Rejected: the boiler control would start up to 15 s later. Avoiding that was the reason behind TASK-3618.
- **Let `setup()` go on and wait in `loop()`.** This was the first draft; a second reader refuted it. Our web server would already hold port 80 when the portal opens, so a new unit without a cable probably could not be given WiFi (inferred from the code, not run). And MQTT, mDNS and the WebSocket would start twice, against ADR-335.
- **Read the PHY directly for a faster answer.** Not chosen now: it needs access next to the library, and the time a cable needs to get link after a cold start is not measured. It can replace the wait later if a tester shows that 5 s hurts.
- **Start WiFi and Ethernet together and let the cable win.** Rejected: ADR-363 puts the cable first, and every WiFi connect clears the DNS server that the cable received (TASK-3629, TASK-3641).
- **Leave Ethernet on while the guard is closed (question 15, option B).** Not chosen by Robert. The guard would not stop a crash loop in the Ethernet driver.
- **Turn Ethernet on again after 120 s without a crash.** Not chosen: Robert's answer is "tot de stroom eraf is geweest", and the driver could then crash again every few minutes.

## Consequences

**Positive:**

- A unit with a cable normally starts on the cable, without a switch from WiFi a few seconds later.
- When the cable is taken within the wait, no WiFi connect clears the DNS server that the cable received.
- A crash loop in the Ethernet driver ends after two crashes, and the unit stays reachable over WiFi or the portal.

**Negative:**

- An OTGW32 with a W5500 but without a cable gets WiFi or the portal up to 5 s later at every boot. With a cable but without a DHCP server it takes up to 15 s.
- A unit with only a cable has no network after two crashed boots until someone switches the power off and on. *Mitigation:* the setup portal is open, and the log says what to do.
- The guard counts every crash in the first 120 s, not only crashes in the Ethernet driver. Another fault that crashes twice at boot therefore also turns Ethernet off.
- An update over the network does not clear the guard, because it restarts by software. A fixed firmware uses the cable again only after a power-off.
- The web page, MQTT and telnet also start later by the time of the wait. Without a network they could not be used anyway.
- After the wait the rest of `setup()` runs without the OT engine, so there is one gap in the frames before `loop()` starts. The engine is also silent for about 0.5 s when the portal opens (`delay(500)` in the WiFiManager library, `WiFiManager.cpp:531`). *Mitigation:* measure the gap on .76; the OpenTherm specification asks for a frame at least every 1.15 s and allows a heat demand on a silence of 5 s or more (cited at `OTGW-firmware.ino:1235-1239`).
- WiFi that is entered in the portal while the guard is closed works after the software restart that follows. Ethernet stays off then too.
- After a triple reset the portal does not stay open while a cable with a network is plugged in (Robert, Open Question 2). *Mitigation:* the manual says to pull the cable first.
- The 5 s and the 10 s are not measured on a real cable.

## Open Questions

- [x] 1. Does Robert accept this ADR? The two answers above settle the behaviour. The coordinator asks for the acceptance separately. - **Answered 2026-12-22 by User: Robert van den Breemen:** Yes. His words, interactive, 10:09: "Ja, accepteren (Recommended)".
- [x] 2. Should the portal stay open after a triple reset when a cable is plugged in? Today it probably closes after a few seconds: the unit gets an address over the cable, switches, and `loopWifiPortal()` stops the portal (`Ethernet.ino:300-305`, `networkStuff.ino:303-310`; read, not run). Someone who wants to set WiFi must then pull the cable first. Option A: leave it and write it in the manual. Option B: do not start Ethernet in that boot; the portal stays, and the unit uses the cable again after the next restart. Advice: B, because a triple reset is a request for the portal, and ADR-363 point 6 promises that manual WiFi setup stays possible. - **Answered 2026-12-22 by User: Robert van den Breemen:** Option A, leave it as it is. His words, interactive, 10:09: "Nee, laten zoals het is".

## Related Decisions

- **ADR-363** (Accepted): amended as listed above; the order "cable first at every boot", the 10 s, the flap rule and the return to the cable stand.
- **ADR-335** (Accepted): Decision 5 amended as listed above; Decisions 2 and 4 stand.
- **ADR-238** (Accepted): the triple reset still forces the portal, also with a closed guard.
- **ADR-127** (Accepted): the order on every other board does not change.
- **ADR-364** (Proposed): recovery of a link that passes no traffic. Its steps may not start Ethernet while the guard is closed.

## References

- TASK-3339 (implementation, units U3c and U4), TASK-3618 (non-blocking WiFi start), TASK-3629 and TASK-3641 (DNS server cleared by a WiFi connect), TASK-1730 (crash loop in the Ethernet driver).
- `src/OTGW-firmware/BootEarlyPath.h`; `src/OTGW-firmware/Ethernet.ino` (`startEthernet()`, `initEthernet()`, `loopEthernet()`); `src/OTGW-firmware/OTGW-firmware.ino:627-640`, `:695`; `src/OTGW-firmware/networkStuff.ino:300-320`, `:1007-1052`.
- EthernetESP32 1.0.2, the library version pinned in `platformio.ini:183`: `src/Ethernet.cpp:50-63`, `:67-90`, `:141-146`, `:292-300`.
