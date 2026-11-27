---
id: TASK-3133
title: >-
  Remote telemetry: settings and REST (opt-in state, ask flag, consent version,
  deletion request)
status: To Do
assignee: []
created_date: '2026-11-27T18:53:00Z'
updated_date: '2026-11-27T19:44:00Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otgw-poc 2026-11-27 (lane-poc-priv): consent version, ADR-302 decision 1. NVS telemetry/consent_ver (u8, 0 = never) and consent_at (u32 unix s, 0 = unknown); firmware constant rtel::CONSENT_VER_CURRENT = 1 (RemoteTelemetryPolicy.h consent block). A Yes stores both; a switch-off keeps them; a Yes under an older version (or none) renews them without a restart of the state; the dialog asks again when opted in under another version (ask = askNow || askAgainForConsent); remoteTelemetryStart() sends nothing without the current version. POST remotetelemetry=1 needs consentVersion == current, else 400. health.remote_telemetry gains consent_ver, consent_at and state (off/connecting/connected/error). A No stays final (offsrc 1, unchanged, no separate declined key: ADR-299). Evidence: tests/test_remote_telemetry_optin_state.py compiles the real blocks: 22 tests, 8 new (C1-C5 scenarios, 5 consent mutants each red: store, ask-again, renew, any-version, post-without-version). Telemetry suites 43/43. Not verified: a full firmware compile, the web UI wiring, a bench run.
<!-- SECTION:NOTES:END -->
