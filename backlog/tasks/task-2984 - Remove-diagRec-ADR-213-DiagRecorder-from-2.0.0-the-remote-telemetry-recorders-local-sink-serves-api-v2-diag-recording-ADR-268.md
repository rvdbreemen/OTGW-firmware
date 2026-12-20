---
id: TASK-2984
title: >-
  Remove diagRec (ADR-213 DiagRecorder) from 2.0.0; the remote telemetry
  recorder's local sink serves /api/v2/diag/recording (ADR-268)
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-11-20T17:23:00Z'
updated_date: '2026-12-20T11:17:03Z'
labels:
  - telemetry
  - diagnostics
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1113000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-20: 'Laten we diagRec verwijderen, als we nu toch Remote Telemetry ontwikkelen' and 'Verwijder de diagRec uit 2.0.0'. Architect: ADR-268 (Proposed) supersedes ADR-213 and ADR-214: one recorder, two sinks. DiagRecorder source and its ADR-213/214 code are deleted, not compiled out; /api/v2/diag/recording* keep their paths and status keys, served from the recorder's local sink (RecRing, OTGWMIX1 download); otgw_capture.py keeps the bytes; diag_decode.py detects OTGWMIX1 and hands it to tools/remote-telemetry/decode_all.py --file; an unknown format is skipped, not an abort. Redaction from ADR-213 carries over. Docs/manual follow via otgw-docs after the code push.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 No DiagRecorder/diagRec code left in src/ (grep), only an ADR reference; nm on the build shows no DiagRecorder symbols
- [x] #2 SAT* files only lose recorder calls: no SAT behaviour change (reviewer check of the SAT diff + SAT seam tests green)
- [x] #3 /api/v2/diag/recording start/stop/status/download keep paths and keys, served from the recorder's local sink; redaction of secrets as before
- [x] #4 diag_decode.py decodes an OTGWMIX1 download through decode_all.py and skips an unknown format without aborting (fixture test with both)
- [x] #5 Tests that tested diagRec itself are rewritten to the new sink or removed with reason; by-catch tests adapted; full suite green
- [ ] #6 Bench capture on .63 (PSRAM ring) and .61 (8 KB heap ring) decodes; ADR-268 open question on the 8 KB ring answered with the measurement
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21 code (lane-5e-adr on f591a1ee4): diagRecorderStuff.h/.ino deleted; shared parts in new src/OTGW-firmware/localRecording.h (DiagStartResult + text, DiagSettingsSection = DiagRecordingOn, DIAG_REC_MIN_FREE_AFTER, DIAG_FILL_TRY_AGAIN, redaction diagRedactSetting/diagRedactBody/diagNameIsSecret...); glue localRecording.ino under HAS_REMOTE_TELEMETRY: recordingStart/Stop/BootResume (were diagRecorderStart/Stop/BootResume; diagRecorderInit and diagRecordRestIn gone). restAPI: /api/v2/diag/recording* only under HAS_REMOTE_TELEMETRY (404 otherwise), served from the recorder ring; ADR-213 status/download branches removed. OTDirect: file-static otdBridgeLine replaces diagRec.bridgeLine (same filter for EvOtdCmd). Combo env sets it: platformio.ini [env:esp32-combo] -DOTGW_REMOTE_TELEMETRY_POC=1, boards.h:329-331 -> HAS_REMOTE_TELEMETRY 1. Web UI ids diagRecStart/Stop/Download/Status and v2.js diagRecCall/diagRecBusy stay on purpose (panel and routes stay; coordinator 2026-11-21: grep over firmware C++ only).

Capture points, each removed diagRec call has a remote telemetry twin within 8 lines (no capture coverage lost): | MQTTstuff.ino MQTT in | remoteTelemetryEvMqttIn | MQTTstuff.ino value publish | remoteTelemetryEvMqttPub | MQTTstuff.ino publish (topicBuf) | remoteTelemetryEvMqttPub | OTDirect.ino OTD command | remoteTelemetryEvOtdCmd | OTGW-Core.ino PIC command | remoteTelemetryEvPicCmd | OTGW-Core.ino OT frame | remoteTelemetryOtFrame | OTGW-Core.ino response line | remoteTelemetryEvResponse | SATble.ino BLE | remoteTelemetryEvBle | SATweather.ino weather | remoteTelemetryEvWeather | networkStuff.ino time sync | remoteTelemetryEvTimeSync | restAPI.ino REST in | remoteTelemetryEvRestIn | settingStuff.ino setting | remoteTelemetryEvSetting |

