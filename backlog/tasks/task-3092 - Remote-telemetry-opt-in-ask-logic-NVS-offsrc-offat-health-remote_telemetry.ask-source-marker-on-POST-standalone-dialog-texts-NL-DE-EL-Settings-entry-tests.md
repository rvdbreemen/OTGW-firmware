---
id: TASK-3092
title: >-
  Remote telemetry opt-in: ask logic (NVS offsrc/offat, health
  remote_telemetry.ask, source marker on POST), standalone dialog, texts
  NL/DE/EL, Settings entry, tests
status: Done
assignee: []
created_date: '2026-11-26T00:29:00Z'
updated_date: '2026-12-06T22:22:28Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1160000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (26 Nov 2026, via the coordinator): remote telemetry ships in dev/2.0.0 as an opt-in that is ASKED. Ask when the setting was never set (first start, also existing installs: standalone dialog, not only the wizard) or when the user switched it off manually in Settings and the firmware was flashed since (once per flash, offat = _VERSION_BUILD until Robert says otherwise). A No in the dialog is final (offsrc=1). Never on a board without PSRAM. What is sent is NOT changed; the text is made honest (OTGW-field-data/_comms/telemetry_optin_text.md, corrections of otgw-poc-dev 2026-11-26). Split: otgw-poc-dev firmware/REST/tests; otgw-webui the dialog and the NL/DE/EL packs. Do not start code before the remote telemetry proof (09:50 slot on .63) and Robert's separate yes for the dev push.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 NVS telemetry/offsrc (none/prompt/settings) and offat (build when switched off in Settings) exist; the decision is a pure function with a host test table (never set, off by prompt, off in Settings same build, off in Settings after a flash, on, no PSRAM) that is red on code without it
- [ ] #2 GET health remote_telemetry.ask is computed on the device; POST remotetelemetry carries a source marker (prompt|settings); the key is present in the GET emitter, the POST whitelist and the POST dispatch (REST round trip test)
- [ ] #3 A No in the dialog sets offsrc=prompt and the dialog never returns; a switch-off in Settings sets offsrc=settings and offat; switching on clears both
- [ ] #4 Standalone dialog in the web UI (otgw-webui) with the approved text in EN, NL, DE and EL, shown from health.ask, and the Settings > General entry stays
- [ ] #5 Bench on .63 with a flash between two builds: the dialog appears after a manual switch-off and a flash, not after a No in the dialog (otgw-bench-tester)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Pure decision in RemoteTelemetryPolicy.h (host-compilable, no Arduino deps): rtel::askNow(bool psram, uint8_t optin /*0 off,1 on,2 never asked*/, uint8_t offsrc /*0 none,1 prompt,2 settings*/, uint32_t offat, uint32_t build). True when psram && (optin==2 || (optin==0 && offsrc==2 && offat != build)). One constant REMOTE_TELEMETRY_ASK_AGAIN_KEY decides what 'build' is (_VERSION_BUILD today; the semver core if Robert chooses per release).
2. NVS namespace telemetry: new u8 offsrc, u32 offat next to optin. remoteTelemetryRequestOptIn(on, src): on -> optin=1, offsrc=0, offat=0; off from the prompt -> optin=0, offsrc=1; off from Settings -> optin=0, offsrc=2, offat=_VERSION_BUILD. Written on the loop task like optin today.
3. REST: GET /api/v2/health remote_telemetry.ask (bool, from askNow with the cached NVS values); POST /api/v2/settings remotetelemetry keeps its key and gets an optional "source":"prompt|settings" (default settings); the settings GET/whitelist/dispatch stay as they are (three places already exist). No new setting key.
4. Tests (host, red on the code without the feature): table test of askNow (never set, on, off by prompt, off in Settings same build, off in Settings after a flash, no PSRAM) compiled from the real header + mutants (offsrc ignored, build compare removed, psram ignored); REST source test that health has ask and the POST reads source; NVS write test with the existing Preferences stub pattern (tests/test_remote_telemetry_identity_secret.py).
5. Bench (otgw-bench-tester, after the proof and a build slot): .63 flash A -> B: dialog flag appears after a manual switch-off in Settings and a flash, not after a No in the prompt; counters and the proof upload unaffected.
6. otgw-webui: dialog, texts (approved EN text: Robert, DM 1575376575451504731) and NL/DE/EL packs, reading health remote_telemetry.ask; the facts were sent to otgw-webui 2026-11-26.
Not started: no code before the proof passes and Robert's push yes.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-26 02:3x otgw-poc-dev: state at the dream pause. Nothing started on this task (no code before the proof). Full state: OTGW-field-data/_comms/telemetry_state_0226.md. Merge branch lane-poc-merge 61607df14 local only; build slot 05:30; proof 09:50 on .63.

