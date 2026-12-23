---
id: TASK-3718
title: >-
  Switching WiFi off can crash the unit: received packets outlive the WiFi
  interface (switch to Ethernet)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-22T17:30:56Z'
updated_date: '2026-12-23T14:27:11Z'
labels:
  - firmware
  - wifi
  - network
  - crash
  - otgw32
milestone: 2.0.0
dependencies: []
priority: high
type: bug
ordinal: 3680000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When the firmware switches WiFi off with WiFi.mode(WIFI_OFF), the station's network interface (esp_netif) is destroyed while received packets of open connections can still point to it. Reading or closing such a connection afterwards can crash the unit. switchToEthernet() (Ethernet.ino:249) does this in the released firmware when the unit moves from WiFi to the cable.

Seen once, on the bench: unit .63 (Classic S3 with PSRAM), bench-only image bc0550300 (beta.734-benchonly3709), 2026-12-22 18:12:42, panic (4). A bench key switched WiFi off in the order of switchToEthernet(), while the telemetry task was in a TLS handshake. It has not been seen in the released firmware.

Scope: Robert, interactive 18:24: "ja", to the question whether TASK-3718, the crash when WiFi is switched off, is solved in 2.0.0 (reported by the coordinator).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test drives the real switchToEthernet() code with received data waiting on a WiFi connection: red on the old code because the data is released after the interface is gone, green on the fix
- [x] #2 The design names every connection that can hold received WiFi data (telemetry TLS, MQTT, web server, web socket, telnet, port 25238, webhook) and what the fix does with each
- [x] #3 The switch from WiFi to cable still ends with MQTT, web page, web socket and mDNS on the cable, and the existing Ethernet and WiFi tests stay green
- [x] #4 Bench on .63 with a bench-only image: WiFi is switched off during a telemetry upload, repeatedly, without a panic and with the same bootcount; the number of runs and how many hit an open upload are recorded
- [ ] #5 Field proof of the real cable switch on an OTGW32: a named public beta that carries the fix and a field signal of that beta, quoted in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Crash evidence (elf id 7993fbbb, OTGW-field-data/bench-63/b3709a_bc05503/A1_crashlog.json, decoded with the elf of image-bc0550300). Task: telemetry. Frames from the inside out: pc 0xfffffffd; esp_pbuf_free (esp_pbuf_ref.c:36); pbuf_free (pbuf.c:770); lwip_recv_tcp (sockets.c:1049); lwip_recvfrom; lwip_read; esp_vfs_read; read; mbedtls_net_recv (net_sockets.c:351); mbedtls_ssl_fetch_input; ssl_get_next_record; TLS 1.2 client handshake step; mbedtls_ssl_handshake; esp_mbedtls_handshake (esp_tls_mbedtls.c:289); esp_tls_low_level_conn (esp_tls.c:532). No frame in Ethernet.ino, loopWifi, MQTT or the bench code.

Certain (frames and source read): the crash is the release of a received packet in the telemetry task. WIFI_OFF calls espWiFiStop(), then wifiLowLevelDeinit(), which destroys the station esp_netif (WiFiGeneric.cpp:321). In ESP-IDF 5.5 a packet keeps a plain pointer to the esp_netif, without a reference count, and esp_netif_destroy() does not wait for packets. The bench log has the line 'radio run C' at 24257 ms and not 'switchToWiFi() done', so the crash fell in or after WIFI_OFF and before the end of switchToWiFi(). Likely, not proven: that this order is the cause. It fits, but it is one crash and it was not reproduced. ESP-IDF master stores the driver handle and the free function in the packet instead.

Same code in releases: switchToEthernet(), switchToWiFi() and RemoteTelemetryDevice.h are identical in beta.732 and in the lane the bench image was made from. beta.736 has the same WIFI_OFF call at Ethernet.ino:249.

