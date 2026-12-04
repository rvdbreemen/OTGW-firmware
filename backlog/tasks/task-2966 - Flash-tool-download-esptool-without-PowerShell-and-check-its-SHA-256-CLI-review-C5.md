---
id: TASK-2966
title: >-
  Flash tool: download esptool without PowerShell and check its SHA-256 (CLI
  review C5)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-20T15:31:00Z'
updated_date: '2026-12-04T16:22:00Z'
labels:
  - tools
  - security
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1098000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the TASK-2963 CLI review (docs/reviews/2026-11-20_ux-cli-tools/README.md, C5). flash_otgw.bat downloads esptool with powershell -ExecutionPolicy Bypass Invoke-WebRequest and Expand-Archive (flash_otgw.bat:110-140), the pattern TASK-1711 removed from the capture launcher after a tester's Defender quarantined it as a Trojan (capture-mqtt-debug.bat:72-75). Neither flash tool checks the SHA-256 of the esptool archive (flash_otgw.bat:110-140, flash_otgw.sh:265-270), while both capture launchers pin one. The .bat also calls PowerShell at :450 (layout check), :468 (timestamp) and :523 (settings compare, Bypass).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The esptool download in flash_otgw.bat uses curl.exe, certutil and tar.exe from System32 like capture-mqtt-debug.bat, with no PowerShell
- [x] #2 Both flash tools pin the SHA-256 of the esptool v4.8.1 assets they download and refuse a mismatching archive with a message that names the mismatch, deleting the file
- [x] #3 The three other PowerShell calls in flash_otgw.bat are replaced or keep a written reason in a comment
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN 13:3x (otgw-dev, coordinator order 13:22; tooling only, no src/ change, no bump, no build). READ: TASK-3220 (Done, beta.535): extract step sets PSModulePath= and wraps Expand-Archive; its tests (BatEsptoolExtract in tests/test_flash_otgw_bat_layout.py) cut the real region 'Extracting esptool' to 'esptool installed' and keep markers; going PowerShell-free (tar.exe) removes the PSModulePath cause, the tests stay valid (pwsh7 PSModulePath good zip, bad-name zip says 'Could not extract esptool zip'). TASK-2968 (Done): menu, ERASE, --yes, bare run: untouched. PINS: GitHub gives NO digest for the v4.8.1 assets (API digest null, release body has no checksum, no .sha256 asset), so there is no upstream hash to quote: the pins are the SHA-256 of the five assets downloaded over HTTPS from the release on 2026-12-04 13:22 (trust on first use), sizes equal the GitHub API sizes (64617805, 45859246, 54432159, 29821681, 33608517 B); the pin catches later tampering or a swapped asset, not a bad original. Hashes in _comms/esptool_v4.8.1_sha256.txt. DESIGN: flash_otgw.bat: curl.exe -fsSL --retry 2, certutil -hashfile SHA256, tar.exe -xf, all from %SystemRoot%\System32 (capture-mqtt-debug.bat pattern, TASK-1711), missing tool -> message with manual steps; ESPTOOL_SHA256 constant next to ESPTOOL_VERSION; mismatch prints expected and actual, deletes the zip, exit 1. flash_otgw.sh: pin table per asset (win excluded), sha256sum or shasum -a 256, same refusal. The other PowerShell calls (layout bytes, timestamp, settings compare, input-redirect, bootcount): kept, each with a written reason comment (JSON/byte parsing and a locale-free timestamp have no stock cmd equivalent; wmic is gone on Windows 11 24H2). TESTS: tests/test_flash_esptool_sha256_2966.py: real verify region of the bat (harness under cmd) and real verify function of the sh (bash): pinned-hash file passes, one flipped byte fails with a message naming expected/actual and the zip deleted; the real win64 zip (scratch, sha pinned) passes; red on the old files (no verify region, 0 tests/markers missing). Also flash tool runs without a board: dry (bare run without input exits 2, --help) as transcript. evaluate --quick before commit; no flashing, no unit touched.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
EVIDENCE 13:5x (otgw-dev). HASH SOURCE: none upstream. gh api repos/espressif/esptool/releases/tags/v4.8.1: asset digest null, release body has no checksum, no .sha256 asset. The pins are TRUST ON FIRST USE: sha256 of the five assets downloaded over HTTPS 2026-12-04 13:22 (sizes equal the API sizes); URLs, tag, sizes and hashes in OTGW-field-data/_comms/esptool_v4.8.1_sha256.txt. A pin catches a later swap or tampering of the asset, not a bad original; this is NOT 'verified against upstream'. RED on the old files: _comms/red_2966.txt (tests/test_flash_esptool_sha256_2966.py, Ran 13, failures 9 errors 4). GREEN: green_2966.txt, 13 tests OK incl. the opt-in runs against the REAL assets (OTGW_ESPTOOL_ASSET_DIR): win64 and the four sh pins equal the real files; CI uses a small fixture zip. Related files green: bat_layout 5 (incl. the 3220 pwsh7 PSModulePath test), bat_questions_2968 17, menu_erase_2968 17, sh_update 11, bat_exit_code 4, migrate_settings_compare 9, usb_pid_filter 4, zip_modes 5, migrate_restore_retry 12, zip_capture_imports 3 (_comms/green_2966_*.txt). 3220 TEST CHANGE: the bad-zip case used a name Windows cannot create (Expand-Archive non-terminating error, exit 0); tar.exe reports errors by exit code, so the case is now a truncated zip, still expecting 'Could not extract esptool zip'. REAL RUN, no device: flash_otgw.bat --update --yes in a temp copy without tools\esptool (stdin closed): downloads win64 zip with curl.exe, '[OK] SHA-256 matches the pinned value', tar.exe extracts, '[OK] esptool installed' (esptool.exe 6760840 B), then stops at '[ERROR] Update mode found neither a firmware nor a filesystem image' (no images, no flashing; _comms/dry_2966_ok.txt). Tampered pin (all zeros) in a second copy: '[ERROR] SHA-256 mismatch ... expected 000...0 got 2483d409...', zip deleted, tools\esptool empty, rc 1 (dry_2966_bad.txt). evaluate --quick 0 failed. NOT verified: flash_otgw.sh against a real download (it only runs on Linux/macOS; the verify function and the pin table are tested in bash, the real assets match the pins); Windows without curl.exe/certutil/tar.exe (older than 1803) only reads the new 'missing tool' message; no flash of any unit.

