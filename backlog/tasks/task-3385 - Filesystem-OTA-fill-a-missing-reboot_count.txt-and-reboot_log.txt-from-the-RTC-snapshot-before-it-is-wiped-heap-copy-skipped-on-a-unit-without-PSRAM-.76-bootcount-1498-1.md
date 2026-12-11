---
id: TASK-3385
title: >-
  Filesystem OTA: fill a missing reboot_count.txt and reboot_log.txt from the
  RTC snapshot before it is wiped (heap copy skipped on a unit without PSRAM,
  .76 bootcount 1498 -> 1)
status: To Do
assignee: []
created_date: '2026-12-10T20:26:12Z'
updated_date: '2026-12-11T22:23:07Z'
labels:
  - firmware
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1319000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench finding of 10 Dec 21:0x on beta.593 (test unit .76, no PSRAM): after a filesystem OTA the boot counter went 1498 -> 1 and the reboot log kept one line; .63 kept both. Cause: candidate, not proven (otgw-architect read-only analysis, origin/dev 6dbdc589f). On a successful filesystem OTA the counter and the log come back from HEAP copies; a heap copy is skipped when the largest free INTERNAL block is below file size + 8192 B (KEEP_HEAP_RESERVE). The RTC snapshot that also holds both files is then wiped as soon as settings.ini was written, without filling a missing counter or log. ADR-233 intends that the counter and the log survive a filesystem OTA.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The cause on .76 is shown from a telnet capture of one filesystem upload (the '[OTA] /reboot_count.txt not kept: low heap (largest block N)' line with N, or the line that names another cause); if another cause, the task is re-scoped before any code
- [ ] #2 _restoreRuntimeFiles() fills reboot_count.txt and reboot_log.txt from an armed, valid RTC snapshot when the file is missing or empty after the heap restore, with the same 'missing or empty' rule as fsOtaRtcRestoreAtBoot() (one shared helper, no second copy of the rule), then wipes the snapshot as today
- [ ] #3 Host test that runs the real _restoreRuntimeFiles() and fsOtaRtc* code with a stub LittleFS and platformMaxFreeBlock() forced below 8208 B: the old code ends with no counter and no log (red), the fix restores both byte-identical (green); a heap copy that WAS made is not overwritten; a counter written after the restore is not replaced; and the case where writeSettings() succeeds first, so fsOtaRtcDropSettings() has already moved counter and log down and zeroed len[0]: the fill reads slots 1 and 2 at their shifted offsets
- [ ] #4 Bench by otgw-bench-tester on .76: app and filesystem via ota_flash.py: the boot count continues (+1 per reboot) and the log keeps its earlier lines including the '[OTA] handover to safeboot' line; .63 unchanged. The heap state at upload start is not deterministic: if the old build does not reproduce the loss on the bench, the host test of AC3 is the red/green proof and the bench shows no regression
- [ ] #5 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
No ADR needed: ADR-233 lines 111-133 already give 'missing or empty' and the wipe after a successful restore; the fix applies that rule one step earlier. Not chosen: lowering KEEP_HEAP_RESERVE (it protects the upload itself) or moving counter and log first in KEEP_LIST (the 8 KB reserve still applies). Priority medium: diagnostics only (counter, reset history), no control or settings loss; settings.ini comes from RAM and is not affected.

Source: otgw-architect read-only analysis (FACT = read in code, INFER = reading, not shown on a unit), all cites in src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h (MUS) unless named. FACT: two mechanisms. Heap: _keepFiles() MUS:1007 copies KEEP_LIST (MUS:982-995, counter :993 and log :994 are the last two entries) at upload start :719; _restoreRuntimeFiles() MUS:888 writes settings from RAM :890, then the heap copies :893. RTC: fsOtaRtcFill() :332 (called :720, before LittleFS.end() :721), armed at the first chunk :786 (fsOtaRtcArm :378), consistent after Update.end :811 or after a format :877, restored ONLY at boot by fsOtaRtcRestoreAtBoot() :411 (OTGW-firmware.ino:358).

FACT: a heap copy is skipped when LittleFS is not mounted at start (:1009, no log line), a file exceeds its cap, the total cap is hit, or platformMaxFreeBlock() < len + KEEP_HEAP_RESERVE 8192 (:1035, telnet line 'not kept: low heap (largest block N)'). platformMaxFreeBlock() = ESP.getMaxAllocHeap() (Platform/platform_esp32.h:339) = largest free INTERNAL block, also on PSRAM boards; so the counter needs 8208 B, the log up to 12972 B. FACT: the RTC snapshot is wiped after a successful settings write whether or not the heap copies of counter and log were made: 'if (saved) fsOtaRtcWipe();' MUS:896 (ADR-233:133). That is the gap. The snapshot validation (magic FSOT :328/:412, placement >= 0x50000220 per ADR-239 :306, CRC32 :414) is a binding build gate, so placement is not a plausible cause.

INFER, not shown on a unit: .63 vs .76 differ only through heap (no board switch in this code); .63 itself showed hd_min_max_block 7668 B in the TASK-3107 bench; .76 (OTGW32, OT-Direct, no PSRAM) keeps every buffer in internal RAM. FACT: the counter was intact before the flash (bootcount 1498 at 21:01, 1 after the fs step), so the counter loss happened in this flash; for the log there is no pre-flash copy. FACT: the missing '[OTA] handover to safeboot' line is explained by the log loss (requestDeferredReboot MUS:572, helperStuff.ino:822; g_rtcRebootReason helperStuff.ino:336-349, takeRebootReason :360-370 at the next main boot), no separate wipe needed. The safeboot updater source does not touch LittleFS or RTC (flashed binary on .76 not compared).

2026-12-11 otgw-docs. Field data from otgw-poc-dev's daily report of 2026-12-11, not re-measured by the coordinator or by otgw-docs (local: OTGW-field-data/remote-telemetry/daily_2026-12-11/INDEX.md; unit folder rexa, report.md). The filesystem OTA of rexa at 10 Dec 20:38:02 CET printed ten lines '[OTA] <file> not kept: low heap (largest block 8180)', for the SAT state files and for the reboot count and log; the next boot (20:38:22) reported boot count 1. The report cites the code at d4c9b7a: OTGW-ModUpdateServer-esp32.h, KEEP_HEAP_RESERVE 8192 at line 1005 and a check on platformMaxFreeBlock() (the full condition was not read by otgw-docs). The coordinator's brief says the same symptom was seen on a second unit; in the 2026-12-11 daily folder the text 'not kept' occurs only in rexa/report.md, so no second unit is recorded here. No AC ticked.
<!-- SECTION:NOTES:END -->
