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
updated_date: '2026-12-11T00:01:56Z'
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
- [ ] #9 Host test of the boot-loop guard: two early-path boots in a row without a stable run make the next boot portal-first; a stable run is 120 s of uptime on the early path (not the end of setup(), because the TASK-1730 crash was the w5500_tsk task watchdog after initEthernet()); a power-on or a wrong magic value resets the guard; scripts/check_rtc_layout.py passes on the built ELF (ADR-239)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
ADR-335 stays Proposed until AC 1-8 have passed; Robert accepts it, nobody else. Reader findings to re-check while implementing (not verified by the architect): WiFiManager getWiFiIsSaved() reads the STA config of the started driver (.pio/libdeps WiFiManager.cpp:3248-3249, :3747-3769); before detection the auto pin map is Classic, so LED1 drives GPIO16 = W5500 reset on an OTGW32; a wired-only unit with the cable pulled falls back to the AP fallback after its WiFi attempts (networkStuff.ino:631-639, 1005-1012). Implementation notes from the architect's DM draft: decide on Ethernet.linkStatus(), not only on startEthernet(1000) DHCP success (Ethernet.ino:154); a Classic without WiFi keeps going to the portal.

Correction (architect, 2026-12-09): the guard AC is now #9 (replaced the old #3 after the TASK-1730 timing check); ADR-335 stays Proposed until every AC (#1-#9) has passed.

Robert 2026-12-10, interactive 23:04: '3339 gating, 3338/3341/3342 niet'. This task is a blocker for 2.0.0 stable (TASK-1740 plan table 2.4); milestone 2.0.0 was already set.

lane boot-3339 started 2026-12-11, worktree wt-boot-3339
<!-- SECTION:NOTES:END -->