Does a wired unit take this path at every start? Yes, from the code: startWiFi() starts the saved network in the background (networkStuff.ino, WiFi.begin() with stored credentials), then setup() calls initEthernet() (only on a confirmed OTGW32). With link and address within 1 s (startEthernet(1000)) it calls switchToEthernet() inside setup(); otherwise loopEthernet() does so at the first 5 s check after the address arrives. So WIFI_OFF runs at every wired start. That is not a crash at every start: it also needs received data waiting on a WiFi connection at that moment, and at a start that window is short. The larger exposure is a cable plugged in while the unit runs on WiFi. The other way, cable pulled (switchToWiFi()), starts with WiFi off, so no WiFi connection exists.

What a user would see (from the code, not observed on an OTGW32): an unexpected restart when the cable is plugged in, with reboot cause Exception/panic in the crash log. After it the unit should come up on the cable. Which units: remote telemetry needs PSRAM, so a board without PSRAM cannot have exactly this crash. MQTT and the web server also hold received packets; that they can crash the same way is reasoning, not seen.

Milestone moved to 2.0.1 on 2026-12-22. Robert chose the content of stable 2.0.0 as '736 plus geheugen' (reported by the coordinator, interactive 18:34). This replaces his 'ja' of 18:24 for 2.0.0. No code is written; the design below is parked.

Design, parked. Holders of received WiFi data found in the source: telemetry TLS (own task, connect timeout 10 s), MQTT (loop task), web server, web socket, telnet and port 25238 (AsyncTCP), HTTPClient in webhook.ino and SATweather.ino (webhook task), HTTPClient twice in OTGW-Core.ino (PIC file check and download), and clients of the AP fallback, because WIFI_OFF destroys the AP interface too. Not checked yet: mDNS, LLMNR, SNTP and DNS.

Option 1: close every connection and wait for the tasks before WIFI_OFF. Weak: the list is open-ended, a new client brings the bug back, and the wait can last 10 s or more in the loop or in setup(), where the OT-Direct engine must keep running. Giving up the wait keeps the crash.

Option 2 (advice): disconnect and stop the radio with esp_wifi_stop(), but keep the driver and the esp_netif. According to esp_wifi.h, stop frees the station control block and deinit frees everything esp_wifi_init allocated. Variant: the deinit follows later from loopEthernet(), when no WiFi connection is left. Trap: Arduino keeps _esp_wifi_started true after a direct esp_wifi_stop(), so I expect WiFi.mode(WIFI_STA) in switchToWiFi() to return early (cm == m, WiFiGeneric.cpp:496) and the radio to stay off after a cable pull. The fix therefore needs its own start, through a platformXxx() shim, also for the AP+STA mode and for the second caller of switchToWiFi() in ADR-364. The host stub must model that early return.

What decides between option 2 and its variant: the RAM that the driver keeps on a wired unit without PSRAM. Not measured. Write the limit down first, then measure free internal heap and the largest block after WIFI_OFF and after esp_wifi_stop(), on .76 if possible.

Proof needed: the host test only encodes our model of the fault. The bench image for AC4 must hold the old and the new path, triggered during an open TLS handshake; first show how often the old path crashes, else 'no panic in N runs' proves nothing. Also check: the DNS restore order of TASK-3629 and TASK-3649, and WIFI_OFF inside WiFiManager. With option 2 the fixed address of TASK-3713 probably survives by itself; keep applyWifiStaticIp().

Milestone back to 2.0.0 on 2026-12-22 (Robert, interactive 19:06, reported by the coordinator): 2.0.0-rc.1 comes first and stable waits for TASK-3710, so TASK-3718 belongs to 2.0.0 again, not to rc.1. This replaces the note about 2.0.1. The design below is no longer parked; it waits for the choice between the options.

Design addition after reading the framework again (WiFiGeneric.cpp:312-369 and :490-526, esp_wifi.h:415-426). WIFI_OFF does three things in one call: esp_wifi_stop(), destroy both esp_netifs, esp_wifi_deinit(). Option 2 splits them. Now: WiFi.disconnect() and esp_wifi_stop() through a platform shim. Later, from loopEthernet(): WiFi.mode(WIFI_OFF), only when nothing holds a WiFi packet any more. Cable pulled before that moment: the shim calls esp_wifi_start() itself, because getMode() still reports STA and WiFi.mode(WIFI_STA) then returns early. Cable pulled after it: the present code.

