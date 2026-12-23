---
id: TASK-3740
title: >-
  Reset and set up the W5500 again at runtime, without a gateway restart, with
  fast detection of a lost chip setup
status: To Do
assignee: []
created_date: '2026-12-23T12:04:29Z'
updated_date: '2026-12-23T12:18:20Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3707000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
an OTGW32 whose wire goes silent with the link up needs about 8 minutes and then WiFi or a gateway restart (ADR-364). The chip can be pulsed and set up again while the driver stays installed, so OpenTherm and SAT keep running. A chip that lost its setup can be recognised in seconds from its registers.
Milestone 2.0.0. No code before RC1 is on dev; first firmware task after RC1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A lost chip setup is detected within 15 seconds and logged with the register values; a healthy wire gives no detection in a 60 minute run.
- [ ] #2 After detection, and as the first step after a dead-link verdict, the W5500 is reset and set up again without a gateway restart: same boot count, uptime continues.
- [ ] #3 A forced failure of esp_eth_stop panics with the plain sequence (red) and survives with the final code (green).
- [ ] #4 The longest loop hold during the sequence is measured with a chip that answers and with one that does not, and no OpenTherm frame gap exceeds 1.15 s because of it.
- [ ] #5 When the chip does not come back, or a reset after the 8 minute verdict brings no traffic back before its deadline, the unit goes on to the existing WiFi or restart step. An early reset that times out with a good chip changes nothing and leaves the decision to the 8 minute check. No step opens the access point.
- [ ] #6 With a network cable: 20 provoked chip resets in a row each end with an answering gateway, MQTT connected and the .local name answering, without a restart.
- [ ] #7 An ADR that amends ADR-364 (point 5 ladder, point 8) is on dev before the code.
- [ ] #8 Field proof: a public beta carries the change and the chip record or a recovery line of a wired tester is read back and quoted.
- [ ] #9 With a wire on which nothing arrives while the link is up, the chip reset starts within 60 seconds; a gateway that is only silent to ping while other frames arrive causes no early reset.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Order (Robert, typed 2026-12-23 12:57): "Helemaal goed, als W5500-reset optie, met snelle dectectie van dode kabel verbinding mogelijk is, dan wil ik dat je dat zo snel mogelijk implementeerd na RC1."
ADR (Robert, typed 12:58): "Ik zag zo wie zo akkoord met de aanpassing van ADR 364" (within what was described to him).
Basis: source reading by three independent checks, w5500_reset_findings_2026-12-23.txt. Nothing was run on hardware. ADR number 372 is reserved for this amendment.

Design rules from the checks:
- Sequence: gates (linkChipMayRead, linkLwipSlow), esp_eth_stop, wait until DISCONNECTED and STOP are handled and the receive task is idle, reset pulse, mac->init, MAC address, esp_eth_start. A state machine over loop passes with its own deadline, never one blocking call chain.
- When esp_eth_stop fails it posts no STOP (esp_eth.c:323-346). Post DISCONNECTED and then STOP ourselves; never call start before STOP is handled, else lwIP asserts "netif already added" and the gateway restarts.
- Never start after a failed mac->init. A failed start needs the same care before a retry.
- Pause the link sampling of loopEthernet() and do not count our own link drop as a replugged cable.
- Failure or deadline (link, address, answering gateway) goes to the existing ADR-364 step: stored WiFi with the wire held, or the counted restart. Never the access point.
- Detection: two bad samples in a row of PHYCFGR bit 6, VERSIONR, MAC address, Sn_MR, Sn_RXBUF_SIZE; with the link up also SIMR and Sn_SR (offset 0x0003). A chip with correct registers that is still deaf stays with the gateway probe (about 8 minutes).

Not proven: whether a reset cures the hangs reported from the field; all of those ended with a power cycle.

Addition 13:08, after Robert's question of 13:06 ("Kan je ook sneller ontdekken dat er al 8min geen dataverkeer meer is via de kabel?")
Read in 6b7404298: networkStuff.ino:717-722: one probe per 60 s, 8 dead probes before acting, so that a router reboot of a few minutes passes unharmed, because the first step was a reconnect, WiFi or a restart. With a cheap first step that reason falls away for that step only.
Proposal, two limits:
- Early, for the chip reset only: target within 60 seconds. After the first unanswered probe the next ones follow at once instead of a minute later, and the normal wired probe interval is shorter than 60 s.
- Late, for WiFi or a gateway restart: the 8 minutes stay.
- New witness: the receive pointer Sn_RX_RD of the chip. The driver writes it after every received frame (esp_eth_mac_w5500.c:743). Pointer standing still plus unanswered pings = nothing comes in: act early. Pointer moving while the gateway is silent = the wire receives, so probably the router (or our transmit side): do not act early.
- "MQTT connected" cannot be a witness for the early limit: the client notices a dead broker only after up to 2 keepalives of 60 s (networkStuff.ino:700-703, :990).
- One early reset per dead streak, then the late limit decides.
All times are targets, not measured.

Full design in ADR-372 (Proposed, lane/adr-372, 2c9140cf5). No code before the TASK-3723 repair is on dev with its bench proof.
<!-- SECTION:NOTES:END -->
