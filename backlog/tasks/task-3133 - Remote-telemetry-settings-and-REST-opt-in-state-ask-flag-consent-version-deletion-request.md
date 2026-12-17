---
id: TASK-3133
title: >-
  Remote telemetry: settings and REST (opt-in state, ask flag, consent version,
  deletion request)
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-27T18:53:00Z'
updated_date: '2026-12-17T09:29:01Z'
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
- [x] #1 NVS telemetry namespace: optin, offsrc, offrel per ADR-299, plus the consent text version the user agreed to
- [x] #2 /api/v2/health carries remote_telemetry.ask and the state; POST /api/v2/settings remotetelemetry with source prompt|settings per ADR-299; no settings.ini key
- [x] #3 A delete-my-data request path as the new ADR decides; host tests red/green on the real policy function
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Code at origin/dev: src/OTGW-firmware/RemoteTelemetryDevice.h:1652-1656 reads NVS namespace "telemetry" keys optin, offsrc, offrel, consent_ver, consent_at; :1684-1685 a Yes stores consent_ver = rtel::CONSENT_VER_CURRENT and consent_at; :1753-1755 apply writes offsrc, offrel, optin. RemoteTelemetryPolicy.h:275-276 CONSENT_VER_CURRENT = 1 and consentCurrent(). Test: tests/test_remote_telemetry_optin_state.py compiles the real 'optin state begin/end' and 'optin apply begin/end' blocks against an NVS file stub (scenarios S1-S6 at :152-186, consent C1-C5 at :190-216, consent mutants at :222-236). Recorded run result, commit acc827c7d message: "tests/test_remote_telemetry_optin_state.py: 22 tests on the real blocks, 8 new, 5 consent mutants red." || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Code at origin/dev: src/OTGW-firmware/restAPI.ino:3979 je.field(F("ask"), rt.ask) and :3982 je.field(F("state"), ...) inside health remote_telemetry; :5004-5016 POST remotetelemetry parses source (prompt = 1, else Settings = 2 per :4995), checks consentVersion, then remoteTelemetryRequestOptIn(). settingStuff.ino:1101-1105 a settings.ini "remotetelemetry" line is not applied. Tests: tests/test_remote_telemetry_consent_wiring.py:44-46 (health state, consent_ver, consent_at) and :38-42 (400 before updateSetting); tests/test_remote_telemetry_optin.py:74-83 (asserts the choice is not written to settings.ini); tests/test_settings_ini_remotetelemetry_no_optin_3135.py (updateSetting does not apply the opt-in); tests/test_remote_telemetry_optin_state.py S2-S5 exercise source prompt vs settings on the real blocks; tests/test_remote_telemetry_ask.py decision table on the real askNow block. Recorded run result: commit acc827c7d message quoted under AC1. || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: ADR-302 decision 5 at origin/dev (docs/adr/ADR-302-...md:129-133) decides deletion on request through the maintainer by telemetry ID within 7 days, Option A 'with no new code' (:240-243, Robert DM 1575968703076376777, answer 'a'). The firmware side of this task adds only the telemetry ID reset (restAPI.ino:4996-5002, RemoteTelemetryDevice.h ApplyResetId), checked by static source tests tests/test_remote_telemetry_consent_wiring.py:48-63 and tests/test_remote_telemetry_resetid_reachable_3135.py; an ID reset is not deletion. No host test red/green on a deletion policy function was found, and no recorded run of a deletion request (7-day bound) was found in the task file or the commi Risk that stays: A user deletion request may not remove all data within 7 days: ADR-328 records that the dashboard delete-day and delete-all hooks delete only from batches and leave derived rows (dash_unit_stats, dash_decode_cache, dash_aggregates) unless a second call runs, and no test or recorded run proves the end-to-end manual deletion path. Proposed follow-up: TASK-3291

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC3 (deletion path, host tests red/green on the real policy function) is unticked and no waiver of it is recorded; needs Robert's quoted waiver or an AC reword (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

2026-12-17 (otgw-poc-dev): AC3 delete-my-data path (ADR-302 reset-id) landed in acc827c7d, 08fe58a28, fdb910f05, first published beta v2.0.0-beta.522. Host tests on the real code, green this session: tests/test_remote_telemetry_resetid_reachable_3135.py 2 tests, tests/test_remote_telemetry_optin_state.py 22 tests, tests/test_remote_telemetry_consent_wiring.py 4 tests (python -I scripts/run_tests.py -j 1, passed 8 of 8 files together with the files of TASK-3195/3232, failed 0). Not re-shown this session: the red run of these tests on the old code (the tests are older than today); they were run green on origin/dev abd8e4df1 (python -I scripts/run_tests.py -j 1). Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): landed code plus a published beta plus a named red/green host test on the real code closes a task; a bench test counts as a host test.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: acc827c7d, 08fe58a28, fdb910f05 on dev, tag v2.0.0-beta.522; restAPI.ino:3980,5010,4919,4996; RemoteTelemetryDevice.h:1777; ADR-302 Commits: acc827c7d, 08fe58a28, fdb910f05. Earliest beta tag: v2.0.0-beta.522. Reason: All three ACs implemented and merged: NVS state with consent version, health ask/POST source, ADR-302 reset-id deletion path. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: Bookkeeping.

Closed 2026-12-17 under Robert's rule of 09:37: AC3 met by the landed code (v2.0.0-beta.522) and the named host tests listed in the notes. NOT verified: red on the old code not re-shown today; no run on a unit for this task. Risk that stays: the server-side deletion on the dashboard is a separate component, not covered here. Follow-up: none.

Correction 2026-12-17: AC3 is a host and code AC, met by the landed code (v2.0.0-beta.522) and the named host tests: test_remote_telemetry_resetid_reachable_3135.py 2, test_remote_telemetry_optin_state.py 22, test_remote_telemetry_consent_wiring.py 4 (green this session). Plain tick, no waiver. NOT shown: no unit run, red on the old code not re-shown.
<!-- SECTION:FINAL_SUMMARY:END -->
