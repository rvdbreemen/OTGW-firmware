---
id: TASK-3973
title: >-
  Prepare the 2.0.2 release notes and CHANGELOG (draft; no release without the
  coordinator's sign)
status: To Do
assignee: []
created_date: '2026-12-30T16:09:00Z'
updated_date: '2026-12-30T17:37:00Z'
labels:
  - release
  - docs
dependencies: []
priority: high
ordinal: 3900000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Prepare 2.0.2 release documentation: CHANGELOG [2.0.2] section and docs/releases/RELEASE_NOTES_2.0.2.md, listing the tasks since v2.0.1 and today's landings, honest about what was not tested. Held in a docs lane until the coordinator signs that the 2.0.2 lanes are green. After the 2.0.2 release, dev goes to 2.0.3-beta.1.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 CHANGELOG [2.0.2] and RELEASE_NOTES_2.0.2.md drafted with the landed tasks and the not-tested list; held for the coordinator's sign before dev push.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 ~17:15 Robert gave explicit publication approval for 2.0.2 in DM 1587866671874572421: 'Publicatie van 2.0.2 is expliciet hierbij gegeven. Met verwijdering van server-registraties van alles pre-2.0.2, behalve de Remote Telemetry. Het gaat alleen om de unit registratie, omdat daar iets fout gegaan was in verkrijgen van toestemming.' The release still goes only after the green lanes + build/bench/soak; the server cleanup of pre-2.0.2 unit registrations (excluding Remote Telemetry) runs after the release (TASK-3963).

2026-12-30 16:24 release planning: beta.10 (025e37300, build basis f7175b7d1) is an internal bench/build for TASK-3950 and NOT the public beta; the public beta plus the 60-minute soak are done on the next build that sits exactly on HEAD (beta.11/12 or the first following). Dev gets 025e37300 landed without rebase/amend (merge with the docs commit 0afc3c8e1 if needed) so the image githash stays 025e37300.

2026-12-30 17:23 Q7 = A: TASK-3950 step 4 (thermostat) is 'not tested' and 2.0.2 may proceed with that note in the release notes. Q8 = A: beta.12 is cancelled; beta.11 is TASK-3799 (13bb59f34 landed 7ff1420d5); the ADR-389 text is adjusted.

2026-12-30 17:28: removed the TASK-3385 claim from CHANGELOG.md and RELEASE_NOTES_2.0.2.md (no code/test yet); listed as NOT in this release (open). If Claude-dev-2 reports red/green evidence before 19:30 it goes back; otherwise it stays for 2.0.3.

2026-12-30 release-docs handoff (requested by Robert): two corrections for the existing release lane before public 2.0.2 notes go out. No new firmware change or release/test approval is implied.

1. **DIYLESS upgrade route:** the v2.0.1 published release notes and the v2.0.2 draft currently give a general web-update instruction. Explicitly exclude DIYLESS board mode from that instruction and direct those users to update over USB only, following the [v2.0.0 DIYLESS instructions](https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v2.0.0#diyless-boards). Correct both the live v2.0.1 notes and the upcoming 2.0.2 notes. Credit [Crash-Evans, GH #738](https://github.com/rvdbreemen/OTGW-firmware/issues/738#issuecomment-8218611428): beta.698 hung even with the boiler disconnected; on a real DIYLESS board on v2.0.1 the web Reboot button was refused and boot count stayed unchanged. Only that button was checked; no in-hang GPIO36 reading, root cause or hardware validation of other restart/OTA paths. Do not request a boiler-connected retest for this documentation correction.
2. **Registration retention wording:** replace the generic claim that all pre-2.0.2 registrations are removed after the release in the release notes and align the CHANGELOG if needed. Follow the latest TASK-3963/ADR-437 decision: legacy unit registrations get a deletion date of 2027-02-01; the backend sets dates using its own receipt time, and clean registrations from 2.0.2+ expire 24 months after receipt, renewed upon clean re-registration. Legacy registrations are excluded from statistics until clean re-registration. Remote Telemetry is excluded entirely. This describes the planned retention policy, not evidence that migration/cleanup has run. The backend migration and live execution remain within the existing TASK-3963 approval and count-check boundary.

Suggested concise upgrade line: "Upgrade: from v2.0.1 via the web updater, except for DIYLESS board mode, which requires USB updates (see DIYLESS boards in the v2.0.0 notes). From 1.x, use the USB first-flash procedure on ESP32-S3." The release lane owns the final wording and existing release gates.
<!-- SECTION:NOTES:END -->
