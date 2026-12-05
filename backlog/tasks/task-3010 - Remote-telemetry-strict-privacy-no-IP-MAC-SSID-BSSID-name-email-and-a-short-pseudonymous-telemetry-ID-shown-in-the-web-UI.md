---
id: TASK-3010
title: >-
  Remote telemetry: strict privacy (no IP, MAC, SSID, BSSID, name, email) and a
  short pseudonymous telemetry ID shown in the web UI
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-21T15:28:00Z'
updated_date: '2026-12-05T07:54:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies:
  - TASK-2937
priority: high
ordinal: 1126000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-21 (chat, replaces the hostname part of his decision C): 'Ik wil echt strak aan geen persoonlijke data in pocketbase, dus IP, Mac, SSID, BSSID, Name, Email. Niks van dat alles. Alleen locatie zou ik graag wel krijgen. Anoniemiseer dit genoeg dat het geen precieze locatie is, zeg binnen 10km ofzo.' / 'een uniek ID ... niet al te lang ... per gebruiker uniek ... gebruikt om alles aan elkaar te koppelen ... opgeslagen op de OTGW ... MOET afleidbaar zijn van het MAC adres of het ESP unique id.' / 'De afgeleide unique ID moet ook in het interface terug te vinden zijn ... door hun unique ID te delen, vrijwillig, kunnen ze dan ook de data via de discord community ophalen.' Today the device uid is otgw-<MAC hex> and the device label is the hostname; the settings snapshot carries hostname and other free-text values; the boot banner prints the hostname.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The telemetry ID is derived from the ESP base MAC by a fixed one-way function, short (about 10 characters), stored on the gateway (NVS) and is the only identity in PocketBase (device uid and label); the MAC itself never leaves the gateway
- [ ] #2 The web UI shows the telemetry ID (settings, remote telemetry section) so a user can share it voluntarily
- [ ] #3 The stream carries no IP, MAC, SSID, BSSID, hostname/gateway name or e-mail address: settings snapshot sends only numbers, booleans and the rounded location; free-text values become set/empty; the hostname and any e-mail address are masked in debug lines, events and MQTT values; host tests with mutants
- [ ] #4 Location is rounded so it is not precise (0.1 degree, at most ~11 km); checked on a real download
- [ ] #5 A real download from a unit is grepped: 0 hits for IPv4, MAC, the SSID, the hostname, '@' e-mail patterns; the PocketBase device record holds only the telemetry ID
- [ ] #6 Before the release all test data (bench device record and its batches) is removed from PocketBase
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21 part 1 (strict values, no MAC/hostname/e-mail), independent of the ID choice A/B (asked to Robert): diagRedactSetting sends a value only when it is a plain number or a boolean (else set/empty), location rounded to 0.1 degree, secrets set/empty; diagScrubEmail masks local@domain.tld; the recorder masks the own MAC as bare hex (lower and upper), the hostname, the SSID, IPv4, MAC/BSSID, e-mail and the AP password on debug lines, MQTT values AND topics (pub + in) and REST bodies; the PocketBase device label is sent empty (no hostname). Evidence: test/host/test_local_recording_redaction.py 36/36, each mutant fails exactly its cases (no-strict-values S14,S17,P1,P2,A4; no-email-scrub B4,E1; ...); tests/test_remote_telemetry_no_addresses.py old code 4 failures, now OK; single files build_id, one_recorder, diag_decode OK. Full suite: via 09 on the NAS before the push. Open: the telemetry ID (A or B), web UI display, a real download check, PocketBase test data removal at release.

2026-11-21: deferred to 2026-11-25 (token budget, Robert via coordinator). Commits stay as they are, no builds, no new work until then. The .63 25 h soak of 464a188 runs unattended; 09 reads only the end result.

2026-11-21 Robert (interactive, in this lane): telemetry ID = option B: ID = base32(SHA-256(MAC || 16-byte random secret from esp_random, stored once in NVS))[:10]; not reversible to the MAC even with the source; stable over reboot, OTA and filesystem flash; a full flash erase / factory reset gives a new ID (as with the opt-in). Timing: continue on 2026-11-25 as decided (token budget): build the ID then, one build, 09 tests on .61, then push via the coordinator.

2026-11-21 Robert (interactive): location stays rounded to 0.1 degree (~11 x 7 km in NL); settings stay strict (only numbers and booleans, no allowlist of text values; add a tested exception per case if diagnosis needs one).

