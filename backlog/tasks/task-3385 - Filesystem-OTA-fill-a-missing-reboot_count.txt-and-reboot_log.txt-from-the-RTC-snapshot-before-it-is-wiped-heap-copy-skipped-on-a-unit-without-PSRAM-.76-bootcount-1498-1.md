---
id: TASK-3385
title: >-
  Filesystem OTA: fill a missing reboot_count.txt and reboot_log.txt from the
  RTC snapshot before it is wiped (heap copy skipped on a unit without PSRAM,
  .76 bootcount 1498 -> 1)
status: Done
assignee:
  - '@claude-dev-2'
created_date: '2026-12-10T20:26:12Z'
updated_date: '2026-12-30T22:38:21Z'
field_updated_at:
  status: '2026-12-30T22:38:21.137Z'
  content: '2026-12-30T22:38:21.137Z'
labels:
  - firmware
milestone: m-4
dependencies: []
priority: high
ordinal: 1319000
workflow_history:
  - at: '2026-12-30T17:48:13Z'
    from: To Do
    status: In Progress
    checked: {ac: [2, 3, 5, 6]}
  - at: '2026-12-30T22:38:21Z'
    from: In Progress
    status: Done
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench finding of 10 Dec 21:0x on beta.593 (test unit .76, no PSRAM): after a filesystem OTA the boot counter went 1498 -> 1 and the reboot log kept one line; .63 kept both. Cause: candidate, not proven (otgw-architect read-only analysis, origin/dev 6dbdc589f). On a successful filesystem OTA the counter and the log come back from HEAP copies; a heap copy is skipped when the largest free INTERNAL block is below file size + 8192 B (KEEP_HEAP_RESERVE). The RTC snapshot that also holds both files is then wiped as soon as settings.ini was written, without filling a missing counter or log. ADR-233 intends that the counter and the log survive a filesystem OTA.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 AC1 waived by Robert (interactive 2026-12-30 16:24, his words: 'Vraag Task 3385 ac1: A'): the cause is recorded twice (field 10 December and the .63 capture of 21 December, largest block 8180); no .76 capture is required (on .76 the largest block was 63476 B, no low-heap line, counter 660->662, old log lines intact). The proof is AC3 (host test red on old code, green on fix) and AC4 (bench without loss).
- [x] #2 _restoreRuntimeFiles() fills reboot_count.txt and reboot_log.txt from an armed, valid RTC snapshot when the file is missing or empty after the heap restore, with the same 'missing or empty' rule as fsOtaRtcRestoreAtBoot() (one shared helper, no second copy of the rule), then wipes the snapshot as today
- [x] #3 Host test that runs the real _restoreRuntimeFiles() and fsOtaRtc* code with a stub LittleFS and platformMaxFreeBlock() forced below 8208 B: the old code ends with no counter and no log (red), the fix restores both byte-identical (green); a heap copy that WAS made is not overwritten; a counter written after the restore is not replaced; and the case where writeSettings() succeeds first, so fsOtaRtcDropSettings() has already moved counter and log down and zeroed len[0]: the fill reads slots 1 and 2 at their shifted offsets
- [x] #4 Bench by otgw-bench-tester on .76: app and filesystem via ota_flash.py: the boot count continues (+1 per reboot) and the log keeps its earlier lines including the '[OTA] handover to safeboot' line; .63 unchanged. The heap state at upload start is not deterministic: if the old build does not reproduce the loss on the bench, the host test of AC3 is the red/green proof and the bench shows no regression
- [x] #5 python evaluate.py --quick shows no new FAIL
- [x] #6 A failed settings save keeps the snapshot for the next boot, shown by the host test (taken over from TASK-3699 AC3)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
No ADR needed: ADR-233 lines 111-133 already give 'missing or empty' and the wipe after a successful restore; the fix applies that rule one step earlier. Not chosen: lowering KEEP_HEAP_RESERVE (it protects the upload itself) or moving counter and log first in KEEP_LIST (the 8 KB reserve still applies). Priority medium: diagnostics only (counter, reset history), no control or settings loss; settings.ini comes from RAM and is not affected.

