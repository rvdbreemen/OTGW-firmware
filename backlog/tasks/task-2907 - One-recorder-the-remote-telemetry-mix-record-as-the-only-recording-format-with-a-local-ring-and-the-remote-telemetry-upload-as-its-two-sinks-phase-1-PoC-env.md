---
id: TASK-2907
title: >-
  One recorder: the remote telemetry mix record as the only recording format,
  with a local ring and the remote telemetry upload as its two sinks (phase 1,
  PoC env)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-15T22:27:00Z'
updated_date: '2026-12-09T05:31:38Z'
labels:
  - cloud-recording
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1009000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-15, option A: one way of recording that covers all streams; remote first, minimal volume, simple over complex, local recording without a backend stays possible. Phase 1 (this task, esp32-combo-tlsdyn only): the cloud recorder also records locally into a ring of LZ-coded records (PSRAM 1.5 MB, or 8 KB heap with the ADR-213 start rule), served by the existing /api/v2/diag/recording routes with the same status keys; diagRec stays off in this env; decode_all.py reads a download file. Phase 2 (after the bench run and ADR acceptance): normal builds switch, diagRec code and its tests retire, an ADR supersedes ADR-213's format.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 RecRing.h: ring of records with eviction of the oldest, lookup by seq and a download serialisation; host-tested with random sizes
- [ ] #2 Capture runs while local recording is on or the cloud logs; each closed record goes LZ-coded into the ring and, when the service is up, to the cloud; a cloud outage no longer pauses a local recording
- [ ] #3 The diag recording routes (status/start/stop/download) drive the new ring in the PoC env with the same status keys; local recording resumes at boot as before
- [x] #4 decode_all.py --file decodes a download into the same four logs; tested on a ring image built by the real header
- [x] #5 esp32-combo-tlsdyn builds; evaluate --quick no new FAIL; no new test failures
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-15 phase 1 built (2.0.0-poc.8). RecRing.h (pure): entries magic|fmt|len|seq|t0|payload, wrap-around, eviction of the oldest with a count, find by seq, ringFill for a chunked download with a pin on a partly sent entry (lapses after 10 s) so no entry is ever cut. tests/test_rec_ring.py 2/2 (2,000 random entries, ring holds the newest that fit, download in random chunks gives whole entries in seq order byte-identical); a mutant without the pin fails both. CloudRecDevice.h: cloudRecLocalStart/Stop (PSRAM 1.5 MB once, or 8 KB heap with the ADR-213 rule incl. the task stack), cloudRecUpdateActive (capture while local on or cloud up, clock set), cloudRecStoreLocal (two-pass LZ into the ring, as sent), the task stores every closed record locally before the upload; a cloud outage or block no longer stops a local recording (blocked keeps the task alive with no connection). diagRecorderStuff.ino start/stop/boot-resume and restAPI.ino status/download go to the ring under #if HAS_CLOUD_REC with the same status keys (+ format otgwmix1; seq as text, 64-bit); the web UI needs no change. decode_all.py --file reads an OTGWMIX1 download. tests/test_cloudrec_local_file.py: 30 min of harness records through the real lzEncode + RecRing + ringFill into a file: every record back byte for byte, OT frames, SATTICK and events identical. Test suite: the same 46 pre-existing failing files as the clean-HEAD baseline, no new failure (test_cloudrec_policy fixed for the new Slot member). Build esp32-combo-tlsdyn exit 0: RAM 156,820 B, app 2,259,011 B (98.5 %). evaluate --quick 0 FAIL 0 WARN. Bench check 16 added. Phase 2 (normal build, retire diagRec, ADR superseding ADR-213's format) waits for the bench and Robert.

AC 2 and 3 unticked again: the code is built and the parts that run on the host are tested, but the behaviour on a device (capture during a cloud outage, the routes, resume at boot) needs bench check 16.

PR #701 review follow-up: suppress webhook and BLE provisioning secrets in recordings, finish empty downloads and admit one reader, isolate the experimental PlatformIO core, and associate cloud batches with exact firmware builds. Targeted host tests and a PocketBase upgrade with retained data passed.

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for bench check 16 (docs/diagnostics/telemetry-bench-job.md:57 at origin/dev: 'stop the PocketBase container: the local recording goes on (no gap in the download)'). No ledger line or bench folder records check 16 as such. Closest: _builds/2.0.0-beta.530.md:32 (TASK-3217 on .63): 'A2 local recording start OK ... B 30 min outage via dashboard pause (503 path) 23:32:56-00:04:51: ring_unsent 2->165, evicted 0, dropped 0 ... B4 local download during drain: HTTP 200, 1532 B OTGWMIX1, dropped 0'. bench-63/2026-12-03_bench3217_530/b_outage_30s.log shows ring_entries 22 -> 185 while state error / last_status 503, so capture into the ring went on during the outage. But post/local_dl_B4_during_ Risk that stays: A local recording downloaded after a cloud outage may miss the records captured during that outage (the ring holds them for upload, but the local download window may not include them), so a tester's local capture could have a silent gap exactly when the cloud was down. Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Code: origin/dev restAPI.ino:2133 and :4142 serve /api/v2/diag/recording from the remote telemetry ring; localRecording.ino:33-39 has recordingBootResume(). Tests: tests/test_local_recording_one_recorder.py at origin/dev is static only (route table, handleDiag serves recording/status/start/stop, no ADR-213 code left); no test exercises status keys or the boot resume. Bench: start and download recorded (_builds/2.0.0-beta.530.md:32 'A2 local recording start OK', 'B4 local download ... HTTP 200'; bench-63/2026-12-03_bench3217_beta525/results.md:9 'A2.2 local recording starts on .63 | PASS', :14 C2 download 1315 B). Not found: a bench or ledger line for stop, for a status-key comparison with th Risk that stays: A local recording started by a tester may not come back after a reboot or crash (the moment it matters most), or the web UI / capture tool may misread a changed status key, and nobody would notice until a capture is missing. Proposed follow-up: TASK-2984 (In Progress, AC3 'start/stop/status/download keep paths and keys' unticked); it does not cover the boot resume
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 846782148 and 76747d8d8 on dev, tag v2.0.0-beta.522; restAPI.ino:2133,4142 serve /api/v2/diag/recording from the RecRing; ADR-268 exists; no DiagRecorder source file left. Commits: 846782148, 76747d8d8. Earliest beta tag: v2.0.0-beta.522. Reason: The one-recorder ring and its diag routes are merged; ADR-268 retired the old recorder; outage bench cited by analyst (I). Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: none.
<!-- SECTION:FINAL_SUMMARY:END -->
