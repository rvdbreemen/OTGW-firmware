---
id: TASK-3740
title: >-
  Reset and set up the W5500 again at runtime, without a gateway restart, with
  fast detection of a lost chip setup
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T12:04:29Z'
updated_date: '2026-12-25T08:53:49Z'
field_updated_at:
  status: '2026-12-24T08:22:32.732Z'
  content: '2026-12-25T08:53:49.270Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3707000
workflow_history:
  - at: '2026-12-24T08:22:32Z'
    from: In Progress
    status: In Review
    checked: {ac: [5, 7, 9]}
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
- [x] #5 When the chip does not come back, or a reset after the 8 minute verdict brings no traffic back before its deadline, the unit goes on to the existing WiFi or restart step. An early reset that times out with a good chip changes nothing and leaves the decision to the 8 minute check. No step opens the access point.
- [ ] #6 With a network cable: 20 provoked chip resets in a row each end with an answering gateway, MQTT connected and the .local name answering, without a restart.
- [x] #7 An ADR that amends ADR-364 (point 5 ladder, point 8) is on dev before the code.
- [ ] #8 Field proof: a public beta carries the change and the chip record or a recovery line of a wired tester is read back and quoted.
- [x] #9 With a wire on which nothing arrives while the link is up, the chip reset starts within 60 seconds; a gateway that is only silent to ping while other frames arrive causes no early reset.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (ADR-372, Accepted). Line numbers are of 9c6349fae.

What the code does now: a dead verdict on the wire goes straight to the WiFi switch or the counted restart (networkStuff.ino:1202-1213, ethDeadNextStep() :1088). Nothing looks at the chip before that; the only reset pulse is the one at boot (Ethernet.ino:139-153). A lost link falls back at the second down sample (Ethernet.ino:413-417).

Callers of what changes (scripts/graph.py affected): handleWifiProbeVerdict() from wifiLinkProbeTick() and wifiProbeStarvedDead(); linkDeadRecordVerdict() and linkDeadRecordAdd() from handleWifiProbeVerdict() only; switchToWiFi() from loopEthernet() and ethHoldWireAndUseWiFi(); ethDeadRestart() from handleWifiProbeVerdict() and loopWifi(); loopEthernet() from doBackgroundTasks() only; handleMQTT() from doBackgroundTasks() and startMQTT().

Files:
- src/OTGW-firmware/EthChipReset.h (new): the two detectors, the limits, the state machine and the failure tables of ADR section 3. Plain C++ without Arduino, clock or driver, like LinkDeadRecord.h, so the host test compiles the shipped file.
- Ethernet.ino: the driver steps (esp_eth_stop, own DISCONNECTED/STOP/marker events, pulse, mac->init, set_addr, esp_eth_start) and a tick per loop pass; loopEthernet() keeps its 5 s timer running and judges nothing while the sequence runs; the chip is asked at the second down sample.
- networkStuff.ino: probe bursts for the silent trigger and for "Wait up", the record before a reset, the verdict goes to the chip reset first, no address on an armed wire counts as an unanswered probe.
- LinkDeadRecord.h: step value 3 = chip reset; the number of a record and the count of flash writes are separated, so repeated repairs cannot use up the 3 writes. The stored layout does not change.
- MQTTstuff.ino: no connect attempt while the sequence runs. restAPI.ino: four device/info fields (resets, successful ones, last trigger, failed registers). OTGW-firmware.h: declarations. docs/api/openapi.yaml.
- platform_esp32.h is not touched.

Rules that need care in the code:
- STOP bookkeeping in the loop task: "owed" from before every esp_eth_start() call, cleared when a STOP was really posted, and "handled" only when our own marker event behind it was handled. The marker carries a number, so a late one of an earlier try does not count. esp_eth_start() has one call site, behind that state.
- A failed reset after a verdict takes the ADR-364 step itself: the verdict code is quiet until the gateway answers (networkStuff.ino:1203).
- The link state is kept at the moment a trigger fires, whichever trigger it is: with the link down the ADR-363 table applies.
- An open probe is closed before Stop. A missed extra probe never reaches handleWifiProbeVerdict(false).

Order, each step green before the next:
1. Red on today's code: a new host test that runs the real Ethernet.ino and networkStuff.ino against a model of the chip, the driver and its event queue. The model aborts on a second netif_add, as lwIP does.
2. EthChipReset.h with its own tests, a mutant per rule of the ADR's verification list.
3. The glue. Step 1 goes green. Tests that expect WiFi or a restart right after the verdict get the reset window as an explicit new expectation.
4. evaluate, area tests, build, static RAM, bench request.

Verification per AC:
- AC1: host test (two samples, limits of 15 s, good registers); bench without cable: the register values of a healthy chip, and after a pulse, on real hardware. Needs a cabled unit: 60 minutes without a detection.
- AC2: host test. Needs a cabled unit for real traffic.
- AC3: host mutant and bench without cable, with a bench-only build that makes esp_eth_stop() fail.
- AC4: bench without cable: longest loop pass with a chip that answers and with one held in reset.
- AC5: host test, every row of the tables.
- AC6: needs a cabled unit (tester).
- AC7: ADR-372 is on dev since 9c6349fae, before the code.
- AC8: field, tester.
- AC9: host test. Needs a cabled unit for real traffic.

