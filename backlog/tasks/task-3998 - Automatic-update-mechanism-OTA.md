---
id: TASK-3998
title: Automatic update mechanism (OTA)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-31T08:38:00Z'
updated_date: '2026-12-31T19:25:37Z'
field_updated_at:
  status: '2026-12-31T19:25:37.248Z'
  assignee: '2026-12-31T19:25:37.248Z'
  content: '2026-12-31T19:25:37.248Z'
labels:
  - needs-maintainer-ok
milestone: '2.2'
dependencies: []
priority: medium
workflow_history:
  - at: '2026-12-31T19:25:37Z'
    from: To Do
    status: Done
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Idea of Robert (DM 1588111555369767059, 2026-12-31 09:37 local: 'Idea: can we do an automatic update mechanism?'). No instruction; assess after 2.0.3. Scope to assess: opt-in default off; release channel/version check; integrity/signing; no inbound HTTPS/WSS; outbound TLS only on PSRAM (ADR-218); security/rollback; testability. Needs an ADR (architecture/security/new mechanism). Milestone 2.2. Do not build now.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Assessment (architect) after 2.0.3 recorded in this task.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 09:04 Robert (via OMP-Coordinator): first a plan + analysis + research into existing OTA/auto-update mechanisms for comparable ESP32 firmware. Scope is research/plan, no build. Deliverables: plan, analysis, research. Milestone 2.2 / needs-maintainer-ok stays. Claude-architect delivers OTGW-field-data/_comms/auto-update-assessment-20261231.md.

2026-12-31 09:11 assessment v2 in _comms/auto-update-assessment-20261231.md (Claude-architect, 9 projects: EMS-ESP/Tasmota/ESPHome/Zigbee2MQTT etc.; EMS-ESP only reports); 4MB one app slot -> no rollback, signing needed; advice: first signed releases, then option B (update helper on a computer on the own network, default off, stable only), option C after a bench test; nothing unattended before TASK-3994. Question to Robert is Q44 after 2.0.3 (not now); AC1 still open.

2026-12-31 09:17 assessment v2 is in but misses the research into existing OTA/auto-update mechanisms for comparable ESP32 firmware (Robert's request); Claude-architect is adding it now. Assessment + research live in _comms/auto-update-assessment-20261231.md; open questions to Robert only after 2.0.3/Q40-Q41; no build.

2026-12-31 09:23 assessment v3 in _comms/auto-update-assessment-20261231.md: research 9 projects (links/versions/TLS numbers, HTTPUpdate/ArduinoOTA); open points: TLS in the updater does not fit (51.392 B free vs ~103.700 B needed, calculated), OTGW32 relay falls off during the updater (without the relay directly; relay optional, firmware cannot see it) = condition; advice: signed releases, then B, bench test before C, nothing unattended before TASK-3994. Question A/B/C = Q44 to Robert after Q40/Q42/Q43; AC1 after 2.0.3.

2026-12-31 10:16 Q44=A (Robert): keep the current 'report and click in the browser'; no auto-updater/helper; research done, AC1 after 2.0.3, no build.

2026-12-31 20:25 Claude-architect: AC1 closed on the order of OMP-Coordinator. 'After 2.0.3' holds: the tag v2.0.3 exists and BlueFlame reported the GitHub release of 16:04 UTC (DM 1588229017851527238). Assessment: OTGW-field-data/_comms/auto-update-assessment-20261231.md (version 3, a local file). Robert's answer, read in his own DM 1588135249177485426 (11:02 local): 'Q44. A houden zoals het nu is. Oftewel Melden en klik in browser.'
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the assessment is in OTGW-field-data/_comms/auto-update-assessment-20261231.md (version 3, a local file: our code and ADRs, nine other projects, three options); its result is in the notes of this task. It was closed after v2.0.3 (tag present, GitHub release of 2026-12-31 16:04 UTC reported by BlueFlame). Decision of Robert, DM 1588135249177485426: 'Q44. A houden zoals het nu is. Oftewel Melden en klik in browser.' So the browser keeps reporting a new version and the user clicks. No automatic updater, no helper on a computer, no ADR and no code. Not verified: read and calculated only; nothing was built, flashed or tested. Follow-up task: none. If the idea comes back, the assessment advises signed releases first, and nothing unattended before TASK-3994.
<!-- SECTION:FINAL_SUMMARY:END -->
