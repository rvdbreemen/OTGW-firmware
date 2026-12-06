---
id: TASK-3027
title: >-
  Web UI: the disabled remote-telemetry switch on a no-PSRAM board shows checked
  and cannot be switched off
status: Done
assignee: []
created_date: '2026-11-22T02:21:00Z'
updated_date: '2026-12-06T22:21:57Z'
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

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 38b269b9f on origin/dev, first in v2.0.0-beta.535; v2.js:4914 remotetelemetry in SET_HIDE_ROW; rtelCard shows only no_psram text (TASK-3214) Commits: 38b269b9f. Earliest beta tag: v2.0.0-beta.535. Reason: The disabled checked switch no longer appears: the Settings row is hidden and the no-PSRAM card shows only the reason. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
