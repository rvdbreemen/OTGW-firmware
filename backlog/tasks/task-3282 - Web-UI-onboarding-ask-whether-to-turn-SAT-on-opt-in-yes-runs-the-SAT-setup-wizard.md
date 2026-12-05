---
id: TASK-3282
title: >-
  Web UI onboarding: ask whether to turn SAT on (opt-in); yes runs the SAT setup
  wizard
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-05T07:40:00Z'
updated_date: '2026-12-05T08:55:00Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
ordinal: 1259000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-05 about 08:36 (typed, relayed by the coordinator): "Voeg in de onboarding vragen toe of je SAT wilt inschakelen. Als een gebruiker SAT inschakelt, run dan de onboarding van SAT." Robert 2026-12-05 about 08:37: "SAT moet een opt-in optie zijn." The first-run setup wizard (startOnboarding in v2.js) gets one neutral question whether to turn SAT on. No: nothing changes. Yes: the existing SAT setup wizard (startSatOnboarding) runs as the next step. SAT never ends up enabled unless that wizard is completed. SAT control behaviour and defaults do not change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The first-run wizard asks one neutral question whether to turn SAT on: never pre-selected, no 'recommended', default answer No; Enter, skip, close and Escape all mean No
- [x] #2 Yes runs the existing SAT setup wizard as the next step; satenabled is written only when that wizard completes; cancel or close of it leaves SAT off
- [x] #3 An already-onboarded unit, an update and a settings migration never enable SAT and never show the question again by themselves; a unit with SAT already on or sat_onboarded true is not asked
- [x] #4 Texts in en (built in) and nl, de, el packs via the t() helper; i18n tests green for all four languages
- [x] #5 No concurrent API calls beyond rest_max_inflight; the question and the hand-over fit at 320 px and on a short laptop screen with the buttons reachable
- [ ] #6 Tests red on old code and green after for each path: yes then wizard completed, yes then cancel, no, Enter, Escape, close, already-onboarded, SAT already on; before/after screenshots (synthetic data) en plus one other language at 320 px and desktop; keyboard and focus path checked
- [ ] #7 Byte delta of v2.js and the language packs (raw and gzip) reported before implementing and from the next build log; LittleFS margin respected
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implementation (lane-ux-satonb, local, not pushed): v2.js startOnboarding gets screen 'sat' after telemetry, before Done. Shown only when satenabled and sat_onboarded are both known and false (satOffered). Two equal buttons 'No, leave it off' / 'Yes, set up SAT', neither preselected, focus on No (Enter = No), Escape = No; the wizard has no close button. No: commit() as before, nothing written for SAT. Yes: commit() first-run answers, close wizard, startSatOnboarding('enable'); satenabled is written only by the SAT wizard Finish (unchanged code). satAnswer() guards double clicks (st.committing); commit() stays sequential, so rest_max_inflight is untouched. Step counter counts the extra step.

Evidence: tests/webui/onboarding-sat-optin-3282.test.mjs (Chrome, fake device recording every settings POST): 9/9 pass on the fix. Same file on HEAD v2.js: question screen, No, Enter, Escape, Yes+completed, Yes+cancelled all FAIL (red); the already-onboarded and SAT-already-on cases pass on both (they must: nothing may change). The last two old-code results were cut by my kill of a hung run (not counted). tests/webui/onboarding-sat-i18n-3282.test.mjs 4/4 (en built in; nl/de/el five keys, no nudge words). Existing i18n-lang 6/6, i18n-no-hardcoded 3/3, i18n-followups 4/4, one file per call, chrome.exe 0 afterwards. Screenshots (synthetic data) OTGW-field-data/ux-3282-2026-12-05/sat-question-{en,nl}-{320,700,1280}.png: no horizontal overflow, buttons 44 px high, focus on No.

Bytes (CRLF normalised, gzip -9, vs HEAD): v2.js raw +3594 gz +794; nl.json +343/+116; de.json +376/+108; el.json +596/+125; total gz +1143 B (limit 1536 B). Real LittleFS delta still to read from the next build log (AC7). Not verified: on a real device; the 'close' path (the first-run wizard has no close control, Escape covers it); a before screenshot (the old wizard went straight to Done); hand-over at 320 px of the SAT wizard itself (existing code).

Register: private submodule docs/sat/decisions was NOT readable in my tree. Checked by otgw-architect 08:4x, read-only (register 80e9571, 600 entries): no conflict. Entries relied on, by number only: 34 (assistant should match the Home Assistant config flow; agrees, Yes runs the existing wizard unchanged), 202/203 (heat-pump type offered from the wizard's own answer; agrees while the wizard questions stay), 70/72 (wizard does not write satcoefficient in Automatic; 3282 adds no write). No entry decides SAT default on/off, opt-in wording, the enable confirmation or what first run may ask or write. Robert 2026-11-21 'SAT is designed to work out of the box' concerns settings once SAT is on, not satenabled. I do not claim register agreement myself.
<!-- SECTION:NOTES:END -->
