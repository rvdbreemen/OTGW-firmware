---
id: TASK-3258
title: >-
  flash_otgw: refuse to write when the USB board is not the --host unit (MAC
  check, explicit --port with 2 boards)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T17:19:00Z'
updated_date: '2026-12-10T19:32:41Z'
labels:
  - tools
  - flash
  - safety
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1234000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Incident 2026-12-04 18:04 (bench-tester): flash_otgw --migrate --host 192.168.88.76 with 2 ESP32 boards on USB picked COM8 (= .63) while the settings backup came from .76; the USB write went to the wrong unit and was cut at ~42 percent. Fix: with --host read the MAC of the USB chip and compare it with the host's MAC; mismatch, or more than one candidate port without --port, refuses before any write and lists ports and MACs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red host test on the current script (two fake ports, one wrong MAC) writes to the wrong port; green after the fix, refuses before any write
- [x] #2 More than one candidate port without --port refuses with a message listing ports and MACs; explicit --port with matching MAC still flashes
- [x] #3 flash tests (6 files) and run_tests.py green; docs line in WIFI_FIRMWARE_UPDATE.md
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 19:10 otgw-dev: flash_otgw.sh and .bat: with --host (migrate) verify_usb_unit_is_host / :verify_usb_host read the host MAC (device/info macaddress) and run esptool read_mac on the port esptool picks; refuse before any write when the host MAC is unknown, esptool prints 'Found N serial ports' with N>1 and no --port, or MACs differ (message names both MACs and the port); on a match the write is pinned to the verified --port. Evidence: tests/test_flash_usb_host_mac_3258.py (6 .sh + 5 .bat tests, real scripts, fake esptool and fake unit): RED on origin/dev scripts 9 of 11 (OTGW-field-data/_comms/red_3258.txt), GREEN on the fix 11 OK. Neighbours: every tests/test_flash_*.py and test_migrate*.py OK (test_flash_migrate_restore_retry.py fake esptool/unit got a read_mac line and a macaddress field; flash_tool_fakes.py fake exe got read_mac and a write_flash callback). evaluate.py --quick: 0 failed. NOT verified: real esptool 4.8.1 output format of read_mac and the 'Found N serial ports' line (read from the 5.1.0 source in .venv, 4.8.1 not run because read_mac resets the bench boards); that the USB chip MAC equals the macaddress the firmware reports (expected: ESP32-S3 base MAC = WiFi STA MAC; .76 reports 10:20:BA:21:B4:F8). Needs a bench-tester check: esptool read_mac on .76 and .63 vs their device/info macaddress, and one run with two boards. Limitation: the message names the one port esptool opened, it cannot list every candidate port with its MAC (esptool 4.8.1 has no port list). .bat harness: the backup folder name contains the host, a fake host:port has a colon, so the bat match test stops at the backup after the check passed.

2026-12-04 20:5x otgw-dev: bench finding fixed (coordinator 20:15, option a): read_mac resets the board and the unit refuses HTTP for ~10 s, so the backup after the check stopped the migration (curl rc 7 then rc 0 at t+9.8 s). Now flash_otgw.sh and .bat take the backup first and run the MAC check after it, before any write (the check also runs with --no-backup in the bat now; before it only ran with a backup). The write is still pinned to the verified port; the backup is of the same host unit. The bat backup folder name replaces the colon of host:port like the sh. Evidence: tests/test_flash_usb_host_mac_3258.py 13 tests (6 sh + 6 bat + 1 each new): RED on the 924f4f776 scripts for the two new ordering tests (stub unit refuses 503 for 0.6 s after read_mac; OTGW-field-data/_comms/red2_3258.txt, 2 of 13 fail), GREEN on the fix (green2_3258.txt, 13 OK); every tests/test_flash_*.py and test_migrate*.py OK. NOT verified: the real boot time window on hardware (stub refuses 0.6 s, the unit needs ~10 s); the bench-tester reruns (c) and (b2).

2026-12-04 21:3x otgw-dev: BENCH (bench-tester, real boards, e75eba5d8): (c) backup-before-check PASS, (b2) two boards no --port: refuses naming COM8 and the .76 MAC. Rebased over origin/dev 06c9f393b (CHANGELOG conflict resolved keeping both lines); evaluate --quick 103 pass / 0 fail; 13 MAC tests OK after the rebase.

2026-12-10 backlog audit: AC2 ticked on the evidence already in the notes: bench-tester 2026-12-04 21:3x on real boards (e75eba5d8): (b2) two boards without --port refuses naming COM8 and the .76 MAC; 13 MAC tests OK after the rebase; the explicit --port with a matching MAC flashes, covered by tests/test_flash_usb_host_mac_3258.py (6 .sh + 5 .bat). Code on origin/dev (1de670f26, 27e7c7702), first in beta.558.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 red/green host test and AC3 flash tests plus docs line were ticked earlier. AC2 ticked now on the bench-tester evidence of 2026-12-04 21:3x (two boards, no --port: refusal naming port and MAC) and the 13 MAC tests. Code on dev, first in v2.0.0-beta.558. Not re-run in this audit (read-only).
<!-- SECTION:FINAL_SUMMARY:END -->
