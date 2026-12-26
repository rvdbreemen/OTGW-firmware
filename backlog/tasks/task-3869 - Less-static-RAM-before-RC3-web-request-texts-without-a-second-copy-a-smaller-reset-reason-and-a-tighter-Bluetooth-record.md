---
id: TASK-3869
title: >-
  Less static RAM before RC3: web request texts without a second copy, a smaller
  reset reason and a tighter Bluetooth record
status: To Do
assignee: []
created_date: '2026-12-25T19:53:48Z'
updated_date: '2026-12-26T07:20:39Z'
field_updated_at:
  content: '2026-12-26T07:20:39.711Z'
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
- [ ] #1 A1: the test of TASK-3868 for action=sr is green with the new accessors
- [ ] #2 A1: a test with arguments, headers and a path longer than the old limits shows that no caller writes outside its buffer, and that a too long value is refused or cut as the notes describe
- [ ] #3 A1: every caller of the four accessors is checked; the list is in the notes, and none keeps the pointer after the request, also not for a delayed answer or an answer in pieces
- [ ] #4 A1: the same-origin check gives the same answer as before, for equal, different, missing and very long Origin, Referer and Host headers; shown by a test
- [ ] #5 A3: a test on the real source shows that every text of platformResetReason() fits in the new buffer, and goes red when a longer text is added
- [ ] #6 A6: sizeof(BLERuntime) is 52 bytes, read from the ELF, and the tests of the Bluetooth sensors pass
- [ ] #7 The static RAM of the ELF before and after is in the notes, per point, measured on the same base commit; check_static_ram.py passes and the baseline is set to the new figure
- [ ] #8 The build passes and evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 otgw-docs: the coordinator gives this task to otgw-heap, after TASK-3866.

Waiver AC6 (Robert, interactive 08:13): "3869 #6 laten vervallen" for "A6: sizeof(BLERuntime) is 52 bytes, read from the ELF, and the tests of the Bluetooth sensors pass"

Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator. The number and the text of #6 stay, so that the other criteria keep their numbers.
<!-- SECTION:NOTES:END -->