2026-11-21 23:xx Robert in chat: 'Voer A+ B uit' (continue now, overriding the 25 Nov deferral). Part 2, telemetry ID option B: RemoteTelemetryPolicy.h rtel::telemetryIdFromDigest() (first 50 bits of a SHA-256 digest, lowercase base32, 10 chars); remoteTelemetryIdentity() keeps a 16-byte random secret in NVS telemetry/idsalt and sets the identity to telemetryIdFromDigest(SHA-256(MAC || secret)) instead of otgw-<MAC>; health JSON remote_telemetry.id; web UI shows 'Your telemetry ID: ...' under the remote telemetry setting (only where the upload is offered, i.e. PSRAM) with NL/DE/EL strings (EL not native-reviewed). PocketBase: new migration 1763100002 sets the devices.uid rule to ^[a-z2-7]{10}$ (the old rule ^otgw-[0-9a-f]{12}$ would refuse every new ID): must be deployed on the NAS PocketBase BEFORE a gateway with this firmware enrolls (server change, coordinator/Robert). test_client.py uses the new form and checks the old MAC form is refused. Evidence: tests/test_remote_telemetry_id.py (real encoder vs hashlib/base32 reference for 4 MAC/secret pairs, device and migration source checks): OK, old code 2 failures; no_addresses, tls_floor OK; web UI remote-telemetry-optin 13/13, i18n-lang 6/6, i18n-followups 4/4, i18n-no-hardcoded 3/3 (single files).

2026-11-21 coordinator: migration 1763100002 accepts BOTH forms during the transition (^(otgw-[0-9a-f]{12}|[a-z2-7]{10})$) so gateways on older firmware are not refused when it is deployed; deploy Sunday right before the .63 check, by whom: asked to Robert (proposal: 09). Trade-off for Robert's strict rule: during the transition an old-firmware gateway can still enroll with otgw-<MAC>; a later migration drops that form (follow-up). Build 22:37-22:41: 2.0.0-beta.425+bbb803c (image githash == bbb803c5d), app 2,261,776 B (98.6 %), artifacts OTGW-build-artifacts/lane-5e-trim-bbb803c/ (sha256 in SHA256SUMS.txt).

DEPLOY INSTRUCTION for Robert (PocketBase migration 1763100002, Sunday right before the .63 check; no superuser login needed). File: D:\Users\Robert\Documents\GitHub\RvdB\OTGW-build-artifacts\lane-5e-trim-bbb803c\pocketbase\1763100002_device_telemetry_id.js (sha256 bb31d280bb227821a5065500089466f0cf8930ac3f4a8cff7eb75a5fb0471b64). (1) Backup: in Container Manager stop the 'pocketbase' container of otgw-recorder, then in File Station copy /docker/otgw-recorder/pb_data to /docker/otgw-recorder/pb_data-backup-20261122. (2) Apply: copy the file into /docker/otgw-recorder/pb_migrations/ (next to 1763100000 and 1763100001) and start the container; its log shows the migration applied; the devices.uid rule then accepts both otgw-<12 hex> and a 10-character ID. (3) Rollback: stop the container, put pb_data-backup-20261122 back as pb_data, remove the file from pb_migrations, start again. This is the same credential-free route otgw-bench-tester proposed (stop, copy pb_data, copy migration, start, read the log); either Robert or 09 can do it, 09 only if it has File Station/Container Manager access to /docker/otgw-recorder.

2026-11-22 PROOF PART 1 on .61 (no PSRAM), 2.0.0-beta.425+bbb803c, otgw-bench-tester, OTGW-field-data/bench-otgw32/2026-11-22_telemetry-part1-bbb803c/: (1) OTA through the minified update page (A1 trim, 7b8989243) in NAS Chromium with app+fs: PASS, all five steps, bootcount 1184->1185, back on the v2 UI with beta.425 after ~60 s; only 3 ERR_CONNECTION_REFUSED during the restart (expected). Caveat: bbb803c -> bbb803c, the first install was by script. (2) Remote telemetry off without PSRAM: PASS, enabled false, connects/sent 0, telnet 'remote telemetry upload needs a board with PSRAM; off'; settings row disabled with the PSRAM hint. Finding -> TASK-3027 (disabled switch shows checked). (3) Real reboot (/ReBoot) -> bootcount 1186, still off. (4) Local recording start refused 'allocation failed' with the 8 KB ring kept: leak -> TASK-3026, fixed in e9a4c799a (beta.426). (5) id '' on .61 is by design: the identity is made in the recorder init, which a no-PSRAM unit never reaches; the ID format, its stability over a reboot and the recording-download privacy counts move to .63 (part 2). Heap low watermark 1540 B on bbb803c vs 172 / 304 B on today's .61 dev baselines (56dd422, 4846f20): no regression.

