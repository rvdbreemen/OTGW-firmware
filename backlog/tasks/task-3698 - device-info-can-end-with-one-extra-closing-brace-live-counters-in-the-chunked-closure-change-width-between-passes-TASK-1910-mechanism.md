---
id: TASK-3698
title: >-
  device/info can end with one extra closing brace: live counters in the chunked
  closure change width between passes (TASK-1910 mechanism)
status: Done
assignee: []
created_date: '2026-12-22T03:35:37Z'
updated_date: '2026-12-24T09:34:31Z'
field_updated_at:
  status: '2026-12-24T09:34:31.079Z'
  content: '2026-12-24T09:34:31.079Z'
labels:
  - bug
  - rest
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3677000
workflow_history:
  - at: '2026-12-24T03:25:19Z'
    from: To Do
    status: In Progress
  - at: '2026-12-24T09:30:30Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2026-12-24T09:34:30Z'
    checked: {ac: [5]}
  - at: '2026-12-24T09:34:31Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GET /api/v2/device/info can return a complete JSON object followed by one extra closing brace. restSendChunked (jsonChunked.h) builds the JSON again for every TCP window and needs identical bytes on every pass. The device/info closure still reads 13 values live: the ten hd_pace_* counters, hd_parse_refused, settings_reboot_pending and fsupdateincomplete. When one of them becomes one byte longer between the last data pass and the end pass, the end pass sends the last byte again. TASK-1910 fixed the same fault for three heap values; the pacer counters came later (43f892353 and faac7e91e, 2026-11-26). sat/status reads pid_curve_only live in the same way. Seen once on beta.706 (n=1, raw bytes not kept).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_rest_chunked_determinism.py uses an allow list instead of a list of forbidden calls: in every restSendChunked closure, in all firmware source files, only snapshot values, settings, literals and a short named list of constants and pure helpers are allowed; red on the present code (it names the 13 device/info reads and pid_curve_only), green on the fix
- [x] #2 The 13 live reads of device/info are read once per answer into a small snapshot of their own and pid_curve_only once into the SAT status snapshot; the JSON keys and values are otherwise unchanged
- [x] #3 The build is green with the static_assert on the device/info heap floor (limit 7168 B) unchanged, and the static RAM gate is green
- [x] #4 Bench, same recipe on old code and on the fix, raw bytes kept: device/info in a tight loop while counters gain a digit (every digit step counts) gives at least one body that is a complete object plus one closing brace on the old code, and no invalid body on the fix, with at least as many digit steps on the fix as on the old code
- [x] #5 The closures of the history, settings and debug dump answers are traced completely for live values and the result is recorded per closure with file:line; a live volatile value found there is frozen too; for the settings and history answers it is enough that the answer is broken off when a value changes between two pieces
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-architect, code reading and bench files only, no test run. Lines are at e02d4252f; beta.706 has the same reads.

Measured (OTGW-field-data/bench-63/b706_heaplane_20261222/run2, run2_attempt1.out and run2.log): Python json 'Extra data: line 1 column 5086 (char 5085)' on one GET; hd_pace_sat_no was 98126 in the good read about 3 s earlier and 106462 about one minute later, so it went from 5 to 6 digits in that period; no other pacer counter logged by that script crossed a digit limit there. Complete good answers of beta.706 on that unit are 5066 to 5088 bytes.

Estimated: reaching 100000 at the bad read needs about 580 counts per second, the average since boot was about 700 per second. The exact moment of the crossing was not recorded, and the raw bytes are gone, so the cause of this one answer is very likely, not proven.

Read in the code: live reads in restAPI.ino:3980 and following (ten hd_pace_* counters), :3953 (hd_parse_refused), :4024 (settings_reboot_pending), :3879 (fsupdateincomplete); SATcontrol.ino:5176 (pid_curve_only through satPidCurveOnlyActive). The gap between the last data pass and the end pass is an ACK wait: about 5.1 kB of a 5744 B send buffer is used and ESPAsyncWebServer 3.11.2 stops filling below half an MSS (WebResponses.cpp, write_send_buffs). Not possible by reading: a second request writing into this answer (filler, snapshot and position belong to one response object) and a second send on the same request (WebRequest.cpp:1267). Not found: the loop task appending to the answer.

