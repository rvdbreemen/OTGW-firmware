---
id: TASK-3192
title: >-
  Telemetry flip review S6-S9: refresh heap gate, host override flag, opt-in
  mailbox, AceTime on loop task (S7 = ADR-263 decision)
status: Done
assignee: []
created_date: '2026-12-02T08:25:00Z'
updated_date: '2026-12-07T07:32:11Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1220000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review S6, S8, S9 fixed in 712fdfbfc; S7 is an ADR-263 decision (global mbedTLS allocator also serves the WiFi supplicant).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 heap_gate, host_fixed, acetime_loop, races, optin_state tests OK; S7 decision recorded by Robert or the architect
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-02 coordinator 14:08 (otgw-docs finding): the settings help for remotetelemetry (settingsHelp.h, the gzipped /settings-help.json, English copies in i18n nl/de/el) still said 'NAS in the Netherlands, 30 days' while the consent dialog says 'a NAS at the maker's home' and lists more. Reworded to the dialog's facts: NAS at the maker's home, Cloudflare relays and can see it in transit, all data categories, text settings only as set or empty, location rounded to about 11 km, the scrub residual risk (unusual host name ending, 1-2 character MQTT user name), 30 days or within 7 days on request, pointer to Settings > System > Remote telemetry. New tests/test_remote_telemetry_help_matches_dialog.py (7 tests): 5 FAIL on the old text, 7 OK on the new; test_progmem_assets_deflated went red on the stale settingsHelpGz.h, green after webui_pages.write_asset_headers (generator only, no firmware build). Consent drift, wiring and settings-switch tests stay OK. Not verified: rendering of the longer help in a browser; esp32 build (rides the migrate-fix rebuild).

2026-12-02 14:2x help text shortened to 297 chars at the coordinator's decision (A): 605ed1b4e (807 chars) failed settings-help.test.mjs and settings-help-pack-keys-2927.test.mjs (20..300 chars per key, also nl/de/el). New text keeps host (NAS at the maker's home via Cloudflare), off by default + choose in a dialog, text settings only as set or empty, 30 days / 7 days on request, pointer to Settings > System > Remote telemetry. Evidence: test_remote_telemetry_help_matches_dialog.py 6/6 OK on the new text, 3 FAIL on the 807-char text from 605ed1b4e (old-vs-fix); node --test settings-help, settings-help-pack-keys-2927, settings-help-translated-2927: 39 pass 0 fail; test_progmem_assets_deflated 4/4 OK after regenerating settingsHelpGz.h. Not verified: esp32 compile, browser render of the popover.

2026-12-02 19:2x lane/test-flip-fixups (off 4bf290c67, tests only, no src change): four host tests expected pre-flip code. test_ot_override_refused_3033 regex follows c201a5e87 (accepted verdict in the drain); test_tlsdyn_env_config follows f4ba22024 (heapGateOk replaces the REMOTE_TELEMETRY_MIN_FREE/BLOCK names, the connect still gates before c.connect); test_fs_ota_rtc_snapshot and test_settings_atomic_write get a settingsWriteBlocked() stub (TASK-3195 3310ae093; the guard is tested by test_migrate_settings_upload_guard.py). Red = C3861 and assertion output of the four runs on 4bf290c67, 3/3 deterministic; green 3x each at -j1; one mutant per regex test fails (drop the accepted check, replace heapGateOk by false).

2026-12-07 00:57 otgw-architect: AC1 TICKED. (a) Tests on origin/dev 76d30fd47 in this session: python -m pytest -q tests/test_remote_telemetry_heap_gate.py tests/test_remote_telemetry_host_fixed.py tests/test_remote_telemetry_acetime_loop.py tests/test_remote_telemetry_races.py tests/test_remote_telemetry_optin_state.py: '38 passed in 413.99s'. (b) S7 decision recorded by the architect as ADR-313 (Proposed, 2026-12-02, amends ADR-263); acceptance stays Robert's. Today ADR-313 Open Question 'compare the MBEDTLS_MEM_ALLOC_MODE choice block 5.5.0 vs 5.5.1' was answered from primary source (identical, Kconfig:3-51 at 9bb7aa84fe and v5.5.1, sha256 321da227a045 both). Remaining before acceptance: the A/B bench run of ADR-313 Verification items 1-6; none exists (indirect evidence only, tls_refused 0 on .63 and .76 in 2026-12-05 runs). Evidence pack and bench request: OTGW-field-data/_comms/adr313_evidence_pack_2026-12-07.md. Status left To Do->In Progress is the coordinator's call: the AC is met, the task title also names the ADR-263 decision which waits for Robert.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 holds with evidence from this session. Tests, run on origin/dev 4307931c2 (contains 76d30fd47) with python tests/<file>.py: test_remote_telemetry_heap_gate 5 OK, host_fixed 3 OK, acetime_loop 4 OK, races 4 OK, optin_state 22 OK, all exit 0, 38 tests in total; the same count as the architect's earlier run at 76d30fd47 (38 passed). I did not run old-vs-fix red runs; the red evidence of the fixes is in the task notes (712fdfbfc, lane/test-flip-fixups) and was not re-checked. S7 decision: recorded by the architect as ADR-313 (docs/adr/ADR-313-the-mbedtls-allocator-serves-every-mbedtls-user-from-psram-first-on-boards-with-psram-amends-adr-263.md, Status Proposed 2026-12-02); acceptance stays Robert's and is not claimed here. Not verified: no bench run of S6 to S9 by me. Follow-up: acceptance of ADR-313 (Robert); no new task.
<!-- SECTION:FINAL_SUMMARY:END -->

