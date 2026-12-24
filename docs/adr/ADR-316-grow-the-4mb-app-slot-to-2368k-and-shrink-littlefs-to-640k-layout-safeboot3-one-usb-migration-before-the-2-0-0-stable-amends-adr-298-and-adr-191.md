---
id: "ADR-316"
title: "Grow the 4MB app slot to 2368K and shrink LittleFS to 640K, layout safeboot3, one USB migration before the 2.0.0 stable (amends ADR-298 and ADR-191)"
status: "Accepted"
date: "2026-12-06"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-390"
topics:
  - "partition-table"
  - "flash-size"
  - "ota"
  - "usb-migration"
  - "littlefs"
aliases:
  - "safeboot3"
  - "app0 2368K"
  - "LittleFS 640K"
  - "second partition step"
  - "TASK-3218"
components:
  - "4MB partition table safeboot3 (partitions_otgw_esp32.csv and its mirrors)"
symbols:
  - "OTGW_PARTITION_LAYOUT"
  - "partitionLayout"
  - "kPartitionLayoutMarker"
  - "APP_MAX"
  - "FS_SIZE"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-316 Grow the 4MB app slot to 2368K and shrink LittleFS to 640K, layout safeboot3, one USB migration before the 2.0.0 stable (amends ADR-298 and ADR-191)

## Status

Accepted, 2026-12-06. Guideline-level (ADR-080) with the same CI check as ADR-298: `tests/test_partition_mirrors.py` fails when a mirror differs from `partitions_otgw_esp32.csv`.

