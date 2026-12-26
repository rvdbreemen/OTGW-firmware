---
id: TASK-3828
title: check_rtc_layout.py compares the RTC records with the last public release
status: In Progress
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-24T18:36:27Z'
updated_date: '2026-12-26T00:22:26Z'
field_updated_at:
  status: '2026-12-26T00:22:26.885Z'
  assignee: '2026-12-26T00:22:26.885Z'
  content: '2026-12-26T00:22:26.885Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3784000
workflow_history:
  - at: '2026-12-24T18:36:28Z'
    status: To Do
  - at: '2026-12-26T00:22:26Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2, 3, 4, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, chose this task for 2.0.0. No firmware change.

In 2.0.0-beta.855 the new record g_rtcBootGuard (8 B) landed between the others. g_rtcBoardHint and g_fsOtaRtc moved up by 8 B compared with beta.835, and nothing went red. Every record starts with its own magic word, so new firmware rejects a record that moved and its content is lost once. For g_fsOtaRtc that matters: it holds settings.ini during a filesystem update. When that update is cut off and another version is installed before the settings are put back, the gateway can start with default settings.

scripts/check_rtc_layout.py now checks only that the records start at 0x50000220 and stay out of the first 32 B. It has to compare the name, address and size of each record with the last public release, from a small file in the repo that the script itself writes from the ELF of a public build. Names need the compiler additions removed (_ZL14, $lto_priv$0). A field that gets another meaning at the same size cannot be seen this way; the magic word has to change then.

Source: OTGW-field-data/_comms/rtc-records-fixed-places_2026-12-24.md, part 2 (otgw-dev, read from the ELF files of beta.835 and beta.855). Part 1 of that proposal, one struct with fixed places, is not part of this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The repo holds a file with the version of the last public release and the name, address and size of each of its RTC records, written by an option of check_rtc_layout.py from the ELF of that build
- [x] #2 The check goes red when a record of that release moved, changed size or was removed without leaving its place empty, and when a new record starts before the end of the last old one
- [x] #3 A test with three wrong layouts (moved, grown, inserted) is red for each of them, and an unchanged layout with a new record at the end is green
- [x] #4 On the ELF files of beta.835 and beta.855 the check reports the two records that moved
- [x] #5 A move on purpose needs a line with the reason in that file, and the release checklist says that the reason goes into the release notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs, evidence opened and read. On dev in 83f091212 and 3a25bc72e. #1: scripts/rtc_layout_release.json names 2.0.0-beta.883+240132f and the name, address and size of its seven records; check_rtc_layout.py --write makes it from an ELF. #2 and #3: tests/test_rtc_layout_check.py is red for a moved, a grown and an inserted record and for a removed record whose place was filled; green for an unchanged layout and for a new record at the end. #4: test_real_elf_files_write_compare_accept on the real ELF files of beta.835 and beta.855, green. #5: a move on purpose needs a reason in that file (tested), and the skills beta-release-2x and release-2x say that the notes name what is lost. 17 tests, 1 skipped: the one with the old ELF of beta.243, which is not on this laptop. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3828/test.log.
<!-- SECTION:NOTES:END -->