2026-12-02 12:4x consent text for the first beta (UX review by otgw-ux-designer, approved by the coordinator 12:33/12:34): TEL_PARAS order swap (masked before kept), dlg_masked last sentence now "pseudonymous, not anonymous", dlg_choice says sent data stays until deleted after 30 days or on request (7 days). The sentence "we may ask again after a firmware update" is removed: the code rule (RemoteTelemetryPolicy.h askNow) is: No in the dialog is final, a switch-off in Settings is asked once more when the release string differs; it is NOT "only when the consent text changes". Checked: retention hook on the NAS runs hourly (last 11:17Z, deleted 0, nothing older than 30 d exists yet, so the deletion itself is not seen live); tests/test_remote_telemetry_consent_scrub_drift.py 4 OK, tests/webui/remote-telemetry-optin.test.mjs 16 pass. CONSENT_VER_CURRENT unchanged. Not verified: rendering in a browser, contrast, 7-day delete in practice.

2026-12-02 12:5x second read of the flip fixes (architect) + S3, one commit: (1) M5: lock once per write (remoteTelemetryTeeBytes), a write that loses the lock sets recLostPending, the next write under the lock calls recTee.loseLine(): keep whole tokens before the loss, skip the rest of the line (no split SSID/broker); tests/test_remote_telemetry_tee.py 6 OK incl. a mutant (loseLine no-op) that leaks half the SSID. (2) S6: a refresh skipped for low heap sets remoteTelemetryLastSkipped, so remoteTelemetryBackoff() takes the 30 s retry without a back-off step (was OUT_DOWN = server back-off); tests/test_remote_telemetry_heap_gate.py 5 OK. (3) S9: remoteTelemetryEvDateIfNew runs the timezone conversion at most once a second unless forced; test_remote_telemetry_acetime_loop.py 4 OK. (4) re-ask sentence at the end of dlg_choice, tied to the real askNow by the drift test (6 OK). (5) S3: the Settings switch Off to On opens showRtelConsent (same text, No/Yes); only Yes posts; Off stays direct; tests/test_remote_telemetry_settings_switch_consent.py 5 OK, 4 of 5 red on the previous v2.js. Webui optin test 16 pass. Not verified: compile for esp32-combo (the device header is not host-compilable), rendering of the new dialog in a browser, the full webui suite (run before any push), debugTelnet.write(buf,size) exists on the Print type (assumed, unverified until the build).

2026-12-02 12:5x security review of d0ba28fa2: flushAll() cleared the dropping flag, so the rest of a line that lost a write could be recorded after a new debug call (half-word reaches the scrub). Fixed: only a newline ends a dropped line; new harness case LOST_LINE_STAYS_DROPPED and a mutant test (flushAll clearing the flag leaks exactly that case). tee test 7 OK, not skipped.

2026-12-02 12:5x dlg_sent now names "commands sent to the boiler (also those typed into the gateway network serial port)" (coordinator OK 12:52; the Classic bridge residual of ADR-312). Drift test 6 OK, webui optin 16 pass. Grep for any safety-copy promise in v2.js, field-list, ADR-299/302/312: no hit.

2026-12-02 13:1x build beta.516+fd0dd7c: one warning from our code, RemoteTelemetryDevice.h:112 "++" of a volatile deprecated (-Wvolatile). Fixed as x = x + 1 (same load/add/store, no behaviour change; a health counter). Not compiled by me; rides a later build.
