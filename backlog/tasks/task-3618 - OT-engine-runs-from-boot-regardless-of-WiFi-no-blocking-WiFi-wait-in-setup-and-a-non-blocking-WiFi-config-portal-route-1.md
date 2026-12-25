---
id: TASK-3618
title: >-
  OT engine runs from boot regardless of WiFi: no blocking WiFi wait in setup()
  and a non-blocking WiFi config portal (route 1)
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-20T18:48:00Z'
updated_date: '2026-12-25T16:38:40Z'
field_updated_at:
  content: '2026-12-25T16:38:40.926Z'
labels:
  - bug
  - wifi
  - opentherm
  - network
milestone: 2.0.0
dependencies:
  - TASK-3521
priority: high
ordinal: 3611000
workflow_history:
  - at: '2026-12-24T18:37:00Z'
    checked: {ac: [2]}
  - at: '2026-12-25T16:38:40Z'
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 2026-12-20 (cloud session, interactive, 18:48 UTC): "Het hele doel was dat de OT engine blijft werken onafhankelijk van wifi beschikbaarheid." and "Route 1 en dan testen. Als dat werkt dan is dat voor 2.0.0." TASK-3521 runs the engine when the network drops at runtime, but at boot setup() calls startWiFi(hostname, 240, ...) before initOTDirect() (OTGW-firmware.ino:447) and doBackgroundTasks() returns until bSetupComplete (:445). With saved WiFi and the router unreachable (power cut: ESP up before the router) the direct connect blocks timeOut/2 = 120 s (networkStuff.ino:397-409) before the AP fallback; with no saved WiFi the WiFiManager config portal blocks 240 s and then restarts (networkStuff.ino:456-462), so the engine never starts. Change: setup() never waits for WiFi; the reconnect goes to loopWifi() (ADR-047) and the config portal runs without blocking setup()/loop(). No ADR change expected beyond a note in ADR-047/ADR-211 if the boot decision moves; check ADR-211 and TASK-2931.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 RED on the old build: OTGW32 boots with the saved AP switched off; time from boot to the first master frame is measured and recorded (expected about 120 s or more)
- [x] #2 GREEN: same boot, first master frame within 15 s of boot and one gap of at most 7 s during the start, further no master-frame gap above 1150 ms during the first 180 s; the unit reaches its AP fallback and later rejoins the saved AP when it returns
- [ ] #3 Boot without saved WiFi credentials: the engine runs within 15 s, the unit offers WiFi configuration over its own AP, it does not restart after 240 s, and a configured network is joined
- [x] #4 Boot with the saved AP present: WiFi connects as before (no AP fallback at a normal boot) and MQTT, web UI and webhook come up
- [ ] #5 setting wifinoportal and the WiFi-supervisor-restart boot (ADR-211) keep their documented behaviour
- [x] #6 Host test on the real code: setup()/startWiFi() contain no wait loop on WiFi.status() and no blocking portal call; red on the old code
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implementation (beta.690, networkStuff.ino): startWiFi() no longer waits. With a saved network it runs WiFi.begin(), sets wifiBootConnectPending and returns; loopWifi() picks that up in WIFI_CONNECTING with a fresh 30 s attempt timer (two attempts, then the AP fallback per TASK-2931, or keep retrying with wifinoportal). The boot-time AP fallback in startWiFi() and the final WL_CONNECTED wait are gone. With no credentials (first boot or triple reset) the WiFiManager portal runs non-blocking (setConfigPortalBlocking(false), timeout 0) on a heap object s_wifiPortal; loopWifi() calls loopWifiPortal() only: process() each pass, doRestart('WiFi: configured through the config portal') after a save (no ADR-211 mark), stopConfigPortal when Ethernet comes up. A second startWiFi() while the portal runs returns at once (WiFi.mode(WIFI_STA) would end the portal AP). The ADR-211 skip decision is kept: it consumes the mark and logs.

