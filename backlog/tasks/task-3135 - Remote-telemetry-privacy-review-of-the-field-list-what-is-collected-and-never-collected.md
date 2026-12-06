---
id: TASK-3135
title: >-
  Remote telemetry: privacy review of the field list (what is collected and
  never collected)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-27T19:01:00Z'
updated_date: '2026-12-06T22:25:04Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1186000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (relayed by the coordinator 2026-11-27 19:5x): remote telemetry in the next beta (target Sat 28 Nov 20:00), opt-in, off by default, PSRAM boards only, experimental. Governing: ADR-218 (outbound TLS, PSRAM only), ADR-263 (PSRAM buffers), ADR-268 (one recorder, diagRec retired), ADR-299 (opt-in ask), and the new remote telemetry data-contract ADR (Proposed, otgw-architect, tonight). Existing work on lane-poc-merge: TASK-2937, 2984, 3001, 3010, 3026, 3092. Owners: otgw-poc-dev writes the field list, otgw-architect reviews it against the new ADR. Lane task TASK-3010 has the strict-privacy rules.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 One field list file: every recorded field or event, its source, its redaction; reviewed by otgw-architect with findings resolved
- [x] #2 Never collected: IP, MAC, SSID, BSSID, host names, user names, e-mail, passwords, tokens, API keys, MQTT credentials, location beyond what the ADR allows; a host test greps a recorded sample for each and fails on a mutant that leaks one
- [x] #3 The pseudonymous ID cannot be derived back to the MAC by a reader of the stored data
- [x] #4 R1/R2 (coordinator 2026-11-28 21:20, owner otgw-poc-dev on the rebased telemetry lane): settings.mqtt.sHaprefix and settings.sat.sPresetSyncTopic are in remoteTelemetryScrubWords() and refreshed with the other setting words; tests/test_remote_telemetry_privacy_sample.py carries both values in the sample and the no-word-list mutant leaks both; R3 field-list row Debug text lists the full word set; R4 (an MQTT user of 1-2 characters is not masked) is named as a known limit in the privacy text
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 21:3x otgw-architect re-review (O1) of the field list after c98f2a94e and dfed46681, read in a detached worktree of lane/telemetry-298 3d127095f (the code is not on origin/dev). F1 fixed: RemoteTelemetryDevice.h remoteTelemetryScrubWords() adds the MQTT broker, user, topic prefix (factory OTGW kept readable), unique id and NTP server to the scrub, refreshed at init and in remoteTelemetryLoop(); MQTT in/out and REST bodies go through diagPrepareMqtt/diagPrepareBody (localRecording.h). F2 fixed: EV_FW sends diagFwClass() = the extension only. F3 decided: EV_S0 and EV_DATE never written (c98f2a94e). F5: tests/test_remote_telemetry_privacy_sample.py exists. F4 accepted as known (field list open items).

Residual findings of the re-review (none blocks the beta in my view; the coordinator decides): R1 should: settings.mqtt.sHaprefix (MQTTstuff.h:60, user-editable, default homeassistant) is not in the word list, my F1 proposal named it. R2 should: settings.sat.sPresetSyncTopic is printed in a debug line (SATcontrol.ino:2307 on the lane) and is not in the word list; a user-chosen topic. R3 nit: field-list.md row Debug text (line 17) still lists the old scrub set; add the five new words. R4 nit: diagScrubWord leaves a word shorter than 3 characters alone, so a 1-2 character MQTT user is not masked; name it as known. Webhook URLs are not logged with their value (webhook.ino:37-228 print fixed strings only), so no finding there.

O2 evidence (this session, otgw-architect, one process, CPU 30 % and 7.2 GB free before the run): GREEN on lane/telemetry-298 3d127095f: python tests/test_remote_telemetry_privacy_sample.py -v -> Ran 2 tests in 48.8s OK (test_the_real_pipeline_leaves_no_hit: 0 hits with at least 5 control values seen; test_each_mutant_leaks_exactly_what_it_breaks: 8 mutants of localRecording.h, each leaks exactly its set). RED on the old code: the same test with localRecording.h from dfed46681^ -> FAILED (failures=9): the REAL build and the mutant builds do not compile (diagScrubAll, diagPrepareMqtt, diagFwClass do not exist there) and 3 mutant patterns do not match. That red is structural, not a leak shown on the old pipeline; the leak-level red is the mutants: no-word-list leaks ssid, ap-pass, host, mqtt-user, broker, ntp, topic-prefix (the F1 regression) and no-fw-class leaks fw-name (the F2 regression). Gap: the test calls the shared pipeline functions, not the platform-bound remoteTelemetryEv* functions; their wiring is checked by tests/test_remote_telemetry_privacy_wiring.py (not run by me) and on the bench (decoded download, ADR-302 Verification).

