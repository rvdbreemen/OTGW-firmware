---
id: TASK-3133
title: >-
  Remote telemetry: settings and REST (opt-in state, ask flag, consent version,
  deletion request)
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-27T18:53:00Z'
updated_date: '2026-12-06T22:22:53Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1184000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (relayed by the coordinator 2026-11-27 19:5x): remote telemetry in the next beta (target Sat 28 Nov 20:00), opt-in, off by default, PSRAM boards only, experimental. Governing: ADR-218 (outbound TLS, PSRAM only), ADR-263 (PSRAM buffers), ADR-268 (one recorder, diagRec retired), ADR-299 (opt-in ask), and the new remote telemetry data-contract ADR (Proposed, otgw-architect, tonight). Existing work on lane-poc-merge: TASK-2937, 2984, 3001, 3010, 3026, 3092. Owner: otgw-poc-dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 NVS telemetry namespace: optin, offsrc, offrel per ADR-299, plus the consent text version the user agreed to
- [ ] #2 /api/v2/health carries remote_telemetry.ask and the state; POST /api/v2/settings remotetelemetry with source prompt|settings per ADR-299; no settings.ini key
- [ ] #3 A delete-my-data request path as the new ADR decides; host tests red/green on the real policy function
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: acc827c7d, 08fe58a28, fdb910f05 on dev, tag v2.0.0-beta.522; restAPI.ino:3980,5010,4919,4996; RemoteTelemetryDevice.h:1777; ADR-302 Commits: acc827c7d, 08fe58a28, fdb910f05. Earliest beta tag: v2.0.0-beta.522. Reason: All three ACs implemented and merged: NVS state with consent version, health ask/POST source, ADR-302 reset-id deletion path. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: Bookkeeping.
<!-- SECTION:FINAL_SUMMARY:END -->
