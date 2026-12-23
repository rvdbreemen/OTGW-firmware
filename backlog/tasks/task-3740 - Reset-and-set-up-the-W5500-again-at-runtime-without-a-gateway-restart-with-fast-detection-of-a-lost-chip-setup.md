---
id: TASK-3740
title: >-
  Reset and set up the W5500 again at runtime, without a gateway restart, with
  fast detection of a lost chip setup
status: To Do
assignee: []
created_date: '2026-12-23T12:04:29Z'
updated_date: '2026-12-23T12:05:23Z'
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
- [ ] #5 When the reset does not bring traffic back before its deadline, the unit goes on to the existing WiFi or restart step and does not open the access point.
- [ ] #6 With a network cable: 20 provoked chip resets in a row each end with an answering gateway, MQTT connected and the .local name answering, without a restart.
- [ ] #7 An ADR that amends ADR-364 (point 5 ladder, point 8) is on dev before the code.
- [ ] #8 Field proof: a public beta carries the change and the chip record or a recovery line of a wired tester is read back and quoted.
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
<!-- SECTION:NOTES:END -->
