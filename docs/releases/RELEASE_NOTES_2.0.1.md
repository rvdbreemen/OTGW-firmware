# OTGW-firmware v2.0.1

**v2.0.1 is a stable minor release of the 2.x firmware (ESP32-S3 only).** It is built from the tested dev commit on `release/2.x` without a public beta or RC build (Robert's fast-minor rule, 2026-12-29); the version id is `2.0.1+<hash>` with no prerelease part.

The user-facing text of these notes is filled at the release by Phase 2 of `/release-2x`. The changes since v2.0.0 are the list in [CHANGELOG.md](../../CHANGELOG.md) (`## [Unreleased]` until the release is cut; at the release the section gets the date and the version `2.0.1`).

Build numbering: once 2.0.1 starts, dev is `2.0.1-beta.1` and every subsequent dev build counts up (beta.1, beta.2, ...); the fast stable release build from `release/2.x` is `2.0.1+<githash>` without a prerelease part; the next new semver restarts at `beta.1`.

Post-publication: after v2.0.1 is published, dev gets the release content back and becomes `2.0.2-beta.1` (at least a patch level up, beta numbering reset, all banners via `scripts/autoinc-semver.py --update-all`; Robert, DM 2026-12-29 ~22:50); a release is not complete until dev is at the next patch beta.1.
