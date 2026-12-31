---
id: TASK-2967
title: >-
  Flash and capture tools: failure checklist, open the upload folder, same mode
  header (CLI review C6 C7 C8)
status: In Review
assignee:
  - '@claude-docs'
created_date: '2026-11-20T15:33:00Z'
updated_date: '2026-12-31T16:50:00Z'
labels:
  - tools
  - ux
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1099000
field_updated_at:
  content: '2026-12-31T12:33:12.838Z'
workflow_history:
  - at: '2026-12-31T12:27:33Z'
    checked: {ac: [1, 2, 3]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the TASK-2963 CLI review (docs/reviews/2026-11-20_ux-cli-tools/README.md, C6, C7, C8). C6: a failed write_flash prints only '[ERROR] write_flash failed.' (flash_otgw.bat:235-237; .sh:576-580). C7: the capture prints the upload path deep under logs/mqtt-diagnostics (otgw_capture.py:4163-4171) and the tester has to find it by hand. C8: the .sh mode header leaves out the WiFi erase (flash_otgw.sh:216 vs flash_otgw.bat:87).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After a failed write_flash both flash tools print a 4-step checklist: close other serial programs (OTmonitor, Arduino, a serial monitor), use a USB data cable, add --port when several boards are connected, try --baud 115200; with the platform's port example (COMx or /dev/ttyACM0)
- [x] #2 After a successful interactive capture the tool offers to open the folder with the upload zip selected (explorer /select on Windows, open -R on macOS, xdg-open on Linux); --no-prompt runs are unchanged
- [x] #3 The flash_otgw.sh factory header names the WiFi erase like the .bat
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 07:56 assigned to Claude-docs as light docs/text work.

2026-12-31 13:27 (Claude-docs) Evidence. New test tests/test_tools_failure_checklist_open_folder_2967.py: 16 of 16 pass; an earlier version with 15 tests gave 13 failed and 2 passed on the old code (42ffcf741).

AC1: both flash tools print the four steps after a failed write_flash, with COMx in the .bat and /dev/ttyACM0 in the .sh; the exit code stays that of the failure. Beyond the text of the AC: the same checklist also follows a failed read of the partition table and a failed read_mac, because a busy port already fails there in the default update mode.

AC2: the question 'Open the folder with the upload file? [Y/n]' comes only when both input and output are a console, never with --no-prompt and not after a stop by a signal. The output check was added after tests/test_capture_tool.py showed that a scripted run on Windows got the question too (isatty() is true for NUL).

AC3: the factory header of flash_otgw.sh reads 'factory reset (erase flash + WiFi credentials)'.

Regression: evaluate.py --quick rc 0, 0 failed, health 98.4 %; test_capture_tool 63 run, 2 skipped, rest pass; test_capture_py39_compat 3 pass. Eight .bat tests in test_flash_usb_host_mac_3258 and test_flash_migrate_restore_retry time out at 240 s on the loaded laptop, on the unchanged base as well as here (PowerShell needs 26 to 28 s to start); with a six times longer limit all eight pass here. One failure in test_flash_migrate_restore_retry was seen once in a run that was cut off, without its details, and did not come back in two later runs.

Already failing on the unchanged base 42ffcf741, not part of this task: test_flash_esp_download_3866 (test_build) and test_flash_esptool_sha256_2966 (reason comment at USB_ETH_MAC).

Not verified: a real Explorer, Finder or xdg-open window, a run on macOS or Linux, and a real board whose write fails.

2026-12-31 (Claude-docs) After the automated security review of de2ed32a8: the file manager is started by its full path (explorer.exe in the Windows folder, /usr/bin/open, the path that xdg-open was found at). A bare name lets Windows start an explorer.exe that lies in the current folder. The three platform tests are stricter: 3 failed on de2ed32a8, 16 of 16 pass now; test_capture_tool and evaluate.py --quick pass again.

2026-12-31 16:49 OMP-Coordinator: In Review, not Done until a real Explorer/Finder/xdg-open window, macOS/Linux and a board with a failed write are verified (AC1-3 ticked).
<!-- SECTION:NOTES:END -->