Options in short. 2a: never do the later part; simplest, no waiting rule, but the driver's memory stays in use on a wired unit. 2b: do the later part; the memory comes back, but it needs a safe rule for 'nothing holds a packet', the same open list as option 1, though without blocking the loop. Advice: 2a if the measured memory is acceptable on a unit without PSRAM, else 2b.

Not known, to be answered before code: whether releasing a received packet after esp_wifi_stop() and before deinit is safe in the closed WiFi driver (esp_wifi.h does not say it); how much memory the driver keeps after esp_wifi_stop(); whether a socket still bound to the WiFi address ends with an error or waits for its own timeout. The first one decides whether option 2 works at all, so the bench run for it comes first.

Second opinion of otgw-architect (2026-12-22, ESP-IDF 5.5.1 source read, nothing tested): option 2 agreed, 2a when the memory is acceptable; no ADR for 2a. TCP connections on the old address end with an error soon after the disconnect; a packet already waiting in a socket stays until the task reads or closes it. Releasing after esp_wifi_stop() is likely safe, but the last step is closed code, so the bench must confirm it.

For 2b, if 2a costs too much memory: count received WiFi packets at the input pointer of the station's lwIP netif, as the bench image of TASK-3704 does, and call WIFI_OFF only at count 0. Count before the original input is called; do not count in esp_netif_free_rx_buffer(). Ask the architect again first, that needs an ADR.

Rules for the 2a shim: AP mode off first, then disconnect, then esp_wifi_stop(); back with esp_wifi_start() before WiFi.begin(). When esp_wifi_stop() fails: log it, keep the disconnected station, do not fall through to WIFI_OFF. Check every reader of WiFi.getMode() and WiFi.status(), because the mode still says STA on a wired unit. The second caller of switchToWiFi() in ADR-364 needs the same start.

Bench code written, not compiled and not run: branch bench/3718-radio, 7b3487465, local, bench only. It keeps DNS answers unread in a socket while the radio goes off, on the old path, on 2a and on 2b, and logs the free internal heap at every step. Plan: OTGW-field-data/_comms/task-3718-wifi-off/run-plan-v1.md. The coordinator plans the build and the bench time after the release candidate.

Robert on a wired OTGW32 on our bench, typed 20:05 on 2026-12-22 (relayed by the coordinator), verbatim: "1. Nee. Dat moet een tester doen".

So the bench on .63 and .76 answers only whether the crash is gone. The memory decision on option 2a waits for a tester with a wired OTGW32 without PSRAM: first today's values on beta.736 (asked in #beta-testing), then today's image against the same image with 2a, 5 starts each. No 2a on dev before that evidence.

Memory limits accepted by the coordinator before run 1: .76 after the radio stop 46,592 B free and largest block 22,516 B with the webhook on (a pass there does not approve 2a); wired without PSRAM, page open, 5,120 B free and largest block 7,168 B in each of 5 starts.

Bench code bcf21d626 (local, bench only) was read by otgw-architect, no objection to a build. Not compiled, not run.

2026-12-23: may go into a beta before a tester has measured the memory, after our own bench test (Robert, same DMs).

2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).

2026-12-23 08:45: picked up by the SAT session (session 1348de) on the coordinator's word, from set 3 of otgw-dev, so that RC1 does not wait for it. Repair option 2a. Lane lane/3718-wifi-stop, worktree wt-3718-2a, from origin/dev 81f2e2cf7.

2026-12-23 09:20, repair 2a written (beta.759, lane/3718-wifi-stop). wifiRadioOff() stops the radio with esp_wifi_stop() (platformWifiRadioStop()) instead of WiFi.mode(WIFI_OFF); an open access point goes off first; a stop that fails is logged and never falls back to WIFI_OFF. wifiRadioOn() starts it again (esp_wifi_start()): in switchToWiFi(), in startWiFi(), before the network scan, in resetWiFiSettings(), and every 5 s from loopWifi() when a start failed. Host test tests/test_wifi_radio_stop_3718.py, 8 cases on the real switchToEthernet(), switchToWiFi(), loopEthernet(), loopWifi(), startWiFi(), wifiRadioOff(), wifiRadioOn() and resetWiFiSettings(): fix rc 0, Ran 8 tests OK; old code (sources as at c3e7a0b78) rc 1, 4 failures, among them DEAD STA1 received data released; a mutant without the start in switchToWiFi() rc 1 (WiFi does not come back). The test proves the firmware against a model of the library; it does not prove that the closed driver allows a release after esp_wifi_stop(), nor the memory the kept driver costs: bench AC4.