Source: otgw-architect read-only analysis (FACT = read in code, INFER = reading, not shown on a unit), all cites in src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h (MUS) unless named. FACT: two mechanisms. Heap: _keepFiles() MUS:1007 copies KEEP_LIST (MUS:982-995, counter :993 and log :994 are the last two entries) at upload start :719; _restoreRuntimeFiles() MUS:888 writes settings from RAM :890, then the heap copies :893. RTC: fsOtaRtcFill() :332 (called :720, before LittleFS.end() :721), armed at the first chunk :786 (fsOtaRtcArm :378), consistent after Update.end :811 or after a format :877, restored ONLY at boot by fsOtaRtcRestoreAtBoot() :411 (OTGW-firmware.ino:358).

FACT: a heap copy is skipped when LittleFS is not mounted at start (:1009, no log line), a file exceeds its cap, the total cap is hit, or platformMaxFreeBlock() < len + KEEP_HEAP_RESERVE 8192 (:1035, telnet line 'not kept: low heap (largest block N)'). platformMaxFreeBlock() = ESP.getMaxAllocHeap() (Platform/platform_esp32.h:339) = largest free INTERNAL block, also on PSRAM boards; so the counter needs 8208 B, the log up to 12972 B. FACT: the RTC snapshot is wiped after a successful settings write whether or not the heap copies of counter and log were made: 'if (saved) fsOtaRtcWipe();' MUS:896 (ADR-233:133). That is the gap. The snapshot validation (magic FSOT :328/:412, placement >= 0x50000220 per ADR-239 :306, CRC32 :414) is a binding build gate, so placement is not a plausible cause.

INFER, not shown on a unit: .63 vs .76 differ only through heap (no board switch in this code); .63 itself showed hd_min_max_block 7668 B in the TASK-3107 bench; .76 (OTGW32, OT-Direct, no PSRAM) keeps every buffer in internal RAM. FACT: the counter was intact before the flash (bootcount 1498 at 21:01, 1 after the fs step), so the counter loss happened in this flash; for the log there is no pre-flash copy. FACT: the missing '[OTA] handover to safeboot' line is explained by the log loss (requestDeferredReboot MUS:572, helperStuff.ino:822; g_rtcRebootReason helperStuff.ino:336-349, takeRebootReason :360-370 at the next main boot), no separate wipe needed. The safeboot updater source does not touch LittleFS or RTC (flashed binary on .76 not compared).

2026-12-11 otgw-docs. Field data from otgw-poc-dev's daily report of 2026-12-11, not re-measured by the coordinator or by otgw-docs (local: OTGW-field-data/remote-telemetry/daily_2026-12-11/INDEX.md; unit folder rexa, report.md). The filesystem OTA of rexa at 10 Dec 20:38:02 CET printed ten lines '[OTA] <file> not kept: low heap (largest block 8180)', for the SAT state files and for the reboot count and log; the next boot (20:38:22) reported boot count 1. The report cites the code at d4c9b7a: OTGW-ModUpdateServer-esp32.h, KEEP_HEAP_RESERVE 8192 at line 1005 and a check on platformMaxFreeBlock() (the full condition was not read by otgw-docs). The coordinator's brief says the same symptom was seen on a second unit; in the 2026-12-11 daily folder the text 'not kept' occurs only in rexa/report.md, so no second unit is recorded here. No AC ticked.

2026-12-21 otgw-docs, second sighting, now on the bench (coordinator raised the priority to high: 10 Dec in the field and 21 Dec on the bench, the same largest block 8180, and the same rule also guards settings.ini). Bench-tester finding on the Classic S3 bench unit with PSRAM, app and filesystem OTA from 2.0.0-beta.697 to 2.0.0-beta.698+ac97020: the boot counter read 1 after the update instead of 25. Evidence: OTGW-field-data/bench-63/beta698/telnet_boot.log (bench-tester capture 13:50:45 to 14:15; run line with the FINDING in OTGW-field-data/_builds/2.0.0-beta.698+ac97020.md). Lines read by otgw-docs in that file follow.

Capture, in time order. Line 403: '[OTA] Flash start: ...littlefs.bin'. Lines 406-411: '[OTA] <file> not kept: low heap (largest block 8180)' for sat_preset, sat_energy, sat_energy_estimate, sat_pwm_state, reboot_count.txt and reboot_log.txt, then line 412 '[OTA] kept 0 bytes of runtime files on the heap'. Lines 413-414: the RTC snapshot WAS filled: 'reboot_log.txt (1909 B) does not fit the RTC snapshot (1459 B free): kept its newest 1428 B of whole lines' and 'RTC snapshot: 7393 B of settings, reboot counter and reboot log'. Line 879 '[OTA] End: success (655360 bytes)'. Lines 883-889: '[OTA] Restoring settings to filesystem', then '[Settings] State: Settings saved successfully to /settings.ini'. Line 917 after the reboot: 'Reboots: 1'. No '[OTA] Restored ... from the RTC snapshot' line in the capture.