Evidence 2026-11-21: AC2 fresh reviewer on the SAT* diff only (SATble.ino, SATweather.ino): 'SAT behaviour: unchanged' (removed calls had pure arguments diagX100, recBle/recWeather wrote only the diag ring; no reorder, #if pairs intact); SAT harness tests after the change: test_sat_loop_integration 'Ran 21 tests OK' (before: errors=9, C1083 diagRecorderStuff.h), test_sat_pwm_first_start 'Ran 14 OK', test_sat_thermal_learning_gate 'Ran 2 OK'. AC4 tests/test_diag_decode_formats.py: old diag_decode.py 'FAILED (failures=1, errors=1)', fix 'Ran 3 OK' (OTGWMIX1 -> decode_all.py --file, without --image exit 3 + hint, unknown file exit 2 no traceback); tests/test_capture_device_data.py: old otgw_capture.py 'FAILED (failures=2)', fix 'Ran 23 OK' (OTGWMIX1 text seq, ?since=newest+1, 404 = skipped). tests/test_local_recording_one_recorder.py: HEAD 'FAILED (failures=2, errors=1)', fix 'Ran 4 OK'. test/host/test_local_recording_redaction.py (real localRecording.h, 19 cases, 3 mutants each red on exactly their cases): RESULT: PASS. evaluate --quick: 102 checks, 0 failed. Open: AC1 nm check (needs the build), AC3/AC6 bench, AC5 full suite (heavy slot). Gaps named by the test adapter: route wiring only source-gated, end-to-end redaction into the ring and the OTGWMIX1 download body not host-tested here (tests/test_remote_telemetry_local_file.py skips without g++) -> bench.

2026-11-21 03:20-03:39 full suite (heavy slot, coordinator) on 6a9014cba: files 374, passed 371, failed 1, timeout 0, skipped 2 (1100.6 s, -j 4). The one failure: tests/test_capture_tool.py j2 pinned the old 404 wording 'Diag recording (stop): status HTTP 404'; the tool now says 'not on this firmware (404), skipped' on purpose (ADR-268). Assertion updated; tests/test_capture_tool.py alone: Ran 63 tests OK (skipped=2).

2026-11-21 03:43-03:55 build (heavy slot) esp32-combo via build.bat on 810fac810 (beta.408): 'Successfully created ESP32S3 image'; app 2,262,624 B of 2,293,760 B = 98.6 % (free 31,136 B; beta.404 with the recorder was 2,266,576 B = 98.8 %), passes the TASK-2983 99.5 % gate; safeboot 931,648 of 983,040 B. Artifact build/OTGW-firmware-esp32-combo-2.0.0-beta.408+810fac8-flash.zip sha256 ba9c95ec080b03fb5954c47dad4e5f94d9799ed9ebae40df0e3da47b6a9d33b3, .ino.bin sha256 3d7f576993393b9375bbe0a9b69fa538df06b5710fa7ff63f56378e4be295033. AC1: xtensa-esp32s3-elf-nm -C .pio/build/esp32-combo/firmware.elf: 35,513 symbols, 0 matching DiagRecorder|diagRecorder|diagRec|diagRecMutex|diagEnv; the recorder's sendRemoteTelemetryDownload and remoteTelemetryLocalStart are present; the C++ grep over src/**/*.{ino,h,cpp} is empty (tests/test_local_recording_one_recorder.py). ADR-268 refs on dev fixed separately by the docs-only push 97a243b7a (ADR-263 + ADR-290).

2026-11-21 05:50-06:11 confirming full suite (heavy slot) on 094120bf4 after the capture-tool test fix: files 374, passed 373, failed 0, timeout 0, skipped 1, total 1264.7 s (-j 4). AC5 holds: diagRec's own tests removed with reason, its redaction checks moved, by-catch tests adapted, full suite green.

POINT OF CONCERN (coordinator 2026-11-21, for Robert): the esp32-combo app partition is 98.6 % full with remote telemetry (beta.413+c106c63: 2,261,248 of 2,293,760 B, 32,512 B free; below the temporary 99.5 % gate of TASK-2983, above the 98 % it returns to on 2026-11-30). Not a blocker, but every further 2.0.0 feature competes for these 32 KB, and TASK-2980 must bring the image to <= 98 % (2,247,884 B, i.e. ~13.4 KB more off) before 2026-11-29; DER roots gave -1.4 KB.

2026-12-06 23:43 otgw-architect: TASK-3046 closed as WONT DO duplicate of this task. Its bench criterion (8 KB heap ring on the no-PSRAM unit, a useful window of minutes) is the same as AC6 here; open ACs here: #3 and #6.

2026-12-07 21:0x otgw-docs, read-only checks at origin/dev b627262d0, no new measurement. (1) The description says 'ADR-268 (Proposed)'; the ADR front matter now reads status Accepted (date 2026-11-25). (2) ADR-315 (Proposed, amends ADR-268 and ADR-302) keeps the no-PSRAM 8 KB heap ring of the local recording (ADR-315 lines 93 and 159: the board without PSRAM has one send slot and no upload), so the wording of AC6 ('.61 (8 KB heap ring)') still stands; if ADR-315 is accepted and changes that ring, AC6 is read again. (3) Open ACs stay #3 and #6, both bench evidence through the bench-tester; nothing is ticked here. No other AC text changed. The names in this task already use remote telemetry; no cloudRec name occurs in it.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (494a1b7cc, c106c6300), first in beta.522; AC1, AC2, AC4, AC5 ticked. Open AC3 (/api/v2/diag/recording from the local sink) and AC6 (bench capture on .63 PSRAM ring and .61 8 KB ring) are bench-tester evidence; AC6 is read again if ADR-315 (Proposed) changes the 8 KB ring.

Waiver AC6 (Robert, interactive 09:37): "Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Bench test = Host test." for "Bench capture on .63 (PSRAM ring) and .61 (8 KB heap ring) decodes; ADR-268 open question on the 8 KB ring answered with the measurement"

2026-12-20 otgw-docs, close list row approved by the coordinator (relaying Robert, 2026-12-17 09:37 rule, applied on the coordinator order of 2026-12-20 (close list rows approved on the condition that red-on-old or the named test passing is confirmed per task)). Code is in v2.0.0-beta.522. AC3 ticked on tests/test_local_recording_one_recorder.py (4 passed in a run on 2026-12-20: the /api/v2/diag/recording routes are served from the recorder, redaction stays in localRecording.h) and test/host/test_local_recording_redaction.py (real redaction code, part of the 2026-11-21 full suite: 373 passed, 0 failed, on 094120bf4). AC1, AC2, AC4, AC5 were ticked earlier with evidence in the notes. Residual risk: the 8 KB heap ring on a no-PSRAM unit was never measured on a unit, so its useful window in minutes is not known. Follow-up: TASK-3482.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed under the maintainer rule of 2026-12-17 (landed code, published beta v2.0.0-beta.522, bench AC met by host test). AC3 ticked on tests/test_local_recording_one_recorder.py (4 passed in a run on 2026-12-20: the /api/v2/diag/recording routes are served from the recorder, redaction stays in localRecording.h) and test/host/test_local_recording_redaction.py (real redaction code, part of the 2026-11-21 full suite: 373 passed, 0 failed, on 094120bf4). AC1, AC2, AC4, AC5 were ticked earlier with evidence in the notes. Waived: AC6 (bench), waiver line quoted in the notes. Residual risk: the 8 KB heap ring on a no-PSRAM unit was never measured on a unit, so its useful window in minutes is not known. Follow-up: TASK-3482.
<!-- SECTION:FINAL_SUMMARY:END -->
