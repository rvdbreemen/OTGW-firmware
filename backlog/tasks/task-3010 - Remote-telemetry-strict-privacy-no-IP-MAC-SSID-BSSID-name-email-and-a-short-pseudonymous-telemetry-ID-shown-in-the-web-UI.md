---
id: TASK-3010
title: >-
  Remote telemetry: strict privacy (no IP, MAC, SSID, BSSID, name, email) and a
  short pseudonymous telemetry ID shown in the web UI
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-21T15:28:00Z'
updated_date: '2026-11-21T17:58:00Z'
labels:
  - remote-telemetry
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
<!-- SECTION:NOTES:END -->