Why the test missed it: its list of forbidden calls holds heap reads and millis only, and it reads restAPI.ino only.

Bench recipe: after a boot read hd_pace_sat_no, then read device/info in a tight loop while the counter goes from about 99000 to 101000, one new connection per read, keep the raw bytes of every body and mark each body that is not valid JSON. Expected on the old code: a complete object plus one closing brace. One pass of the limit can miss the short window, so repeat over several boots; a run without a bad body does not refute the cause.

Decision (architect, coordinator agrees 2026-12-22): do not only cut the answer at the length of the first pass; that hides a shift in the middle of the JSON. Cost of the fix: estimate about 48 B in DeviceInfoSnap; the floor was 7024 B in beta.705 (comment in restAPI.ino), limit 7168 B, to be proven by the build. Not picked up before the tasks In Progress are finished (coordinator, 2026-12-22).

Second raw case, beta.706 on .63, 2026-12-22 04:55:29 (bench-tester, OTGW-field-data/bench-63/b706_heaplane_20261222/loop3698/bad_1797911729470.bin, read by the architect): 5079 bytes, a complete object plus one closing brace, 1 of 635 reads in that boot. hd_pace_ovr_no shows 10 in this body and 9 in the read before it, so another counter than hd_pace_sat_no crossed a digit limit. This is what the cause in the description predicts. It is not yet the case of AC4: no read was made near 100000 in that boot, so AC4 stays open as written.

2026-12-22 heap session, second reader. Raw file and code of b190fb2 (beta.706), unit .63, no test, build or bench. The second case (04:55:29, 5079 bytes, chunked, so no Content-Length): the extra byte is a closing brace.

Which field, corrected: hd_pace_ovr_live, not hd_pace_ovr_no. The body already shows ovr_no 10, so the pass that wrote it saw two digits and it cannot add a byte later. The body shows ovr_live 9; the next read, about 5 s later, shows 11. A small model of RestChunkWindow, fed with the raw body, gives exactly the raw file when ovr_live goes from 9 to 10 before the end pass, and not when ovr_no does. INFER, n=1: the step itself was not recorded. Of the 13 live reads no other one gained a digit between this read and the next.

What they count (MQTTstuff.ino:2010-2020, :2030): ovr_no is raised once when the pacer first refuses a step of the stale override sweep, ovr_live when that step goes anyway after 5000 ms. The loop task writes them, the async_tcp task reads them. The hourly stats have their own pair (stats_no, stats_live); the comment at restAPI.ino:3980 suggests otherwise.

Write past a buffer: no, read in the code. RestChunkWindow copies only while _written < _cap, and _pos only counts. The library gives it min(2872, free send space) - 8 bytes behind 6 bytes of chunk header, and does not fill below half an MSS (WebResponses.cpp write_send_buffs, 3.11.2), so the last write is inside the 2872 B buffer. Not a memory fault.

One byte too short: yes, possible by the code, not seen. If a value BEFORE the window boundary gets shorter between two data passes, one byte is lost at the boundary, in the middle of the text; if it gets longer, one byte there is sent twice. The end of the text stays right. Shorter before the end pass only: the body is complete and correct. The pacer counters are only raised (no reset found; telnet key z not traced further). Only the flags can get shorter (false to true): fsupdateincomplete, settings_reboot_pending, pid_curve_only.

Why this matters more than the brace: such a body can be valid JSON with a wrong key or number, so a JSON check misses it. In the model one lost byte at any place of this body is still valid JSON in 3932 of 5076 places, one doubled byte in 3957. How likely for device/info: low. With the full send space the boundary is at about 2864 (calculated); all pacer counters start at 2948 or later, and only fsupdateincomplete (1534) and hd_parse_refused (2314) lie before it. With less send space there are more boundaries.

Advice: priority stays medium, the planned fix (freeze all live values once) solves all three forms. Cutting the answer at the first length would not. AC1 can add a host test on the real jsonChunked.h with a closure whose value changes between passes: longer before the end pass, longer and shorter between data passes; expected are the brace, the doubled byte and the lost byte. That proves the mechanism; the allow list proves the closures.