2026-11-28 21:20 coordinator decision: R1 and R2 are fixed before telemetry ships (AC4, otgw-poc-dev); R3 is a field-list doc fix; R4 is named as a known limit in the privacy text. AC1 stays open until R1/R2 are fixed. AC3 (ID derivation) is re-checked by otgw-architect in the next light slot.

2026-12-02 06:2x (otgw-poc-dev, from git, nothing pushed, nothing built): AC4 commits 8e3168ccb and 98316c325 (local branch lane-poc-tel-ac4, worktree wt-poc-tel) are on NO remote branch and not ancestors of origin/dev f6065328a (origin/dev has none of the remote-telemetry files: RemoteTelemetryDevice.h, field-list.md, the privacy tests). They ARE carried by the flip lane under other hashes: 8335ea1ee (= 8e3168ccb) and 57db83413 (= 98316c325), both ancestors of lane/telemetry-flip-real c42f7af8a; patch-id of the 5 substantive files identical (420e1a9cc15f), blobs of tests/test_remote_telemetry_privacy_wiring.py, RemoteTelemetryDevice.h, tests/remote_telemetry_privacy_sample.cpp, docs/telemetry/field-list.md and tests/test_remote_telemetry_privacy_sample.py identical at both tips. So no AC4 commit has to join the flip. Host tests on the flip tip: test_remote_telemetry_privacy_sample Ran 2 OK, test_remote_telemetry_privacy_wiring Ran 10 OK. A rebase of lane-poc-tel-ac4 onto origin/dev is not a useful prep: the lane is 222 commits ahead / 244 behind with 34 merges, a trial merge has 65 conflicted paths (62 content, 2 modify/delete, 1 submodule). Release criteria R1-R5 + R3b (8 h) in _comms/telemetry_proof_plan_2026-11-28.md; none run on a current build.

2026-12-02 06:2x (otgw-poc-dev): shared stash list checked after my stash mishap in a temp worktree (git stash pop kept its entry on conflict): git stash list = 7 entries now (coord-beta224-wolf, autostash, Teleport auto-stash, WIP c4b4a9a1a, maintree-sync-2026-11-02, wt1479-pre-rebase-backup, TASK-1331 blocked by review); the reflog of the stash ref shows no drop or pop entry; I did not record a count BEFORE the mishap, so the proof of 'unchanged' is the intact reflog, not a before/after number.

2026-12-05 08:0x otgw-architect, review of every recorder and uploader field at origin/dev 91531a831 (coordinator order 07:56), full table in OTGW-field-data/_comms/telemetry_privacy_review_2026-12-05.md. No upload or record field carries IP, MAC, SSID, BSSID, name or e-mail as a field: upload bodies RemoteTelemetryDevice.h:1030, :1034, :1055 (label empty, fw, board), :1190-1191; every event writer :632-911 (EV_NET u32 is 0 when up via diagNetField localRecording.h:320; EV_DALLAS drops the ROM id :769; EV_FW extension only; EV_S0, EV_TELNET_KEY, EV_BRIDGE_IN, EV_DATE never written); EV_SETTING values through diagRedactSetting localRecording.h:342 (numbers and booleans only, else set/empty). Free text (debug text, command and response events, MQTT, REST bodies) passes diagScrubAll localRecording.h:412. Named exception: ADR-326 (bridge answer, EV_RESPONSE and Debugln). Field-list rows match the writers.

2026-12-05 otgw-architect, evidence run on origin/dev 91531a831: python tests/test_remote_telemetry_privacy_sample.py 'Ran 2 tests in 61.781s OK' (the second test runs the mutants, each leaks exactly its set); tests/test_remote_telemetry_scrub_vectors.py 'Ran 2 ... OK'; tests/test_remote_telemetry_privacy_wiring.py 'Ran 10 ... OK'; tests/test_remote_telemetry_no_addresses.py 'Ran 8 ... OK'. AC4: R1/R2 in remoteTelemetryScrubWords() RemoteTelemetryDevice.h:410-421 and refreshed in remoteTelemetryRefreshSettingWords() :1938-1953; the sample test carries both at tests/test_remote_telemetry_privacy_sample.py:44 ('ha-prefix', 'preset-topic'); R3: field-list.md row Debug text names 'discovery prefix' and 'preset-sync'; R4 named as Known limit at the end of docs/telemetry/field-list.md.

