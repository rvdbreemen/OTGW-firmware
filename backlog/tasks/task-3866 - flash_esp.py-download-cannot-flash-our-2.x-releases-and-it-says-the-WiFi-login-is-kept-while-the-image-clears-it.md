---
id: TASK-3866
title: >-
  flash_esp.py --download cannot flash our 2.x releases, and it says the WiFi
  login is kept while the image clears it
status: Done
assignee:
  - '@claude'
created_date: '2026-12-25T18:21:07Z'
updated_date: '2026-12-25T20:24:01Z'
field_updated_at:
  status: '2026-12-25T20:24:01.624Z'
  assignee: '2026-12-25T20:23:58.559Z'
  content: '2026-12-25T20:24:01.624Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3822000
workflow_history:
  - at: '2026-12-25T18:21:10Z'
    status: To Do
  - at: '2026-12-25T20:23:58Z'
    from: To Do
    status: In Progress
  - at: '2026-12-25T20:24:00Z'
    checked: {ac: [1, 2, 3, 4, 5, 6]}
  - at: '2026-12-25T20:24:01Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two faults in flash_esp.py for the ESP32-S3. Only the script changes; no firmware, no build.

1. --download stops. On the real release 2.0.0-beta.895 the script downloads the merged-full image, the SHA256 is right, and then it stops with "No esp32 firmware found in release", exit 1. A 2.x release has only the merged-full image as a loose file, and main() looks only for "firmware" and "merged". The same check stands in four places: after --download, after --build, and after both choices in the menu.
2. The script promises too much. The comment in flash_device() says that a normal flash keeps the NVS memory with the WiFi login. The merged-full image is written from address 0x0 and holds only FF bytes in the NVS area (0x9000, 0x5000 bytes), so the WiFi login is cleared. It also holds a new file system, so settings.ini is replaced as well. The user sees nothing about this before the write.

Evidence: otgw-bench-unit2, 2026-12-25, laptop only, no unit written: OTGW-field-data/bench-unit2/3116/nounit895.out and routes.out, build ledger 2.0.0-beta.895+ede7828 at 19:17. otgw-docs read the image of that build again: all 0x5000 bytes from 0x9000 are FF. That a unit really loses its WiFi login this way was not tried on a unit.

Robert, interactive in the coordinator session, 2026-12-25, about 19:14: "In 2.0.0 vóór RC3 (Recommended)".

Not part of this task: changing the default so that the settings are kept. That is TASK-3394.
To check by the implementer: the merged image without the file system is also written from 0x0, so it may clear the WiFi login too.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 flash_esp.py --download on a release with only a merged-full image, such as 2.0.0-beta.895, gets to the esptool write command; a test on the real script, with the network and the write replaced, is red on the old script and green on the fix
- [x] #2 The same check is right for --build and for both menu choices; a release or build folder without any usable image still stops with a clear message and exit code 1
- [x] #3 The comments and the texts of the script say what each image does to the WiFi login and to settings.ini; the claim that a normal flash keeps the WiFi login is gone where it is not true
- [x] #4 Before merged-full is written, the script says on the screen that the WiFi login and the settings are lost, also with --yes
- [x] #5 The refusal of an image without a partition table still works: tests/test_flash_esp_table_guard.py and tests/test_flash_esp_refusal_on_stdout.py pass
- [x] #6 Texts about flash_esp.py in docs/MANUAL.md and in both manuals agree with the script
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
One helper that knows an image with firmware in it, used at all five places; a warning before the write that names what is lost; correct the comments and both manuals; host test on the real script, red on the old one.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 19:26, coordinator: implementer otgw-heap, after TASK-3865. Script only, no build number.

2026-12-25 otgw-heap: tests/test_flash_esp_download_3866.py on the real script with network, build and write replaced: 11 of 17 red on the script of 3e6b7e4b6, 17 of 17 green on the fix. Older tests green: table_guard 6, refusal_on_stdout 5, usb_pid_filter 4, partition_mirrors 8, esptool_sha256_2966 13 (2 skipped), release_assets_3116 21 (1 skipped). Output: OTGW-field-data/_evidence/task-3866/red-green.txt (local).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 and AC2: a release or build with only a merged-full image reaches the write with --download, --build and both menu choices; without a firmware image the script still stops with exit code 1 (classes MergedFullOnly and NothingToFlash). AC3: comments corrected, class Texts. AC4: the loss of the WiFi login and the settings is printed before the write, also with --yes (class SaysWhatIsLost). AC5: both named tests pass. AC6: docs/MANUAL.md and both manuals say the same as the script. Not verified: no gateway was flashed; that the merged images clear the WiFi login was read from one beta.574 image of each kind (FF at 0x9000, 0x5000 bytes).
<!-- SECTION:FINAL_SUMMARY:END -->