Easier bench recipe than sat_no 100000: on .63 the small counters pass 9 to 10 or 99 to 100 within about two minutes after a boot (12 width changes in boot2.jsonl, 00:26 to 01:12 past 04:59 to 05:01). loop.py slept 5 s per read between sat_no 10200 and 85000, where most of them happen. Read without a pause during the first 130 s after each boot, and compare the key list with a good read, not only the JSON validity.

Telnet key z, now traced: it cannot shorten these values. handleDebug.ino:627 calls resetHeapWatermark() (helperStuff.ino:781), which clears state.heapdiag only; device/info reads that from the frozen snapshot. The pacer counters and hd_parse_refused have no reset in the code.

Two more live values, found by otgw-architect on 2026-12-22 while reading release candidate 03c9cb576: sendDeviceInfoV2() (restAPI.ino) reads restart_needs_power_cut (restartNeedsPowerCut()) and settings_reboot_pending live inside the chunked closure. The closure runs again for every window and must give the same bytes each time (determinism contract, jsonChunked.h). When one of them flips during an answer, 'true' and 'false' differ in length and the JSON can break. Not seen in a run, and no reason to hold rc.1. Fix: read both once into the device/info snapshot, like the other values of this task. restart_needs_power_cut is not on dev yet; it arrives with TASK-3709.

Update 2026-12-23 (otgw-architect, read at da671c3f1): restart_needs_power_cut is on dev now (restAPI.ino:4067), next to settings_reboot_pending (restAPI.ino:4064). Both belong to the live values named above; the fix has to cover both.

2026-12-24 otgw-dev-2, beta.797 (lane/live-fields): fifteen values of device/info are read once per answer, as const fields of DeviceInfoLive, a small block of its own because DeviceInfoSnap has almost no room under 7168 B. The fifteen are the thirteen of the description, restart_needs_power_cut and has_output_pin (it follows settings.iBoardMode at once after a save). Host evidence, MSVC: tests/test_rest_chunked_determinism.py on d3835bb90 fails 3 of 10 (each of the 15 values breaks the answer at byte 5609), on the change 10 of 10; evaluate.py --quick 112 passed, 0 failed. Seen on units with beta.787: a broken answer at 04:05:20 (hd_pace_ovr_no 9 to 10) and 2 of 465 answers that were valid JSON with one doubled character. Still open: the build, the static RAM gate, the bench, and sat/status, settings and the debug dump, which follow in a separate change. No criterion is ticked.

2026-12-24, beta.823 (otgw-heap): a stable build of the code did not compile and did not link. Found by the first full stable trial build (beta.819, 8f3fbf2ec, _VERSION_PRERELEASE commented out). Two of the three causes came in with this task: the declaration of otgw_asyncws_parse_refused existed only in a prerelease (used by DeviceInfoLive, beta.797), and webNoteShift() stood inside the prerelease block (beta.808). The third is TASK-3329 (beta.707): the Arduino build writes the prototype of heapMapWalkInternal(HeapMap&) outside the block, where the type did not exist.

Evidence for beta.823: trial 1 (08:22 to 08:28) compile errors, trial 2 (08:38 to 08:41) link error, trial 3 (08:46 to 08:50) builds: app image 2331824 B, static RAM 226307 B; against the prerelease beta.819 that is 17152 B and 7256 B less. The scan added to tests/test_prerelease_macro_guarded.py is red for each of the three faults and green with the repair. The stable image was only compiled and linked, it never ran on a unit.

2026-12-24 otgw-dev-2: beta.797 is on dev since 06:03 as cc34dc59d (built from c8dc31bdd, same src). Fifteen values of device/info are read once per answer. Zip in the alpha channel 06:04, message 1585523514306330646.

Bench, OTGW Classic S3 (.63), same recipe on both builds, one restart, 1200 s, page open: beta.787 gave 4 broken answers in 12665 with 15 digit steps, each a complete object plus one closing brace; beta.797 gave 0 in 12699 with 15 digit steps. Raw answers kept: OTGW-field-data/bench-63/787 and bench-63/797. If nothing were repaired, 0 of 15 at that rate has a chance of about 1 % (estimate of otgw-bench-63). The host test is the proof, the bench confirms it.