Code, read on origin/dev in src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h: KEEP_LIST :982 with /reboot_count.txt at :992 (cap 16 B); KEEP_HEAP_RESERVE = 8192 at :1004; _keepFiles() :1006 skips a file when platformMaxFreeBlock() < len + KEEP_HEAP_RESERVE (:1034, log line :1036); the RTC paths kFsOtaRtcPath :303. _restoreRuntimeFiles() :888 writes settings.ini from RAM (writeSettings :890), restores only the heap copies (_restoreKeptFiles :893), and on a saved settings write wipes the whole snapshot (:896 'if (saved) fsOtaRtcWipe();'). The counter and the log in the snapshot are therefore never used on a successful upload: fsOtaRtcRestoreAtBoot() :411 fills a missing or empty counter and log (:446-459) only when the snapshot is still armed at the next boot, which it no longer is.

Answers to the coordinator's two open questions, from the capture and the code above (read, not run): (1) The RTC snapshot did hold the counter (line 414), and :896 wiped it after the settings write succeeded, before anything copied the counter back; this is the gap AC2 closes. (2) settings.ini survived through the RAM copy, writeSettings() at :890 (capture lines 883-889), not through the heap copy and not through the RTC snapshot. The settings survived this time; AC1 asks for the line on the unit without PSRAM, so this capture from the PSRAM unit does not tick it. Observation by otgw-dev-2, labelled as such: the 8192 B reserve is the same for a 16 B file as for a 4780 B one. Not verified: the fix; nothing was built or run for this note.

Milestone 2.0.0 to 2.0.1. Robert, interactive, read back 00:08 on 2026-12-24 by the coordinator: "Ja, alle negen (Recommended)", for TASK-3126, 3142 and 3385 to 2.0.1 and TASK-3448, 3462, 3500, 3616, 3645 and 3646 to 2.1.0. Status and criteria unchanged.

Robert, interactive in the otgw-docs session, answer read 01:00 on 2026-12-24: "Ja, 3385 houden (Recommended)". TASK-3699 described the same fault and the same repair and is archived; its one extra requirement is the new AC here.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.

2026-12-30 16:21 assigned to Claude-dev-2 (after TASK-3950 and TASK-3799). Analysis of the .76 capture on 2.0.2-beta.7: largest block 63476 B, no low-heap line, counter 660->662, 18 old log lines equal; the cause line was recorded twice (field 10 Dec, .63 21 Dec, block 8180); the gap in _restoreRuntimeFiles() (OTGW-ModUpdateServer-esp32.h:913) still exists; the risk is mainly on units without PSRAM since TASK-3508. The coordinator asks Robert whether AC1 is adjusted/waived (advice A) or stays (B); AC3 is the real proof. No AC text change until Robert answers.

2026-12-30 16:24 Robert chose A on AC1: no .76 capture required, use the already recorded cause (field 10 Dec, .63 21 Dec, largest block 8180); proof via AC3 host test and AC4 bench. Remaining risk: on units without PSRAM, with too little heap before the fix, the counter/log can still be lost.

2026-12-30 16:26 correction to the AC1 waiver ground (Claude-dev-2): the cause line (largest block 8180) was recorded twice, but on units WITH PSRAM (.63 certain, field unit probably; both before TASK-3508); on a unit without PSRAM the line was never recorded. On .76 on 10 Dec only the effect was seen (counter 1498->1); the capture of 30 Dec had largest block 63476 B and lost nothing. Advice stays A (the gap in the code is shown; AC3 host test covers that path; low heap on .76 is probable, not proven). The coordinator puts this to Robert as Q2; AC1 text/waiver waits for his answer.

2026-12-30 16:28 Robert answered interactively 'Q2: A' on the corrected ground: AC1 stays A (adjusted/waived) with the corrected ground (cause line recorded only on PSRAM units: .63 certain, field unit probably, before TASK-3508; never on non-PSRAM; .76 showed only the effect); proof via AC3 host test + AC4 bench; remaining risk in the waiver.

