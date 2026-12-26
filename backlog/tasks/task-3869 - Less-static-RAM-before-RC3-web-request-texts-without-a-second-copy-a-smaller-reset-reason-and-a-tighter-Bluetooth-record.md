---
id: TASK-3869
title: >-
  Less static RAM before RC3: web request texts without a second copy, a smaller
  reset reason and a tighter Bluetooth record
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-25T19:53:48Z'
updated_date: '2026-12-26T10:27:51Z'
field_updated_at:
  status: '2026-12-26T10:27:51.460Z'
  assignee: '2026-12-26T10:26:14.359Z'
  content: '2026-12-26T10:27:51.460Z'
labels:
  - heap
  - web
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3825000
workflow_history:
  - at: '2026-12-25T19:53:51Z'
    status: To Do
  - at: '2026-12-26T10:26:14Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T10:27:51Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 7, 8]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Static RAM is at its limit: 224,292 B in the measuring build of beta.915, 44 B above the baseline and with nothing left under the limit. Three small savings, together about 809 B by estimate. Nothing is built or measured yet.

Robert, interactive in the coordinator session, 2026-12-25, about 20:50: "Bug + A1/A3/A6 (Aanbevolen)". Before RC3. The names A1, A3 and A6 are those of the report OTGW-field-data/_comms/voorstellen_ruimte_2026-12-25.md.

A1, about 672 B: argCompat(), headerCompat(), hostHeaderCompat() and uriCompat() (webServerCompat.h) return the text that the request already holds, not a copy in a static buffer; isSameOriginRequest() (restAPI.ino:401-410) needs no buffers of its own.
Take care: today these copies cut a text at 159 or 79 characters. That limit goes away, so every caller must limit its own copy. The returned pointer is valid only while the request exists. The same-origin check is a security check: its answer may not change.

A3, about 105 B: lastReset from 129 to 24 bytes (OTGW-firmware.h:1243). The longest text of platformResetReason() is "Interrupt watchdog", 18 characters.

A6, about 32 B: another order of the fields of BLERuntime (SATble.ino:89), 56 to 52 bytes, 8 records.

May touch TASK-3766 (web buffers) and TASK-3761. TASK-3868 repairs the bug that the shared buffer of argCompat() causes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A1: the test of TASK-3868 for action=sr is green with the new accessors
- [x] #2 A1: a test with arguments, headers and a path longer than the old limits shows that no caller writes outside its buffer, and that a too long value is refused or cut as the notes describe
- [x] #3 A1: every caller of the four accessors is checked; the list is in the notes, and none keeps the pointer after the request, also not for a delayed answer or an answer in pieces
- [x] #4 A1: the same-origin check gives the same answer as before, for equal, different, missing and very long Origin, Referer and Host headers; shown by a test
- [x] #5 A3: a test on the real source shows that every text of platformResetReason() fits in the new buffer, and goes red when a longer text is added
- [ ] #6 A6: sizeof(BLERuntime) is 52 bytes, read from the ELF, and the tests of the Bluetooth sensors pass
- [x] #7 The static RAM of the ELF before and after is in the notes, per point, measured on the same base commit; check_static_ram.py passes and the baseline is set to the new figure
- [x] #8 The build passes and evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
A1: the four accessors return the text of the request itself instead of a static copy. A3: the reset reason buffer gets the length of the longest text. A6: see the note.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs: the coordinator gives this task to otgw-heap, after TASK-3866.

Waiver AC6 (Robert, interactive 08:13): "3869 #6 laten vervallen" for "A6: sizeof(BLERuntime) is 52 bytes, read from the ELF, and the tests of the Bluetooth sensors pass"

Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator. The number and the text of #6 stay, so that the other criteria keep their numbers.

Landed as beta.940. Host test: the 2 accessor tests red on the old code, 5 of 5 green, reset reason names 4 of 4, chunked answers 11 of 11, reboot listener 6 of 6, 69 older test files green. Callers, by reading: value(), host() and url() of the request return a reference that is valid as long as the request; no caller keeps the pointer across a send or an abort; the path is copied into URI[50] and a longer one gets 414; the same-origin check copies into 128 and 64 bytes on the stack. A6: TASK-3858 and TASK-3864 added two fields to BLERuntime, so by calculation the record is 60 bytes in either order; the new order has no use any more and is not in this commit. Criterion 6 waits for Robert. Evidence OTGW-field-data/_evidence/task-3869/.

Static RAM per point, from the symbols of the ELF of beta.934 and beta.944. A1: 672 B (same-origin check 192, header text 160, argument text 160, host 80, path 80). A3: 105 B in the reset reason. A6: 0 B, not done. Total in the sections 768 B, rounding between symbols included. The two builds also hold the other RC3 tasks of this lane, so this is not a build of this commit alone. scripts/static_ram_baseline.json is set to 221020 B.

Size, measured on the full build of beta.944 against beta.934, the eight RC3 tasks together: image 2365728 B, the same; static RAM 221020 B, 768 B lower.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The request texts have no second static copy any more and the reset reason has a smaller buffer: static RAM 221788 to 221020 B, image the same size. #1 to #4: test_web_accessors_3869.py, 2 accessor tests red on the old code, 5 of 5 green, and test_otd_override_action_3868.py 5 of 5. #5: test of the reset reason names 4 of 4. #6 is waived, see the notes. #7: numbers in the notes, check_static_ram.py passes. #8: build rc 0, evaluate.py --quick 0 FAIL. Risk that stays: none known. Follow-up: none. Commit 7974fcd5d.
<!-- SECTION:FINAL_SUMMARY:END -->
