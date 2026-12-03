---
id: TASK-3214
title: >-
  Remote telemetry is off and not configurable on a unit without PSRAM: card
  says so, settings refuse it, onboarding skips the question
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-02T22:52:00Z'
updated_date: '2026-12-03 23:51'
labels:
  - telemetry
  - firmware
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1039000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-02 23:51: remote telemetry must be disabled when the unit has no PSRAM. The Remote telemetry card must state that there is no PSRAM (nothing more). The card must not be configurable from settings then (REST/UI refuse the opt-in). Onboarding or device configuration skips the telemetry question when there is no PSRAM, because telemetry is not possible there. Bench units: .76 (OT-Direct, check PSRAM) and .63.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 firmware: with no PSRAM the opt-in cannot be turned on by settings, REST or MQTT/import, and an existing opt-in is ignored (off), host test red on current code then green
- [x] #2 web UI: the Remote telemetry card shows that the unit has no PSRAM, controls disabled, texts in en/nl/de/el, screenshot per language
- [ ] #3 onboarding/first-run: the telemetry question/dialog is skipped with no PSRAM, shown with PSRAM; evidence on a no-PSRAM and a PSRAM unit (bench-tester)
- [ ] #4 docs and consent text consistent
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 10:40 otgw-poc-dev, read-only gap list for the no-PSRAM rule (Robert 2026-12-02 23:51), against origin/dev 484f1d5a0. Nothing run on a unit; .76/.63 unreachable (laptop lost the 88.x LAN). Whether .76 really has no PSRAM is not verified. | ALREADY DONE in code (needs bench evidence only, AC3): (a) upload refused: remoteTelemetryStart() returns without PSRAM (RemoteTelemetryDevice.h:1709), so no recorder core, queue, task, TLS; (b) the consent dialog is never asked: rtel::askNow(psram,...) returns false (RemoteTelemetryPolicy.h:264), askAgainForConsent and mayUpload also need psram (:277-284), health ask=false; (c) first-run wizard step skipped: v2.js telOffered() needs the setting remotetelemetrypsram=true (v2.js:9315, used :8634), and maybeTelAsk needs rtel.psram !== false (:9319); (d) settings.ini and import: 'remotetelemetry' in a settings file is never applied (settingStuff.ino:1101-1105, on every board); (e) MQTT: no remotetelemetry command or topic exists in the code (grep), so AC1's MQTT leg has nothing to close; (f) the card shows the English 'Not available on this board ... needs PSRAM' (rtel.no_psram, v2.js:151) and the switch is disabled and unchecked (v2.js:9546-9550). | GAPS: G1 REST POST remotetelemetry=true on a no-PSRAM unit answers HTTP 200 with the body although nothing happens: remoteTelemetryRequestOptIn() returns silently (RemoteTelemetryDevice.h:1693) after restAPI.ino:4764-4778 already replied; AC1 'REST refuses' fails today. Fix: refuse in the handler with a 4xx JSON error when the board has no PSRAM and the value is on (off stays allowed so a stale opt-in can be cleared); put the decision in a pure rtel:: function (host test red on current code, green on the fix). Size: firmware small. G2 stale NVS optin=1 (a unit that was opted in before, or NVS copied) on a no-PSRAM unit is still reported as on: remoteTelemetryOptIn() returns the raw NVS value (RemoteTelemetryDevice.h:1647-1661), so health.remote_telemetry.optin=1 (restAPI.ino:3738), GET settings remotetelemetry=true (restAPI.ino:4340), the header badge shows 'alert' (v2.js telBadgeState: optin===1 and svc off) and the card state reads on. AC1 'an existing opt-in is ignored (off)' fails today. Fix: one effective-optin function (psram ? stored : off) used by health, GET settings and ask; NVS value left untouched. Size: firmware small (one function + host test), no web change needed for the badge once optin reads 0. G3 the card on a no-PSRAM unit still renders the other rows (status, gateway ID row, consent row, 'What is sent' link, delete paragraph) next to the notice (v2.js:9540-9600): Robert wants the card to say only that there is no PSRAM. Fix in v2.js: if no PSRAM render title + notice only (decide: keep the Experimental badge?), no switch, no rows. Size: web-only small (ux-designer lane). G4 i18n: rtel.no_psram is English in the nl/de/el packs (the ADR-309 English rule covers consent text only, this is not consent text); TASK-3211 (ux-designer, local 09d7c2475) translates the card keys, check that it includes no_psram and the shortened wording. Size: i18n small. G5 docs: TASK-3136 user page and the settings help text must say no-PSRAM units cannot use it; consent text unchanged (the dialog never shows there). Size: docs small. G6 tests/evidence: host test for G1+G2 (red then green), v2 screenshot per language (AC2), bench on .76 (no dialog, card says no PSRAM, POST refused, no TLS attempt in telnet, no heap change) and on .63 (dialog still appears, nothing regresses) by the bench-tester. | Open question for Robert: the local diagnostic recording (ADR-268, /api/v2/diag/recording*) can still start on a no-PSRAM board with an 8 KB heap ring (RemoteTelemetryDevice.h:1392-1401, refused when heap would fall under the ADR-030 margin). Rule says telemetry is off there; should that local recorder also be off on no-PSRAM, or stay? Order of work suggestion: G1+G2 firmware together (~1 task slot, host test), G3+G4 in the web lane, bench together.

