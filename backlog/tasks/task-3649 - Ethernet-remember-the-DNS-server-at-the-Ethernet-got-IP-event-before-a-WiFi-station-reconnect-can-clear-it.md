---
id: TASK-3649
title: >-
  Ethernet: remember the DNS server at the Ethernet got-IP event, before a WiFi
  station reconnect can clear it
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-21T16:51:35Z'
updated_date: '2026-12-25T08:53:39Z'
field_updated_at:
  content: '2026-12-25T08:53:39.678Z'
  status: '2026-12-25T08:53:39.678Z'
labels:
  - bug
  - ethernet
  - network
milestone: 2.0.0
dependencies:
  - TASK-3641
priority: high
ordinal: 3639000
workflow_history:
  - at: '2026-12-24T12:56:55Z'
    checked: {ac: [2, 3]}
  - at: '2026-12-25T08:53:39Z'
    from: In Progress
    status: In Review
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3641 option (1), chosen by the coordinator 2026-12-21. On every boot of a wired OTGW32 with a stored WiFi network the DNS server of the Ethernet boot ACK is lost before the switch to the wire, and part B gets it back with a lease renew about 10 s after the switch (tester berserker on beta.702, after a software reset and after a power cycle, his clock: 'lease renew 1 of 3 asked', DNS back about 30 s after boot). Goal: keep the server of the boot ACK so the renew is not needed. No code before the coordinator's word; otgw-dev has the build slot.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a boot where a WiFi station reconnect clears the DNS table after the Ethernet address is bound, the unit runs on the wire with the DNS server of the boot ACK and sends no lease renew, proven by a host test that fails on adf36e195 and passes on the fix
- [x] #2 The remembered server is still forgotten in switchToWiFi() and replaced by a later DHCP answer (TASK-3629 rules unchanged), shown by the existing 3629 and 3641 tests
- [x] #3 The value is handed from the event task to the loop task without a torn read, by code read or test
- [ ] #4 Field: after a switch to the wire the DNS server is back within 1 second, from a tester capture or remote telemetry
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Event order, read at framework-arduinoespressif32 3.3.5 (the package this build uses, D:/DevData/platformio/packages/framework-arduinoespressif32, package.json version 3.3.5), otgw-dev-2 2026-12-21, nothing run. Paths below are under libraries/. (1) Who clears the table: NetworkInterface::config() with no address writes 0 into all three DNS slots (Network/src/NetworkInterface.cpp:377-403, then esp_netif_set_dns_info x3 at :533-535). The station calls config() from STAClass::connect() when no static address is set (WiFi/src/STA.cpp:340), and connect() runs (a) synchronously from WiFi.begin() (WiFi/src/WiFiSTA.cpp:99-104 -> STA.cpp:300-312) and (b) from the station event handler on every ARDUINO_EVENT_WIFI_STA_DISCONNECTED that reconnects: always after the first failure, later when auto-reconnect is on and the reason is reconnectable (STA.cpp:150-165: disconnect() then connect()). A successful association (STA_CONNECTED, STA.cpp:119-129) does not call config(); the station's own DHCP answer then writes the WiFi router's DNS instead.

Event order, continued. (2) Timing at boot: startWiFi's WiFi.begin() (networkStuff.ino:438) runs before initEthernet (OTGW-firmware.ino:632/:642 against :694), so that first clear comes before the Ethernet DHCP starts and cannot hit the boot ACK. What hits it is (b): a failed attempt of the stored network posts STA_DISCONNECTED and the handler reconnects through connect() -> config(), clearing the table while the unit still waits for the 5 s poll to switch. The tester's DNS 0 at the switch fits a station that keeps failing (an unreachable or slow stored network); with a station that associates, the table would hold the WiFi router's DNS instead of 0. Which of the two he has is not known (no question to the tester from me). (3) The got-IP event: esp_netif posts IP_EVENT_ETH_GOT_IP; the Arduino IP handler (NetworkInterface.cpp:49-70, registered at :305) maps it to ARDUINO_EVENT_ETH_GOT_IP (:72-95) and posts it to one queue (:157). One task, 'arduino_events', takes events from that queue in order and runs every registered callback for each (Network/src/NetworkEvents.cpp:66-75, :108-140). The station's reconnect handler is such a callback (STA.cpp:280, Network.onSysEvent), so an ETH_GOT_IP callback of ours and the station's reconnect run in the same task, one after the other, in posting order: no clear can run in the middle of our callback.

