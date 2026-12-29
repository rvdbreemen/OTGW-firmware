---
id: TASK-3873
title: >-
  Save about 700 B of static RAM after RC3: web body buffer, unused fields, PIC
  text fields and the boiler cache flags
status: To Do
assignee: []
created_date: '2026-12-25T23:01:12Z'
updated_date: '2026-12-29T19:45:05Z'
field_updated_at:
  content: '2026-12-29T19:45:05.619Z'
labels:
  - heap
milestone: 2.1.0
dependencies: []
references:
  - OTGW-field-data/_comms/prioriteit_ruimte_2026-12-25.md
  - OTGW-field-data/_comms/voorstellen_ruimte_2026-12-25.md
  - TASK-3767
priority: medium
ordinal: 3829000
workflow_history:
  - at: '2026-12-25T23:01:16Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Four small savings of static RAM without loss of a function. Robert, interactive in the coordinator session, 2026-12-25, about 23:49, passed on by the coordinator: he chose "RAM besparen na RC3" in a list of new tasks. Nothing of this lands before RC3.

1. The buffer for a web request body goes from 2560 to 2052 B (WEB_BODY_MAX_LEN, webServerCompat.h:100): about 508 B. The largest body that is used is 2048 B, for the sensor labels, and that limit stays.
2. Fields that are only written or only declared go: about 36 B. The places are in the proposal, item A9.
3. Three PIC text fields go from 32 to 16 B: sFwversion, sDeviceid and sType (PICtypes.h:35-44), 48 B. sLatestFw stays 32, because it comes from a web header without a proven maximum.
4. The 128 flags of the boiler cache on OT-Direct become a bitmap: otBoilerCacheValid (OTDirect.ino:808-809), 112 B.

The numbers are estimates from the symbols of older builds. Nothing was built or measured. Line numbers are of beta.895.

Points for the implementer (from the proposal, not run):
- iSlaveCfgChangeMs and iRequestedControlMode stay: a test reads the first, the code reads the second.
- The bitmap changes the meaning of two sizeof limits in OTDirect.ino (:2515 and :4327). They must become 128, or messages 16 to 127 read as unknown. About 10 host tests change.
- Check whether part 4 overlaps TASK-3767.
- Each part is its own commit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test with web bodies of 2048, 2049 and 2560 bytes: 2048 is accepted whole, and a larger one never leads to a cut body that is used
- [ ] #2 The removed fields are named in the notes, and a search in src/ and tests/ shows that nothing reads them
- [ ] #3 A test with the longest real PIC version, device and type text shows that each fits in 16 bytes with its end mark; a longer text is cut without writing past the field
- [ ] #4 A test on the real code for boiler message 0, 15, 16, 127 and 128 gives the same result with the bitmap as before, and 128 is refused; the notes show that only one task writes the flags
- [ ] #5 The static RAM is measured before and after each part, and the limit in scripts/check_static_ram.py is lowered in the same change
- [ ] #6 python evaluate.py --quick shows no new FAIL, and each test that changes is named in the notes with the reason
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