Web part (otgw-ux-designer, lane wt-ux-3214, 2026-12-03): G3 rtelCard returns early on psram===false with title + the no-PSRAM note only (no Experimental badge, switch, status, ID, consent, link or delete hint; a stored opt-in is not shown). G4 rtel.no_psram translated in nl/de/el. Test remote-telemetry-ui: no-PSRAM test red on origin/dev 5418a7c0f (present: rtelSwitch, rtelMore, rtelExperimental), green on the fix; remote-telemetry-ui 10/10, optin 16/16, id-hint 4/4, i18n-lang 6/6, i18n-no-hardcoded 3/3, i18n-followups 4/4, one file at a time. Screenshots en/nl/de/el, 1400 light and 375 dark, 0 overflow, 0 exceptions: scratchpad shots-3214. Not checked: header chip 'Telemetry offline' still shows on a no-PSRAM unit (not in G3/G4); real unit.

Web part addendum (coordinator + poc-dev, 2026-12-03 11:55): the header chip 'Telemetry offline' is also hidden on psram===false (telBadgeState). Test red first: remote-telemetry-optin badge test (optin 0/1/2 x svc 0-4 with psram:false all hidden) and remote-telemetry-ui no-PSRAM test (hdrTel hidden with optin 1, svc 3); green after the fix; optin 16/16, ui 10/10, id-hint 4/4, i18n-lang 6/6, i18n-no-hardcoded 3/3.

AC2 evidence (otgw-ux-designer, 2026-12-04 00:3x, docs-only). Web UI part is on dev as 38b269b9f: on a board with psram=false the Remote telemetry card shows only its title plus the rtel.no_psram note, no switch and no Learn more, and the header chip is hidden. Screenshots of that card, Settings > System at 390 px, light theme, synthetic fake device (psram:false, hostname otgw), one per language: docs/evidence/task-3214-ac2/nopsram-en-390-light.png, nopsram-nl-390-light.png, nopsram-de-390-light.png, nopsram-el-390-light.png. Each shows the card with the sentence 'Not available on this board: remote telemetry needs a board with PSRAM (extra memory). Nothing is ever sent.' in that language; no overflow at 390 px in any of the four. Script that made them: docs/evidence/task-3214-ac2/shots.mjs (run from repo root, harness tests/webui/lib/page-harness.mjs). Tests run on this tree at origin/dev: node --test tests/webui/remote-telemetry-ui.test.mjs = 10 tests, 10 pass, 0 fail, including 'no PSRAM: the card in light mode (390 px)' and 'the no-PSRAM reason is translated in nl, de and el'. NOT verified: the nl, de and el texts were not read by a native speaker; a real board without PSRAM (this is a fake device on 127.0.0.1); a phone; remote-telemetry-optin.test.mjs was not rerun in this session. AC2 is not ticked by me; the task owner ticks it from this note.

2026-12-04 01:0x otgw-poc-dev (owner): AC1 evidenced by tests/test_remote_telemetry_no_psram_gate.py + test_remote_telemetry_optin*.py (chain commit 24f7517c2 on lane-poc-nopsram, not yet on dev). AC2 ticked on otgw-ux-designer's evidence docs/evidence/task-3214-ac2/ (commit 9644d71a4): I opened nopsram-en, nopsram-de and nopsram-el 390-light.png myself: the Remote telemetry card shows the text 'Not available on this board: remote telemetry needs a board with PSRAM (extra memory). Nothing is ever sent.' (de, el translated, same layout) and shows no switch or buttons at all, so the controls are absent rather than greyed out. nl png present, not opened by me. His not-verified list stays: nl/de/el not read by a native speaker, fake device, no phone, optin test not rerun. AC3 (onboarding on a no-PSRAM and a PSRAM unit) = bench-tester, AC4 (docs and consent text) open. Status stays In Progress.
<!-- SECTION:NOTES:END -->