Memory: the state is allocated once at boot, only on a board where the chip was found. The static RAM limit is 241,843 B; the aim is no growth, and any growth goes to Robert first.
<!-- SECTION:PLAN:END -->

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

Red run on the code before the change (src of 9c6349fae, 2026-12-23 15:28 to 15:31, shared test runner, exit code 1): tests/test_eth_chip_reset_3740.py runs 19 tests. 7 are green, the ones that say what must not change: no reset on a healthy wire in an hour, a short link loss, a pulled cable goes to WiFi at once, a gateway that only stops answering ping, a router that reboots, a low heap, a gateway that never answered. 12 are red: the lost chip setup, the chip that answers nothing, the silent wire and the dead verdict never lead to a chip reset. One of these 12 (twenty losses in a row) ends in an ERROR of the test code instead of a failed check; make that a check. Not run yet: test_eth_dead_recovery_3628.py with the extended model on the old code. The firmware code is a draft outside src/ that compiles in the host harness; no scenario has run on it.

Difference from the plan: MQTTstuff.ino is not changed. isUplinkUp() is false on the wire while a chip reset runs, and that already stops MQTT, WebSocket and webhook attempts.

Review by three read-only agents and otgw-architect (2026-12-23, reading the source only). Fixed because of it, each with a host test: a cable pulled during the reset of the 8 minute check led to a counted restart (against the Must Not of ADR-372, which goes before the row 'B, good registers, verdict'); the 15 minute retry skipped the gates and was not counted; the line with wrong registers repeated every 5 s (now once per change); an open extra probe could swallow one WiFi probe; no gateway counted as no address; the armed gateway was not kept before the reset, so a silent wire with a fixed address was not judged again.

Left as it is, two narrow windows found by reading the driver (IDF 9bb7aa84fe): (1) the cable comes back in the few ms of esp_eth_stop(): no DHCP address after the reset until the next link drop. (2) the event queue is full when the driver reports 'link down' and a reset starts within 2 s: a fixed address is wiped until a restart.

Known limits: SPI reads of EthernetESP32 1.0.2 always report success, so bit 128 of eth_chip_bad cannot occur. isNetworkUp() stays true during a reset, so a remote telemetry upload in that window can fail once and back off. At most 3 record writes per boot; a verdict with a failed reset uses 2 of them. After mac->init IPv4 multicast stays blocked until mDNS joins again, so the .local name must be checked after a real chip reset.

Needs a tester with a cable: AC6, AC8, the 60 minutes of AC1, real traffic for AC2 and AC9. The bench has no cabled unit and shows only that nothing breaks without a cable, plus the forced esp_eth_stop() failure (AC3) and the loop times (AC4).

2026-12-23, otgw-dev. The area test test_eth_dead_recovery_3628 found a fault in the first version of this change: while an early chip reset ran and failed, the 8 minute clock stood still, so the verdict could come after 522 s (limit 490 s). Repaired in ethResetEnded(): the probe of the minute that was due during the reset counts. A mutant without the repair gives 539 s and is seen; the real code gives 480 s in the same run. The six other failures of that file were record numbers only: the chip reset for a silent wire now takes a number first. Formal run of tests/test_eth_chip_reset_3740.py on the code of this commit: 45 tests OK (18:24). OPEN before the push: the 41 area tests on the final code, the bench run, and the tester with a cable.

Bench, 2026-12-23, bench-only build 803 (b68a1c983): .76 and the second OTGW32 both report ethernetpresent false. Whether the W5500 is missing or does not answer is not known. So no step that needs the chip can run on our bench. AC1, AC2, AC3, AC4 and AC9 now rest on host tests that are red on the old code, as far as the chip is involved; AC6 and AC8 need a tester with a cable, in a named public beta. The bench can only show that a unit without the chip behaves as before. The AC texts stay as they are until Robert agrees to a change.

Host model, not hardware (2026-12-23, otgw-dev): a short link drop without a new DHCP address. Gateway armed, cable out for 3 s, back in, the chip silent from that moment. On the sources of v2.0.0-beta.767 nothing happens for 30 minutes: no chip reset, no switch to WiFi, no restart, no access point, no record (networkStuff.ino:1313 leaves the probe tick without counting when there is no gateway address). On the lane (cec582b39, class ShortDropWithoutALease in tests/test_eth_chip_reset_3740.py) the missing address counts as no answer: a chip reset within 9.5 minutes and the wire works again.
When the reset does not help: with a stored WiFi network that is gone, the switch to WiFi and then a counted restart within 13 minutes, at most 3; without stored WiFi a counted restart; with WiFi in reach the gateway goes on over WiFi.
Evidence: 4 tests green on the lane; on 767 69 failed assertions, 68 of them behaviour and one because the line of the mutant is not in 767. Output: OTGW-field-data/_comms/task-3740-wip-20261223/short-drop-red-on-767.txt (local).
A field report on beta.767 fits this sequence. It is a candidate, not a proven cause: a switch log, a DHCP log or a field run must support it. Low memory is the second candidate (free heap under 8192 B with a largest block of 4096 B or more also stops the count in 767; the lane closes that too).

