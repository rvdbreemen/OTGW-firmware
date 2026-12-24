---
id: TASK-3461
title: >-
  Web UI: split the Credits 'Built on' card into OTGW makers and Software we
  build upon (Robert)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T12:19:18Z'
updated_date: '2026-12-24T01:23:48Z'
field_updated_at:
  content: '2026-12-24T01:23:48.448Z'
  status: '2026-12-24T01:23:48.448Z'
  assignee: '2026-12-24T01:23:48.448Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1371000
workflow_history:
  - at: '2026-12-24T01:23:48Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert (via the coordinator, 2026-12-16, with a screenshot of the Credits tab): split the "Built on" card (v2.html setCredits, h_set.about_credits) in two cards. Card 1, the OTGW makers, in this order: Schelte Bron, George Ntellas (Sergeant D; keep the existing lines incl. who wrote the SAT code), Alex Wijn (Alexwijn), Tim, Nodo Shop, and last Ihor Melnyk. Card 2, the software libraries we build upon ("not specifically OTGW but important enough to mention"): Bert Melis (espMqttClient), Jens Fleischer (FSexplorer), RobR (S0 pulse counter) plus the closing line naming the open-source library authors. Not part of the beta that is soaking now; rides a later beta. Web UI only (v2.html, v2.js built-in English, i18n/nl.json, de.json, el.json, tests/webui). OPEN FACT: who "Tim" is (full name, one-line role, any link) is not in the repo; it must come from Robert and is not invented here.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Open fact answered by Robert: who Tim is (name and one-line role; no link) and recorded in the task notes with his words; nothing invented