2026-11-22 (coordinator): the remote-telemetry soak of 464a188 on .63 ended early after ~16 h for the public beta's 1 h soak on .63: bootcount 366, no restart in that time; 09 saves the end state (counters, heap). That covers the uploading PoC base (PSRAM queue, keep-until-uploaded), not the later lane commits (privacy, TLS floor, A1 trim, ID, TASK-3026). Part 2 on .63 runs on 2.0.0-beta.427+dc2cd78 after the beta soak and Robert's PocketBase migration deploy.

2026-11-22 decision Robert 'B' (DM 1573973554545037363): the .63/464a188 records with MAC and hostname stay in PocketBase until the planned pre-release wipe of the PoC data; the wipe plus a MAC12/hostname check afterwards is now an AC of TASK-2937. See TASK-3030.

2026-11-22 PROOF PART 2a on .63 (PSRAM), 2.0.0-beta.429+b28e005, opt-in off, nothing uploaded (otgw-bench-tester, OTGW-field-data/bench-63/2026-11-22_b28e005-part2a/ and 2026-11-22_f74dba3-part2a/): telemetry ID ^[a-z2-7]{10}$ in health, byte-identical after a reboot; local recording works (1.5 MB PSRAM ring, 43 queue slots, 30 min, 0 dropped); decoded download: 0 hits for IPv4, MAC (all forms), otgw-<MAC12>, hostname, SSID, e-mail, header uid = telemetry ID; heap min_free min 19396 B, maxblock min 15860 B, tls_refused 0 over 32 samples. Open: (1) the Settings row does not show the ID (span #telIdHint exists but empty and hidden while health has the ID; cause being checked by 09); (2) part 2b, the upload with the new ID, waits for Robert's PocketBase migration path.

2026-11-25 #telIdHint fix (coordinator go): bench .63 (beta.429) showed health with the ID but the Settings span empty and hidden. Cause (code reading, bench confirmation pending): the ID reached the UI only through the 15 s health poll (fetchConn -> applyTelBadge), which does not run in a hidden tab and starts 400 ms after load; a row built before that never got it. remote_telemetry sits inside health (restAPI.ino 3606-3684), so the JSON shape is not the cause. Fix in v2.js: showTelId() asks /api/v2/health once itself when it has no ID (an empty ID on a no-PSRAM board is final for the page load; a failed or 503 answer allows a retry). Test tests/webui/remote-telemetry-id-hint.test.mjs runs the REAL showTelId/applyTelBadge from v2.js against stubs: OLD v2.js (HEAD): a, b, c FAIL on behaviour (no request, no text), d passes (poll path); FIX: 4 of 4 pass. Related green: remote-telemetry-optin 13, health-chain-one-in-flight 2, health-carries-simulation 2, v2-nested-helper-scope 2, harness-stall 1, test_webui_pages OK, evaluate --quick Passed 96 Failed 0. Not verified: a real browser tab; needs a build (heavy slot not yet given) and a bench check on .63: Settings row shows the ID with opt-in off, also from a hidden/background tab.

2026-11-25 Robert chose option B for part 2b (via the coordinator/this session): 09 applies the PocketBase migration 1763100002 through a path Robert sets up; 09 never holds the superuser credential. Built: tools/remote-telemetry/pocketbase/apply-migration.sh (a root script run by DSM Task Scheduler every minute: only files whose plain migration name AND sha256 are in an approved list that only Robert can write are applied: stop pocketbase, back up pb_data, copy, start, wait for /api/health, APPLIED or ROLLED BACK with the file removed again) and a README section with the 6 setup steps (own SMB share for the drop folder, non-admin bench user, approved-migrations.sha256 with bb31d280bb227821a5065500089466f0cf8930ac3f4a8cff7eb75a5fb0471b64  1763100002_device_telemetry_id.js). tests/test_pb_migration_watcher.py: 7 of 7 pass against the real script with a fake compose; mutants: without the hash check test b FAILS, without the name check test c FAILS. NOT verified: docker compose on Container Manager, the real health endpoint, DSM Task Scheduler (needs the NAS: run once with DRY=1). Robert must do the NAS-side setup; then 09 drops the file, reads result.txt, and part 2b on .63 can start.

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.
<!-- SECTION:NOTES:END -->