Docs/tools follow-up 2026-12-04 (coordinator 15:14): (1) CHANGELOG [Unreleased] line and docs/guides/WIFI_FIRMWARE_UPDATE.md note for curl.exe/certutil/tar.exe (Windows 10 1803+, older Windows stops with a message). (2) compare_settings in flash_otgw.bat: -ExecutionPolicy Bypass removed; reason: the policy only governs script files, this is an inline -Command, the other PowerShell calls never had it; test_flash_migrate_settings_compare (9) and test_flash_migrate_restore_retry (12) PASS on the real bat. (3) Final Summary above already names the evidence per AC; still NOT verified: flash_otgw.sh end to end, Windows older than 10 1803, any flash of a unit.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
esptool download in flash_otgw.bat is PowerShell-free (curl.exe, certutil, tar.exe from System32) and both flash tools check a pinned SHA-256, refuse a mismatch naming expected and got, and delete the archive. The pin is trust on first use: Espressif/GitHub publish no checksum for v4.8.1, so the values are the hashes of the assets downloaded 2026-12-04 13:22; they catch a later swap or tampering, not a bad original (not verified against upstream). AC1: test_the_esptool_step_uses_curl_certutil_and_tar_from_system32_and_no_powershell green; real run downloaded, hash-checked, extracted and installed esptool without PowerShell. AC2: bat region test (right zip passes, one flipped byte refused, zip deleted) and bash test of the real verify function; tampered-pin real run shows the mismatch message and an empty tools dir; real assets match the pins (opt-in). AC3: the five remaining PowerShell calls (input check, partition bytes, timestamp, settings compare, bootcount) keep a TASK-2966 reason comment, pinned by a test. Red on old files: 9 failures 4 errors; green 13 OK. TASK-3220/2968 tests stay green; one 3220 case changed (truncated zip instead of an illegal name, because tar reports errors by exit code). NOT verified: flash_otgw.sh end to end on Linux/macOS, Windows older than 10 1803, any flash of a unit.
<!-- SECTION:FINAL_SUMMARY:END -->
