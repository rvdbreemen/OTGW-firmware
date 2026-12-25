---
id: TASK-3723
title: >-
  OTGW32 on a cable: panic in the mDNS service after the cable is pulled and put
  back, and the wired network stops before it
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T06:14:57Z'
updated_date: '2026-12-25T13:38:44Z'
field_updated_at:
  content: '2026-12-25T13:38:44.781Z'
labels:
  - bug
  - network
  - crash
  - otgw32
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3686000
workflow_history:
  - at: '2026-12-25T13:29:16Z'
    checked: {ac: [1, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field report on 2.0.0-beta.736 (OTGW32, cable only, no WiFi credentials): after about 7 hours all network traffic stopped while the unit kept running (telnet and MQTT in the same second, ports 23 and 80 dead). About 25 minutes later only the network cable was pulled and put back; the unit then restarted with a panic. The day before 2.0.0-beta.706 crashed on the same route. Both core dumps decode to the mDNS service task: _mdns_service_task, perform_event_action, _mdns_enable_pcb, _mdns_pcb_init, _udp_join_group, esp_netif_is_netif_up. The firmware always starts mDNS (startMDNS at boot, in switchToEthernet and after a hostname change) and no setting switches it off. Step 1 is a test build without mDNS for one tester, on its own lane, never pushed to dev. Robert allowed that test build on 2026-12-23 at 06:52. Related: TASK-3641, TASK-3649, TASK-3711.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test build that differs from 2.0.0-beta.736 only by not starting mDNS, checked on the bench
- [ ] #2 The tester's result with and without mDNS is read back and quoted
- [x] #3 The cause of the mDNS panic is shown by a test or a bench reproduction that fails on the old code
- [x] #4 The fix passes the same reproduction
- [x] #5 The loss of all network traffic before the panic is explained, or named as not explained with the evidence
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Set 1 of the cable and WiFi repairs (order of the coordinator, 2026-12-23 08:19). This commit is part C of _comms switch-plan-v2.
1. New helper wifiRadioOff() in networkStuff.ino: MDNS.end(), then WiFi.disconnect(), then WiFi.mode(WIFI_OFF). switchToEthernet() calls it in place of its two own lines; the startMDNS() that follows there already starts mDNS again.
2. Callers of the changed function (scripts/graph.py affected): switchToEthernet() is called by initEthernet() (setup) and loopEthernet() (doBackgroundTasks). No other place in src switches WiFi fully off, except resetWiFiSettings(), see the notes.
3. Proof: tests/test_net_switch_model.py runs the real switch, start and loop functions on a model of the libraries, red on the old code and green on the fix. Then a bench pair 801 (old) and 802 (new) that switches as if the cable came and went.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).

2026-12-23, otgw-dev, host test (real functions of dev 2607805c4 on a model of the libraries, tests/test_net_switch_model.py).
MECHANISM: mDNS (espressif/mdns 1.9.1) keeps a pointer to every network object it has seen (mdns.c:179-190). WiFi.mode(WIFI_OFF) destroys the station and access point objects. mdns_init() returns at once when mDNS runs already (mdns.c:5666), so the startMDNS() after the switch refreshed nothing. mDNS then uses a destroyed object as soon as the access point opens or WiFi gets an address.
WHEN, old code: (1) without stored WiFi: a short break of 30 s, back on the cable, then an outage longer than about 65 s. One long outage alone does not do it. (2) With stored WiFi: ONE outage is enough, when the stored network is away and the access point opens after about 65 s, also when WiFi was connected before the cable took over; or when the cable took over while WiFi was still connecting and WiFi connects after the pull. In every case mDNS must have seen a packet on the cable, which is normal on a home network.
RESULT: 5 of 7 tests red on dev 2607805c4, all 7 green with wifiRadioOff(). The other 2 check that mDNS runs again on the cable and that a failed start is tried again at the next switch.
LIMITS: this is a model result, not a proven cause of the crash of 2.0.0-beta.736. A use of freed memory crashes a unit only when that memory was used again. The model assumes the event order of the library sources. The core dump and the bench pair decide.
SEPARATE DEFECT found in the same runs, repaired under TASK-3724: the access point never opens in a second outage.
CORRECTION of an earlier reading of mine: the start of the setup portal does not switch WiFi fully off (WiFiManager.cpp:720-726 goes through AP+STA, because WM_DISCONWORKAROUND is always defined). Found by otgw-dev-2 in a refuting read, checked in the source. So the portal needs no change here.
FOUND, NOT CHANGED: resetWiFiSettings() (web page "reset wireless") also switches WiFi fully off, in the async_tcp task. The unit restarts right after it. Only a DIYLESS board runs on (TASK-3709) until the user removes the power, and there an access point that opens after about 65 s can meet the same destroyed object. MDNS.end() in that task could run at the same time as startMDNS() in the loop task, so it needs a hand-over to the loop task: its own small task.

2026-12-23, in beta.754: the web page button "Reset wireless" on a DIYLESS board also switches WiFi fully off and that board runs on (TASK-3709). resetWirelessButton() now ends mDNS first. tests/test_diyless_no_restart_3709.py, test_reset_wireless: RED with the old FSexplorer.ino (no "MDNS end" before the clear), GREEN on the fix, 26 tests OK. This runs in the web task; what stays open is a change of the host name in the loop task at the same moment, which starts mDNS again. All other boards restart right after the reset and are unchanged.
CORRECTION: this replaces the "found, not changed" note above on resetWiFiSettings().

2026-12-23 10:52, test repair on top of beta.767 (no firmware change): tests/test_reboot_listener_and_reason.py did not compile since beta.754, because resetWirelessButton() calls MDNS.end() and the harness had no MDNS (found by the SAT session on 6b7404298: 'C2065: MDNS: undeclared identifier'). The stub records the call, and a new case checks a board that runs on after 'Reset wireless': mDNS ends before the WiFi reset. In a built tree: 6 tests OK, no skips. RED with the two lines swapped (order resetWiFiSettings, mdns.end) and RED on FSexplorer.ino of dev 25df6b23c (no mdns.end), one failure each. test_platform_tcp_abort_where.py in the same tree: 13 OK, no skips. All 13 test files that name a function with mDNS in it were checked: no other harness misses the stub.

2026-12-23, bench result of the test build 2.0.0-beta.800+f4b451b (release 2.0.0-beta.736 without the mDNS service; the source differs from tag v2.0.0-beta.736 only in startMDNS(), one telnet line and the version stamps): PASS by the bench-tester on an OTGW32 on WiFi, without a network cable. The .local name gives 0 answers on 800 in three checks and answers before and after on 750; web page, telnet and MQTT work on the IP address, also with a broker set by a .local name; 30 minutes, 61 samples, no restart, no crash log; settings 173 of 173 equal; the way back to 750 over the update page works. Not tested: anything on a cable. Evidence: OTGW-field-data/bench-3723/verdict_800.md. This is the bench part of AC1.

2026-12-23, core dump of the OTGW32 on beta.736 (decoded by the coordinator with the matching ELF, sha256 bd51022c). The uploaded dump was deleted on 2026-12-23 on Robert's word, so the addresses below, written down by one session, are what is left and no second reading is possible. FACTS: the mDNS task crashed while it joined its multicast group on the access point (action MDNS_EVENT_ENABLE_IP4). At that moment the loop was in startAPFallback() (networkStuff.ino:520) and the event task handled "access point started". The WiFi driver had just started the object 0x3fcd7a04 (wifi_start). mDNS used another object, 0x3fcd7334, and its fields held rubbish: lwip_netif pointed into the object itself, related_data was 0x061c0000, the address of the panic. So mDNS used an old pointer and not the running access point. This is field evidence for the MECHANISM above; it stands beside the bench run with image 801 for AC3, not in its place.

READ from the source of 736: Ethernet.ino:249 is the only full WiFi off in our own code. When the cable takes over from the setup portal at boot, that WiFi off destroys the portal's access point object, but the access point was open, so its stop event empties the mDNS entry (mdns.c:4378, :4514). Closing the portal (networkStuff.ino:303-307) then makes a new object and leaves the radio on as a station (WiFiManager.cpp:991-998).

MODEL (real firmware functions on a model of the libraries, not hardware): after that start, one pull of the cable does not lead to the crash, because the object is still valid. An earlier short link loss does: down at two checks 5 s apart (Ethernet.ino:104, :365) and back before the access point opens, about 65 s. The switch back to the cable then destroys the object while no access point is open, so no stop event reaches mDNS. At the next pull the access point opens after about 35 s and mDNS uses the old object.

NOT SHOWN: that the old object was destroyed at Ethernet.ino:249, and that a short link loss came before in this field case. The report names one pull. It does not exclude an earlier loss: eth_link_blips counts only a single missed check (Ethernet.ino:346-347), and telnet runs over the same cable, so it cannot show the loss. Telnet and MQTT stopped in the same second at the start of the hang, which is also what a link loss looks like. Why the network stayed dead after that is not explained (AC5).

Bench 2026-12-23 (bench-tester), AC3 and AC4 on unit 2 (OTGW32 without PSRAM), telnet key W, MQTT off for both halves. Old code (build 801, 42be0ad): 3 of 3 valid runs panic with DESTROYED and frames esp_netif_is_netif_up / _udp_join_group. Fix (build 802, 0719ba7): 3 of 3 valid runs DONE, no DESTROYED, no panic (14:59-15:09). Both bench-only builds. Ledger 801 and 802.

2026-12-25 otgw-docs, evidence opened and read back. #1: OTGW-field-data/bench-3723/verdict_800.md, PASS on an OTGW32 on WiFi. The build differs from 2.0.0-beta.736 in startMDNS(), in one telnet line that says mDNS is off, and in the version stamps. Not tested there: a network cable, which the criterion does not ask.
#5: the loss of the traffic is NOT EXPLAINED. What is known is in the notes above: telnet and MQTT stopped in the same second while the unit kept running, and a loss of the link would look the same. ADR-402 and TASK-3846 repair a fault in the receive loop of the network chip driver, but do not claim that it is the cause of this report.
#2 stays open: the tester's own result with and without mDNS is not quoted here yet.

2026-12-25 otgw-docs, for #2: the tester's result on both builds is known, but it was given in a private message. It is not quoted here until the tester agrees. #2 stays open.
<!-- SECTION:NOTES:END -->