2026-12-30 Claude-dev-2, fix (2.0.2-beta.12). _restoreRuntimeFiles() now fills a missing or empty reboot_count.txt and reboot_log.txt from the RTC snapshot after the heap restore, and only then wipes it. The slot loop of the boot restore moved into one helper, fsOtaRtcRestoreSlots(withSettings), which both paths call, so the rule 'missing or empty' exists once. The validity check is fsOtaRtcValid() (armed, placed, length, CRC) and runs before writeSettings(), because writeSettings() drops the settings slot and writes a new CRC, which would hide damage.

AC3 and AC6, host test test/host/test_fs_ota_rtc_snapshot.py. It now runs the real _restoreRuntimeFiles() and KEEP_LIST code; before, the driver put the counter and the log back by hand, so this fault could not show. RED on origin/dev: exactly T15, T17 and T19 fail (T15: counter missing, log missing, next boot count 1, the picture of the field). GREEN on the fix: 20 runtime and 8 static cases. T15 low heap 8180 B, both files byte for byte back; T16 a heap copy is not replaced; T17 a failed settings write keeps the snapshot, slot 0 unshifted; T18 a later counter is not replaced; T19 empty files; T20 a damaged snapshot fills nothing. 13 mutants each fail exactly the expected cases. RESULT: PASS at 18:45:14.

AC5 and related tests on the same tree: evaluate.py --quick 116 passed, 1 warning, 0 failed; run_tests 11 files that read this header, 11 passed, 0 failed, 1 test skipped by itself. The documented run --old-rev 08f42d625 did not compile since T13 was added; a guard repairs that.

NOT verified: AC4, no build and no bench yet. The loss itself was never reproduced on a unit without PSRAM (AC1, waived by Robert, 'Q2: A'); the red/green proof is the host test. Limit that stays: a log larger than the room in the snapshot comes back shortened to its newest whole lines (ADR-246).

2026-12-30 23:37 Claude-dev-2, AC4. Bench on 2.0.2+6f34810, app and filesystem with scripts/ota_flash.py on both units. .76 (no PSRAM): boot count 675 to 677 (two restarts: app and filesystem), then 678 after one more restart. .63: 371 to 373, then 374. The restart log kept its 15 earlier lines on both units and the line '[OTA] handover to safeboot' is in it. The memory copy ran (2176 B on .76, 2072 B on .63) and no 'not kept: low heap' line came, so the bench shows no regression; it did not run the repaired low-heap path. As this criterion allows, the red/green proof of that path is the host test of AC3.
The release build 2.0.2+0e8b78d has the same update code (OTGW-ModUpdateServer-esp32.h is identical). Its app and filesystem went on both units too: boot count .63 374 to 376, .76 682 to 684. The lines of the restart log were not compared again on that build. After it a soak of 75 minutes: 299 of 299 samples good per unit, no restart.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A filesystem update no longer loses the restart counter and the restart log when the unit is short of memory. _restoreRuntimeFiles() fills a missing or empty reboot_count.txt and reboot_log.txt from the RTC snapshot before that snapshot is wiped. Released in v2.0.2 (tag on 0e8b78d0b).

AC1, waived:
Waiver AC1 (Robert, interactive 16:28): "Q2: A" for "option A on the corrected ground: no capture of a unit without PSRAM is required, the proof is the host test of AC3 and the bench of AC4"
Date of the answer: 2026-12-30, recorded in the notes by the coordinator. Risk that stays: the loss was never reproduced on a real unit without PSRAM. Follow-up task: none.
AC2: one helper, fsOtaRtcRestoreSlots(), used by the boot path and by the update path.
AC3 and AC6: test/host/test_fs_ota_rtc_snapshot.py runs the real code. Old code: T15, T17 and T19 fail. With the fix: 20 runtime and 8 static cases pass; 13 deliberate mistakes are each found.
AC4: bench on 2.0.2+6f34810, .76 and .63: counter continues, 15 of 15 earlier log lines kept, handover line present. On the release build 0e8b78d the counter continued again.
AC5: evaluate.py --quick 116 passed, 0 failed.

Not verified: the low-heap path on a unit. A log larger than the room in the snapshot comes back shortened to its newest whole lines (ADR-246).
Evidence: OTGW-field-data/_builds/2.0.2+6f34810.md and 2.0.2+0e8b78d.md, bench-202-final-2.0.2/.
<!-- SECTION:FINAL_SUMMARY:END -->
