# OTGW-firmware v2.0.1

**OTGW-firmware v2.0.1** is a patch release with small fixes and improvements on top of v2.0.0. For the main features of the 2.x firmware, see the [v2.0.0 release notes](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0).

Fixes and improvements:
- PS=1 liveness summary keeps the connected flags true
- SAT setpoint warning when the setpoint does not reach the boiler
- TC=0 on push off
- 32-bit flow delta
- GW= readback
- refused commands are reported
- Home room temperature
- setup wizard focus
- SAT beta notice and simulation question
- build.bat exit codes
- flash scripts Ethernet MAC
- the sharing card and the Gateway registration card are one card, without the old label
- Gateway registration is default on, with a once-ever opt-out and registration again on every upgrade

Upgrade: from v2.0.0 via `http://<device-ip>/update` (your settings stay); from 1.x via USB first flash (2.x runs on the ESP32-S3).

DIYLESS board mode: update over USB only, not via /update (GH #738).
Assets: the `esp32-combo` flash zip and filesystem are in the release assets.

## Internal (not user-facing)

Release type assessment: PATCH 2.0.1 (bug fixes, tooling and one UI card change; no new feature, no breaking changes). Shelly BLU H&T ZB support (issue #714) moved to 2.1.0 and its fix commit e053d6ad8 reverted on dev for 2.0.1 (recoverable in history for 2.1.0). Robert's decision 2026-12-29 ~23:05 CET: "shelly moet naar 2.1.0". Build numbering: once 2.0.1 starts, dev is 2.0.1-beta.1 and counts up; the stable build from release/2.x is 2.0.1+<githash> without prerelease. Post-publication: dev becomes 2.0.2-beta.1 (at least a patch level up, beta numbering reset, all banners via scripts/autoinc-semver.py --update-all; Robert, DM 2026-12-29 ~22:50); a release is not complete until dev is at that next patch beta.1. Minimal notes per Robert DM 2026-12-29 22:46:39 local: "Zorg voor een kleine 2.0.1 release notes. Minimaal, en verwijs naar 2.0.0 release notes terug."
