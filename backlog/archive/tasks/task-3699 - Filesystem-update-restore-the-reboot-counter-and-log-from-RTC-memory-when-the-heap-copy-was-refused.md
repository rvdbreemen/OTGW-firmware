---
id: TASK-3699
title: >-
  Filesystem update: restore the reboot counter and log from RTC memory when the
  heap copy was refused
status: To Do
assignee: []
created_date: '2026-12-22T04:25:51Z'
updated_date: '2026-12-24T00:01:49Z'
field_updated_at:
  content: '2026-12-24T00:01:49.848Z'
labels:
  - bug
  - ota
dependencies: []
priority: medium
ordinal: 3678000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by reading in the refute review of 7b16dae28 (TASK-3508), not reproduced on a unit. (1) At the start of a filesystem update fsOtaRtcFill() copies settings.ini, reboot_count.txt and reboot_log.txt (whole, or its newest whole lines) to RTC memory. _restoreRuntimeFiles() (OTGW-ModUpdateServer-esp32.h:896) wipes that snapshot as soon as settings.ini is saved, also when _keepFiles() refused the heap copy of the counter and the log. A good copy is then thrown away and both files are gone. (2) TASK-3508 takes the copies from PSRAM first, so a board without PSRAM (.76) still has this loss when its largest free block is below the file length plus 8192 B. The bench saw reboot_count.txt go from 40 to 1 on .63 with beta.721; that fits this path, but the cause is not proven. Scope: only these two files; the other files of KEEP_LIST are not in the snapshot.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real code shows the loss: heap copies refused, settings saved, snapshot filled; reboot_count.txt and reboot_log.txt are missing after the restore on the old code (red) and are back from the RTC snapshot on the fix (green)
- [ ] #2 The snapshot only fills a missing or empty file: a counter or log that came back from the heap copy is not overwritten, shown by the host test
- [ ] #3 The snapshot is still wiped after a successful restore (it holds the cleartext settings), and a failed settings save still keeps it for the next boot, shown by the host test
- [ ] #4 Bench on a board without PSRAM with the largest free block below 8192 B just before the upload: after a filesystem update the counter goes on from its old value and the log keeps its earlier lines
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the otgw-docs session, answer read 01:00 on 2026-12-24: "Ja, 3385 houden (Recommended)". Archived as a duplicate of TASK-3385; the requirement that a failed settings save keeps the snapshot moved to that task. Nothing here was built or tested.
<!-- SECTION:NOTES:END -->