AC6 evidence (host, this session): tests/test_wifi_boot_nonblocking_3618.py 7/7 OK on the fix. On the old networkStuff.ino (git show HEAD:..., OTGW_NETWORK_INO): 3 FAIL and the loopWifi part skipped: 'rel: startWiFi() blocked setup() 120 s with the router down' and no-credentials 'RESTART at 247 s, REASON WiFi: config portal timeout, PORTAL blocking=1 tmo=240'. The loopWifi part, run on the real state machine: router down, AP fallback 55-75 s after the boot handover; router up, connects, no AP fallback; portal running, 3000 process() passes in 5 min, no AP fallback, no forced reconnect. Updated deliberately to the new behaviour: test_wifi_skip_portal.py (38 OK, the ADR-211 mark still decides the skip log and is consumed once), test_wifi_deadlink.py (stubs + 3 scenarios, 32 OK), test_reboot_reason.py, test_wifi_strongest_ap.py, test_wifi_link_record.py. Sweep of the 58 tests that read networkStuff.ino/OTGW-firmware.ino: only the 4 baseline failures remain (test_firmware_ota_path, test_pic_settings_cycle_drip, test_remote_telemetry_ap_name_3413, test_rest_gate_diag; they fail on origin/dev in this container too). test_gate fails without these changes too (test_boot_early_ethernet, test_hourly_facts, test_restack have no area). evaluate.py --quick: 0 failed.

Open for the bench-tester (AC1-AC5): RED/GREEN timing to the first master frame with the AP off, the non-blocking portal live (WiFiManager process(), DNS, port 80 while our AsyncWebServer waits in handleWebserverListener), no restart after 240 s, a portal save that restarts and joins, the OLED config screen, and mDNS/NTP coming back after an offline setup(). Not host-testable: WiFiManager's real non-blocking portal.

Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.

