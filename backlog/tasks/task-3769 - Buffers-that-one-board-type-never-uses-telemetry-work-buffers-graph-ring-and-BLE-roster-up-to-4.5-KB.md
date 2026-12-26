---
id: TASK-3769
title: >-
  Buffers that one board type never uses: telemetry work buffers, graph ring and
  BLE roster, up to 4.5 KB
status: Done
assignee: []
created_date: '2026-12-23T15:27:46Z'
updated_date: '2026-12-26T19:24:21Z'
field_updated_at:
  status: '2026-12-26T19:24:21.371Z'
  content: '2026-12-26T19:24:21.371Z'
labels:
  - heap
  - telemetry
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3728000
workflow_history:
  - at: '2026-12-23T15:30:00Z'
    status: To Do
  - at: '2026-12-26T15:28:01Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T19:10:16Z'
    checked: {ac: [1, 3, 4, 5]}
  - at: '2026-12-26T19:24:19Z'
    checked: {ac: [2]}
  - at: '2026-12-26T19:24:21Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Telemetry work buffers are static on the OTGW32, which never uses them, and can go to PSRAM on the Classic (1647 B). The static graph ring is dead on boards with PSRAM (2268 B). The BLE roster takes settings space on the OTGW32 (600 B). Graph ring: ADR-193 and ADR-053. Roster: a decision about roster entries in a settings file on a board without PSRAM. Source: memory audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local), findings diagnostics-1, diagnostics-3, diagnostics-11. Figures come from the symbols and from reading the code; nothing was built or measured. Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every use of a buffer that can be absent handles that; a test covers telemetry reset and the answer No without telemetry ever started
- [x] #2 A settings file with roster entries survives a load and save on a board without PSRAM, or Robert has decided otherwise
- [x] #3 ADR text that a part needs is accepted by Robert before that part is pushed
- [x] #4 Bench on both boards: largest free block before and after, and the graph history still works
- [x] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

What it does (part 1 of 2 of this task, for RC3). The small graph ring comes from the internal heap, once, only when there is no PSRAM ring (ADR-420). The login token and the GET counters of remote telemetry are in RemoteTelemetryBufs, the block that is allocated when telemetry or a local recording starts (ADR-263). The BLE roster part does not go into RC3; it stays in the settings and is not touched, so loading and saving a settings file do not change (criterion 2 is untouched by this commit).

Every reader and writer of the moved buffers. Graph ring: graphHistoryInit() makes it, once, in setup(), before the loop and the web server run. graphHistoryTick() (loop task) writes it and sendGraphHistory() (web server) reads it. Both ask graphHistReady() first, the tick through graphHistIntervalsDue(). Token: remoteTelemetryWriteHead(), WriteJson(), TakeAuth(), LocSyncSend(), Upload(), Probe() and the task itself, all in the telemetry task, which starts after the allocation; remoteTelemetryStop() on the loop task, which now looks first. GET counters: remoteTelemetryEvRest() (every web request, only while capture is active, which is after the allocation) and remoteTelemetryFlushGets() (the minute event of the telemetry task, only while capture is active). The block is set once, before both tasks start, and is never freed.

Left where they are: remoteTelemetryRing (200 B), which the health answer, the status and the download of a local recording read also when telemetry never started, and remoteTelemetryStage (128 B) and remoteTelemetryCfg (68 B), which the setup and the stop use before there is a block. The 1647 B of the audit was measured on beta.767; in the image of beta.994 these two buffers are what is left to move.

Evidence. tests/test_graph_ring_absent_3769.py: PSRAM ring there, its allocation refused, a board without PSRAM, no ring at all; two hours of ticks and the requests. tests/test_telemetry_never_started_3769.py: the answer No, an Off after a boot without memory for the block, a reset of the ID, the answers of the page before any start, a board without PSRAM, no room for the block, and telemetry on as control. In both files a variant without the check stops in the first case that needs it. Red on the old code: on the source of beta.994 five of the six graph tests are red. Three because the old code never asks for the internal block (it always has the static array, so "no ring" could not happen there), one because the static array is in the source, one because the old source has no check to take out. The proof for the checks is the variant without them on the new code: a boot without a ring then stops at the first tick, and an Off without the block stops in remoteTelemetryStop(). Green on the new code: the two new files, 6 and 9 tests, and 75 existing test files that read one of the changed sources, 728 tests, none skipped; all of this on beta.994 plus this change. Files that only read platform_esp32.h were left out, except test_platform_module_kind, because the change there is one new function. The 29 test files whose generated source differs on the whole row of beta.995 to beta.999 run on this commit after it is made; that result is in the ledger of the build. evaluate.py --quick: 115 passed, 1 warning (an old one, about w5500.h), 0 failed, on this row.

