---
id: TASK-3848
title: The seven records in the restart memory stand in one struct with fixed places
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-25T06:42:44Z'
updated_date: '2027-01-01T08:53:00Z'
labels:
  - memory
milestone: 2.0.0
dependencies: []
references:
  - TASK-3828
priority: high
ordinal: 3804000
field_updated_at:
  status: '2026-12-26T00:22:43.728Z'
  content: '2026-12-30T23:59:59.737Z'
workflow_history:
  - at: '2026-12-25T06:42:46Z'
    status: To Do
  - at: '2026-12-26T00:22:43Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Seven records live in the RTC slow memory from 0x50000220. Each is a separate RTC_NOINIT variable in its own source file, so the linker decides the order and the source does not. In beta.855 a new record landed in the middle, and two others moved up by 8 bytes.

Every record starts with its own magic word, so new firmware rejects a record that moved. Its content is then lost once, at the first start after the update. For six records that costs little. For the seventh, g_fsOtaRtc, it matters: it holds settings.ini during a filesystem update. When that update is cut off and another version is installed before the settings are put back, the gateway can start with default settings.

One struct holds all seven records, in the order of the last public release. In beta.855 g_fsOtaRtc is the last one, in beta.883 it is the second and g_rtcBootGuard is the last. A new record goes behind the last one. RAM and flash should stay equal, and that is to be measured. The host tests that cut the seven declarations out of the source need the new form.

This is part 1 of OTGW-field-data/_comms/rtc-records-fixed-places_2026-12-24.md. Part 2, the check against the last public release, is TASK-3828.

Robert, interactive, 2026-12-25, about 07:34: "Ja, in 2.0.0 vóór RC3 (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The seven records stand in one struct. A static_assert on the place of each record and on the size of g_fsOtaRtc stops the compile when one moves or grows. Shown red once for a moved and once for a grown record
- [x] #2 The order is that of beta.855 when this lands before beta.883 is public, otherwise that of beta.883 (rtc-records-order-855-or-883_2026-12-25.md)
- [x] #3 The ELF of the build shows every record at the address of the chosen version
- [x] #4 The checks on the RTC memory and all host tests that use one of the seven records are green
- [ ] #5 Image size and static RAM are measured against the build before it, and both stay under their limits
- [ ] #6 Test bench: after an update from the version of criterion 2 a restart reason and the restart counts are still there, and a filesystem update puts the settings back
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Criterion 3: the ELF then holds one symbol, g_rtcRecords, not seven. The address of each record is the address of that symbol plus its place in the struct. scripts/check_rtc_layout.py makes that sum; the compiler proves the places.

2026-12-25 11:30, otgw-dev-2: the change is commit 309cb6d59 on lane/rtc-records-3848, made as beta.900; not on dev, not built. The order of the records is that of beta.883. tests/test_rtc_records_3848.py: 13 tests green; the header does not compile with two records swapped or with a record that grows. 173 test files, all green in the last run of each. Evidence: OTGW-field-data/_evidence/task-3848/.

2026-12-25 11:35, otgw-dev-2: the commit is now 4a61964f6 (still beta.900), not 309cb6d59. It differs from it in scripts/check_rtc_layout.py, one line of RtcRecords.h and tests/test_rtc_records_3848.py. The test runs of the note above are from before this change.

2026-12-26 otgw-docs, evidence opened and read. On dev in 19a827ccb. #1: RtcRecords.h holds the seven records in one struct with a static_assert on each place, on each size and on the whole; tests/test_rtc_records_3848.py (13 tests) shows that the header does not compile with two records swapped or with a grown record. #2: beta.883 is on dev, so the order is that of beta.883. #4: 173 test files, all green in the last run of each (OTGW-field-data/_evidence/task-3848/round2/ and the logs beside it). Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/).

#3: the build of beta.923 ends with "RTC layout check OK: ... 7 records against the last public release". The reference file in the commit of that build names 2.0.0-beta.883+240132f. Evidence: OTGW-field-data/_builds/artifacts-923-6454054b5/build.log.

#5 stays open: the size was measured for the whole stack only (OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 23:06), not against the build just before. #6 stays open: update of an OTGW32 from beta.895 (same places as beta.883) to beta.923, the reboot log names the cause after the app update and after the filesystem update, 178 settings equal except otdmsginterval, which changes on purpose. The criterion names beta.883 and the restart counts; the counts were not reported separately. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:01.

2026-12-31 00:42 AC handover (Claude-dev-2 -> coordinator): AC6 -> OMP-bench-tester; AC5 stays with Claude-dev-2 (two build slots later).

2026-12-31 00:56, Claude-dev-2, details of the handover of #6. Old version: 2.0.0-beta.883+240132f, in OTGW-field-data/_builds/artifacts-883-240132f1c/, firmware sha256 4470605dc35d8a400ce399181b7357b09296c44059b4bc7a04fb6cd3919dfb77, file system sha256 1d325166778503362226e9b487d65d27a2e26655d22cdf93e9a529f124272967; the flash zip has the digest of the published release. The partition table is the same as in 2.0.2, so 2.0.2+0e8b78d can be the new version and no build is needed. Measure after the app update, after the file system update and after one normal restart: bootcount, lastreset, resetraw, eth_dead_restarts, eth_chip_resets, the new lines of reboot_log.txt and the difference in settings. The boot count is in /reboot_count.txt: an app update leaves that file alone, a file system update erases it and puts it back together with settings.ini. So it counts for #6 only after the file system update; for the restart memory after the app update look at the restart reason and the Ethernet counters. A counter that is 0 before and after proves nothing. Save the settings first: beta.883 does not know the newer ones, SATcurvereset202 included, so the slope goes to 2.0 again on the way back. #5 stays with Claude-dev-2: two builds, after 2.0.3, in a slot of the coordinator.

2027-01-01 08:50 WAIVER AC6 A per Robert DM 1588478950055616704: '4. A, we gaan door.' Start counter and restart reason measured; Ethernet/WiFi restart counters not (can start at 0 once).
<!-- SECTION:NOTES:END -->