2026-12-22 otgw-docs: to In Review. Code is on dev and in public beta.694 (97dccbaa1). Open: AC1 and AC2 (bench timing on an OTGW32 with the saved AP off; needs a measurement method outside /ottiming), AC3 (credential wipe on the bench unit, waits for Robert's yes), AC4 and AC5 (normal boot with webhook check, wifinoportal and supervisor-restart boot on a current beta).

2026-12-23 bench-tester (nothing ticked): on .76, 2.0.0-beta.750+16e6e08, WiFi configured, after /ReBoot, telnet key D: first_frame_ms 11776 (boot 209, read 23 min after start), 11757 / 11712 / 11655 (boots 210-212, read about 60 s after /ReBoot); max_gap_us 5874100 / 5714105 / 5540909 in the first minute, stalls 1. AC2 and AC3 ask under 10 s for other boot cases, which were not measured. Raw files: OTGW-field-data/bench-3723/dkey_76_750*.local.log and serial_com4_reboot.local.log. Cause not examined by the bench-tester.

2026-12-23 bench-tester, .76 on 2.0.0-beta.750+16e6e08 (nothing ticked): (1) boardmode 2, one restart: first_frame_ms 9356, max_gap_us 5789987, stalls 1 (boot 213); boardmode back to 0, API settings and settings.ini equal. (2) boardmode 0: first_frame_ms 11688 (boot 214); heap windows of boot 215: setup-early dur=1020, setup-net 11817, setup-services 1146, setup-late 3144 ms; no 'boot done' line within 150 s. Raw: OTGW-field-data/bench-3723/dkey_76_750_bm2.local.log, dkey_76_750_m2.local.log, boot_done_76_750_b.local.log.

2026-12-23 otgw-dev-2, reading only (no code, no build, no test run), code at 51f4d9db1, for the bench numbers in the two notes above. Full text with file:line: OTGW-field-data/_comms/task-3618-first-frame-reading_2026-12-23.md (local). First frame: about 1.1 s to the end of readSettings() (setup-early window), about 2.1 s up to the PIC search that reading does not explain (OTGW-firmware.ino:558-633; it needs timestamps), 3.4 s for three PIC tries (:378-382), 5.0 s thermostat window (OTDirect.ino:1992). WiFi, portal and cable probe come after it on this board. The gap is the rest of setup(): the engine is only called once bSetupComplete is set (OTGW-firmware.ino:1269, :763).

AC2 and AC3 as written do not pass on this build. First frame: one PIC try instead of three on a board that cannot be a Classic brings it below 10 s. Board mode 2 already does one try, and the bench read 9356 ms there against 11688 ms with three (one restart each; calculated before the run: 9.3 to 9.6 s). ADR-201 (Accepted, binding) states three tries, so the change needs Robert's decision. Gap: without all known pauses about 2.4 s stays, so 1150 ms needs an engine that runs during setup(), a larger change. Coordinator, 2026-12-23: nothing for RC1; the choice between a new AC text and the one-try change with the ADR change goes to Robert after RC1. Measure AC2 with an answering boiler or simulator: without one the normal pace is already one frame per 1.12 s.

Side finding: a board without a W5500 waits the full 1.0 s for a cable although the Ethernet driver install failed at once (startEthernet(1000), Ethernet.ino:312, wait loop :141).

2026-12-23 otgw-docs: AC2 and AC3 new text, Robert, interactive 11:38: "Eis versoepelen (Recommended)", described as first message within 15 seconds and one gap of at most 7 seconds during the start. Old AC2: "GREEN: same boot, first master frame within 10 s of boot and no master-frame gap above 1150 ms during the first 180 s; the unit reaches its AP fallback and later rejoins the saved AP when it returns". Old AC3: "Boot without saved WiFi credentials: the engine runs within 10 s, the unit offers WiFi configuration over its own AP, it does not restart after 240 s, and a configured network is joined". No criterion ticked by this change.

2026-12-24: the measurement on the old build (AC1) lapses; the measurement on the new build stays. Robert, interactive in the otgw-docs session, answer read 02:18 on 2026-12-24: "Ja, laten vervallen (Recommended)". Known when he answered: the difference between the old and the new build is not measured on real hardware.

Waiver AC1 (Robert, interactive 02:18): "Ja, laten vervallen (Recommended)" for "RED on the old build: OTGW32 boots with the saved AP switched off; time from boot to the first master frame is measured and recorded (expected about 120 s or more)"

2026-12-24 10:34: a router block of the unit counts as "access point switched off" for AC2. Robert, interactive in the coordinator session between 10:33 and 10:34: "Ja, blokkade telt (Recommended)". Difference: with a block the unit still sees the network name and is refused; our code only looks whether there is a connection. Risk that stays: the Espressif WiFi part may react differently when the access point is really off; not investigated. Follow-up task: none. Robert allowed the block on this day only, for .76 only ("Ja, vandaag, alleen .76 (Recommended)", 10:26), at most 15 minutes per block and one hour in total. The runs are not done yet, nothing is ticked.

2026-12-24 otgw-bench-tester, .76, 2.0.0-beta.823+5d0cbb4: the attempt for AC2 was not valid. The USB reset at 12:09:43 did not restart the unit (the boot counter stayed 358), so no start without WiFi was measured. The method was not tried beforehand. Next attempt only after a USB reset has been seen to raise the boot counter. AC5 was not tested. Ledger 2.0.0-beta.823+5d0cbb4, 12:15.

2026-12-24, otgw-bench-tester, AC2 is met on 2.0.0-beta.855+3ede088. Unit .76 (OTGW32, no thermostat, no boiler), app sha256 ddc43cf82dab.
Method: block on the router, not the access point itself switched off (Robert, 10:34: "Ja, blokkade telt (Recommended)").

- Router closed 19:02:08 (The Boss), one USB reset 19:02:38 (boot counter 392 to 393), router open 19:06:16.
- First master frame 11.781 s after the boot (limit 15 s).
- One gap above 1150 ms: 4.962 s (limit 7 s). Counter read 228 s after the boot: 191 frames, 1 gap in total.
- Own setup network seen by the laptop at 19:05:06, so the unit reached its AP fallback.
- Back on the saved network 19:06:19, MQTT connected at the first check after that (19:06:38 at the latest). 174 settings equal, no crash, web page 200.
- Not proven by the counter: at which second the one gap fell. It stores no time. The gap is as long as the one in a start with WiFi on this build (4.823 s, inside the first 17 s), so it is most likely the same start gap.
- Not tested: a real switched-off access point, and a unit with a thermostat or boiler.

2026-12-25 otgw-docs, evidence opened and read back. Bench by otgw-bench-tester on bench unit .76 (OTGW32 without PSRAM), 2.0.0-beta.895+ede7828, ledger of that build. Normal boot with the saved network present: MQTT back after 23 s, 0 WiFi drops, no own network in the air, web page complete, webhook received. File: OTGW-field-data/bench-76/2026-12-25/tri/h895_round3.out, ledger 17:34. #1, #3 and #5 stay open.
<!-- SECTION:NOTES:END -->