AC2, connections that can hold received WiFi data and what the repair does with each: none is closed or waited for. Telemetry TLS, MQTT, web server, web socket, telnet, port 25238, webhook and weather HTTP, the two PIC HTTP clients and clients of the fallback access point: the station object they point to stays alive after the radio stop, so a later read or close releases the data on a live object. The access point object also stays: WiFi.mode(WIFI_STA) does not destroy it (AP.cpp:179, read by the second reader). Connections on the old WiFi address end with an error or their own timeout (architect, 2026-12-22, not measured).

Found by the second readers (otgw-architect and a review agent, 2026-12-23), repaired in the same commit: Reset WiFi on a wired unit would not erase the stored network while the page says cleared (esp_wifi_disconnect() fails on a stopped radio before the erase, STA.cpp:528); now the radio starts first and the erase runs without WIFI_OFF; a failed erase is logged. A radio start that failed was never retried; now loopWifi() retries every 5 s and asks for the connection. Model only, not on a unit: that the erase is reached on real hardware (own step in the wipe round on .76).

Known limits, not changed for RC1: (1) setup portal open when the cable comes in: closing it costs one extra 1 s block and an error line, end state correct; (2) the network scan on the cable starts the radio and nothing stops it until the next switch (the old code also switched the station on); (3) telnet r on the cable starts WiFi, as before; (4) with a fixed WiFi address the page shows the stored WiFi address on the cable where it showed 0.0.0.0; (5) comments in Ethernet.ino still say WIFI_OFF in lines that belong to TASK-3724 and TASK-3725; (6) the driver memory stays in use on the cable, not measured on a wired unit without PSRAM (tester, row W of the run plan).