- [x] #2 Credits page shows the OTGW makers card (Schelte Bron, Tim Steele (tjfs), George Ntellas, Alex Wijn, Nodo Shop, Ihor Melnyk, in that order) and the Software we build upon card (Bert Melis, Jens Fleischer, RobR, closing libraries line); before and after screenshots from headless Chrome
- [x] #3 Built-in English and the nl, de and el packs carry the new keys and not the dropped one; credits-page, i18n-lang and i18n-no-hardcoded webui tests green (one file per run), credits-page test updated and red on the old markup
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Current state (v2.html 918-935, read 2026-12-16): three cards on page-credits: setAbout "Makers" (Robert), setCredits "Built on" (9 rows: Schelte, George, Alex, Nodo Shop, Ihor, Bert, Jens, RobR, closing libraries line), setContrib "Community". Keys h_set.about_* in v2.js (18 hits, built-in English) and i18n/nl.json, de.json, el.json (only these three packs exist). tests/webui/credits-page.test.mjs asserts about_credits = "Built on" (lines 94-96) and the ids setAbout/setCredits/setContrib (line 26).
Plan:
1. Open question to Robert (via coordinator), build everything else meanwhile: who is Tim (display name, one-line role in the same style as the other rows, optional link). Row is added with a placeholder only in the lane, never shipped without the answer.
2. Titles (proposal, Robert's own words as base): card 1 "OTGW makers" (key h_set.about_otgw, id setCredits kept so the ABOUT_IDS contract holds); card 2 "Software we build upon" (key h_set.about_software, new id setLibs). Collision to decide: the existing first card is already titled "Makers" (Robert). Recommendation: keep "Makers" for Robert and use "OTGW makers" for card 1, as Robert wrote; alternative "OpenTherm Gateway and SAT" if two "makers" titles read badly on the screenshot.
3. Card 1 rows in Robert's order: Schelte Bron, George Ntellas (Sergeant D) with both existing hint lines (about_george, about_george_code), Alex (Alexwijn) with the existing link rows, Tim (open), Nodo Shop, Ihor Melnyk last. Existing keys and link attributes reused; no text rewritten except what the order needs. Ihor keeps his role line (OpenTherm library for OT-Direct) although he is last.
4. Card 2 rows: Bert Melis, Jens Fleischer, RobR, then the closing libraries line (about_libs) kept as the last row. The line starts with "And the authors", which still reads right under a list of three people; check on the screenshot, reword only if it does not.
5. Remove the key h_set.about_credits (no longer used) from v2.js and the three packs; add h_set.about_otgw and h_set.about_software and the Tim keys in v2.js (English) and nl/de/el via the translate_webui_otgw-firmware skill (sync mode), glossary kept. Names stay untranslated (data-i18n-skip).
6. Tests: update credits-page.test.mjs (ids, the "Built on" assertion becomes two titles, order of the six makers, the three library rows, each pack has the new keys and not the old one); add a check that both card ids exist on page-credits and that no person row appears twice. Run the Chrome-free file, then i18n-lang and i18n-no-hardcoded, one file per node --test, Chrome gates and lock as usual.
7. Evidence: before and after screenshot of the Credits tab (desktop light, 375 px dark, and nl once) from headless Chrome; the page holds no personal data. No ifdef, no firmware C++, no ArduinoJson; data/ is a firmware path so the commit carries a prerelease bump and rides a later beta; dev is frozen for pushes, work stays in the lane until the coordinator lifts it.
ADR check: ADR-318 (browser may call two named HTTPS services) and ADR-221 (i18n packs) are not touched; credits.* data-services card unchanged.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert via the coordinator, 2026-12-16: Tim = Tim Steele (aka tsjf), the Nodoshop hardware PCB designer of the OTGW Classic board and the OTGW32 PCB; he ranks high on the OTGW maker card, along Schelte, Nodoshop, George and others. Built order for Robert's check on the screenshot: Schelte Bron, Tim Steele (tjfs), George Ntellas, Alex Wijn, Nodo Shop, Ihor Melnyk (Tim moved directly under Schelte; his earlier list had him fourth). Handle spelled tjfs as in README, CONTRIBUTORS.md and Discord; his message says tsjf, to confirm. No link: none in the repo.

Route (Robert via the coordinator, 2026-12-16, interactive): 'Deze credit fix moet met prioriteit geimplementeerd worden.' and 'Eigen snelle beta direct na 635 (Recommended)'. So TASK-3461 is top priority and rides its own small beta right after beta.635, soak 15 min (web UI data files only), nothing else rides along. Order: commit prepared in the lane with the prerelease bump, held until the coordinator gives the push slot; after the 635 push the lane is rebased onto origin/dev and re-bumped above the final tip; then build and bench request through the coordinator. Chrome screenshot pass after the Chrome slot.

2026-12-24: AC2 has a new text, the order that is shipped. Robert, interactive in the coordinator session, asked 01:01, on this order: "Ja, zo laten (Recommended)". The handle tjfs equals the Discord account name (read back 2026-12-24). Old text: Credits page shows the OTGW makers card (Schelte Bron, George Ntellas, Alex Wijn, Tim, Nodo Shop, Ihor Melnyk, in that order) and the Software we build upon card (Bert Melis, Jens Fleischer, RobR, closing libraries line); before and after screenshots from headless Chrome

2026-12-24: AC1 no longer asks for a link. Robert, interactive in the otgw-docs session, answer read 02:18 on 2026-12-24: "Ja, geen link (Recommended)". Old text of AC1: Open fact answered by Robert: who Tim is (name, one-line role, link) and recorded in the task notes with his words; nothing invented
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The Credits page has two cards instead of one "Built on" card: "OTGW makers" and "Software we build upon". Tim Steele (tjfs) is on it. Built in abcfb3783, in public betas since beta.636.

Evidence per criterion, checked again on the current page on 2026-12-24:
- AC1: Robert's words about Tim Steele are in the notes of 2026-12-16. The handle tjfs equals the Discord account name.
- AC2: screenshots from headless Chrome, before (page of abcfb3783^) and after (current page): OTGW-field-data/_builds/artifacts-b2b/tests-3778/credits-old.png and credits-new.png. The page shows both cards with the names in the order of AC2. Robert on that order, interactive, 2026-12-24 01:01: "Ja, zo laten (Recommended)".
- AC3: credits-page 14 of 14, i18n-lang 6 of 6 and i18n-no-hardcoded 3 of 3 green. The credits-page test on the old markup: 4 tests red.

Not verified: the page on a real phone. The Italian texts were not read by a native speaker.
<!-- SECTION:FINAL_SUMMARY:END -->
