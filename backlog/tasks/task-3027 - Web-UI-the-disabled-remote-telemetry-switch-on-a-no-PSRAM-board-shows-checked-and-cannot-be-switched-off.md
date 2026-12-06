---
id: TASK-3027
title: >-
  Web UI: the disabled remote-telemetry switch on a no-PSRAM board shows checked
  and cannot be switched off
status: Done
assignee: []
created_date: '2026-11-22T02:21:00Z'
updated_date: '2026-12-06T23:31:04Z'
labels:
  - remote-telemetry
  - webui
dependencies: []
priority: low
ordinal: 1128000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .61 (no PSRAM), 2.0.0-beta.425+bbb803c, 2026-11-22 (otgw-bench-tester, OTGW-field-data/bench-otgw32/2026-11-22_telemetry-part1-bbb803c/tel1-ui3-61): when remotetelemetry is true (set through REST), Settings > General shows the switch disabled AND checked; the user cannot turn it off in the UI. The firmware keeps it off (no PSRAM), so nothing is sent, but the stored setting stays true.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On a board without PSRAM a stored remotetelemetry=true can be switched off in the UI (or is shown unchecked and stored false), checked in the browser on .61
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a browser check on .61 and a code path that clears or shows unchecked a stored true. Found: commit 38b269b9f (TASK-3214 G3/G4) makes rtelCard return title plus rtel.no_psram only on psram===false, and origin/dev src/OTGW-firmware/data/v2.js:4914 puts remotetelemetry in SET_HIDE_ROW, so the switch is hidden, not switched off or stored false. The only screenshots are of a fake device on 127.0.0.1 (docs/evidence/task-3214-ac2/, TASK-3214 notes: 'NOT verified ... a real board without PSRAM'). No .61 browser check found in task notes, commits or OTGW-field-data. OTGW-field-data/_comms/beta_next_2026-12-04/release_body_535.md:68 says verbatim: 'The card now shows only the reason there  Risk that stays: A no-PSRAM unit with a stored opt-in keeps remotetelemetry=true in NVS and may still report optin=1 in /api/v2/health and GET settings (TASK-3214 G2); the user has no UI way to clear it, and if the unit's NVS moves to a PSRAM board it would upload without a fresh choice. The hidden-card UI was never seen on a real no-PSRAM unit such as .61. Proposed follow-up: TASK-3214 (In Progress: AC1 stale opt-in ignored, AC3 bench on a no-PSRAM unit); TASK-3138 (To Do, bench proof on .76 no-PSRAM)
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 38b269b9f on origin/dev, first in v2.0.0-beta.535; v2.js:4914 remotetelemetry in SET_HIDE_ROW; rtelCard shows only no_psram text (TASK-3214) Commits: 38b269b9f. Earliest beta tag: v2.0.0-beta.535. Reason: The disabled checked switch no longer appears: the Settings row is hidden and the no-PSRAM card shows only the reason. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
