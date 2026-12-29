# OTGW-firmware v2.0.1

**v2.0.1 is a stable patch release of the 2.x firmware (ESP32-S3 only).** It is built from the tested dev commit on `release/2.x` without a public beta or RC build (Robert's fast-minor rule, 2026-12-29); the version id is `2.0.1+<hash>` with no prerelease part.

The user-facing text of these notes is filled at the release by Phase 2 of `/release-2x`. The changes since v2.0.0 are the list in [CHANGELOG.md](../../CHANGELOG.md) (`## [Unreleased]` until the release is cut; at the release the section gets the date and the version `2.0.1`).

Build numbering: once 2.0.1 starts, dev is `2.0.1-beta.1` and every subsequent dev build counts up (beta.1, beta.2, ...); the fast stable release build from `release/2.x` is `2.0.1+<githash>` without a prerelease part; the next new semver restarts at `beta.1`.

Post-publication: after v2.0.1 is published, dev gets the release content back and becomes `2.0.2-beta.1` (at least a patch level up, beta numbering reset, all banners via `scripts/autoinc-semver.py --update-all`; Robert, DM 2026-12-29 ~22:50); a release is not complete until dev is at the next patch beta.1.

## Release type assessment (patch / minor / major)

Assessed 2026-12-29 before choosing the version number (Robert, DM 2026-12-29 ~23:00 CET: "En let op, voor een release moet je altijd de inschatting nog doen of het een patch is, een minor of a major release.").

Changes since v2.0.0: bug fixes and tooling (TASK-3938, 3911, 3903, 3874, 3919, 3904, 3826, 3830, 3861, 3829, 3814, 3888, 3845, and the gateway registration fix TASK-3941) + one UI change (TASK-3940: remote telemetry card label and merge). No new feature, no breaking changes.

Assessment: PATCH, version 2.0.1 - bug fixes, tooling and one UI card change only; no new feature, no breaking changes. Robert decided on 2026-12-29 ~23:05 CET: "shelly moet naar 2.1.0": the Shelly BLU H&T ZB support (TASK-3445, issue #714) is moved to milestone 2.1.0 and its fix commit e053d6ad8 is reverted on dev for the 2.0.1 release (recoverable in history for 2.1.0). Issue #714 stays open; the support is planned for 2.1.0 with no date promise. The post-publication dev bump follows the same level (+1), at least a patch: dev -> 2.0.2-beta.1.