2026-12-23 10:03, repair on the merged code (beta.765, on 51f4d9db1): three gaps of commit 5c3d40be8 found by the area tests, which I had not run before that commit. (1) The late radio start in loopWifi() called WiFi.begin() without platformWifiPreferStrongestAp(): a unit with several access points of one network could join a weak one after a cable pull. (2) Reset WiFi on the cable disconnects without wifiLinkMarkSelf(): the WiFi link record would count it as a field outage. (3) startWiFi() started the radio before wifiLinkEventsBegin(): the first link event after a start could miss the record. Test stubs for wifiRadioOn() added in test_wifi_skip_portal.py; test_telnet_setup_gate.py got state.net.eMode in its stub (it was red on 51f4d9db1 by the telnet r line of set 1). Correction: the note stamped 09:20 above was written at 09:13. Network files on this tree, runner rc per file: net_switch_model 20 OK, wifi_radio_stop_3718 8 OK, wifi_link_record 15 OK, eth_dhcp_once_3641 37 OK, eth_dns_kept_3629 11 OK, eth_switch_clears_ap_fallback_3630 3 OK, wifi_deadlink 63 OK, wifi_strongest_ap 3 OK, diyless_no_restart_3709 26 OK, wifi_skip_portal 39 OK, wifi_boot_nonblocking_3618 7 OK, telnet_setup_gate 4 OK, link_dead_record_3628 26 OK, eth_to_wifi_static_ip_3713 4 OK, net_link_loss_services_3617 28 OK. Not run yet: test_boot_early_ethernet.py (stopped on the coordinator's word, runs after the build, must be green before the push) and the rest of the union list.

2026-12-23 11:33 AC1 to AC3 ticked, In Review, AC4 (bench) and AC5 (field proof) open. AC1: tests/test_wifi_radio_stop_3718.py through the test queue, harness of 28c0929c6 (src equal to 6b7404298, beta.767). RED with OTGW_ETH_INO and OTGW_NET_INO on the sources of c3e7a0b78 (before the repair, no platformWifiRadioStop in them): rc 1, Ran 8 tests, FAILED (failures=4), among them test_data_held_on_wifi_is_released_after_the_switch_to_the_cable with [['DEAD', '20.0', 'STA1', 'received data released']] != []. GREEN on 28c0929c6: rc 0, Ran 8 tests, OK, no skips. AC2: the design note above (all seven connections plus four more). AC3: union list of 45 test files for the whole RC1 set on 6b7404298, one file per queue call: 43 rc 0, 2 rc 1, both tests-only and repaired on the lane: test_reboot_listener_and_reason.py (missing MDNS stub, 0942d8165, run by otgw-dev in the built tree: 6 OK, 0 skipped) and test_diyless_no_restart_3709.py (guard list did not know the new ethDeadRestart() of TASK-3628, 28c0929c6, run by the Heap session: 30 OK, no skips); those two I read and did not run on 28c0929c6. In the list: test_boot_early_ethernet 47 OK, test_wifi_deadlink 63 OK, test_eth_dhcp_once_3641 37 OK, test_net_link_loss_services_3617 28 OK, test_eth_to_wifi_static_ip_3713 4 OK. Build 767 on 6b7404298: exit 0, reported by otgw-dev, not built by me. Not verified: any run on hardware (AC4), evaluate.py --quick and check_static_ram on this head.

2026-12-23, bench on the Classic (over WiFi, no cable), bench-only image beta.802+0719ba7 (the source of beta.767 plus the bench keys): the fault is red and the repair is green on real hardware. A run switches WiFi off, writes a pattern into the memory that comes free, counts how much of the station interface it hit, releases what was held, checks the heap and connects again.

Repair (beta.767): 15 valid runs, all connected again, same bootcount, heap check good, 0 of 40 words of the station interface overwritten in every run. In 10 runs 305 bytes of received data waited on a WiFi connection. The other 5 switched WiFi off at the start of a telemetry connection: the image sets its mark just before the connect, so an established connection is not shown for these 5. One more start was invalid: no telemetry connection within 120 s.

At least 3 of the 15 repair runs switched WiFi off while a telemetry upload call was running (runs 1, 4 and 9; bench-rc1/overlap3718.py, checked by a second reader). Each upload ended with HTTP 0 about 20 s later, without a panic. Start of the upload, then the window in which the radio stopped: run 1 11:52:30.457, 32.476 to 32.532; run 4 12:01:01.613, 02.952 to 03.021; run 9 12:03:44.115, 44.144 to 44.220. In run 9 the call used a connection that was already established, and the three uploads just before it took 106 to 132 ms. In runs 1 and 4 the call also made its connection, so the stop can have come during the connect. All three records turned out to be stored at the server when the unit sent them again.

"At least 3", because telnet is silent for 8 to 20 s around every stop, so an upload line can be missing.

Old order (WIFI_OFF first), 1 run with 305 bytes waiting: 40 of 40 words overwritten, then a panic at the release of the data. Crash log, decoded with the ELF of 802 (sha256 633cd57f, the same as in the crash log): loopTask, lwip_recv, netbuf_delete, pbuf_free, esp_pbuf_free, jump to 0xA5A5A5A5.

Price of the repair: the driver keeps its memory while the radio is stopped. Internal heap free after the stop: 36396 to 38884 B with the repair (15 runs), 63528 B with the old order (1 run).

Not shown here: the real switch to a cable (AC5), and which bytes of an upload were on their way at the moment of the stop.

Files, local only: OTGW-field-data/bench-rc1/bench3718_63.local.txt, keys3718_63_telnet.local.log and *_802C.local.*

Bench 2026-12-23 (bench-tester), AC4: .63, bench-only build 802 (0719ba7): 15 valid runs, at least 3 during a running upload call (1 on an established connection), 5 at the start of a telemetry connection, same bootcount (85), no panic. Old order (key C): panic. Ledger 2.0.0-beta.802+0719ba7, line 12:34.
<!-- SECTION:NOTES:END -->
