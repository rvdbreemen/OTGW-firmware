---
id: TASK-3339
title: >-
  OTGW32 without stored WiFi: resolve the board and probe Ethernet before the
  WiFi setup portal, skip the portal on a wired link with an address (ADR-335;
  boot-path change, full bench before any push)
status: In Progress
assignee:
  - boot-3339
created_date: '2026-12-09T22:50:10Z'
updated_date: '2026-12-11T11:34:01Z'
labels:
  - network
  - otdirect
milestone: 2.0.0
dependencies: []
references:
  - >-
    docs/adr/ADR-335-an-otgw32-without-stored-wifi-tries-ethernet-before-the-wifi-setup-portal-amends-adr-127.md
priority: high
ordinal: 1300000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert chose option A by DM 1580352682034602107 (2026-12-09, reply to 1580350163900170266); the coordinator's reading, an interpretation: in 2.0.0. Design and contract: ADR-335 (Proposed). Today a new OTGW32 without stored WiFi cycles WiFi setup portal -> timeout -> restart and never reaches initEthernet() (OTGW-firmware.ino:403 vs :587, networkStuff.ino:414-417, :447-453 at 56548a581); a triple reset or 'Reset wireless' strands a wired-only unit the same way. This task implements ADR-335 Decision 1-5: early path only when no WiFi is stored (read after WiFi.mode(WIFI_STA)), no forced portal, the boot-loop guard allows it and the pre-probe isOtgw32HardwarePossible() is true; the existing detection block moved into one function with one call site; applyResolvedComboPins() before any LED blink; the UART closed again on no-PIC; the W5500 probe only after isConfirmedOtgw32(); link plus address within a bounded wait (start value 10 s, set from the bench measurement) -> state half of switchToEthernet() (new helper, services started once by setup()) and startWiFi() skipped; link without address or no link -> portal as today; RTC_NOINIT guard (>= 0x50000220, ADR-239) that skips the early path after two early boots in a row that did not finish setup(). THIS IS A BOOT-PATH CHANGE: no push before every bench AC below has passed and is in the build ledger. TASK-3338 (web UI Ethernet display bug) is separate and not part of this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real boot-decision code: the early path is taken only when all four ADR-335 Decision 1 conditions hold (no stored WiFi, no forced portal, guard allows, isOtgw32HardwarePossible()); each condition false on its own gives today's portal-first order; red on origin/dev 56548a581 (no early path), green on the fix, both runs quoted
- [ ] #2 Host test of the link rule: link plus address within the wait skips the portal; link without address after the wait opens the portal; no link opens the portal; the decision uses the physical link state, not only DHCP success
- [ ] #3 tests/test_w5500_otdirect_only_on_otgw32.py and tests/test_board_detect_persist_gate.py (ADR-201) are updated to the moved block, each with a mutant that goes red, and are green on the fix; exactly one initEthernet() call site and one detection-block call site; only a positive PIC verdict is persisted
- [ ] #4 MQTT, mDNS and the WebSocket start once per boot on the early path (host test or telnet log of one boot quoted); the startWiFi() side effects that the early path skips (hostname re-apply, the DHCP-NTP rule) are checked on the Ethernet interface and the result noted
- [ ] #5 Bench by otgw-bench-tester on an OTGW32 with W5500 and cable, WiFi credentials cleared: online over Ethernet without the portal, OT-Direct running, the githash reported; the same unit without cable opens the portal; a triple reset opens the portal; ledger lines in OTGW-field-data/_builds/<build>.md
- [ ] #6 Bench: an OTGW32 without W5500 (or with the W5500 absent) and no stored WiFi opens the portal and does not crash-loop over three boots; a link without DHCP opens the portal after the wait; link-up and DHCP time measured and the wait value set from it; ledger lines
- [ ] #7 Bench: a Classic with an ESP32-S3 module and no stored WiFi still opens the portal exactly as today and the PIC is not reset or probed before it; a triple reset opens the portal; ledger line
- [ ] #8 python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py is green; the firmware commit carries its own prerelease bump
- [ ] #9 Host test of the boot-loop guard, crash-only counting (ADR-335 Decision 5, Robert's answer B): panic, interrupt watchdog, task watchdog, other watchdog and brown-out count when the previous boot took the early path and had not run 120 s; a software restart or USB reset neither counts nor clears; two crashed early boots in a row, with software restarts between them allowed, make the next boot portal-first until a power-on; 120 s of uptime on the early path clears; a power-on or a wrong magic resets; the reset classification is a pure function with a host test per raw code and hint pair, red on option A and on each mutant, green on the fix; scripts/check_rtc_layout.py passes on the built ELF (ADR-239)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ADR-335 stays Proposed until AC 1-8 have passed; Robert accepts it, nobody else. Reader findings to re-check while implementing (not verified by the architect): WiFiManager getWiFiIsSaved() reads the STA config of the started driver (.pio/libdeps WiFiManager.cpp:3248-3249, :3747-3769); before detection the auto pin map is Classic, so LED1 drives GPIO16 = W5500 reset on an OTGW32; a wired-only unit with the cable pulled falls back to the AP fallback after its WiFi attempts (networkStuff.ino:631-639, 1005-1012). Implementation notes from the architect's DM draft: decide on Ethernet.linkStatus(), not only on startEthernet(1000) DHCP success (Ethernet.ino:154); a Classic without WiFi keeps going to the portal.

