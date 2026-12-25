---
id: TASK-3641
title: >-
  Ethernet at boot: DHCP lease is released 2 s after the first ACK and the DNS
  servers of the second ACK are lost (DNS 0.0.0.0 until the lease renews)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T13:43:36Z'
updated_date: '2026-12-25T20:47:39Z'
field_updated_at:
  content: '2026-12-25T20:47:39.289Z'
labels:
  - bug
  - ethernet
  - network
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3632000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
After a reboot of a wired OTGW32 the Ethernet DNS can stay 0.0.0.0 until the lease renews. The gateway gets an address and DNS servers, sends a DHCPRELEASE 2 s later, runs DHCP again and gets a second ACK; the DNS servers are then lost and the weather fetch fails with DNS lookup failed. Seen in the field; the details are kept in the local evidence folder and are not quoted here. beta.697 contains TASK-3629 (keep the Ethernet DNS across the switch away from WiFi), so that fix does not cover this boot case.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The code path that sends the DHCPRELEASE about 2 s after the first ACK at boot is named with file:line, and whether TASK-3339 U3b can cause it is answered from the code
- [x] #2 A reproduction shows the lost DNS servers on the old code (host test, or bench if only hardware shows it; say which)
- [x] #3 After the fix the DNS servers of the lease in use are present after boot in the same reproduction
- [ ] #4 Field or bench: a wired unit shows its DHCP DNS servers after 10 reboots in a row
- [x] #5 The 5 s poll falls back to WiFi only after two consecutive link-down samples (>= 5 s of loss, per the wired design proposal); a single down sample keeps the unit on the wire and is counted as eth_link_blips in device/info
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
A: start the Ethernet DHCP client once; loopEthernet() no longer calls begin() on link up with mode WiFi but switches when the interface has an address (no release, no second DORA, no 2 s block of a loop pass, which is TASK-3634). B: on the wire with DHCP and a DNS table of 0.0.0.0 with nothing remembered, restart the Ethernet DHCP client once through the library's config(INADDR_NONE), at most once per minute and 3 times. Host test red on the old code for both (it models the library from the source reading, not the chip); the real reproduction needs a wired OTGW32. Waits for the coordinator's OK.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC1, read 2026-12-21 (Arduino-esp32 3.3.5, EthernetESP32 1.0.2, esp-idf 9bb7aa84fe and esp-lwip fd432e4e read from GitHub at the commits of our package): the DHCPRELEASE is sent by our second call of the library's begin(). initEthernet() calls startEthernet(1000) (Ethernet.ino:181); the library waits at most 1000 ms for an address (Ethernet.cpp:56-60) and the DHCP client keeps running. lwIP handles the ACK (DNS servers written, dhcp.c:802-813 via :1920), then checks the address for conflicts (:1924; on in this build, sdkconfig:2701, lwipopts.h:319-321) and binds it afterwards, so the first call normally returns without an address. loopEthernet() then sees link up with mode WiFi and calls startEthernet(2000) (Ethernet.ino:218-221); begin() on an existing interface calls config(INADDR_NONE) unconditionally (Ethernet.cpp:51-52), which stops the DHCP client (NetworkInterface.cpp:517): lwIP sends DHCPRELEASE for a bound lease (dhcp.c dhcp_release_and_stop, dhcp_supplied_address :2073-2081), the DNS table is cleared (esp_netif_lwip.c:1987, :1619) and DHCP starts again.

TASK-3339 U3b and the release: U3b does not send it. Its diff of Ethernet.ino is the version header line only (git diff ef11545af 74f83da2c --stat), line 181 dates from 2026-10-12 (74c9eaf6c) and line 221 from 2026-04-04 (5a9a584de); initEthernet() runs at OTGW-firmware.ino:694, after the boot-order block (:626-643), before and after U3b. U3b does start WiFi later on an OTGW32, which can change how often the race below hits; not excluded, not claimed.

DNS loss, NOT proven: the second ACK writes the servers, then the conflict check runs for some seconds before the bind, and only after the bind switchToEthernet() remembers the server (Ethernet.ino:122, TASK-3629). One thing in the code clears the shared table in that gap: a WiFi association, esp_netif_action_connected() starts the WiFi DHCP client (esp_netif_handlers.c:48-49) and that start clears the DNS table of all interfaces (esp_netif_lwip.c:1619; one table, sdkconfig:2140 and :2832). It needs stored, reachable WiFi on the unit, which is not known. Without it no mechanism is found. The TASK-3629 fix does not catch it because the table is already empty at the switch.