Event order, consequence and limits. A callback on ARDUINO_EVENT_ETH_GOT_IP that copies Ethernet.dnsServerIP() into the remembered server (ethDnsKnown, Ethernet.ino:134-138) catches every clear that comes after the address is bound, the whole window up to the 5 s switch. It does NOT catch a clear between the DHCP ACK and the bind: lwIP writes the DNS servers when it takes the ACK, and the bind (and so the got-IP event) follows after the address conflict check of about 1 s (components/lwip/port/acd_dhcp_check.c, cerebrum; the lwIP ACK handling itself not re-read today: label estimate). That narrower gap stays with part B (the renew), which is also the host test case wifi_gap_round1. Design points for the code lane: the callback runs in the arduino_events task, not the loop task, so the hand-over needs a single 32-bit store or a lock (AC 3); it must not run on a static address (no lease) and must keep the TASK-3629 rules (forget in switchToWiFi, a later DHCP answer replaces it); B stays as the fallback. ADR-363 is touched only in that the boot order stays as it is.

2026-12-21 implementation (lane/task-3649). Got-IP: Network.onEvent(ethOnGotIp, ARDUINO_EVENT_ETH_GOT_IP) is registered once in startEthernet() before the one begin(); the callback stores a non-zero DNS server in one volatile 32-bit word; ethDnsRemember() falls back to that copy when the table reads 0.0.0.0. Source chain, read not run: EthernetESP32 1.0.2 Ethernet.cpp:195 Network.begin(), :275 initNetif(ESP_NETIF_ID_ETH + index); arduino-esp32 3.3.5 NetworkInterface.cpp:305 registers the IP_EVENT handler, :92 maps an ETH interface to ARDUINO_EVENT_ETH_GOT_IP; NetworkEvents.cpp:191-201 onEvent only appends to the list, so registration before begin() is fine; the DNS read goes through the tcpip thread (IDF 9bb7aa8 esp_netif_lwip.c:2177).

Schedule per switch to the wire: the first renew in switchToEthernet() itself (after WIFI_OFF), then one per 5 s check while the table stays empty, for 60 s (12 tries), then at most 3 more 60 s apart: 15 per switch. Counters in device/info: eth_dns_from_gotip (switches refilled from the got-IP copy) and eth_dns_restore_ms (last switch that needed renews: ms from the switch until a server was back, measured at the 5 s check; reset to 0 when a new switch starts renewing, so a stale time never sits next to eth_current_dns 0.0.0.0).

Coordinator point (b), what the DHCP server sees: our code sends at most one renew (a DHCPREQUEST for the lease it holds, nothing released) per 5 s check, because a switch to the wire happens only at a check and the schedule never asks twice in one check. Per switch at most 15. A link that flaps restarts the schedule per switch but never raises the rate above one per 5 s, so at most 12 a minute (host test test_a_flapping_link_never_asks_more_than_once_per_poll). On top of that the IDF runs its own DHCP round (DISCOVER/REQUEST) at every link-up; that traffic is not ours and was there before.

Coordinator point (c), the limit: the 60 s holds only when the DHCP server answers a renew within the fast phase (host test: answers to the first N renews lost, N = 0..11, DNS back within 60 s, and within 5 s x N + 1 s). With no answer at all the unit stays on the wire without DNS; device/info then shows eth_current_dns 0.0.0.0, eth_dns_renews growing to 15 per switch and eth_dns_restore_ms 0. The same limit is in the CHANGELOG line. No guarantee is claimed.

Bench check to ask for (wired OTGW32 only; the wired path is NOT shown until then): boot with stored but unreachable WiFi credentials and the cable in. Pass = device/info eth_dns_from_gotip >= 1 AND eth_dns_renews = 0 AND eth_current_dns not 0.0.0.0. A DNS server alone is not enough: the immediate renew would also bring it, which would mean the got-IP event did not fire on hardware.

2026-12-22 otgw-dev-2: correction before the first push (second read by the architect). ethDnsRemember() fell back to the copy of the got-IP event whenever the DNS table was empty, also when the loop had already seen a newer server. A renewal with the same address posts no got-IP event, so the copy could be old and a later clear of the table brought the old server back. Now one word, ethDnsKnown, holds the newest server seen; the event task and the loop both write it. Test tests/test_eth_dns_kept_3629.py test_a_renewed_server_beats_the_copy_of_the_got_ip_event: red with Ethernet.ino of 480d07bcc (newer_than_gotip 0, 1 of 10 fails), green on the fix (10 OK); test_eth_dhcp_once_3641 37 OK, test_eth_switch_clears_ap_fallback_3630 3 OK (WSL g++).

Static RAM: beta.709 was 32 B over the gate (247143 against 247111: 24 B .bss, 8 B .iram0.text). Read from the symbol table of the 709 ELF: ethDnsKnown as IPAddress took 28 B and ethDnsAtGotIp 4 B; one uint32_t takes 4 B. The renew counters (3 variables, 3 B) are one byte of bit-fields. Expected 30 B less .bss before alignment; the number of the build decides, not measured yet. The schedule and the device/info counters are unchanged.