**Decision Maker:** User: Robert van den Breemen.
- **Layout:** DM 1578018197066481676, answer B (option 1 of the flash size report).
- **Timing:** DM 1578018406031032405, answer B: rebuild the beta with the new layout before it is published.
- Both were relayed by otgw-dev (TASK-3218) and the coordinator on 2026-12-03 13:40. otgw-architect read both DMs back on 2026-12-05 (DM 1578018197066481676 "B" at 2026-12-03T12:00:56Z, DM 1578018406031032405 "B" at 12:01:46Z; BlueFlame's message between them states the choice as "grow the app slot by 64 KB, file system 704K to 640K").
- **Text before acceptance:** Robert, interactive 2026-12-05 after 09:42 (relayed by the coordinator 09:44): "Tekstfixes, dan accepteren (Recommended)". This covers the text fixes; the acceptance itself is confirmed with him separately.

## Status History

```yaml
status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. otgw-dev request (TASK-3218) and coordinator order 2026-12-03 13:40 after Robert's DMs 1578018197066481676 (B) and 1578018406031032405 (B)."
    changed_via: adr-kit
  - date: 2026-12-06
    status: Accepted
    changed_by: "User: Robert van den Breemen (interactive, 17:03)"
    reason: "Robert interactive (coordinator session, 2026-12-06 17:03): 'Ja, accepteren (Recommended)'; relayed by the coordinator 17:03. Text fixes on origin/dev as 4422d2a76; bench items (a) and (b) in ledger _builds/2.0.0-beta.563+81e62f1.md, 2026-12-05 09:42."
    changed_via: adr-kit lifecycle
```

## Context

Terms:
- **app0**: the slot that holds the main firmware (ota_0).
- **LittleFS**: the file system for the web UI and runtime files; its partition label is "spiffs".
- **Safeboot**: the WiFi updater in the factory slot (ADR-191). There is no A/B rollback: an image that does not fit app0 leaves the unit in safeboot until a smaller image or a USB flash.
- **Layout word**: the name the tools and the firmware use for a table (ADR-298).
- **AC** (acceptance criterion) of a backlog task; **DM** (Discord direct message); **CI** (continuous integration: the host tests and gates); the labels FACT (opened or run in a session) and INFER (derived, not opened or run) mark each claim; **FAIL** is a failing check.

Labels below: FACT = opened or measured; INFER = derived.

The app slot is nearly full (FACT, otgw-dev's flash size report, `OTGW-field-data/_comms/flash_size_report_2026-12-03.md`):
- The beta.521 combo app is 2,279,744 B: 96.6 % of the 2304K app0 of ADR-298 (2,359,296 B).
- The build gate (`scripts/check_app_size.py`, FAIL above 98 % = 2,312,110 B) leaves 32,366 B.
- From beta.504 to beta.521 the app grew 110,224 B. About 43 KB of that is mbedTLS for the telemetry upload (ADR-218).
- INFER: at about 6.5 KB per beta, the gate trips within one to five betas.

What is published (FACT, opened by otgw-architect 2026-12-03 13:2x):
- The newest public release is v2.0.0-beta.504 (`gh release list`).
- Its `update.html` still has `APP_MAX = 0x230000`. That is the ADR-191 table (`safeboot`, 2240K/768K).
- The ADR-298 bridge guards are in every public release since v2.0.0-beta.496:
  - the `otgw-layout=` image marker in `OTGW-ModUpdateServer-esp32.h`;
  - the update page's marker comparison (`update.html:201`, `:353-355` at v2.0.0-beta.504);
  - `scripts/ota_flash.py:171`.
  - All three compare the marker as a generic `[a-z0-9]+` word, not a fixed list. So a unit on beta.496 or beta.504 refuses, over WiFi, an image marked with any other layout word, and points to `--migrate`.
- The `safeboot2` table of ADR-298 was never published. beta.521 carries it but is not released. otgw-dev reports that only two bench units run it.

Robert's choice B moves the border between app0 and LittleFS by one more 64K step. That is the only partition with slack: the report's options 2 to 5 are below.

LittleFS budget (FACT, ADR-298 and the build log it cites): 484 KiB of assets plus a 96 KiB reserve = 580 KiB. That fits 640K. FACT, opened in wt-layout as `build.py:961-972`, on `origin/dev` 43db88780 at `build.py:1022-1035` (`FS_RUNTIME_RESERVE_KIB = 96` at `:1022`, `littlefs_budget_error` at `:1025-1035`), fails the build when assets plus the reserve exceed the partition. 640K is therefore the lowest 64K step: 576K is below 580 KiB.

LittleFS budget now (FACT, 2026-12-05): the assets grew since the ADR-298 measurement. The build logs of beta.558 (`OTGW-field-data/_builds/beta.558+23d7cb5/build_release558.log:240`) and beta.563 (`_builds/beta.563+81e62f1/build_7.log:240`) both say "LittleFS budget OK: 536 KiB assets + 96 KiB reserve <= 640 KiB partition": 632 of 640 KiB used, 8 KiB left.

## Decision

**All three 4MB targets (esp32, esp32-classic, esp32-combo) move to one new table, `safeboot3`. It is the ADR-298 table with the border between app0 and LittleFS moved by one more 64K. Every partition before app0, and the coredump partition, stay where they are.**

| Partition | Type | Offset | Size | Change from ADR-298 (`safeboot2`) |
|---|---|---|---|---|
| nvs, otadata, safeboot | unchanged | unchanged | unchanged | none |
| app0 | app/ota_0 | 0x100000 | 0x250000 (2368K) | +64K (was 0x240000) |
| spiffs | data/spiffs (LittleFS) | 0x350000 | 0xA0000 (640K) | moved +64K, -64K (was 0x340000, 0xB0000) |
| coredump | data/coredump | 0x3F0000 | 0x10000 | none |

1. **The layout word is `safeboot3`.** The tools and the firmware detect it by the app0 size in the table (0x250000), as ADR-298 does. `legacy`, `safeboot` (0x230000) and `safeboot2` (0x240000) all stay recognised as old layouts. Each needs `--migrate`, and `--migrate` accepts each as its source.
2. **Every ADR-298 Must carries over with the new numbers.** Only the values change:
   - the mirrors (`build.py`, `flash_otgw.bat`, `flash_otgw.sh`, `flash_esp.py`, `scripts/check_app_size.py`, `scripts/otgw-test.py`, `scripts/device-verify.sh`, `scripts/ota_flash.py`, `update.html` `APP_MAX`/`FS_SIZE`, the firmware's `OTGW_PARTITION_LAYOUT`);
   - the image marker;
   - the file-system size and `size=` checks;
   - the layout report;
   - the page block;
   - the `flash_esp.py` rule of ADR-309;
   - the migrate image pair;
   - the notice and release-notes Musts.
3. **No new bridge release.** ADR-298's release-order Must is met by beta.496 and beta.504: public, old table, guards in, and they refuse a `safeboot3` image over WiFi (Context). So the next public beta can carry `safeboot3` directly, as Robert's timing B says. The beta that publishes remote telemetry is rebuilt on this table before it is published.
4. **One USB migration for public units.** A public unit runs beta.504 or older on the ADR-191 table and goes straight to `safeboot3` with one `flash_otgw --migrate`. Only units that already run `safeboot2` (bench) migrate a second time. Texts for testers speak of one USB step, not a second one.
5. **The table changes before the 2.0.0 stable,** as in ADR-298: after a stable, every stable unit would need the USB round.

## Decision Contract

### Must

- Change the layout in `partitions_otgw_esp32.csv` and in every mirror in the same commit. `tests/test_partition_mirrors.py` stays green.
- Detect `safeboot3` by app0 0x250000. Refuse `--update` and WiFi images for a unit on `legacy`, `safeboot` or `safeboot2`, and point to `--migrate`. Let `--migrate` accept all three as its source.
- Mark every app image `otgw-layout=safeboot3`, and report `safeboot3` in `partition_layout` and `partition_layout_expected`.
- Keep the LittleFS budget check (`build.py`) at 640K. It fails the build when assets plus reserve exceed it.
- Rebuild, before publishing, the beta that first ships this table. Update its release notes to the new numbers: the beta.521 draft says 2304 KB / 704 KB and `safeboot2` (`docs/releases/RELEASE_NOTES_2.0.0-beta.521.md:34`, `:38` at origin/dev de766fa02). Update `docs/guides/USB_MIGRATION_PARTITION_LAYOUT.md` too. *Status 2026-12-03:* the beta was rebuilt as beta.522, and the draft was renamed to `RELEASE_NOTES_2.0.0-beta.522.md` with the 2368 KB / 640 KB numbers (docs-95-b522 3abb3ec0f, architect's second read).
- Pass the migration bench before that beta is published, from both source layouts: the public one (`safeboot`, beta.504) and the bench one (`safeboot2`). Keep settings, WiFi, the admin password and the telemetry ID and state, and finish with an OTA (over-the-air) update after the migration.

### Must Not

- Must not publish a beta with `safeboot3` before the migration bench from `safeboot` (beta.504) has passed.
- Must not describe an OTA migration route in any text for testers.
- Must not move the safeboot partition or drop the coredump partition under this ADR (options 2 and 3, rejected below).

### Exceptions

- None.

### Verification

- `tests/test_partition_mirrors.py`, plus the host tests TASK-3218 changes (`tests/test_flash_otgw_sh_update.py`, `tests/test_flash_otgw_bat_layout.py`, `tests/test_ota_flash.py`, `tests/test_firmware_ota_path.py`, `tests/webui/update-orchestrator.test.mjs`). Each shows a `safeboot2` unit refused, with a `--migrate` hint, red on the code before the change.
- Build: the combo app under the 98 % gate of 2368K (2,376,335 B), and the LittleFS budget check passing at 640K.
- Bench by otgw-bench-tester:
  - `--migrate` from beta.504 (`safeboot`) on one unit, and from `safeboot2` on .63 or .76;
  - settings 0 differences, telemetry ID equal;
  - an OTA update after the migration;
  - a WiFi upload of a `safeboot3` image to an unmigrated beta.504 unit is refused with the `--migrate` text.
- Bench evidence (otgw-bench-tester, 2026-12-05, .63, n=1 each), ledger `OTGW-field-data/_builds/2.0.0-beta.563+81e62f1.md`, the two lines of 2026-12-05 09:42, logs in `OTGW-field-data/bench-63/2026-12-05_adr316/`:
  - (a) `safeboot2` source: beta.521+4bf290c (`safeboot2`) migrated with the current tool to beta.563+81e62f1 (`safeboot3`): "Settings restored and verified", settings.ini diff 0 lines; OTA afterwards to beta.558+23d7cb5, "settings: 156 keys, changed: none".
  - (b) refusal: on a not-migrated beta.504+1d0c5e4 unit (`safeboot`), `ota_flash.py` with the beta.563 images exits rc 1 with "the app image is built for the 'safeboot3' partition layout but 192.168.88.63 has 'safeboot'. Migrate the unit once over USB first"; the unit is unchanged.
  - The `safeboot` (beta.504) source migration: TASK-3218 AC #6, .63 retest 2026-12-03 (`bench-63/2026-12-03_layout_migration/retest`).
- Known limits, not tested: a raw HTTP upload of a `safeboot3` image straight to an old unit's updater (bypassing `ota_flash.py`; an old updater may write before it can refuse, so the bench did not try it), and the refusal through the `update.html` page. Both are covered only by reading code (the published guards listed under References).
- TASK-3218 AC #5 names only the `safeboot2` source. The `safeboot` (beta.504) source is added there.

## Alternatives Considered

The options are from the flash size report, section 5.

### Option 2: drop the coredump partition (64K) and give app0 +64K

LittleFS would keep 704K. Rejected: no on-device core dumps for field crash analysis. Open work waits on a second core dump (TASK-3142), and it would need the same USB migration.

### Option 3: shrink safeboot from 960K to 896K and start app0 64K earlier

It keeps LittleFS and the coredump. Rejected:
- The updater image is 931,648 B and would have to lose 14,144 B, which is not shown possible.
- The factory slot is the recovery path, so a mistake bricks the OTA route (ADR-191 has no A/B).
- It means more work than option 1, plus the same migration.

### Option 4: raise the build gate from 98 % to 99 %

It buys 23,593 B of warning margin and no room: the partition limit stays, and so does the unit-stuck-in-safeboot failure. The gate was lifted once already (99.5 % until 2026-11-29, ADR-298 context). INFER: it only delays the same decision by about three betas.

### Option 5: code cuts only (the mbedTLS trim)

About 11.5 KB, measured on beta.429 and not verified on beta.521. That is about two betas of room, and needs a large hybrid IDF (Espressif IoT Development Framework) rebuild and a bench run. It costs users nothing and stays open *next to* this ADR. It does not replace it, because the growth pace outruns it.

### Option 1 later, after the stable

Rejected: every stable unit would then need the USB round (ADR-298, Decision).

## Consequences

**Positive:**
- app0 gains 65,536 B. INFER: about ten betas at the measured pace.
- Public units migrate once. The bridge guards already published since beta.496 protect them, with no new bridge release.
- The mechanism, tools and tests of ADR-298 are reused unchanged; only the values move.

**Negative:**
- **LittleFS shrinks by 64K.** At the ADR-298 measurement (484 KiB of assets) room for asset growth was 60 KiB. FACT on 2026-12-05: 536 KiB of assets plus the 96 KiB reserve leave 8 KiB (build logs of beta.558 and beta.563, line 240). A few KiB of web asset growth now fails the build. Mitigation: the build budget check fails before a unit could run out, and web asset growth needs a check against it.
- **Two units migrate twice:** the bench units on `safeboot2`. Accepted; bench only.
- **Fallback for a unit older than beta.496** (no guards): ADR-298's fallback (case A) applies unchanged. The new firmware may land on the old table while it still fits 2240K; it warns and refuses further images. INFER: today's 2,279,744 B still fits 2240K (2,293,760 B), so this path stays open until the app grows past it.
- **More text to change:** release notes, the migration guide and the 521 draft numbers, before publishing.

## Open Questions

- [x] The 640K floor: checked 2026-12-03 by otgw-architect in wt-layout `build.py:961-972`. It is the budget check (assets plus a 96 KiB reserve, compared with the partition), not a fixed 640K constant. The next 64K step (576K) would fail it.
- [x] The bench from `safeboot` (beta.504) is not yet in TASK-3218 AC #5. Owner: otgw-dev, to add; otgw-bench-tester, to run. — **Answered 2026-12-05 by Agent: Claude (otgw-architect):** Yes: it became TASK-3218 AC #6 and passed twice: .63 retest on 2026-12-03 (bench-63/2026-12-03_layout_migration/retest, beta.504 safeboot to beta.522+12779e4, settings 0 diff, OTA after) and ADR-316 item (b) on 2026-12-05 (ledger OTGW-field-data/_builds/2.0.0-beta.563+81e62f1.md, line 2026-12-05 09:42).
- [x] Which public beta number carries `safeboot3`, and whether beta.521 is rebuilt or replaced by a new number. That is release flow for the coordinator, not this ADR. — **Answered 2026-12-05 by Agent: Claude (otgw-architect):** v2.0.0-beta.522 carries safeboot3 (published 2026-12-03T15:19Z); beta.521 was rebuilt into beta.522 before publication, per Robert's timing answer B.

## Related Decisions

- **ADR-298 (Grow the 4MB app slot to 2304K, LittleFS 704K, one-time USB migration)**: amended. Its table values and its target layout word `safeboot2` are replaced by `safeboot3`. Everything else stays and applies with the new numbers: the guards, the marker, the mirrors, the tests, the fallback, USB-only migration and the notice Musts. Its release-order Must is already met by beta.496/504.
- **ADR-191 (Safeboot factory partition)**: amended again: app0 and LittleFS sizes. The updater, its flow and the no-A/B property are unchanged.
- **ADR-304 (one beta carries guards, table and telemetry)**: Rejected 2026-11-27 (Robert chose the bridge first). It has no effect here, and nothing is superseded.
- **ADR-309 (flash_esp.py partial image set; English consent text in the first telemetry beta)**: unchanged in substance. Its term "flip release" (the first beta with the new table and telemetry) now means the `safeboot3` beta.
- **ADR-218 (outbound TLS on PSRAM (pseudo-static random-access memory) boards)**: the main cause of the recent growth. The mbedTLS trim (option 5) stays a separate lever.

## References

- Robert: DM 1578018197066481676 (B), DM 1578018406031032405 (B), relayed by otgw-dev and the coordinator, 2026-12-03.
- Flash size report: `OTGW-field-data/_comms/flash_size_report_2026-12-03.md` (otgw-dev), sections 1 and 5.
- ESP-IDF partition tables (ESP32-S3): https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-guides/partition-tables.html
- Bench ledger: `OTGW-field-data/_builds/2.0.0-beta.563+81e62f1.md`, lines of 2026-12-05 09:42 (ADR-316 items (a) and (b)).
- Implementation: TASK-3218, worktree `wt-layout` (not pushed). The architect read its diff of `partitions_otgw_esp32.csv`, `build.py`, `flash_otgw.sh`, `update.html`, `restAPI.ino:3564` and `OTGW-ModUpdateServer-esp32.h:129-148`.
- Published guards: `git show v2.0.0-beta.504:src/OTGW-firmware/webui/update.html` (`:201`, `:353-355`, `:668-669`), `v2.0.0-beta.504:scripts/ota_flash.py:171`, and the marker present at v2.0.0-beta.496.
- `docs/releases/RELEASE_NOTES_2.0.0-beta.521.md:34`, `:38` at de766fa02; renamed to `RELEASE_NOTES_2.0.0-beta.522.md` for the release.