Correction (architect, 2026-12-09): the guard AC is now #9 (replaced the old #3 after the TASK-1730 timing check); ADR-335 stays Proposed until every AC (#1-#9) has passed.

Robert 2026-12-10, interactive 23:04: '3339 gating, 3338/3341/3342 niet'. This task is a blocker for 2.0.0 stable (TASK-1740 plan table 2.4); milestone 2.0.0 was already set.

lane boot-3339 started 2026-12-11, worktree wt-boot-3339

2026-12-11 otgw-docs, decision recorded: Robert answered B on the boot-loop guard question (ADR-335 Decision 5, AC9). Verified by otgw-docs by reading the DM channel back: the question is DM 1580873965377683528 from BlueFlame Bot (2026-12-11 09:08:44 UTC); the answer is Robert's DM 1580900184504672380 (2026-12-11 10:52:55 UTC), a reply that is the single letter 'B'. Meaning of B as put to him (translated from the Dutch DM): only crashes count for the guard counter: panic, interrupt watchdog, task watchdog, other watchdog (main, RTC and chip super watchdog at system level) and brown-out (platformExccause 1 to 5). A software restart or a USB reset does not count and leaves the counter as it is, so crash, software restart, crash still closes the guard. The record stays 8 bytes. Option A (every restart counts, only a power-on or the reset button clears the counter, as built) was not chosen; its reason in the question, from BlueFlame's reading of the code and not yet seen on hardware: an Ethernet unit without stored WiFi and without a cable cycles through the WiFi portal and two portal timeouts (esp_restart) would close the guard. BlueFlame also stated that the TASK-1730 notes logged 'Task watchdog (6)' in all 6 crash dumps, which counts under B (not re-opened by otgw-docs). Two limits stated in the question: under A and under B a loop of resets that are reported as power-on (a brown-out or the chip super watchdog) clears the counter on every boot and is never stopped; under B a loop of software restarts within 120 s is not stopped (not known on an Ethernet unit). AC9 and ADR-335 Decision 5 are to follow B; the lane owner changes them, otgw-docs did not. Nothing ticked.

2026-12-11 otgw-docs, AC9 reworded on the coordinator's order after Robert's decision B (DM 1580900184504672380, the single letter 'B', 2026-12-11 10:52:55 UTC, reply to BlueFlame Bot DM 1580873965377683528); the reword follows his decision and does not weaken it; AC9 is NOT ticked. The old AC9 text, kept verbatim for traceability, described option A: Host test of the boot-loop guard: two early-path boots in a row without a stable run make the next boot portal-first; a stable run is 120 s of uptime on the early path (not the end of setup(), because the TASK-1730 crash was the w5500_tsk task watchdog after initEthernet()); a power-on or a wrong magic value resets the guard; scripts/check_rtc_layout.py passes on the built ELF (ADR-239)

