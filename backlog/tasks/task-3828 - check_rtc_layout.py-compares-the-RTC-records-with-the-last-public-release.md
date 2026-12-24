---
id: TASK-3828
title: check_rtc_layout.py compares the RTC records with the last public release
status: To Do
assignee: []
created_date: '2026-12-24T18:36:27Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3784000
workflow_history:
  - at: '2026-12-24T18:36:28Z'
    status: To Do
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
- [ ] #1 The repo holds a file with the version of the last public release and the name, address and size of each of its RTC records, written by an option of check_rtc_layout.py from the ELF of that build
- [ ] #2 The check goes red when a record of that release moved, changed size or was removed without leaving its place empty, and when a new record starts before the end of the last old one
- [ ] #3 A test with three wrong layouts (moved, grown, inserted) is red for each of them, and an unchanged layout with a new record at the end is green
- [ ] #4 On the ELF files of beta.835 and beta.855 the check reports the two records that moved
- [ ] #5 A move on purpose needs a line with the reason in that file, and the release checklist says that the reason goes into the release notes
<!-- AC:END -->
