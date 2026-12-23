---
id: TASK-3566
title: Web UI language packs that do not fit on LittleFS load from GitHub Pages
status: Done
assignee:
  - '@claude'
created_date: '2026-12-18T00:03:03Z'
updated_date: '2026-12-23T06:40:46Z'
labels:
  - i18n
  - webui
  - build
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1446000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
LittleFS on dev has 4 KiB headroom (540 KiB + 96 KiB reserve of 640 KiB); a new pack (it.json.gz, 38.5 KB) breaks the build budget. Robert chose option C (2026-12-18, interactive 01:00): packs not on LittleFS are fetched by the browser from the firmware repo's GitHub Pages (same origin as ADR-321), English stays built in as fallback. Needs an ADR amending ADR-318 and ADR-219/220/221.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 ADR (Proposed) amending ADR-318 and ADR-219/220/221 written and accepted by Robert
- [x] #2 build.py stages only the local packs from an explicit list; a test fails when a remote pack is staged; build.bat LittleFS minimum image size back at about 540 KiB
- [x] #3 Release flow (beta_publish.py, stable flow) publishes releases/<tag>/i18n/<lang>.json for remote packs and check_pages_release verifies them
- [x] #4 v2.js loads a remote pack from releases/<tag>/i18n/ of the running version, falls back to the channels.json beta tag, then English; host tests red on old code, green on new
- [x] #5 Consent rule per Robert's answer implemented and tested
- [x] #6 Bench: a unit with a published beta shows Italian after the menu choice; offline it stays English without errors
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. ADR (Proposed): remote packs from https://rvdbreemen.github.io/OTGW-firmware/releases/<tag>/i18n/<lang>.json; nl, de, el stay on LittleFS (8 NL units keep Dutch offline); only new packs (it) are remote. Amends ADR-318 (third outbound origin = GitHub Pages, already used by ADR-321) and ADR-219/220/221. 2. Build: i18n/packs.json lists local and remote packs; stage_i18n_packs stages only local; test red when a remote pack would be staged; revert test_build_staging PACKS to nl/de/el; build.bat must show about 540 KiB. 3. Release: beta_publish.py and the stable flow copy remote packs to releases/<tag>/i18n/ on gh-pages; check_pages_release.py checks them. 4. UI: loader order local pack, remote pack at the running tag, remote pack at the channels.json beta tag (alpha builds have no own Pages dir), English per key. Menu marks remote languages. Consent rule per Robert. 5. Host tests (red/green), build, bench request via coordinator. First real use: the first beta published after this lands.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Maintainer decision 2026-12-18 (interactive, 01:08): Robert answered "A" to the consent question (and to 'Akkoord met het plan'): a remote pack is fetched only after the user chooses that language in the language menu; the automatic pick uses local packs only; the menu marks remote languages as online. B (also automatic for an Italian browser) and C (only with the update check on) were rejected.

2026-12-18 02:20: two automated security reviews flagged that remote strings reach innerHTML and attribute values through t(). Added i18nSafeRemotePack (v2.js): a remote string keeps only the tags of its English string in the same order, no other '<', at most as many '"', '>' and '&' as English, and an apostrophe becomes U+2019; anything else falls back to English per key. Red then green: tests/webui/i18n-remote-packs-3525.test.mjs 13/13 (red 10 fail before the change). On it.json 2 of 2052 strings drop (settings.help.satexternaltemp, settings.help.remotetelemetry). ADR-357 point 6. Commit 9ecd72b56 (beta.655) on b10ce77a2. evaluate.py --quick: 0 FAIL, 100% (the first run showed 3 FAILs from a leftover OTGW-firmware.ino.cpp of a stopped build; moved aside). lang-menu 7/7, i18n-lang 6/6, test_build_staging 23 OK.

2026-12-18 02:41: build.bat esp32-combo at 9ecd72b56 (beta.655): rc=0, 'Successfully created ESP32S3 image' x2, 'Build completed successfully' x1, staged packs de/el/nl only (it not staged), 'LittleFS minimum image size: 544 KiB', 'LittleFS budget OK: 544 KiB assets + 96 KiB reserve <= 640 KiB partition'. Headroom is now 0 KiB (was 4 KiB at baseline 540): the next web UI growth fails the budget. Artifact: build/OTGW-firmware-esp32-combo-2.0.0-beta.655+9ecd72b-flash.zip. Bench request to the coordinator expired undelivered (permission modes differ); not pushed.

