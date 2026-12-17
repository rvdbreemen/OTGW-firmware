---
id: TASK-3146
title: >-
  FS OTA: a refused filesystem upload leaves LittleFS unmounted until a reboot
  (ADR-298 guards decide too late)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T22:46:00Z'
updated_date: '2026-12-17T09:44:04Z'
labels:
  - bug
  - ota
milestone: 2.0.0
dependencies: []
ordinal: 1191000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .76 beta.482 (old table): POST /update?cmd=100&size=720896 and the same without size= are refused correctly, but only after the writer pause, the runtime-file copy, the RTC snapshot and LittleFS.end(); the completion handler remounts only when !LittleFSmounted and the start keeps it true, so version.hash, / and /settings.ini fail until /ReBoot. Fix: decide the three refusals first (commit 675520b10), order test red on the old code. Links TASK-2980, ADR-298.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A refused filesystem upload (no size=, too large, other table) touches nothing: no writer pause, no copy, no RTC snapshot, no LittleFS.end()
- [x] #2 Host order test red on the old code and green on the fix; the existing OTA/keep/RTC harness tests follow the new contract
- [ ] #3 Bench-tester repeats both POSTs on the old-table unit: LittleFS stays mounted (version.hash, /, /settings.ini answer)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Bench 2026-11-28 12:06 on .76 (beta.496+313c4ba, githash 313c4ba contains 675520b10): three refused FS uploads (POST /update?cmd=100 without size=, with size=900000, with size=4096, a 4096-byte dummy body; nothing valid sent). Each answered 'Flash error: ...' (no size=; image too large; does not match this unit's partition layout) and telnet logged '[OTA] Refused before touching LittleFS' right after '[OTA] Target: filesystem (786432 bytes)'; no pause, copy, RTC snapshot, restore or unmount line between the refusals. After each POST /version.hash, / and /settings.ini answered 200 (before: 200/200/200). /api/v2/settings byte-identical before and after (cmp), bootcount 1253 unchanged, fsupdateincomplete false. Evidence: OTGW-field-data/bench-61/2026-11-28_sat313c4ba/ota3146/.

AC3 status 2026-11-28 12:10, NOT ticked and not waived (a waiver is Robert's decision, on his Monday list). Verified: new-table unit .76 (beta.496+313c4ba), refusal path with three POSTs. Not verified: an old-table unit, a full-size image sized for another table. AC1 and AC2 stay with dev.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Code at origin/dev (61f95c3f1) src/OTGW-firmware/OTGW-ModUpdateServer-esp32.h:694-710: const char *fsRefusal decided for uploadTotal==0 (:699), > fsSize (:701), < fsSize (:706); if (fsRefusal) only strlcpy + log 'Refused before touching LittleFS' (:709-710); LittleFS.end() sits at :721 in the else branch. Introduced by 675520b10 (TASK-2980). Test tests/test_fs_ota_refusal_before_unmount.py (origin/dev) checks the three refusals precede fsWriterPauseAndFlush(2000), _keepFiles();, fsOtaRtcFill(); and LittleFS.end(); and that the refusal block contains none of them. Run this session on a scratch copy of origin/dev: 'Ran 4 tests ... OK'. Bench record: OTGW-field-data/bench-61/2026-11-28_sat313c4ba/ota3146/telnet_ota_refusals.txt shows for all three POSTs '[OTA] Target: filesystem (786432 bytes)' followed directly by '[OTA] Refused before touching LittleFS: ...' (no size=, too large, partition layout), with no pause/copy/RTC/unmount line between. || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Run this session (scratch copies via git archive, nothing in the worktree touched): tests/test_fs_ota_refusal_before_unmount.py against src of 675520b10^ -> 'Ran 4 tests ... FAILED (failures=2)' ('2554 not less than 1625 : a refusal must be decided before fsWriterPauseAndFlush(2000)', 'refusal block not found'); against origin/dev 61f95c3f1 -> 'Ran 4 tests ... OK'. Harness tests adapted in 675520b10, on origin/dev: tests/test_fs_update_keep.py 'Ran 38 tests ... OK'; tests/test_firmware_ota_path.py 'Ran 15 tests ... OK'; test/host/test_fs_ota_rtc_snapshot.py 'CASE S3 pass ... the refusals before any write leave no snapshot behind ... got : too large decided before the fill, begin failed wipes' and 'RESULT: PASS' (all mutants MB1-MB8 fail as expected). || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for an old-table bench repeat of both POSTs. Found task note (2026-11-28 12:06, .76 beta.496+313c4ba): three refused FS uploads (no size=, size=900000, size=4096), after each /version.hash, / and /settings.ini answered 200; files in OTGW-field-data/bench-61/2026-11-28_sat313c4ba/ota3146/ (resp_nosize.txt, resp_toolarge.txt, resp_small.txt, telnet_ota_refusals.txt). The same note says 'NOT ticked and not waived' and 'Not verified: an old-table unit, a full-size image sized for another table'. The size=720896 POST (image for the other table) named in the description was not sent; size=4096 was used. No ledger line in OTGW-field-data/_builds/ references this run. No waiver by Robert reco Risk that stays: The mounted-after-refusal result for the exact other-table image size (720896) is not recorded, and the bench-tester declared the old-table case unverified, so a field unit receiving an FS image for the other table could in principle still behave differently than the bench run showed (low: the same uploadTotal < fsSize branch handled size=4096 and the host test pins the order). Proposed follow-up: none

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC3 (old-table unit repeat) is unticked and unwaived; the bench covered the new-table .76 only (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

Waiver AC3 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Bench-tester repeats both POSTs on the old-table unit: LittleFS stays mounted (version.hash, /, /settings.ini answer)"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Fix in beta.496, source-order test red on old (shown) and green; real .76 bench (3 refused POSTs, LittleFS stays mounted) covers the same path; only old-table unit repeat open.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code 675520b10, first published beta v2.0.0-beta.496. Host tests run this session by the otgw-architect analysis: tests/test_fs_ota_refusal_before_unmount.py: Ran 4 tests in 0.001s / OK (red on old: shown by me: copied to a worktree at 675520b10^ -> 'Ran 4 tests in 0.002s FAILED (failures=2)' (refusal block not found); also recorded in architect a). Open ACs: AC3 waived (bench/field/build/decision AC, host test is the substitute). NOT shown: Caveat: the unit test is a text-order check on the real header, not an execution; the bench run on .76 supplies the behaviour. Optional note that old-table repeat is not run. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
