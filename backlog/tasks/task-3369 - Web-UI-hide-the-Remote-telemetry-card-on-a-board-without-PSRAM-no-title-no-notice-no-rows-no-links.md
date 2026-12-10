---
id: TASK-3369
title: >-
  Web UI: hide the Remote telemetry card on a board without PSRAM (no title, no
  notice, no rows, no links)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T12:00:15Z'
updated_date: '2026-12-10T12:18:33Z'
labels:
  - webui
  - remote-telemetry
milestone: 2.0.0
dependencies: []
references:
  - TASK-3214
  - TASK-3350
  - ADR-302
ordinal: 1311000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (typed 2026-12-10, relayed by the coordinator 12:47): the remote telemetry card should be hidden when there is no PSRAM, to avoid discussions with users. Today (beta.584, TASK-3214 and TASK-3350) the card on Settings > System stays with its title and a no-PSRAM notice (v2.js rtelCard no-PSRAM branch, rtel.no_psram). Change: on a board with health.remote_telemetry.psram false the card is not rendered at all, in every place the UI shows it; with PSRAM nothing changes. The local recorder card (Advanced > Debug) is a separate question and is NOT changed here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a board without PSRAM (health.remote_telemetry.psram false, also with a stored opt-in) Settings > System has no Remote telemetry card: no #setcard-rtel, no title, no notice, no rows, no links, no empty gap, no console error. Test red on the old code, green on the fix, screenshot before/after with synthetic data
- [x] #2 Every other place stays quiet on that board and a card that was shown is removed when health says psram false: header chip, question chip, wizard step, Settings refresh, deep link to Settings (test assertions, one webui test file per run)
- [x] #3 With PSRAM nothing changes: the existing PSRAM card tests stay green (remote-telemetry-ui, -optin, -card-phone-3225, -id-hint, -guide-link-3136, one file per run)
- [x] #4 i18n: rtel.no_psram is removed from I18N_EN and from the nl, de and el packs, i18n-lang and i18n-no-hardcoded are green
- [x] #5 Notes list what the local recorder card (Advanced > Debug, #diagRec) shows without PSRAM and whether sensors.rec_no_psram_warning (v2.js:1112) is dead text there, so the coordinator can ask Robert one question; the recorder card is not changed
- [ ] #6 Committed with bin/bump-prerelease.sh in the coordinator slot order (after beta.585 and beta.586); built only after the coordinator announces the slot; no flash, no push, no bench request by this lane
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (the order came complete from the coordinator 12:47, relaying Robert typed 2026-12-10; lane/ux-rtcard-hide from origin/dev 034f45d48, test first). TODAY: v2.js:5329 adds rtelCard() whenever health.remote_telemetry exists (rtel set by applyRtel v2.js:10266, fed from health at v2.js:4306); rtelCard() v2.js:10352-10357 returns title plus the rtel.no_psram notice (v2.js:234) when psram is false; refreshRtelCard() v2.js:10279-10283 swaps it in place. Other surfaces are already quiet without PSRAM: header chip telBadgeState v2.js:10134, question telAskNeeded v2.js:10127, wizard step telOffered v2.js:10123 via telOn v2.js:9389; the Settings rows are hidden by SET_HIDE_ROW v2.js:4968; hash routes only open pages (v2.js:10558-10559), none targets the card. CHANGE: rtelCardShown() = rtel && rtel.psram !== false; v2.js:5329 renders the card only then; refreshRtelCard() removes a card that was shown when psram turns false; the no-PSRAM branch goes; the dead keys rtel.no_psram and rtel.needs_psram (no t() call reads rtel.needs_psram) go from I18N_EN and the nl, de, el packs (i18n-lang requires parity both ways). ADRs: ADR-302 decision 7 (docs/adr ADR-302 line 141, never TLS, ring or upload without PSRAM, an on-write is ignored), ADR-299 (lines 86, 114, 131, 147: never ask and ignore an on-write without PSRAM), ADR-315 (line 166: the local ring is allowed). No Accepted ADR says the card must show a notice; the notice came from TASK-3214 (Robert 2026-12-02) and is replaced by Robert 2026-12-10, so no ADR changes. TESTS: tests/webui/remote-telemetry-ui.test.mjs no-PSRAM test rewritten (no card), a new removal-on-flip test and a key-gone test; remote-telemetry-optin.test.mjs source check updated. NOT changed: the recorder card Advanced > Debug (#diagRec).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence (otgw-ux-designer, 2026-12-10 13:10, lane/ux-rtcard-hide on origin/dev 034f45d48, change not yet committed). RED on the old code: tests/webui/remote-telemetry-ui.test.mjs, the rewritten no-PSRAM test fails with the card present (ids setcard-rtel and rtelNoPsram), the removal-on-flip test fails (card stays), the key-gone test fails (rtel.no_psram in English), and the deep-link test fails with OTGW_DATA_DIR on the old data dir; remote-telemetry-optin.test.mjs source check fails with OTGW_V2_JS on the old v2.js. GREEN on the fix, one test file per node --test call, chrome.exe 0 before and after each: remote-telemetry-ui 11/11, remote-telemetry-optin 16/16, remote-telemetry-card-phone-3225 6/6, remote-telemetry-id-hint 4/4, remote-telemetry-guide-link-3136 2/2, i18n-lang 6/6, i18n-no-hardcoded 3/3, i18n-telemetry-consent-sync 10/10, i18n-followups 4/4, i18n-el-review-3047 4/4, settings-help-pack-keys-2927 6/6; python tests/test_remote_telemetry_settings_switch_consent.py OK (5); python evaluate.py --quick 111 checks, 104 passed, 0 failed, 0 warnings. Screenshots and page facts, synthetic data, Settings > System 390 px dark and light and 1280 px dark: docs/evidence/task-3369/ (before-* = old code, after-*). Page facts: no-PSRAM board card true to false and the word telemetry on the page true to false at all three viewports; PSRAM board card present before and after with an identical SHA-256 of the card HTML at all three viewports. NOT measured: nothing ran on a unit or on a build (no build, no flash, no bench by this lane); the check that a real board without PSRAM sends health remote_telemetry.psram false rests on restAPI.ino:4013 (je.field psram, rt.psram) and RemoteTelemetryDevice.h:1478 (h.psram = platformHasPsram()), read, not run.

Local recorder card on a board without PSRAM, for Robert's one question; read from the code at origin/dev 034f45d48, nothing run on a unit, NOT changed here. It is not on the Sensors page: it is the card #diagRec on Advanced > Debug (v2.html:844). Without PSRAM it stays visible with: heading 'Diagnostic recording' plus 'stays on this gateway until you download it' (h_set.rec_title and h_set.rec_sub, v2.html:845), the status line 'Recording is not available on this board: it needs a board with PSRAM (extra memory).' (sensors.rec_needs_psram, v2.js:1115, chosen at v2.js:6755 when the status says psram false), Start disabled (v2.js:6760), Stop disabled because nothing is active (v2.js:6761), Download disabled unless old data exists (v2.js:6763-6766), and the static note under the buttons 'Records OpenTherm frames, commands, MQTT values and setting changes in RAM; passwords are never recorded. Decode on a PC with scripts/diag_decode.py.' (h_set.rec_note, v2.html:852). Is v2.js:1112 (sensors.rec_no_psram_warning, 'no PSRAM: Stop clears the recording, download it first') dead text there? By code reading yes: it is only appended when the status state is recording and psram is false (v2.js:6749-6753), but remoteTelemetryLocalStart() returns DIAG_REFUSED_NO_PSRAM before any allocation when !platformHasPsram() (RemoteTelemetryDevice.h:1403-1405; localRecording.h:34 and :43), and the boot resume calls the same function (localRecording.ino:38), so a board without PSRAM never reaches the recording state. The same holds for the no-PSRAM variant sensors.rec_recording (v2.js:1108, used at v2.js:6750 when psram is false). Stale wording that says the opposite: the comment at v2.js:6752 and the enum comment at localRecording.h:34 ('and the heap cannot hold the recorder'). Question for Robert (one): hide the recorder card #diagRec on a board without PSRAM as well, for the same reason (no notice, no discussion), or keep it visible with its notice?

Findings, not changed here. (1) The location dialog and row still name remote telemetry on every board: loc.tel_title and loc.tel (v2.js:154-155, built at v2.js:9224), loc.saved_tel (v2.js:181, built at v2.js:9210) and loc.row_hint_set (v2.js:192, built at v2.js:9354). On a board without PSRAM that text points at a feature the UI no longer shows. TASK-3342 (ADR-336) rewrites these strings and COPY-location-ux.md has no no-PSRAM variant (a gap in the copy by otgw-ux-designer), so the choice is: gate those lines on the PSRAM flag inside TASK-3342 (recommended, one lane, no merge clash) or leave them. (2) docs/guides/remote-telemetry.md, section Boards without PSRAM, still describes the title-plus-sentence card and the rtel.no_psram text and cites v2.js:211 and v2.js:216 for it; it also puts the recorder card on the Sensors page, which is Advanced > Debug. otgw-docs updates it once this lands. (3) TASK-3214 AC2 (card says so) is superseded by this task. (4) The consent text rtel.dlg_* is untouched, no consent_ver change. (5) State: change, tests and evidence are in worktree wt-ux-rtcard, branch lane/ux-rtcard-hide, uncommitted: v2.js is a firmware path, so the commit needs bin/bump-prerelease.sh and a rebase onto origin/dev after the beta.585 and beta.586 holders push; build only in the coordinator slot; no flash, no push, no bench request by this lane.
<!-- SECTION:NOTES:END -->