Image growth (ADR-390). Robert, interactive, read back 02:25 on 2026-12-24, relayed by the coordinator: "Ja, voor heel RC2 tot 97,5% (Recommended)". The question named TASK-3740 with TASK-3759, about 10 KB, and the limit of 2,364,211 B for all RC2 work that was already running.

Split of the growth. Measuring build 958c09cda is 2,349,792 B, beta.774 is 2,339,456 B: +10,336 B. Code +8,100 B: reset of the network chip +3,112, driver and start of the cable +1,720, gateway probe +1,282, fields in device/info +498, log and record +376, WiFi, start-up and other -1,124, not in a named function +2,236. Constants +2,232 B: new texts +1,507, rest +725. Rounding 4 B. Estimate per task: TASK-3740 about +11.0 KB, TASK-3759 about -0.7 KB; there is no build between the two commits. Table: OTGW-field-data/_comms/task-3740-wip-20261223/image-growth-958c09cda.md.

On dev since 2026-12-24 05:05: merge 5767d0732, build commit d3835bb90, beta.787. Flash zip posted in #alpha-testing, message 1585509039700447413. An alpha build is not the named public beta that the field criterion asks for.

Tests of beta.787: all host test groups green; the restcap sweep depends on the speed of the laptop (TASK-3806). Bench, all units on WiFi: one hour on a Classic S3 unit (122 of 122 answers), heavy memory test with 8 restarts on two OTGW32 units, no crash. The chip reset has not run on a unit with a cable. A broken device/info answer was found in the bench round; the cause is older code (counters read live), also reproduced on beta.783; repair in beta.797.

Ticked: #5 "When the chip does not come back ...": host tests. FailedReset.test_the_chip_stays_dead_with_a_stored_wifi (goes to WiFi), test_the_chip_stays_dead_without_wifi (counted restart), test_no_way_out_left_so_a_new_try_every_15_minutes (access point stays off), SilentWire.test_the_network_is_gone_and_the_chip_is_fine (good chip: no change). These have no red run of their own on the old code, which has no chip reset. Not shown on a unit with a cable.

Ticked: #7 "An ADR that amends ADR-364 ...": ADR-372, Accepted, on dev with 9c6349fae (2026-12-23); the first code is 14ab79a10 (2026-12-24 02:48), landed 05:05.

Ticked: #9 "With a wire on which nothing arrives ...": host tests. SilentWire.test_reset_within_60_s_and_the_wire_works_again: red on the old code, green on the fix. HealthyWire.test_a_gateway_that_stops_answering_ping_while_frames_come_in: no early reset; also green on the old code, it guards what must stay. Not shown on a unit with a cable.

Not ticked: #1: the host test finds the lost setup, but its limit is 16 s from the fault where the text says 15 s, and no 60 minute run on a real wire was made.

Not ticked: #2: host test green, red on the old code; no proof on a unit with a cable (same boot count, uptime goes on).

Not ticked: #3, #4: need a unit; no result that I can name.

Not ticked: #6, #8: open; need a tester with a cable and a public beta.

Raw results: OTGW-field-data/_comms/task-3740-wip-20261223/round-787/repreb/3740.txt (92 tests OK) and red_oldcode_test_eth_chip_reset_3740.txt (old code, 19 tests: 43 failures, 1 error).

2026-12-25 05:37, a field report about a silent gateway on a cable, summarised, and what it does not prove.
| Moment | beta.767, 23 December | beta.767, 24 December |
|---|---|---|
| Last address renewal, answered | 15:41:06 | 13:29:50 |
| Gateway silent | about 16:01 | 13:49:27 |
| Renewal that was due | 16:14:26 | about 14:03, not in the log |
| Next line of the router log | 19:10:24, after a restart | 19:40:15, after the power was cut |

- On 24 December the cable was pulled and put back during the silence. The gateway saw the link, the router offered no address.
- beta.855 runs since 24 December 20:09. At 05:32 on 25 December: no silence, eth_chip_resets 0 and eth_chip_bad 0.

Limits: what this does not show
1. The search in the router log shows only answers of the router, not a DISCOVER itself. A request that never arrived and one that got no answer look the same. So it does not prove that the gateway sent nothing.
2. 9 hours and 23 minutes on beta.855 without a silence proves nothing yet: on 24 December beta.767 ran 15 hours and 20 minutes before it went silent.
3. Both counters at 0 means that the chip reset of this task has done nothing yet on that gateway. It is no field signal for AC2 or AC8.
4. The cause of the silence is not known. The report fits more than one explanation.
<!-- SECTION:NOTES:END -->
