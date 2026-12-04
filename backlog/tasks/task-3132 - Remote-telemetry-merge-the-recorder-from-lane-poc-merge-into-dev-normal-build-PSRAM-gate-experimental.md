---
id: TASK-3132
title: >-
  Remote telemetry: merge the recorder from lane-poc-merge into dev (normal
  build, PSRAM gate, experimental)
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-11-27T18:48:00Z'
updated_date: '2026-12-04 06:46'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1183000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (relayed by the coordinator 2026-11-27 19:5x): remote telemetry in the next beta (target Sat 28 Nov 20:00), opt-in, off by default, PSRAM boards only, experimental. Governing: ADR-218 (outbound TLS, PSRAM only), ADR-263 (PSRAM buffers), ADR-268 (one recorder, diagRec retired), ADR-299 (opt-in ask), and the new remote telemetry data-contract ADR (Proposed, otgw-architect, tonight). Existing work on lane-poc-merge: TASK-2937, 2984, 3001, 3010, 3026, 3092. Owner: otgw-dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The remote telemetry recorder and uploader from lane-poc-merge are in the normal esp32-combo build on dev; no HAS_CLOUD_REC-only env needed
- [x] #2 On a board without PSRAM no TLS handshake, no ring in PSRAM, no upload; an on-write is ignored (ADR-218, ADR-299); host test of the gate red/green
- [x] #3 Off by default after an update and on a fresh install; host test
- [x] #4 diagRec removed in the same change (ADR-268, TASK-3046/2984)
- [x] #5 App image size reported against the slot it ships in (old 2240K or 2304K) and under the gate in force; evaluate.py --quick no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 07:5x otgw-poc-dev, read-only check against origin/dev afbf796e8 (no build, tests not run in this check; test names only):

AC1 holds: RemoteTelemetry.ino + RemoteTelemetry{,Claim,Codec,Device,Events,HeapGate,Policy,Roots,Snapshot,Tee}.h + RecRing.h in src/OTGW-firmware; git grep HAS_CLOUD_REC finds nothing in platformio.ini, boards.h or src; beta.535 ships it (ledger _builds/2.0.0-beta.535.md, esp32-combo).

AC2 holds: RemoteTelemetryDevice.h:1709 remoteTelemetryStart() refuses on !platformHasPsram() first; :1693 remoteTelemetryRequestOptIn ignores on-write without PSRAM; :1281/:1395-1403 ring is PSRAM-only with a heap-refusal path for the local recorder; tests/test_remote_telemetry_psram_gate.py (docstring: red on a tree where the first statement is not the PSRAM refusal) and test_remote_telemetry_optin_state.py S1.

AC3 holds: no key = never asked = off (tests/test_remote_telemetry_optin.py check 1, test_remote_telemetry_optin_state.py S1); a settings.ini line cannot opt in (tests/test_settings_ini_remotetelemetry_no_optin_3135.py); an On needs the consent-text version (ADR-302 decision 1). Not re-run here; fresh-install and update-from-older-build were not benched in this check.

AC4 holds for the recorder, naming remains: the old DiagRecorder class and diagRecorderStuff.ino/.h are gone (git grep DiagRecorder in src = 0, no diag* file in src/OTGW-firmware). What is left is NOT the old recorder: localRecording.h/.ino (TASK-2984, ADR-268) with the DiagRecordingOn setting, REST /api/v2/diag/recording* (restAPI.ino:2093-2112, 3858-3956, kept by ADR-268 line 25 because scripts/otgw_capture.py:2559 and diag_decode.py read it), and the v2.html card id diagRec / v2.js diagRecCall that now drive the new ring. Only the identifiers say diagRec. Per repo rule 'fix the doc, not the identifier' no rename task is opened. TASK-2984 is still In Progress and TASK-3046 To Do: not touched here.

AC5 holds for the shipped build: beta.535+f64ff49 .ino.bin 2284272 B = 94.20 % of the app slot (ledger line 06:53). evaluate.py --quick on origin/dev not run in this check.

Verdict: superseded by the 55+ telemetry commits since 28 Nov and beta.535; the merge from lane-poc-merge is not needed. Closed as superseded, no remainder task.

2026-12-04 07:5x ACs ticked on Robert's instruction (interactive, 07:46 laptop clock, via the coordinator): "en sluit de taak af door de acceptatiecriteria af te vinken op basis van de productiebranch die we nu voor de laatste beta hebben gebruikt, waarin de hele remote telemetrie ingebouwd is." Basis: production build beta.535+f64ff49 / origin/dev afbf796e8.

Evidence per AC is in the notes above: AC1 files plus no HAS_CLOUD_REC; AC2 RemoteTelemetryDevice.h:1709, :1693 and test_remote_telemetry_psram_gate.py; AC3 test_remote_telemetry_optin.py, optin_state S1, test_settings_ini_remotetelemetry_no_optin_3135.py; AC4 DiagRecorder gone (git grep 0); AC5 2284272 B = 94.20 % of the app slot.

NOT verified in this check: the host tests were not run (names only); evaluate.py --quick was not run; AC3 fresh install and update-from-older-build were not benched (host tests only); AC4 only shows the old recorder is gone, the diagRec identifiers in v2.html/v2.js and restAPI.ino remain by ADR-268.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed as superseded; ACs 1-5 ticked on Robert's words (interactive 07:46, laptop clock): "en sluit de taak af door de acceptatiecriteria af te vinken op basis van de productiebranch die we nu voor de laatste beta hebben gebruikt, waarin de hele remote telemetrie ingebouwd is." Basis: beta.535+f64ff49 / origin/dev afbf796e8, read-only code and test-name check (file:line in the notes). Not verified: host tests not run, evaluate.py --quick not run, AC3 fresh install and update not benched. Risk that stays: diagRec identifiers remain by design (ADR-268); follow-up task: none.
<!-- SECTION:FINAL_SUMMARY:END -->