Part A built 2026-12-21 (Ethernet.ino): begin() runs once per boot with timeout 0; the boot wait polls link AND address; loopEthernet() switches on link up plus address and starts nothing; no config() call on the DHCP path; the static begin() also runs once. Plan B changed by the coordinator on the architect's advice: no restart of the client (it releases a good lease and removes the address, three times per boot on a network without DNS option) but a renew through lwIP dhcp_renew() in a platform shim. Evidence, host only: tests/test_eth_dhcp_once_3641.py on the old code Ran 12, FAILED (failures=16), among them 1 release at a slow boot, 24 releases in 2 minutes when a DHCP round takes 2.3 s, a WiFi association in the gap of the second round leaving DNS all zeros, and loop passes of 1700 and 2000 ms inside loopEthernet(); on the fix Ran 12 OK. Neighbours (3629, 3630, w5500, boot early Ethernet tests): 65 passed. LIMIT: the test models the library and lwIP from the source reading; cable-in-later and cable-out-and-in rely on the IDF starting DHCP at link-up, read and not run. isFlashing() pauses the poll (OTGW-firmware.ino:1265).

Part B built 2026-12-21 as a lease renew, not a restart (coordinator decision on the architect's advice). platformDhcpRenew() in platform_esp32.h block [eth-dhcp-renew]: under the core lock, only when dhcp_supplied_address() says a lease is in use, one lwIP dhcp_renew(). ethDnsRenewIfEmpty() in Ethernet.ino: on the wire with DHCP, link and address, DNS 0.0.0.0 and nothing remembered by TASK-3629; first try 10 s after the switch to the wire, then at most once a minute, 3 tries per switch (counter reset in switchToEthernet(), the coordinator accepted that rule), one log line with the count and asked/not sent. The remember-at-got-address step is left out: it needs an event handler on the network task and only narrows a gap it cannot close (coordinator accepted). Evidence, host only: tests/test_eth_dhcp_once_3641.py Ran 22: fix OK; part A code 5808114dc FAILED (failures=5); old code 67ecd75ab FAILED (failures=22); six mutants (no limit, no static guard, no reset per switch, restart via config instead of renew, begin again from the poll, address without link) each fail 1 to 4 tests. NOT verified: that dhcp_renew links in the prebuilt lwIP (nm proof comes with the build) and lwIP's answer to a NAK on the chip (read: dhcp.c:345-358 removes the address and starts discovery).

Device info counters added 2026-12-21 (coordinator request: the boot is not on telnet because no client is connected yet, the bench-tester saw the same). /api/v2/device/info, inside the Ethernet block next to eth_current_dns, frozen in the snapshot like the other eth fields, plain uint16 since boot, saturating: eth_begins (library begin() calls; 1 on every healthy boot, also with a static address, so not named eth_dhcp_begins), eth_dns_renews (lease renew tries, sent or not) and eth_dns_lost_at_switch (switches to the wire that found DNS 0.0.0.0). Reading on a wired unit: 1/0/0 = part A was enough; 1/1+/1 = the table was emptied before the switch and B fired; eth_begins above 1 = a second start, which A should make impossible. API doc: one bullet in docs/api/openapi.yaml device/info description (the eth fields are covered by additionalProperties there, no schema entry). Evidence, host only: tests/test_eth_dhcp_once_3641.py Ran 29: on d9b4ce4cd FAILED (failures=12), on the fix OK; test_openapi_yaml_parses 1 passed.

Cause of the empty DNS table: still NOT FOUND on the chip. Read in the source 2026-12-21: every station connect runs NetworkInterface::config(INADDR_NONE) (WiFi STA.cpp:340, :411), which clears the shared table three ways (esp_netif_lwip.c:1987 via set_ip_info, :2091 via set_dns_info with zeros, :1619 via dhcpc_start; CONFIG_ESP_NETIF_SET_DNS_PER_DEFAULT_NETIF off, sdkconfig:2140). The Arduino handler retries the connect after every failed scan (STA.cpp:152-164, NO_AP_FOUND reconnectable at :78, autoReconnect on at networkStuff.ino:477), so a unit with a stored but absent network wipes the table every few seconds until switchToEthernet() turns WiFi off. No association needed. Ruled out by reading: station start, the IDF disconnected action, the order inside switchToEthernet() (the read at Ethernet.ino:180-181 comes before :183-186), the AP fallback DHCP server. Host scenario wifi_retry_no_ap (a connect every 3 s until WIFI_OFF): A alone ends with DNS 0.0.0.0, A+B repairs it with one renew, counters 1/1/1. Part A removes the only clear done by our own code for certain (the release).

Prediction to check on a wired unit (coordinator 2026-12-21), so the field result can refute it: with A+B, /api/v2/device/info after a boot reads eth_begins 1, eth_dns_renews 1 (or 2) and eth_dns_lost_at_switch 1, and eth_current_dns is the router's server again about 10 s after the switch. A reading of 1/0/0 would mean the wipe did not land in the window on that boot; eth_begins above 1 would refute part A. Wording for the cause: one mechanism found by reading that needs no association, not run; in public: not found yet.

Check before the build (coordinator point 5): nothing brings the station back to a connect while the unit stays on the wire. loopWifi() returns at networkStuff.ino:1020 while eMode is NET_ETHERNET, before the retry begin() at :1052, the AP fallback at :1067 and its retry at :1111 and before the dead-link probe that could call platformWifiForceReconnect (:808). switchToEthernet() sets autoReconnect off and WIFI_OFF (Ethernet.ino:183-186). The WiFi scan endpoint (restAPI.ino:2902) turns the station on through enableSTA (WiFi WiFiScan.cpp:75) but never connects (STAClass::begin connects only when asked, STA.cpp:310; WiFi.begin is begin(true), WiFiSTA.cpp:100), so it does not wipe. One edge outside this case: the config portal branch at networkStuff.ino:1010 runs before the Ethernet return, so a unit WITHOUT stored WiFi whose portal is open keeps the portal's station; it only connects after someone submits credentials. Read, not run.

Debounce (coordinator GO 2026-12-21, beta.702): the link-lost branch in loopEthernet now needs two consecutive down samples; a suppressed single sample counts eth_link_blips. Red-green with tests/test_eth_dhcp_once_3641.py: on the code before the debounce (93558de88) 3 failures (blip_one_sample leaves the wire at 65000 ms; hour_blip_no_ap leaves at 3605000 and comes back at 3610000; cable_out_and_in switches at 65000 instead of 70000); on the fix Ran 32 OK. Old code 74f83da2c in the same model: hour_blip_no_ap never reaches the wire at all with a 2.3 s round (779 releases, the boot defect A fixes); blip_one_sample with a 1.7 s round leaves at 65000 and needs 2 releases to come back. Cost: a real cable pull falls back at most 5 s later. This is NOT a repair of the reported network hang (TASK-3628).

Reports from the field exist for this task; the details are kept in the local evidence folder and are not quoted here.

Area run on 3c551354f (143 files) caught that test_eth_dns_kept_3629.py and test_eth_switch_clears_ap_fallback_3630.py no longer compiled after parts B and the counters (their stubs lacked ethDnsRenewReset, ethDnsRenewIfEmpty, ethCountUp and the counters), and that 3629 pulled the cable with one loopEthernet() pass, which the debounce now needs twice. Fixed in the two harnesses only (the counters are cut from the real Ethernet.ino; the renew helpers are stubs, tested in test_eth_dhcp_once_3641.py). Rerun: 3629 Ran 9 OK, 3630 Ran 3 OK, 3641 Ran 32 OK. My earlier neighbour check ran only after part A; this is the gap.

Test adapted to a behaviour change: the cable-pull steps in test_eth_dns_kept_3629.py (scenarios 5 and 6) now call loopEthernet() twice with the link off, because the link debounce of this task switches to WiFi only at the second down sample. The full 143-file area run was NOT rerun after 58f20c018; only the three Ethernet files were (3629 Ran 9 OK, 3630 Ran 3 OK, 3641 Ran 32 OK). Build of 58f20c018: esp32-combo, log build-20261221-165254.log, RAM 44.5 % (145708 of 327680), flash 95.6 % (2318867 of 2424832). Link proof in the ELF: inside ethDnsRenewIfEmpty (0x420383d0, 298 bytes; platformDhcpRenew is inlined) the l32r literals in code order are lock_tcpip_core with sys_mutex_lock, esp_netif_get_netif_impl (0x42176908), dhcp_supplied_address (0x42176344), dhcp_renew (0x420cef34), then sys_mutex_unlock: our code calls dhcp_renew under the core lock for a supplied address only. objdump could not decode this LTO function (shown as data words), so the literals were decoded from the objdump -s bytes with a small L32R decoder.

Commit ids: the lane was rebased twice and the debounce commit rewritten (an em dash in its comment failed the push gate; the src difference is that one comment line, nothing else). Builds and link proof above were made at 58f20c018 and 850120b6c, which are not on origin; their src equals the pushed range except for that comment. The debounce commit on origin is 1a3a1a71c (was e7841c648); the final build is from the pushed tip.

Analysis of a boot of beta.702 with an empty DNS table (read at adf36e195, nothing run). The line is ours: part B, Ethernet.ino:175-176 in ethDnsRenewIfEmpty (:163-177). It fires only when the switch to the wire found the DNS table empty and nothing remembered (:165-168), so the table was already empty at switchToEthernet (:182-216; ethDnsLostAtSwitch counted at :189). Boot order on an OTGW32 with stored WiFi: bootStartWiFi runs before initEthernet (OTGW-firmware.ino:627-640 against :694), and startWiFi calls WiFi.begin() for the stored network and returns at once (networkStuff.ino:430-439). initEthernet then starts DHCP once and waits 1000 ms (Ethernet.ino:251, :87-117). A DHCP round on this build takes about 1 to 1.5 s (two ARP probes 500 ms apart, components/lwip/port/acd_dhcp_check.c, cerebrum), so the address usually arrives after that wait: the unit stays on WiFi, the station association runs, and the 5 s poll switches later (:300-306). A station (re)connect clears the one shared lwIP DNS table (the TASK-3629 reading recorded at Ethernet.ino:127-132, not re-read today), so a boot ACK that arrived before the association is wiped before the switch, and ethDnsRemember (:190) finds nothing to keep.

What A can and cannot do: A (ethBegun, one DHCP start, Ethernet.ino:88-111; the poll switches on hasIP() :300-306) stops the 5 s release-and-restart. It cannot stop the WiFi station from clearing the shared table between the Ethernet ACK and the switch: that clear happens in the WiFi path, outside Ethernet.ino. The host test says so: test_wifi_association_in_the_gap_of_the_only_round_is_repaired (tests/test_eth_dhcp_once_3641.py:406-414, comment 'Part A cannot prevent this one') and test_a_wifi_network_that_is_gone_wipes_the_table_and_one_renew_repairs_it (:416-422) model exactly this order and expect one renew, '1 of 3', 10 s after the switch. The path does not depend on a software reset: it runs on every boot of a wired unit that has a stored WiFi network, so a power cycle should look the same (not verified). So B repairs this case as designed and A does nothing for it, which is what A was never meant to do. This is not a claim that anything is repaired.

Options to keep the boot ACK's DNS (proposals only, nothing decided, each needs its own task and test): (1) remember the Ethernet DNS at the Ethernet got-IP event, before the WiFi association can clear it, instead of at the switch; (2) on a board that can be an OTGW32 with the W5500 present, let the boot wait for the wire cover one DHCP round (about 2 s) before the WiFi station starts; (3) leave it to B (DNS back about 10 s after the switch). Option 1 touches no boot timing; option 2 delays WiFi on every wired boot and overlaps TASK-3642 and ADR-363. My lean is option 1, to be checked against the event order in arduino-esp32 first.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed on a waiver for AC4: the fix is proven by a host test, with a few supporting tester reports, and was never seen on a wired unit of ours.

What changed: the Ethernet DHCP client starts once (0ca8236e1), a lease renew when the DNS table is empty (58823ca66), three counters in device/info (501f5734c), two link-down samples before the fallback to WiFi (1a3a1a71c). All in public beta v2.0.0-beta.706.

AC1 met: the release path is named with file:line in the notes; TASK-3339 U3b does not send it.
AC2 met: host reproduction; the notes record 12 tests with failures=16 on the code before part A (2026-12-21).
AC3 met in that host reproduction: Tests rerun 2026-12-22 on origin/dev c0e1f5017 (src and tests identical). tests/test_eth_dhcp_once_3641.py: Ran 32 OK. Limit: the test models lwIP; in the WiFi-wipe scenario the DNS server returns through one lease renew some seconds after the switch, not at once.
AC5 met: the same run covers one down sample (stays on the wire, counted in eth_link_blips) and two (falls back).

Waiver AC4 (Robert, interactive 02:11): "Ik heb geen netwerk kabel voor de bench unit otgw32. Dus rond de taken af: TASK-3629, 3630, 3641 en 3649 en laat het van een tester afhangen. Sluit de taken nu gelijk af." for "Field or bench: a wired unit shows its DHCP DNS servers after 10 reboots in a row"

Source of the waiver: Robert's words, typed in the coordinator's session on 2026-12-22 (laptop clock 02:11), relayed verbatim to otgw-dev-2 by the coordinator.
Risk that stays: never seen on a wired unit of ours; a tester report must show it. Reports from the field are kept locally; ten in a row are missing.
Follow-up: TASK-3482 (field rows). TASK-3649 (not on dev yet) is meant to remove the wait for the renew.
<!-- SECTION:FINAL_SUMMARY:END -->