More static RAM won back in the same commit, asked by the coordinator because 2 B of margin is too thin: MQTTbrokerIP was an IPAddress static of 28 B and is one uint32_t now; MQTTbrokerIPchar (20 B, used by log lines only) is gone, the text is made on the stack when a line is logged. Sizes read from the 709 ELF. No behaviour change: test/host/test_mqtt_broker_address.py builds the real MQTT_STATE_INIT block and the real address static: all 13 cases pass; test_mqtt_connect_staging 10 OK, test_mqtt_echo_mute_real 10 OK, test_mqtt_override_reboot_clear 5 OK. New static data read from the diffs: 712 and 713 none, web UI lane none, TASK-3571 1 B, TASK-3508 about 4 B. Expected for the whole B2 image: about 45 B under the baseline before alignment; calculated, the build decides.

2026-12-23 otgw-docs: AC4 new text, Robert, interactive 11:38: "Ja, tekst aanpassen (Recommended)". Old text: "Field: the boot log of a wired unit with stored WiFi shows no 'lease renew' line, from a tester capture or remote telemetry". AC4 is not ticked. Field measurement, beta.736, OTGW32 on a cable (OTGW-field-data/_comms/field_signal_dns_736_berserker_2026-12-22.md): "Ethernet: link and address ready", "Network: switching to Ethernet, disabling WiFi", "no DNS server from DHCP, lease renew 1, 0 s after the switch", "DNS server back 21 ms after the switch"; device info eth_dns_restore_ms 21. It shows a switch from WiFi to the wire (logged by loopEthernet, Ethernet.ino:362-363); the tester says it happens at boot, and the excerpt has no timestamps that show this.

2026-12-24 otgw-docs: AC2 is met: on eab86695c test_eth_dns_kept_3629.py 12 OK (test_back_on_wifi_forgets_and_restores_autoreconnect, test_renewed_dns_replaces_the_remembered_one) and test_eth_dhcp_once_3641.py 38 OK. AC3 is met by code read, as its text allows: ethDnsKnown is one aligned volatile 32-bit word (Ethernet.ino:91 and 96).

AC1 stays open: the notes hold no red run on adf36e195 (the red run they name is on 480d07bcc). AC4 stays open: in the field recording of beta.736 the server came back 21 ms after the switch, but through "lease renew 1", so by the older repair and not by the copy of this task. A recording with eth_dns_from_gotip of 1 or more and eth_dns_renews 0 shows it.

AC1, otgw-dev, 2026-12-25 04:30. The same host test ran on the old source and on the fix. Old source adf36e195: red by assertion, one lease renew was sent and the DNS server was back at 15.1 s (renews=1 sent=1 dnsbackat=15100). Fix d42154c9a: green, no lease renew, the DNS server is there at the switch to the wire at 5.0 s (renews=0 sent=0 dnsbackat=5000 switchat=5000). Test: test_a_wifi_network_that_is_gone_is_restored_from_the_got_ip_copy_without_a_renew in tests/test_eth_dhcp_once_3641.py. For the run on the old source the look at the counter eth_dns_from_gotip was left out, because that counter did not exist there. Result file: OTGW-field-data/_comms/tests-after-rc2-20261224/result-3649-ac1-old-and-fix-2026-12-25.txt.

AC3, by reading the code (otgw-dev, 2026-12-25): the value is one aligned 32-bit word, static volatile uint32_t ethDnsKnown (Ethernet.ino:91). The event task writes it with one assignment (:96) and the loop reads it into a local variable once (:247). The ESP32-S3 reads and writes an aligned 32-bit word in one instruction, so a half-written value cannot be read.

AC2, otgw-dev, 2026-12-25 05:16: tests/test_eth_dns_kept_3629.py 12 of 12 and tests/test_eth_dhcp_once_3641.py 38 of 38, nothing skipped. Forgotten on the switch to WiFi: test_back_on_wifi_forgets_and_restores_autoreconnect. Replaced by a later answer of the router: test_renewed_dns_replaces_the_remembered_one and test_a_renewed_server_beats_the_copy_of_the_got_ip_event. Run on the code of beta.883 with TASK-3838 on top; that task does not touch Ethernet.ino. Result files: OTGW-field-data/_comms/adr399-20261225/results/.

AC4 stays open (coordinator, 2026-12-25). The measurement of beta.736 shows the DNS server back 21 ms after a switch to the wire. It does not show criterion 4: the server came back after a lease renew, and the excerpt has no time stamps that show that it was at a start of the unit. A recording with time stamps is needed.
<!-- SECTION:NOTES:END -->
