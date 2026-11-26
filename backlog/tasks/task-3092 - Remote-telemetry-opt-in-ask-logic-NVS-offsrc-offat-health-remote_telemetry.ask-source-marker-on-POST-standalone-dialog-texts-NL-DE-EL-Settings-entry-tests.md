---
id: TASK-3092
title: >-
  Remote telemetry opt-in: ask logic (NVS offsrc/offat, health
  remote_telemetry.ask, source marker on POST), standalone dialog, texts
  NL/DE/EL, Settings entry, tests
status: To Do
assignee: []
created_date: '2026-11-26T00:29:00Z'
updated_date: '2026-11-26T01:31:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1160000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (26 Nov 2026, via the coordinator): remote telemetry ships in dev/2.0.0 as an opt-in that is ASKED. Ask when the setting was never set (first start, also existing installs: standalone dialog, not only the wizard) or when the user switched it off manually in Settings and the firmware was flashed since (once per flash, offat = _VERSION_BUILD until Robert says otherwise). A No in the dialog is final (offsrc=1). Never on a board without PSRAM. What is sent is NOT changed; the text is made honest (OTGW-field-data/_comms/telemetry_optin_text.md, corrections of otgw-poc-dev 2026-11-26). Split: otgw-poc-dev firmware/REST/tests; otgw-webui the dialog and the NL/DE/EL packs. Do not start code before the remote telemetry proof (09:50 slot on .63) and Robert's separate yes for the dev push.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 NVS telemetry/offsrc (none/prompt/settings) and offat (build when switched off in Settings) exist; the decision is a pure function with a host test table (never set, off by prompt, off in Settings same build, off in Settings after a flash, on, no PSRAM) that is red on code without it
- [ ] #2 GET health remote_telemetry.ask is computed on the device; POST remotetelemetry carries a source marker (prompt|settings); the key is present in the GET emitter, the POST whitelist and the POST dispatch (REST round trip test)
- [ ] #3 A No in the dialog sets offsrc=prompt and the dialog never returns; a switch-off in Settings sets offsrc=settings and offat; switching on clears both
- [ ] #4 Standalone dialog in the web UI (otgw-webui) with the approved text in EN, NL, DE and EL, shown from health.ask, and the Settings > General entry stays
- [ ] #5 Bench on .63 with a flash between two builds: the dialog appears after a manual switch-off and a flash, not after a No in the dialog (otgw-bench-tester)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-26 02:3x otgw-poc-dev: state at the dream pause. Nothing started on this task (no code before the proof). Full state: OTGW-field-data/_comms/telemetry_state_0226.md. Merge branch lane-poc-merge 61607df14 local only; build slot 05:30; proof 09:50 on .63.
<!-- SECTION:NOTES:END -->