2026-12-05 otgw-architect, scrub limits (all inside the residual ADR-312 accepted, not new findings, coordinator 08:00): a hostname with an unknown ending is not masked unless it is a cached word, for example fritz.box ('box' is not in kTld, localRecording.h:259); words shorter than 3 characters (R4); another device's MAC as 12 bare digits without a letter a-f (localRecording.h:242, about 0.4 percent of MACs); a person's name in free text. Live bridge residual ADR-312 points 1 and 2 (TASK-3210 To Do): OTDirect.ino:1024 echo via :1118 after the mute ends at :1115, OTGW-Core.ino:4572 ring-full line via OTDirect.ino:1123. Not checked: server-side logs (source IP), a unit, every caller of remoteTelemetryEvUploadPause at RemoteTelemetryDevice.h:1556.

2026-12-05 otgw-architect, AC3 left open: code reading only, no test. The ID is SHA-256(MAC + 16 random bytes in NVS key idsalt), first 50 bits (RemoteTelemetryDevice.h:1963-1983); idsalt is only read and written at :1972 and :1977 and removed at :1788, never sent, so a reader of the stored data cannot test MAC guesses. A host test that checks the record and the PocketBase bodies never carry the salt or the MAC would make AC3 tickable.

2026-12-06 23:3x otgw-architect, AC3 evidence (coordinator 23:16: test in tests/, no src change): new tests/test_remote_telemetry_id_not_from_mac.py. It compiles the REAL remoteTelemetryIdentity() (RemoteTelemetryDevice.h) and the REAL rtel::telemetryIdFromDigest() (RemoteTelemetryPolicy.h) on the host with a FIPS 180-4 SHA-256 and a Preferences stub. Checks: (a) the ID equals base32(SHA-256(MAC || NVS secret))[:10], cross-checked against Python hashlib; (b) the ID differs from every MAC-only derivation (SHA-256(MAC), SHA-256(MAC || 16 zero bytes), the MAC hex); (c) two units with the same MAC and different random streams get different secrets and IDs; (d) the secret is copied to no global, and "idsalt" occurs in src/OTGW-firmware only at RemoteTelemetryDevice.h:1788, :1972 and :1977. Run on lane-architect (base origin/dev e4f3ec5d5): 'Ran 3 tests in 64.043s OK'. Mutants, each failing exactly its expected checks: no-secret-bytes -> a,b,c; mac-only-digest -> a,b,c; constant-secret -> c; secret-to-global -> d; an extra idsalt reader in another file -> d. There is no older code to run red: before TASK-3010 the uid was otgw-<MAC>, so the mutants are the red half. Not covered: the upload bodies themselves (they carry the ID and the enroll secret, never the salt, by code reading at RemoteTelemetryDevice.h:1030-1055) and a unit on the bench.

Correction 2026-12-06 23:24 otgw-architect: the stamp '23:3x' on the AC3 note above is an estimate; per date the note was written by 23:24.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: field list reviewed against every writer at origin/dev 91531a831 (OTGW-field-data/_comms/telemetry_privacy_review_2026-12-05.md); R1-R3 resolved, R4 and the scrub limits (fritz.box ending, words under 3 characters, bare-digit MACs without a-f, names in free text) named as known limits inside the ADR-312 residual. AC2: tests/test_remote_telemetry_privacy_sample.py 'Ran 2 tests in 61.781s OK' on 91531a831, mutants leak exactly their set. AC3: tests/test_remote_telemetry_id_not_from_mac.py 'Ran 3 tests in 64.043s OK' on the real identity code; mutants without the secret, with a constant secret or with a secret copied out each fail. AC4: R1/R2 in remoteTelemetryScrubWords() RemoteTelemetryDevice.h:410-421 and in the sample test :44. Not verified: server-side access logs (source IP), a decoded upload from a running unit, every caller of remoteTelemetryEvUploadPause. Open residuals stay with their own tasks: TASK-3210 (bridge echo and ring-full line, ADR-312) and TASK-3280 (whitelist, ADR-326).
<!-- SECTION:FINAL_SUMMARY:END -->