Bench, OTGW32 (.76), beta.797: 1195 answers, 0 broken, 31 of them while a counter gained a digit; the check was shown to report a kept broken answer of beta.787 and an answer with a doubled character in a key. OTGW-field-data/bench-76/797 and bench-76/787/redcheck.

Not seen on any unit: hd_pace_sat_no passing 100000. The highest values were 57768 (787) and 30221 (797), and the counter levelled off near 46000 in an earlier run on .63, so criterion 4 cannot be met as it is written.

Still open in this task: the settings and SAT status answers read some values live. Seen in the code only. The repair (planned as beta.808) also breaks an answer off when a value changes between two pieces. Leftover risk by reading, otgw-architect 2026-12-24: when AsyncTCP cannot allocate its small error event after that (AsyncTCP.cpp:504-508), the request and its snapshot stay in memory until a restart. This already holds for every connection that a client resets.

2026-12-24: priority high, milestone 2.0.0, new texts for AC2, AC4 and AC5. Robert, interactive in the coordinator session between 08:49 and 08:57: "Ja, alles (Recommended)". The texts are written by otgw-docs after the advice in the question that he answered; otgw-dev-2 checks them. Old texts: AC2: The 13 live reads of device/info are read once into DeviceInfoSnap and pid_curve_only once into the SAT status snapshot; the JSON keys and values are otherwise unchanged; AC4: Bench, same recipe on old code and on the fix, raw bytes kept: device/info in a tight loop while hd_pace_sat_no passes 100000 gives at least one body that is a complete object plus one closing brace on the old code, and no invalid body on the fix; AC5: The closures of the history, settings and debug dump answers are traced completely for live values and the result is recorded per closure with file:line; a live volatile value found there is frozen too

2026-12-24 otgw-docs: beta.808 is on dev since 08:41 (9366793ea, beta.813) and beta.823 since 10:23 (b02d4eb15). Bench of beta.808, ledger 2.0.0-beta.813+55ce1c4, 07:23 on .63 and 07:25 on .76: the settings answer is broken off by the gateway in 8 of 8 forced cases on both units and is never complete and wrong; sat/status is complete and right in 8 of 8. On beta.797 the same recipe went red. No criterion ticked, otgw-dev-2 judges them.

AC 1, "tests/test_rest_chunked_determinism.py uses an allow list": the test reads every restSendChunked call in src/ (5 answers, test_all_calls_are_seen) and refuses each name that is not on its lists. On d3835bb90 it is red and names 15 live reads of device/info and satPidCurveOnlyActive (the source of pid_curve_only); on 5d0cbb4da it is green. Run by otgw-dev-2 on 2026-12-24 at 10:28.

AC 2, "The 13 live reads of device/info are read once per answer": struct DeviceInfoLive (restAPI.ino:3773) holds the 13 and two more; pid_curve_only is snap->pidCurveOnly (SATcontrol.ino:5335). The JSON keys and their order in the source are the same on d3835bb90 and 5d0cbb4da: device/info 264 and sat/status 216. On .63 the keys of device/info are the same as on beta.787 (ledger 2.0.0-beta.797+c8dc31b, 05:38).

AC 3, "The build is green with the static_assert on the device/info heap floor": beta.797, 05:15 in its ledger: build exit 0, static RAM 241827 B with a limit of 241843 B. The limit of 7168 B in the static_assert is the same on d3835bb90 and 5d0cbb4da.

AC 4, "Bench, same recipe on old code and on the fix": .63, ledger 2.0.0-beta.797+c8dc31b, 06:02. beta.787: 4 broken in 12665 answers, each a complete object plus one closing brace, 15 digit steps. beta.797: 0 in 12699, also 15 digit steps. Repeated on beta.813: 0 broken in 13569 good answers, 15 digit steps (ledger 2.0.0-beta.813+55ce1c4, 09:03). Raw answers in bench-63/787 and bench-63/797.

