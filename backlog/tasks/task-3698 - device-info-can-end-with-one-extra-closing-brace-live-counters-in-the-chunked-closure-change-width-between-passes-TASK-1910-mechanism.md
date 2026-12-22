---
id: TASK-3698
title: >-
  device/info can end with one extra closing brace: live counters in the chunked
  closure change width between passes (TASK-1910 mechanism)
status: To Do
assignee: []
created_date: '2026-12-22T03:35:37Z'
updated_date: '2026-12-22T09:16:08Z'
labels:
  - bug
  - rest
dependencies: []
priority: medium
ordinal: 3677000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GET /api/v2/device/info can return a complete JSON object followed by one extra closing brace. restSendChunked (jsonChunked.h) builds the JSON again for every TCP window and needs identical bytes on every pass. The device/info closure still reads 13 values live: the ten hd_pace_* counters, hd_parse_refused, settings_reboot_pending and fsupdateincomplete. When one of them becomes one byte longer between the last data pass and the end pass, the end pass sends the last byte again. TASK-1910 fixed the same fault for three heap values; the pacer counters came later (43f892353 and faac7e91e, 2026-11-26). sat/status reads pid_curve_only live in the same way. Seen once on beta.706 (n=1, raw bytes not kept).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 tests/test_rest_chunked_determinism.py uses an allow list instead of a list of forbidden calls: in every restSendChunked closure, in all firmware source files, only snapshot values, settings, literals and a short named list of constants and pure helpers are allowed; red on the present code (it names the 13 device/info reads and pid_curve_only), green on the fix
- [ ] #2 The 13 live reads of device/info are read once into DeviceInfoSnap and pid_curve_only once into the SAT status snapshot; the JSON keys and values are otherwise unchanged
- [ ] #3 The build is green with the static_assert on the device/info heap floor (limit 7168 B) unchanged, and the static RAM gate is green
- [ ] #4 Bench, same recipe on old code and on the fix, raw bytes kept: device/info in a tight loop while hd_pace_sat_no passes 100000 gives at least one body that is a complete object plus one closing brace on the old code, and no invalid body on the fix
- [ ] #5 The closures of the history, settings and debug dump answers are traced completely for live values and the result is recorded per closure with file:line; a live volatile value found there is frozen too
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
<!-- SECTION:NOTES:END -->
