---
id: TASK-3691
title: >-
  BLE only when it is used: start NimBLE for a chosen sensor or an explicit
  search
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T02:09:49Z'
updated_date: '2026-12-25T14:37:48Z'
field_updated_at:
  content: '2026-12-25T14:37:48.110Z'
labels:
  - firmware
  - heap
  - ble
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3677000
workflow_history:
  - at: '2026-12-23T18:35:39Z'
    checked: {ac: [5]}
  - at: '2026-12-25T14:37:48Z'
    checked: {ac: [6]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
BLE scanning is on by default on boards with PSRAM and costs about 46 kB of internal heap (bench A/B on beta.453, field on/off of one unit on beta.580; not yet measured on 706). In the 16-17 December telemetry snapshots 6 of 12 units run BLE and none of the 6 has a chosen sensor. Changing the default alone does nothing on existing installs, because SATbleenable=true is stored there. Part of the heap lane Robert ordered on 2026-12-22 (interactive, 01:48): "Voer ALLE voorstellen uit." Conflicts with ADR-257 (Must Not: change BLE behaviour or defaults on boards with PSRAM): needs an amending ADR accepted by Robert before push.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 NimBLE starts only when SATbleenable is true and the board has PSRAM and one of these holds: a pinned sensor MAC, a BLE MAC on an area, a roster sensor the user gave a name or key, or a search the user started. Host test on the real source, red on the old code
- [ ] #2 A unit with a pinned sensor behaves as before after the update, without a user action
- [ ] #3 The user starts a search with the existing Rescan action; the memory comes back after a restart, and this is documented
- [ ] #4 A failed NimBLE start is logged, not marked as started and not tried again before a restart, because NimBLE leaves the controller half started; a start refused for lack of heap is tried again every 60 s
- [x] #5 The amending ADR is accepted by Robert before the push
- [x] #6 Bench Classic S3 with PSRAM without a chosen sensor, 3 boots per arm: free internal heap at least 40000 B higher, and a largest block of at least 20480 B on every boot
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: ADR-365 accepted. Robert, interactive, 19:29, in the coordinator session, passed on by the coordinator: "Ja, accepteren (Recommended)", in 2.0.0, with a clear line in the release notes. Still to do for that: the line in the release notes of the build that carries this change (new BLE sensors appear only after Rescan, the search stops at a restart, the BLE sensor count in Home Assistant is 0 without a chosen sensor). Tests, build and bench follow after TASK-3741, TASK-3742 and TASK-3743.

2026-12-24, TASK-3691 put on 838 as beta.840: the code and tests of 4881e5cc4 and 8f6775f0f and the texts of the manuals. The start limit stays 60000 B, as accepted in ADR-365. The host test now takes the limit from the source and runs one byte below it (low_memory) and exactly on it (running). No test and no build has run on this base yet: both wait until RC2 is out. ADR-395 (Proposed) will ask for 72000 B; the bench rows for it are in OTGW-field-data/_comms/bench-request-838-rc3.md, part C.

Measured on .63 on 2026-12-24 with 2.0.0-beta.840+0a6d7da (ledger of that build), no web page open, medians of 3 starts each about 10 minutes after the start: BLE on 46544 B free, largest block 31732 B; BLE off 92604 B free, largest block 47092 B. BLE costs 46060 B, under the limit of 49400 B that was fixed before the run, so the start limit becomes 72000 B (ADR-395, accepted by Robert, 12:49).

Late start by Rescan, one time: 93952 B free and largest block 51188 B before, 47412 B and 31732 B just after, 46516 B and 31732 B after 2 minutes; lowest 35728 B, three sensors found, no restart. Calculated from this: a start at 72000 B leaves about 13800 B at the lowest moment, a start at 60000 B would leave about 1800 B.

Open: the longest time between two answers after Rescan was 7.1 s. The first answer came in the same second and already said running, so the start itself is not the gap; the cause is not known. The start is repeated on the RC3 build with time, ping and telnet per request. A start with smaller free blocks is not tested.

849 (c40e03ae5): own test 7 of 7 green, red on the limit of 60000 (15:24); evaluate.py --quick 113 passed, 0 warnings, 0 failed. For the release notes: a start close to 72000 B is calculated and not tested on a unit.

Page part, beta.845 (otgw-webui): the Bluetooth card on the Sensors page reads scan_state (ADR-365 point 5). It says Scanning only while the search runs; too little memory, a failed start and Bluetooth switched off each have their own line, in English, nl, de, el and it. Firmware without scan_state shows the card as before. Test: tests/webui/ble-scan-state-3691.test.mjs; the results are in the commit message.

2026-12-25 otgw-docs, evidence opened and read back. #6: PASS by otgw-bench-63 on an Original OTGW with S3 module and PSRAM (build ledger 2.0.0-beta.883+240132f, line of 2026-12-25 15:21; raw output in OTGW-field-data/bench-63/3691ac6/). No sensor chosen, Bluetooth on, 3 starts per arm, read 6 minutes after each start, no page open:
- 2.0.0-beta.883: 92548, 92496 and 92572 B free, largest block 47092 B each time, scanner idle.
- 2.0.0-beta.835, the last build before the change: 46640, 46644 and 46540 B free, largest block 31732 B, scanner running with 3 sensors seen.
Smallest difference 45852 B (40000 asked); the lowest single reading of the new build is still 43132 B above the highest of the old one. Largest block 47092 B (20480 asked).
Limit: only the app was changed, the web files stayed those of beta.883. The unit is back on beta.883 with equal settings and an empty crash log.
<!-- SECTION:NOTES:END -->
