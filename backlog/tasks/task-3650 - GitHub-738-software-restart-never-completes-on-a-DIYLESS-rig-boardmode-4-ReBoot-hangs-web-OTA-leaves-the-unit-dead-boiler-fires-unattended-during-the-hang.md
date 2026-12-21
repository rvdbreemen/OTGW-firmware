---
id: TASK-3650
title: >-
  GitHub #738: software restart never completes on a DIYLESS rig (boardmode 4);
  /ReBoot hangs, web OTA leaves the unit dead, boiler fires unattended during
  the hang
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-21T17:29:45Z'
updated_date: '2026-12-21T19:10:55Z'
labels:
  - bug
  - safety
  - github
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3629000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/738 by Crash-Evans. LOLIN S3 Mini with DIYLESS Master shield (GPIO36 out, GPIO35 in), boardmode 4, OT-Direct, SAT on, Ideal Logic Combi, no thermostat; beta.686 and beta.698. Reporter's facts (unverified): after /ReBoot the log ends at 'calling platformRestart() after 2044ms total' and the unit stays off the network until power is pulled (reboot_reason Power on), 2 of 2; about 15 s after the restart began the boiler fired and ramped modulation without OpenTherm control; a cold power-on does not do that. Web UI app update 686 to 698 and 698 to 698 left the unit dead 2 of 2, recovered over USB by writing otadata selecting ota_0. SAFETY: an unattended burner during a stalled restart.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause of the stalled software restart on a DIYLESS board found and written down with file:line, separating facts from hypotheses
- [ ] #2 Before the restart (reboot, OTA hand-over to safeboot) the OT output pin is driven to the OpenTherm idle level and the line state during and after the restart is known from the shield circuit; shown by a test that is red on the old code and green on the fix, or by honest host evidence that names what it cannot show
- [ ] #3 The software restart completes on the DIYLESS profile: red-green reproduction on the old code and the fix (host or bench), or the gap named and a field check asked from the reporter
- [ ] #4 The web OTA app update no longer leaves a DIYLESS unit dead, or the safeboot hand-over gap is named with a follow-up task
- [ ] #5 Reply to the reporter on GitHub only after Robert decides its text
- [ ] #6 Until a fix lands, the beta known-issues text tells DIYLESS owners what to do, covering every software restart path (Reboot, web update, settings saves that reboot, nightly restart, automatic WiFi restarts); text decided by Robert
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 18:4x read-only trace (4 tracers, 4 refuters, lines checked at c8cd133 beta.686, ac97020 beta.698, 055793c beta.704). FACT: /ReBoot and every web OTA (app, filesystem, safeboot hand-over) end in loop -> performDeferredReboot -> doRestart (helperStuff.ino:985) -> delay(2000) (:1013) -> platformRestart = ESP.restart (platform_esp32.h:851); byte-identical in the three builds. The path never stops OT-Direct and never parks the master out pin; frames stop at doRestart entry because loopOTDirect runs from loop. debugTelnet.stop() is commented out (:926), so the last telnet line does not show whether esp_restart or the next boot hangs. Early boot has no core-1 watchdog until initWatchDog (TASK-1919 precedent). The firmware also restarts on its own through doRestart: networkStuff.ino:317, :877, :1102, OTGW-firmware.ino:322, :1088 (nightly), FSexplorer.ino:893 (settings that need a reboot).

Hypotheses (not verified): H1 the reset happens and the next boot hangs early (a software-reset boot skips the early I2C on 35/36 when the RTC hint is 4, OTGW-firmware.ino:484); H2 a stall in the IDF esp_wifi_stop shutdown handler. Boiler: OpenTherm v4.2 section 3.5 (PDF p.24) lets a boiler treat Vlow without a valid frame for 5 s as a heat demand; but a cold power-on also gives 6 to 13 s of silence without a flame, so the better fit is that during the hang the powered ESP holds GPIO36 at idle HIGH for minutes while after a power pull the shield is unpowered; needs the shield level measurement. Safeboot on an FH4R2: close to refuted as a cause; bench unit .63 has the same chip ESP32-S3FH4R2 (bench-63/beta698/before/info.json) and passes the safeboot hand-over; safeboot/platformio.ini uses the same board, qio, 4MB as the main env. beta.704: the RMT transmitter does not reach DIYLESS (no BOARD_CAP_OT_TX_RMT), but the prerelease pad capture opens an RMT RX channel on the master out pin on every board; to be gated to the OTGW32 profile (coordinator agreed, after the beta.704 chain).

Fix options sent to the coordinator 18:4x: (a) recommended, arm the task watchdog on the loop task as the first thing in setup() (timeout above the slowest normal boot, e.g. 30 s), red-green host test on the setup() order, honest limit: proves the order, not the end of the reporter's hang; (b) not recommended: even a good reboot has more than 5 s without frames, the 2 s delay is only for TCP FINs (helperStuff.ino:1013), MQTT and fswriter drains are bounded before it. Open: zip download and questions to the reporter wait for Robert's yes via the coordinator; no code before that.

2026-12-21 20:1x otgw-dev, watchdog timing vs doRestart (coordinator order). FACTS: initWatchDog (OTGW-Core.ino:1670 onward) reconfigures the TWDT to timeout_ms 30000, idle_core_mask 0, trigger_panic true, and subscribes the loop task (esp_task_wdt_add(NULL), :1689), but it runs late in setup(), after the network bring-up (comment :1657-1660); before that feedWatchDog() is a no-op (s_twdtReady false). IDF defaults before that: CONFIG_ESP_TASK_WDT_INIT 1, 5 s, CONFIG_ESP_TASK_WDT_CHECK_IDLE_TASK_CPU0 1 (only core 0 idle task watched); bootloader WDT 9000 ms ends at app start. So: a hang in doRestart at runtime (after setup) IS covered: the loop task is subscribed, a stall over 30 s panics, and the next boot has a crashlog. A hang after the CPU reset and before initWatchDog is NOT covered on core 1. prepareForReboot keeps telnet open (debugTelnet.stop() is commented out, helperStuff.ino:959) and does not disconnect WiFi, so the 'calling platformRestart()' line (helperStuff.ino:1051) most likely reaches telnet (inference); the NOTE at :1042-1044 saying telnet was stopped is stale. Reading of the tester's capture: a crashlog with a task watchdog = hang in our pre-restart path; last telnet line 'calling platformRestart()' and no crashlog = hang after the reset, before initWatchDog: then fix (a) (subscribe the loop task at the top of setup()) targets it.

Correction to the note above: the helperStuff.ino line numbers there (:959, :1042-1044, :1051) are from the wt-rmt-int tree with TASK-3329 lines above them. On origin/dev 055793ca7: prepareForReboot :891, debugTelnet.stop() commented out :926, doRestart :985, stale NOTE :1009, calling platformRestart() :1017. OTGW-Core.ino numbers (:1670, :1677, :1689) are the same in both.
<!-- SECTION:NOTES:END -->