Not proven. No gateway has run this yet: free memory and the largest free block before and after on both boards, and the graph history there (criterion 4), follow on the bench with beta.999.

Robert, typed in the coordinator session, 2026-12-26 15:18: "Pak 3868,3869,3741 en 3742 plus 3767, 3754 en 3769. 1. Ja, de echte fouten moeten er opgelost worden, dus pak ze. En het geheugen ook. Zorg dan dat ze in RC3 meekomen." So this task goes into RC3 (milestone 2.0.1 becomes 2.0.0). Coordinator, 16:28: the Bluetooth roster part is not in RC3; that replaces the coordinator's order of 15:22 to do criterion 2 as written.

2026-12-26 otgw-docs: the part about the list of Bluetooth sensors, which did not go into RC3, is now TASK-3898 (milestone 2.0.0, words of Robert there).

2026-12-26 otgw-docs: correction, the task for the list of Bluetooth sensors is TASK-3899, not TASK-3898.

2026-12-26 otgw-docs, bench results on both boards, read in the build ledgers of 2.0.0-beta.999+0cbe961 and +e3f3b88. Before is beta.994, after is beta.999+0cbe961, which also holds TASK-3754 and TASK-3767, so the figures are of the three together. Original OTGW with an ESP32-S3 module (PSRAM): 57116 B free without an upload, was 49408 and 49304 B; largest free block 31732 B, unchanged; graph history status 200. OTGW32 (no PSRAM), one round after against the mean of three rounds before: 5213 to 5439 B more free; largest free block 63476 B, was 57332 to 61428 B; graph history status 200. On the RC3 build e3f3b88 the OTGW32 gave 120 slots of 30 s after 66 minutes, and the page drew the SAT line at opening and after a reload without page errors. Limits: the temperatures were empty, because that unit has no boiler or thermostat; 40 of the 120 slots have no SAT target, all in the time of the replay trials; the answer No for telemetry was not tried on a gateway, only in the host test.

2026-12-26 otgw-docs, ticks on the request of otgw-dev, with the evidence read or run by me. #1: tests/test_telemetry_never_started_3769.py 9 of 9 and tests/test_graph_ring_absent_3769.py 6 of 6 green on dev, each with a variant without the check that is caught; host tests only. #3: ADR-420 is Accepted in 00c47ba1a, before the code in 0cbe9610c, on the approval in advance of Robert, typed 12:52: "Je hebt mijn akkoord voor besluiten en ADRs." Robert has not read the text. #4: the bench figures of both boards in the note above. #5: evaluate.py --quick on dev gives no FAIL; the build ledger of 0cbe961 has 34 test files, 766 tests, green, 2 skipped with a reason. #2 stays open: the list of Bluetooth sensors is TASK-3899, now for 2.0.1, so this task stays In Progress until Robert has decided about #2.

Robert, interactive in the coordinator session, 2026-12-26, before 20:21, passed on by the coordinator: "Ja, laten vervallen (Recommended)", to the question whether #2 may be dropped here because TASK-3899 (2.0.1) takes over the work. #2 is ticked on its second half, "or Robert has decided otherwise"; the first half was not built and not tested here.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Buffers that only one type of board uses no longer take static RAM: the work buffers of remote telemetry and the small ring of the graph. Static RAM 3052 B lower (ELF of beta.994 against beta.999). Code in 0cbe9610c, part of RC3 (2.0.0-beta.999).

#1: tests/test_telemetry_never_started_3769.py 9 of 9 and tests/test_graph_ring_absent_3769.py 6 of 6 green, run by otgw-docs on 2026-12-26; a variant without the check is caught in both; five of six graph tests are red on the source of beta.994.
#2: the list of Bluetooth sensors was not moved. Robert decided on 2026-12-26: "Ja, laten vervallen (Recommended)"; the work is TASK-3899 (2.0.1).
#3: ADR-420 Accepted in 00c47ba1a, before the code, on Robert's approval in advance; Robert has not read the text.
#4: both boards, before and after, together with TASK-3754 and TASK-3767. Original OTGW with an ESP32-S3 module: 7708 to 7812 B more free, largest block unchanged at 31732 B. OTGW32: 5213 to 5439 B more free, largest block 63476 B (was 57332 to 61428 B). Graph history status 200 on both; 120 slots after 66 minutes on the OTGW32.
#5: evaluate.py --quick 0 FAIL; 34 test files, 766 tests green, 2 skipped with a reason.

Not tested: the answer No for telemetry on a gateway (host test only); a graph with temperatures on a real boiler and thermostat; the effect of this task alone on the free memory.
<!-- SECTION:FINAL_SUMMARY:END -->