2026-12-18 10:04 interactive: Robert answered 'Ja' to 'Zet ik ADR-357 op Accepted?' and 'Ja' to the bench question (read as: resend the bench request). ADR-357 set to Accepted.

2026-12-18 10:20: renumbered from TASK-3525 (ID clash with the DIYLESS TASK-3525 on origin/dev); the Italian pack task is TASK-3566's sibling TASK-3565 (was TASK-3524). ADR number clash too: ADR-357/358/359 were taken on dev meanwhile, so this ADR is ADR-362; notes above that say ADR-357 for this mechanism mean ADR-362. The lane commits were squashed into one on origin/dev 0e4777c24 (local backup branch backup/i18n-it-pre-squash at 898a171dd).

2026-12-18 10:34: rebuilt on origin/dev 0e4777c24 + TASK-3568: build at 3cfc7b052 (beta.662) rc=0, staged packs de/el/nl only, LittleFS 520 KiB + 96 reserve <= 640, app 95.4% (2313583 of 2424832 B). evaluate.py --quick 0 FAIL 100%. Tests on b67ee4df3: i18n-remote-packs-3566 13/13, i18n-lang 6/6, lang-menu 7/7, board-setting-3525 3/3, settings-help-pack-keys-2927 8/8, i18n-telemetry-consent-sync 13/13, no-em-dash 3/3, i18n-followups 4/4, test_release_manifest 38, test_check_pages_release 18, test_build_staging 23, test_adr_governance 17. Artifact build/OTGW-firmware-esp32-combo-2.0.0-beta.662+3cfc7b0-flash.zip.

otgw-webui 2026-12-19, backlog cleanup: web UI side evidence this session: node --test tests/webui/i18n-remote-packs-3566.test.mjs 13 of 13 pass (remote tag order, consent rule, offline fallback, local pack never fetched, markup safety). That covers the host test part of AC4 and AC5 on green; the red-on-old-code run is not repeated this session, so neither is ticked. AC3 (beta_publish.py, stable flow, check_pages_release) is not web UI: owner is otgw-dev or whoever owns the release scripts. AC6 needs the bench-tester with a published beta.

2026-12-22 otgw-docs, AC3 evidence. Stable step: release_stable_manifest.py already passes read_remote_packs to publish; new test LanguagePacks in tests/test_release_stable_manifest.py publishes HEAD into a temporary Pages directory and compares i18n/it.json byte for byte: 14 tests OK, red on a mutant with i18n_packs=None (1 failure, it was not published). Gate: tests/test_check_pages_release.py 13 OK (missing and other pack fail), tests/test_release_manifest.py 38 OK. Beta path: the published it.json of v2.0.0-beta.706 on Pages (HTTP 200) has the same sha256 as i18n/it.json at b190fb298. Not verified: a real stable release (none made); beta_publish.py has no unit test of its own for the packs.

2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: i18n-remote-packs-3566 green 13/13; red with v2.js of f2b27e7da~1 (1 pass, 12 fail). Limit of that red run: the old file has no remote loader at all, so the failures show absence, not wrong behaviour.

AC6 bench 2026-12-22 (otgw-bench-tester), .63 flashed with the PUBLIC 2.0.0-beta.706 release assets (sha256 checked): Italian after the menu choice (706 it.json 200); with github.io blocked in the test browser the UI stays English, no JS page error, console shows only device REST 503s that also occur online; settings diff empty. Evidence: OTGW-field-data/bench-63/rel706/.

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: ADR-362 is Accepted (Robert, interactive 2026-12-18 10:04, "Ja").
AC2: build.py stages the local packs only; a test fails when a remote pack is staged (test_build_staging rerun today, 23 OK). LittleFS minimum image 544 KiB at beta.655, 520 KiB at beta.662.
AC3: beta and stable release steps publish releases/<tag>/i18n/<lang>.json and check_pages_release verifies them; rerun today: test_release_stable_manifest 14 OK, test_check_pages_release 13 OK, test_release_manifest 38 OK. The published it.json of v2.0.0-beta.706 has the same sha256 as the committed file.
AC4 and AC5: i18n-remote-packs-3566 13/13, rerun today (tag order, channel fallback, English, consent rule); red 1 pass 12 fail with the v2.js of before the change.
AC6: bench 2026-12-22, .63 with the public beta.706 assets: Italian after the menu choice; with github.io blocked in the test browser the UI stays English without a page error.
Not verified: a real stable release; beta_publish.py has no unit test of its own for the packs; the red run shows that the loader was absent, not a wrong behaviour; "offline" was made by blocking github.io, not by taking the unit off the network.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
