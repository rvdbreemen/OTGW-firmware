---
id: TASK-3350
title: >-
  Boards without PSRAM: remote telemetry and the local recorder say plainly they
  are unavailable (UI notice, no 200 echo of true on POST remotetelemetry,
  recording start names the missing PSRAM)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T05:11:08Z'
updated_date: '2026-12-10T05:37:13Z'
labels:
  - remote-telemetry
  - webui
  - rest-api
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1304000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided by DM (id 1580451409982136403, answer A to DM 1580375207972044932, relayed by the coordinator 2026-12-10 06:09): on OTGW32 (no PSRAM) remote telemetry and the local recorder stay unavailable as built. The product must say so instead of failing quietly. Bench evidence on .76 (OTGW-field-data/bench-76/2026-12-10_remote_telemetry_test/): POST remotetelemetry true with the right consentVersion answers HTTP 200 and echoes true while the settings read-back stays false (post_2b.json, settings_after_post.json); POST /api/v2/diag/recording/start answers refused with only the 5120 B heap reason (rec_start.json).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The web UI shows on boards without PSRAM that remote telemetry and the local recorder are not available on this board (plain text, no vendor or sales wording, en plus nl/de/el through the translate path, rtel strings follow the architect note: not under ADR-309, not in the consent dialog); the toggle and the recorder Start button are disabled instead of silently reverting
- [x] #2 POST /api/v2/settings with remotetelemetry true on a board without PSRAM no longer answers HTTP 200 echoing true while the read-back stays false: it answers an explicit error (409, like satbleenable at restAPI.ino:5017 under ADR-257); the choice and its citation of restAPI.ino:5035-5044 and RemoteTelemetryDevice.h:1693-1709 are in the task notes
- [x] #3 /api/v2/diag/recording/start on a board without PSRAM keeps its refusal but the reason names the missing PSRAM, not only the 5120 B heap rule (localRecording.h:40, diagStartReasonText)
- [x] #4 Red-first host tests: the same checks fail on the old code and pass on the fix (REST answer, refusal reason, UI state), run against the real code paths
- [x] #5 Bench run on .76 requested through the coordinator (bench-tester), evidence as a line in the build ledger OTGW-field-data/_builds/<build>.md
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (no code before the coordinator confirms). Current code, opened this session at origin/dev a16d81378: (1) restAPI.ino:5035-5044: field remotetelemetry checks consentVersion, calls remoteTelemetryRequestOptIn(EVALBOOLEAN(newValue), source) and then ALWAYS webSend(200, body) = echoes the posted body; RemoteTelemetryDevice.h:1706-1709 remoteTelemetryRequestOptIn returns silently when on && !platformHasPsram(), so the setting stays false. (2) localRecording.h:29-36 DiagStartResult has OK, ALREADY, REFUSED_HEAP, REFUSED_ALLOC and diagStartReasonText gives 'free heap would drop below 5120 B'; restAPI.ino:4145-4152 sendDiagRecordingControl returns HTTP 200 ok:false result refused with that text. (3) v2.js:10346-10356 rtelCard() already shows rtel.no_psram and no switch when r.psram===false (TASK-3214); the recorder card (v2.js:6742-6772 renderDiagRec, button diagRecStart in v2.html:848) has no PSRAM check, it shows 'Refused: free heap would drop below 5120 B' and leaves Start enabled. Approach: (A) REST: in the remotetelemetry branch, before remoteTelemetryRequestOptIn, if EVALBOOLEAN(newValue) && !platformHasPsram() answer 409 {error: remote telemetry needs a board with PSRAM} and return; an Off stays 200. Same pattern as satbleenable at restAPI.ino:5017 (ADR-257); recommendation: 409 over a 200 with the honest value because the client asked for a state the board cannot reach and ADR-257 already set that precedent. (B) Recorder: add DIAG_REFUSED_NO_PSRAM (value 4) returned by remoteTelemetryLocalStart when !platformHasPsram() before the heap rule, text 'needs a board with PSRAM (this board has none)'; status keeps psram:false. This only changes the reason word: the refusal rule itself stays as built (Robert: unavailable as built); the heap-ring branch of ADR-213/268 is not enabled or removed here. If the heap rule can still allow a start on a no-PSRAM board with enough heap, that is a behaviour question I will report, not change. (C) UI: renderDiagRec disables diagRecStart and shows t('sensors.rec_needs_psram') when the status has psram:false; rtelCard keeps its note (no_psram text is extended to also name the local recorder, or the recorder note is a second key, decide at implementation), add a disabled-switch variant only if the card must show a switch; new keys sensors.rec_needs_psram (and any changed rtel.no_psram) in en and nl/de/el via the translate_webui_otgw-firmware skill (sync mode), not in ADR-309 or the consent dialog. (D) Tests red-first: host test that compiles the real REST branch and the real start path (pattern of tests/test_ble_nopsram_refuse.py) failing on a712e old code; webui test one file per node --test call for the Start button state. (E) Gates: evaluate.py --quick, own prerelease bump via bin/bump-prerelease.sh, esp32-combo build through build.bat, then the coordinator requests the bench run on .76 from the bench-tester; local commits only, no push before the coordinator slot. ADR context (adr-kit, this session): ADR-302 and ADR-299 (opt-in and PSRAM gate), ADR-268 (local recorder is the telemetry ring), ADR-257 (no-PSRAM refusal precedent, 409), ADR-263 (PSRAM buffers), ADR-315 Proposed (one PSRAM ring). No conflict found; no new ADR needed (error code and a refusal reason, within existing patterns). Not verified yet: whether the web UI also hides the settings row on no-PSRAM units in every language state, and the real behaviour on .76 after the fix.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence base: OTGW-field-data/bench-76/2026-12-10_remote_telemetry_test/ (post_2a.json: 400 without consentVersion; post_2b.json: 200 echo true with consentVersion 1; settings_before/after_post/after_all: remotetelemetry value false; rec_start.json: refused, reason 'free heap would drop below 5120 B', psram false, ring_blocks 0). Decision: Robert, DM id 1580451409982136403 (answer A), relayed by the OTGW Coordinator 2026-12-10 06:09. Typo to fix in the plan text: the red-first run is against old code a16d81378 (origin/dev).

