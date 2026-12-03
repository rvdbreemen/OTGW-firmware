---
id: TASK-3131
title: >-
  Docs C3: flash layout for ADR-298 (safeboot2, USB migration, rollback) in the
  same commit as the table change
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-11-27T18:42:00Z'
updated_date: '2026-12-03T17:53:00Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3128
priority: high
ordinal: 1182000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Rewritten 2026-12-03 (otgw-dev, on the coordinator's order after an otgw-docs report): the task named ADR-298 and safeboot2 (app0 2304K, LittleFS 704K). ADR-316 amends ADR-298: the shipped layout is safeboot3, app0 2368K at 0x100000 (size 0x250000), LittleFS 640K at 0x350000 (size 0xA0000), per partitions_otgw_esp32.csv at origin/dev 6a459c385. docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md, docs/MANUAL.md and the EN manual chapters already say safeboot3 or 2368K/640K. Still stale (grep at 6a459c385): docs/c4/c4-container.md:63,93,240,572 (0x330000, 768 KB), docs/c4/c4-component-network.md:85, docs/c4/c4-code-web-assets.md:322 (768 KB), docs/manuals/nl/h02-hardware-installatie.md:110 (spiffs 0x330000 768 KB), docs/manuals/nl/h08-ontwikkelaarsgids.md:233. Dependencies TASK-3128 and TASK-3130 describe the superseded 2304K plan.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every doc that states the app0 or LittleFS offset, size or layout name says safeboot3: app0 2368K (0x100000, 0x250000), LittleFS 640K (0x350000, 0xA0000). git grep -n -E '0x330000|0x230000|768 ?K|2240K|2304K|704K|safeboot2' -- docs README.md lists every hit with its fix or the reason it stays (old-layout context, ADR text, history); the five stale places named in the description are fixed
- [x] #2 docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md is checked against ADR-316 and the shipped flash_otgw: one-time --migrate step with settings saved first, what an unmigrated unit shows (boot warning, partition_layout, /update blocked), rollback only with the old release's full merged image; any gap is fixed
- [x] #3 docs/MANUAL.md regenerated when a chapter changes; python scripts/run_tests.py shows tests/test_manual_generated.py and tests/test_docs_no_em_dash.py green
- [x] #4 Reviewed by otgw-architect against ADR-316 before the push
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 18:5x otgw-docs: fixed the 8 named places plus c4-container.md:62/66, c4-component-network.md:85 (migration wording), c4-code-web-assets.md:19, nl h01 (77,123,133), h02:109, h11:47, RELEASE_NOTES_2.0.0-draft.md:188. Facts from partitions_otgw_esp32.csv at origin/dev aa922e932 (app0 0x100000 0x250000, spiffs 0x350000 0xA0000). Hits that stay: release notes of older betas, CHANGELOG history lines, beta.522 notes and README/USB guide (old-layout context), docs/diagnostics (dated measurements on the 768 KiB partition), ADR text. Open: docs/releases/RELEASE_NOTES_2.0.0-beta.next-draft.md:13 still says 2304/704 (stale draft owned by the coordinator, reported). AC1 left unticked until the architect has read the hit list; AC4 pending the architect.

2026-12-03 18:5x otgw-architect review OK on every number (L1 draft wording of what --migrate keeps, N1 bench-only safeboot2 mention): both applied.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: every live doc states safeboot3 (app0 2368K at 0x100000, LittleFS 640K at 0x350000), facts from partitions_otgw_esp32.csv at origin/dev aa922e932; commit 23bc360b4 (10 files); the git grep hit list is in the task notes, remaining hits are history, old release notes, the beta.522 notes, README and the USB guide (old-layout context), docs/diagnostics and ADR text; the architect's own grep over docs and README found no missed live doc. AC2: docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md re-checked, no stale offsets; it had passed two architect reads for beta.522. AC3: scripts/build_manual.py gives no change to docs/MANUAL.md (the NL manual is not part of it); tests/test_docs_no_em_dash.py + tests/test_manual_generated.py 6 passed, with tests/test_partition_mirrors.py 14 passed. AC4: otgw-architect review of 275ae09df against ADR-316, all numbers OK, L1 and N1 applied. NOT verified: nothing was rendered or read on a unit; the NL manual is only covered by the em-dash and existence tests, not by a build of the NL manual; the claim that a migration restores files rests on the retest note of beta.522 (one pass on .63), not on a new run.
<!-- SECTION:FINAL_SUMMARY:END -->