2026-11-26 otgw-poc-dev: Robert answered Q4 'B' (DM 1575376983641301104): ask again after a manual switch-off in Settings only after a new release. Plan change: NVS u32 offat is replaced by string offrel (max 23 chars) = _SEMVER_CORE + '-' + _VERSION_PRERELEASE (e.g. 2.0.0-beta.433; stable: 2.0.0), never the githash or build counter. ask when optin==0 && offsrc==settings && strcmp(offrel, current) != 0. Helpers rtel::releaseId() and rtel::askNow() in RemoteTelemetryPolicy.h; mutants: compare removed, githash used. Caveats: a downgrade also asks; unpublished intermediate dev builds each count as a new release because every src commit bumps beta.N (users only flash published builds).

2026-11-26 otgw-poc-dev (agreed with otgw-webui): (a) source marker key is "source" ("prompt"|"settings", missing/other = settings, only meaningful for value false), in the POST /api/v2/settings body; remote_telemetry.ask stays inside the health object. (b) NEW requirement: on a board without PSRAM an ON write is ignored by the firmware (optin stays as it was), so REST cannot create 'on but not running'; host test for it; the web UI also disables the row when remotetelemetrypsram is false. (c) Opt-in text path is Settings > System (not General).

2026-11-26 otgw-poc-dev (ADR-299 review with otgw-architect): (a) fix the outdated comment at RemoteTelemetryPolicy.h:42 ('turn the opt-in off, stop' for OUT_BLOCKED): the code only pauses and backs off (RemoteTelemetryDevice.h:1511-1520) and the rule since 2026-11-19 is that the collection point can never turn remote telemetry off; do it in the TASK-3092 code commit. (b) Legacy row optin==off with offsrc absent: asks once after the next release if Robert answers B on ADR-299 open question 1 (architect recommends B), never if A; keep askNow() as planned until he answers, then add the row to the host table test. (c) ADR-299 is the decision record for this task; ADR-218 is dev's version.

2026-11-26 otgw-poc-dev: step 1 of the plan done on lane-poc-merge: rtel::askNow(), rtel::releaseId() (+ OptInState/OffSource) in RemoteTelemetryPolicy.h, the outdated OUT_BLOCKED comment fixed (the collection point never turns the opt-in off). tests/test_remote_telemetry_ask.py: decision table A1-A8 and releaseId R1 from the REAL header block, 5 mutants (psram check, offsrc, release compare removed, never-set rule, compare cut to the first character) all killed; red on the header as committed before (8 of 8 fail: no askNow block), green after (8 OK, 38 s). Not done yet: NVS offsrc/offrel writes, health remote_telemetry.ask, POST source, no-PSRAM ON write ignored, per-path lost-item counters (coordinator follow-up: 2 of 8267 items lost in the proof run, cause unknown), and the compile check of the .ino parts, which needs a build slot.

2026-11-26 otgw-poc-dev: step 2 of the plan (lane-poc-merge): NVS offsrc/offrel written by remoteTelemetryApplyOptIn(on, source), health remote_telemetry.ask (rtel::askNow on the stored state), POST /api/v2/settings remotetelemetry takes the optional "source":"prompt"|"settings" (anything else = settings), an ON write on a board without PSRAM is ignored, a write that changes nothing does nothing (a final No of the dialog stays final when Settings posts remotetelemetry=false again). tests/test_remote_telemetry_optin_state.py: 12 tests play reboots and a new release against a file-backed NVS stub from the REAL code blocks; red on Device.h before (12 of 12), green after; 6 mutants killed. It found a real bug in my first version: remoteTelemetryAsk() read optin inside the argument list, argument order is undefined in C++, so the first ask after a reboot could see offsrc/offrel before the NVS load and answer 'no'; fixed with optin read first, and a mutant keeps the test honest. tests/test_remote_telemetry_optin.py (source scan) follows the new signatures. NOT compile-checked yet (restAPI.ino, settingStuff.ino, RemoteTelemetry.h, the device blocks as part of the firmware): build slot 11:20-11:35. Still open: per-path lost-item counters, the web UI dialog (otgw-webui), bench on .63, ADR-299 acceptance.

2026-11-26 otgw-poc-dev: lost-item counters per path (coordinator follow-up after the proof run lost 2 of 8267 items): every remoteTelemetryLoseItem() call now carries a reason, LOSE_LOCK (recorder lock not free within the wait), LOSE_FULL (no room in the buffer), LOSE_CUT (text longer than the buffer), counted since boot and shown in /api/v2/health remote_telemetry as lost_lock, lost_full, lost_cut. tests/test_remote_telemetry_lost_by_path.py: no call without a reason (17 calls), the real function counted on the host, health carries the counters, 2 mutants killed; red on Device.h before (18 bare calls, no block). The next long run answers which path loses items. Not compile-checked yet (build slot 11:20).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 3f5a309f6, 72fae4bb7, 6bfe62a88 on dev, earliest tag v2.0.0-beta.522; ADR-299; tests/test_remote_telemetry_ask.py Commits: 3f5a309f6, 72fae4bb7, 6bfe62a88. Earliest beta tag: v2.0.0-beta.522. Reason: Ask logic, NVS offsrc/offrel, health ask, POST source and dialog are merged and in beta.522. AC5 (bench flash A to B) is a bench check without a recorded line, not tester field data. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: Optional bench-tester confirmation of AC5; tick ACs.
<!-- SECTION:FINAL_SUMMARY:END -->
