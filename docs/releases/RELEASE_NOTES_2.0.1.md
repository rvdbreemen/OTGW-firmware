# OTGW-firmware v2.0.1

**v2.0.1 is a stable patch release of the 2.x firmware (ESP32-S3 only).** It sits on top of v2.0.0: bug fixes and small improvements, no new features, no breaking changes. It is built from the tested dev commit on `release/2.x` without a public beta or RC build (Robert's fast-minor rule, 2026-12-29); the version id is `2.0.1+<hash>` with no prerelease part.

## Changes since v2.0.0

### Fixes

- PS=1 summary updates the OT-bus liveness so the connected flags stay true (TASK-3938).
- SAT: warning when the thermostat stops sending MsgID 1 and the setpoint does not reach the boiler (TASK-3911).
- TC=0 on push off (TASK-3903).
- 32-bit flow delta (TASK-3874).
- GW= readback (TASK-3919).
- Refused commands are reported (TASK-3904).
- Home room temperature (TASK-3826).
- Setup wizard focus (TASK-3830).
- SAT: beta notice and simulation question (TASK-3861).
- build.bat exit codes (TASK-3829).
- Flash scripts: Ethernet MAC (TASK-3814).

### Web UI

- Remote telemetry and Gateway registration are one card, and the "Experimental" label is gone (TASK-3940).
- Gateway registration is default on for all units: an opt-out dialog is shown once ever (default on); doing nothing or accepting means the unit registers now and on every later upgrade; only an active opt-out in the dialog or the switch in Settings stops it; the switch can be turned back on (TASK-3941).

### Tooling

- Test tooling improvements (TASK-3888, TASK-3845).

## Upgrade notes

- From v2.0.0: update over WiFi: open `http://<device-ip>/update` and choose the files from the release zip; your settings stay (save them first anyway).
- From 1.x (ESP8266): 2.x runs on the ESP32-S3 only. Swap the Wemos D1 mini for a LOLIN S3 Mini and flash over USB first (see the README, Migrating from ESP8266).
- Shelly BLU H&T ZB BTHome support is not in 2.0.1; it moved to 2.1.0 (issue #714).

## Release process notes (not user-facing)

The user-facing text of these notes is filled at the release by Phase 2 of `/release-2x`. The changes since v2.0.0 are the list in [CHANGELOG.md](../../CHANGELOG.md) (`## [Unreleased]` until the release is cut; at the release the section gets the date and the version `2.0.1`).

Build numbering: once 2.0.1 starts, dev is `2.0.1-beta.1` and every subsequent dev build counts up (beta.1, beta.2, ...); the fast stable release build from `release/2.x` is `2.0.1+<githash>` without a prerelease part; the next new semver restarts at `beta.1`.

Post-publication: after v2.0.1 is published, dev gets the release content back and becomes `2.0.2-beta.1` (at least a patch level up, beta numbering reset, all banners via `scripts/autoinc-semver.py --update-all`; Robert, DM 2026-12-29 ~22:50); a release is not complete until dev is at the next patch beta.1.

## Release type assessment (patch / minor / major)

Assessed 2026-12-29 before choosing the version number (Robert, DM 2026-12-29 ~23:00 CET: "En let op, voor een release moet je altijd de inschatting nog doen of het een patch is, een minor of a major release.").

Changes since v2.0.0: bug fixes and tooling (TASK-3938, 3911, 3903, 3874, 3919, 3904, 3826, 3830, 3861, 3829, 3814, 3888, 3845, and the gateway registration fix TASK-3941) + one UI change (TASK-3940: remote telemetry card label and merge). No new feature, no breaking changes.

Assessment: PATCH, version 2.0.1 - bug fixes, tooling and one UI card change only; no new feature, no breaking changes. Robert decided on 2026-12-29 ~23:05 CET: "shelly moet naar 2.1.0": the Shelly BLU H&T ZB support (TASK-3445, issue #714) is moved to milestone 2.1.0 and its fix commit e053d6ad8 is reverted on dev for the 2.0.1 release (recoverable in history for 2.1.0). Issue #714 stays open; the support is planned for 2.1.0 with no date promise. The post-publication dev bump follows the same level (+1), at least a patch: dev -> 2.0.2-beta.1.