Correction: the plan text says 'a712e old code'; the old code is origin/dev a16d81378. Implemented per the coordinator approval (06:14): (A) restAPI.ino remotetelemetry branch answers 409 {error} for On without platformHasPsram(), before the consent check; Off unchanged. (B) DIAG_REFUSED_NO_PSRAM = 4 (localRecording.h) returned by remoteTelemetryLocalStart() where the no-PSRAM heap rule refused before (RemoteTelemetryDevice.h:1410); the rule itself is unchanged, only the result and reason word change. Nuance to report: a no-PSRAM board whose heap would pass the rule can still start a heap ring over REST (TASK-3026/ADR-213 branch kept as built); the web UI disables Start on psram:false regardless. (C) v2.js renderDiagRec: status text sensors.rec_needs_psram and Start disabled when the status has psram:false and no recording runs. The rtel card keeps its TASK-3214 note (no switch on no-PSRAM boards). Translations: en is in v2.js; nl/de/el are hand-written fallbacks by the glossary (i18n/nl|de|el.json key sensors.rec_needs_psram), NOT skill-reviewed: the translate workflow of the webui lane was running, so no second workflow was started; a translate_webui sync run should review them.

Evidence (this session, lane/task-3253-solo on origin/dev a16d81378): tests/test_rtel_nopsram_unavailable.py (new, 4 tests) on the OLD code: 3 failed (start result 2 not 4; reason 'free heap would drop below 5120 B' without PSRAM; REST branch has no 409), control test 3 (PSRAM board starts) passed; on the fix: OK 4/4. Compiled real remoteTelemetryLocalStart() and diagStartReasonText(); the REST check is a source check of the branch (a host build cannot run the web server), bench .76 must show the real 409. tests/test_remote_telemetry_local_start_leak.py updated (enum gets DIAG_REFUSED_NO_PSRAM, case d expects 4): OK. tests/webui/diag-recording-controls.test.mjs: the old no-PSRAM test (Start then Stop warning) replaced by 'Start is disabled and the status says unavailable'; with OTGW_DATA_DIR at the old data/ it FAILS (17.9 s timeout), on the fix 3/3 pass. remote-telemetry-ui and i18n-telemetry-consent-sync webui tests: 10/10 each, one file per call. python evaluate.py --quick: 112 checks, 105 passed, 0 failed, 0 warnings. Not verified: build, bench .76 (real 409 answer, UI on the OTGW32, recorder refusal text), the nl/de/el wording by a reviewer.

Bench-tester 06:36: .76 (OTGW32, no PSRAM) flashed with 2.0.0-beta.582+b0f20d6 over OTA 06:27-06:28; REST 409 (with and without consentVersion), recorder refusal names PSRAM, UI card and disabled Start in en/nl/de/el, bootcount 1490 = flash+2 after 6 min, no crashlog, settings diff empty. Evidence: OTGW-field-data/_builds/2.0.0-beta.582+b0f20d6.md and OTGW-field-data/bench-76/2026-12-10_582_b0f20d6/. Open point (not part of the ACs): REST 503 counters on .76 after page loads, see the ledger note.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Boards without PSRAM now say plainly that remote telemetry and the recorder are unavailable. Code b0f20d6eb (beta.582): restAPI.ino answers 409 for remotetelemetry true without PSRAM (before the consent check, Off stays 200; precedent satbleenable, ADR-257); DIAG_REFUSED_NO_PSRAM=4 with a reason naming PSRAM (localRecording.h, RemoteTelemetryDevice.h:1410); v2.js disables Start and shows sensors.rec_needs_psram when the status has psram:false; nl/de/el are hand-written fallbacks, not skill-reviewed (de reworded after the bench-tester remark). Evidence per AC: AC1 UI en/nl/de/el screenshots and checks by the bench-tester on .76 (bench-76/2026-12-10_582_b0f20d6/ui, ledger 2.0.0-beta.582+b0f20d6.md); AC2 .76 POST true with and without consentVersion gives 409, false gives 200, read-back false (post_on_*.json, post_off.json); AC3 .76 recording/start reason names PSRAM (rec_start.json); AC4 red on old code (3 of 4, webui test red on old data) and green on the fix, host runs this session; AC5 bench .76 06:27-06:36, settings diff empty 169/169, bootcount flash+2 after 6 min, no crashlog. Not verified: REST 409 by a host test beyond a source check (bench shows it); nl/de/el wording by a reviewer; heap-ring start over REST on a no-PSRAM board with enough heap stays as built (TASK-3026/ADR-213), hard closing is a separate decision for Robert; open point from the bench-tester, hd_rest_503 28 after about 8 rapid headless page loads on .76, not shown to be caused by this build. Status stays In Progress until the push.
<!-- SECTION:FINAL_SUMMARY:END -->
