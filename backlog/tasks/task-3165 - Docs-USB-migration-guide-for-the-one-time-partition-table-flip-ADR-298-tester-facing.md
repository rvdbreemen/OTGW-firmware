---
id: TASK-3165
title: >-
  Docs: USB migration guide for the one-time partition table flip (ADR-298),
  tester-facing
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-28T21:02:00Z'
updated_date: '2026-12-03T17:27:00Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1201000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Write the tester-facing guide for the one-time USB layout migration of the flip release (ADR-298: app0 2304K, LittleFS 704K; no OTA migration). Source facts (checked in flash_otgw.sh of the merged tree, not on a unit): command per OS is './flash_otgw.sh --migrate --host <ip>' or 'flash_otgw.bat --migrate --host <ip>' (add --password / --port as needed), run from the unpacked flash zip, which holds the two *-migrate-0x0.bin / *-migrate-rest.bin images; the tool saves settings.ini over HTTP first (stops and writes nothing if that fails), keeps the WiFi credentials (writes around NVS), restores settings.ini and compares per key; --no-backup skips the backup and settings return to defaults; a plain merged-full USB flash erases everything. If the unit does not come back the tool prints 'The unit did not come back at http://<ip>/. Saved settings: <folder>': restore settings.ini by hand from that folder. partition_layout / partition_layout_expected in /api/v2/device/info (since beta.496; values legacy | safeboot | safeboot2 | unknown; absent on 474 and older): missing or safeboot = old layout, safeboot2 = new. NOT verified and to be marked so: what a unit shows when the USB flash stops halfway (no spare S3 board, do not test on a live bench unit), and the way back to the old layout (rollback pair is part of the bench plan; if the old tool cannot migrate back the BREAKING section says in plain words that a downgrade needs a full erase). Also needed: the BREAKING section of the flip release notes. Full plan: OTGW-field-data/_comms/flip_release_plan_2026-11-28.md. Owner otgw-docs; the flip lane starts only after beta.503 is tagged and the .63 final soak is PASS.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Guide exists in docs/ (Linux/macOS, Windows, macOS-specific notes if any) with the exact commands, what is kept and what is lost, and the recovery steps from the facts above
- [x] #2 Every claim about a halfway-stopped flash or a downgrade is either bench-verified by the bench-tester or labelled not verified
- [x] #3 BREAKING section text for the flip release notes drafted, in plain words, no stable date
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md on origin/dev (Linux/macOS, Windows, commands, kept/lost, recovery; reworked for safeboot3 2368K/640K in beta.522). AC2: every halfway-stop, downgrade and restore claim is bench-verified or listed under Not verified in the guide and in the beta.522 notes (both 3 Dec restore runs with the old tool did not hold, retest with the new tool passed once on .63). AC3: BREAKING block with the USB-only rule is in docs/releases/RELEASE_NOTES_2.0.0-beta.522.md, no stable date. Tests: tests/test_docs_no_em_dash.py and tests/test_manual_generated.py pass.
<!-- SECTION:FINAL_SUMMARY:END -->