2026-12-11 otgw-docs, relayed from boot-3339 via the coordinator (boot-3339's grep, not re-run by otgw-docs): the crash half of the boot-loop guard cannot be shown on hardware. No deliberate-crash or watchdog-test command exists in handleDebug.ino, debugStuff.ino, restAPI.ino, OTGW-firmware.ino or helperStuff.ino, and the WiFi portal blocks setup(), so no REST trigger reaches an early boot. On hardware only the portal-timeout boots are shown (three early-path boots on the bench OTGW32 marvin-otgw32). If the AC wording needs hardware evidence for the crash half, that is a waiver question for Robert; it is recorded as decision D21c in the stable-gate decisions list (text to follow; advice: waive the hardware half, evidence a host test with the real platform shims plus mutants; risk: the real reset-reason mapping of a physical crash is not seen on the bench; follow-up none). No waiver exists yet.

2026-12-11 otgw-docs, facts for the AC5 and AC6 bench, relayed by the coordinator from the bench-tester's read-only ledger note (build 598+ab5f672; GET only, no reset, no setting change): on the bench OTGW32 marvin-otgw32 (OT-Direct, hardware_type otgw32) the device info reports ethernetpresent False, ethernetlink False and networkmode WiFi, and the Ethernet subnet, gateway and DNS fields are all 0.0.0.0; there is no field for 'W5500 detected' or for the IP source, and the settings have no Ethernet key; /bootdetect.log 'eMode=2' is the hardware-mode probe, not an Ethernet probe (the meaning of eMode=2 is not verified); the boot telnet line about Ethernet was not read (it is printed at boot only and no reset was done). Reading: the firmware found no Ethernet chip on that unit; a W5500 that is fitted but defective cannot be told apart from these fields. Consequence: the AC5 bench needs an OTGW32 that reports ethernetpresent True; which unit that is, is decision D21b (asked of nobody yet).

2026-12-11 otgw-docs, on the coordinator's order. Robert, interactive 12:26, typed in the coordinator chat, exact words relayed by the coordinator: 'OTGW32 ethernet bench gaan we parkeren voor 2.1.0'. Reading by the coordinator (not Robert's words): the hardware bench of the early Ethernet probe on a unit with a working W5500 moves to 2.1.0; everything that needs no Ethernet hardware stays in 2.0.0: host tests, build, RAM and nm diff, boots on marvin-otgw32 without Ethernet. ADR-335 has no backlog task of its own, so this note is also the backlog record under ADR-335; the ADR text is the architect's and is not touched.

Waiver AC5 (Robert, interactive 12:26): "OTGW32 ethernet bench gaan we parkeren voor 2.1.0" for "Bench by otgw-bench-tester on an OTGW32 with W5500 and cable, WiFi credentials cleared: online over Ethernet without the portal, OT-Direct running, the githash reported; the same unit without cable opens the portal; a triple reset opens the portal; ledger lines in OTGW-field-data/_builds/<build>.md"

2026-12-11 otgw-docs: two ACs mix parts that need a working W5500 with parts that need none; they are NOT waived and NOT split here, the split is for the coordinator and Robert. AC4: 'MQTT, mDNS and the WebSocket start once per boot on the early path (host test or telnet log of one boot quoted); the startWiFi() side effects that the early path skips (hostname re-apply, the DHCP-NTP rule) are checked on the Ethernet interface and the result noted' Parts that may need W5500 hardware: 'are checked on the Ethernet interface'. AC6: 'Bench: an OTGW32 without W5500 (or with the W5500 absent) and no stored WiFi opens the portal and does not crash-loop over three boots; a link without DHCP opens the portal after the wait; link-up and DHCP time measured and the wait value set from it; ledger lines' Parts that need a W5500: 'a link without DHCP opens the portal after the wait; link-up and DHCP time measured and the wait value set from it'; the part 'an OTGW32 without W5500 (or with the W5500 absent) and no stored WiFi opens the portal and does not crash-loop over three boots' needs none and stays. AC1, AC2, AC3, AC7, AC8 and AC9 are untouched. Follow-up for the W5500 bench: TASK-3411 (milestone 2.1.0, needs-hardware).
<!-- SECTION:NOTES:END -->