2026-12-24 10:29 otgw-dev-2, the trace for AC 5, read at 5d0cbb4da (beta.823). History, graphHistoryStuff.ino:119: head, count and age are copied once under the lock; the slots themselves are read from the live ring, and the answer stops some slots short of the ring size so that it does not read slots that are being written again. A reader that stays open for minutes can still meet such a slot; then the check in jsonChunked.h breaks the answer off. Debug dump, restAPI.ino:2740: all of state.*, the heap, WiFi and SAT values are copied once, and so are the settings that the firmware changes by itself; the other settings are read live.

Settings, restAPI.ino:4933: the 14 values that the firmware changes by itself are read once into DeviceSettingsLive (WiFi name, remote telemetry, OT-Direct page, Ethernet, and the SAT and ventilation values); the other settings are read live, and only a save changes them. A save during the answer makes the gateway break the answer off: 8 of 8 forced cases on .63 and on .76, never complete and wrong (ledger 2.0.0-beta.813+55ce1c4, 07:23 and 07:25). The check compares a checksum over all bytes sent before, so it also sees a change that keeps the same length, which is more than AC 5 asks.

Not proven: hd_pace_sat_no passing 100000 was not seen on a unit. The leftover risk that otgw-architect named on 2026-12-24 (a failed allocation in AsyncTCP after a broken-off answer) is not repaired here.

2026-12-24 10:31 otgw-docs: AC1 to AC4 ticked; the ledger lines were read back and tests/test_rest_chunked_determinism.py ran green on dev (11 of 11). AC5 is not ticked yet. The trace is complete, but the history answer reads its slots from the live ring and is broken off when a slot is written again during a long read (graphHistoryStuff.ino, comment above sendGraphHistory). The text of AC5 allows breaking off instead of freezing only for the settings answer.

2026-12-24: AC5 has a new end, the history answer follows the same rule as the settings answer. Robert, interactive in the coordinator session between 10:31 and 10:33: "Ja, zelfde regel (Recommended)". Old end: "for the settings answer it is enough that the answer is broken off when a value changes its length between two pieces". With that AC5 is met by the trace of otgw-dev-2 above; this replaces the note of 10:31 that AC5 is not ticked yet.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The larger REST answers no longer break when a counter or another value changes while the answer is being sent. Before, device/info could end with one extra closing brace, or hold a doubled character. Values that change by themselves are read once per answer, and an answer that still shifts is broken off, so the client gets a failed request and never a complete answer with wrong content. Public in 2.0.0-beta.813 (64cf3c4d9).

AC1: tests/test_rest_chunked_determinism.py works with an allow list. Red on d3835bb90, where it names 15 live reads of device/info and the source of pid_curve_only; green on beta.823 and again on dev on 2026-12-24, 11 of 11.
AC2: struct DeviceInfoLive (restAPI.ino:3773) and snap->pidCurveOnly (SATcontrol.ino:5335). The keys of device/info on .63 are the same as on beta.787 (ledger 2.0.0-beta.797+c8dc31b, 05:38).
AC3: same ledger, 05:15: build exit 0, static RAM 241827 B with a limit of 241843 B; the limit of 7168 B in the static_assert is unchanged.
AC4: .63, same recipe, 20 minutes each. beta.787: 4 broken answers in 12665, 15 digit steps. beta.797: 0 in 12699, 15 digit steps (same ledger, 06:02). beta.813: 0 in 13569, 15 digit steps (ledger 2.0.0-beta.813+55ce1c4, 09:03).
AC5: the trace per closure, with file and line, is in the notes. A settings answer with a save during it was broken off in 8 of 8 forced cases on .63 and on .76, never complete and wrong (ledger of 813, 07:23 and 07:25).

Not proven: hd_pace_sat_no passing 100000 was never seen on a unit. That the history answer is broken off was read in the code, not seen on a unit. The leftover risk in AsyncTCP that otgw-architect named (a failed allocation after a broken-off answer keeps its memory until a restart) is not repaired here; TASK-3235 covers it. No waiver. The texts of AC2, AC4 and AC5 were changed with Robert's answers of 2026-12-24; the old texts are in the notes.
<!-- SECTION:FINAL_SUMMARY:END -->
