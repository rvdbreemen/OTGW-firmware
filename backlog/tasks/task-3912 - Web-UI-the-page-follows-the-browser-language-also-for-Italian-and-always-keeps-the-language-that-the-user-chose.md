---
id: TASK-3912
title: >-
  Web UI: the page follows the browser language, also for Italian, and always
  keeps the language that the user chose
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-27T09:38:34Z'
updated_date: '2026-12-28T19:04:07Z'
field_updated_at:
  status: '2026-12-28T19:04:07.047Z'
  assignee: '2026-12-27T09:38:50.558Z'
  content: '2026-12-28T19:04:07.047Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3868000
workflow_history:
  - at: '2026-12-27T09:38:40Z'
    status: To Do
  - at: '2026-12-27T09:38:50Z'
    from: To Do
    status: In Progress
  - at: '2026-12-28T19:04:07Z'
    from: In Progress
    status: Done
    checked: {ac: [1, 2, 3, 4, 5, 6, 7]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An Italian browser without an own choice shows English: Italian is fetched from GitHub Pages, and ADR-362 (point 4) asked for a choice in the menu first. A choice in the menu is kept only when the language pack loads at that moment (setLang() in v2.js). ADR-428 (Proposed) amends ADR-362. By otgw-webui, as beta.1030.

Robert, interactive in the coordinator session, 2026-12-27, 10:34, to the question whether Italian is fetched automatically too: "Ja, automatisch, nog in RC5". Until then his rule of 18 December held: only after the user chooses it.

Robert, typed at the same time: "Indien het overruled wordt door de instelling van een taal, zowel in de firmware als in de web-UI als op de OTGW-site, dan dient dat gerespecteerd te worden, oftewel te onthouden in de browserinstellingen. Dus in het browser lokale opslag sla je de echte gewenste taal op van de gebruiker als die het zelf instelt. Anders volg je de browsertaal."

Not in this task: the pages that the firmware serves itself (update, setup portal, FSexplorer) stay English; Robert, interactive, 2026-12-27, 10:37: "Niet in 2.0.0 (Recommended)". The website is in another repository; on keeping the choice there and following the browser language he said, at the same time: "Ja, bouwen en publiceren (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Without an own choice the page follows the first supported language of the browser, also Italian, and the browser then fetches the Italian pack itself
- [x] #2 An own choice from the menu is kept in the browser at once, also when the pack does not load, and goes before the browser language at every next visit
- [x] #3 The automatic choice is never written to the browser storage
- [x] #4 Without internet, or when the pack is missing, the page stays English and works
- [x] #5 The tests for 1 and 2 are red on the page before the change and green after it
- [x] #6 ADR-428 is Accepted before the change is released, and chapter 3 of the manual (en, nl) describes the new behaviour
- [x] #7 The website (another repository) keeps the language that the visitor chooses in the menu; the English page goes to the kept language, or else to the browser language; a direct link such as /de/ keeps its language. Checked in a real browser before it is published
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
The website belongs to this task after all, as #7, by order of the coordinator, 2026-12-27, 10:41; no task of its own. The text of #7 follows the proposal that Robert answered at 10:37 with "Ja, bouwen en publiceren (Recommended)". Only the pages that the firmware serves itself stay outside this task.

Robert, interactive in the coordinator session, 2026-12-27, 10:54, to the question whether Italian stays automatic when GitHub then sees, without a click of the user, the public internet address and the address of the gateway in the home network: "Ja, toch automatisch". The option said that this stands in ADR-428 and in the release notes.

2026-12-27, otgw-webui, beta.1030. Web page (v2.js): i18nInitialLang() takes the first browser language that the page has, also Italian; setLang() stores the choice at once. ADR-428 (Proposed), chapter 3 in en and nl, CHANGELOG.

Tests, all with the real page. tests/webui/lang-menu.test.mjs in headless Chrome: 9 of 9 green on the new page (11:06), 3 of 9 red on the page of beta.1017 (11:12): a choice whose pack does not load, an Italian browser, an Italian browser without internet. tests/webui/i18n-remote-packs-3566.test.mjs: red on the choice before the change, green after it.

Not verified: a real Italian browser on a real gateway with the pack from GitHub Pages; the tests answer for GitHub.

Website, criterion 7: OTGW-site pull request 43, merge fc7e044, live on 2026-12-27 at 10:54. tools/check_lang.mjs in headless Chrome: 26 of 26 checks pass on the branch and again on the live site (10:57), 11 fail on the site before the change. Checked in Chrome only.

Robert, interactive in the coordinator session, 2026-12-27, 11:22: "Accepteren (Recommended)", to the question whether he accepts ADR-428, with one sentence added about the address of the gateway in the home network. The status in the ADR itself is set on the RC5 lane, because the file is not on dev yet.

RC5 close-out 2026-12-28 (otgw-docs), evidence read back: #1 to #5 tests/lang-menu.test.mjs 9 of 9 and tests/webui/i18n-lang.test.mjs 6 of 6 in the full round (_evidence/rc5b-full/result.txt 12:08:05 and 15:11:17); on the beta.1017 page 3 of 9 red (notes); "an Italian browser without an own choice gets Italian by itself, and nothing is stored" covers #3; tests/webui/i18n-remote-packs-3566.test.mjs 13 of 13. Unit 2 with beta.1044: Italian page by itself (pack of beta.1017 because 1044 not published yet), English stays after reload (bench-unit2/ram/rc5_1044/run.out 12:02:58). #6 ADR-428 Accepted 2026-12-27 (docs/adr/ADR-428) and chapter 3 EN/NL updated (docs/manuals/en/ch03-web-interface.md, docs/manuals/nl/h03-webinterface.md). #7 OTGW-site PR 43 merge fc7e044 live 2026-12-27 10:54, tools/check_lang.mjs 26 of 26 (notes).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The web page follows the browser language (also Italian, fetched from GitHub Pages) when the user made no own choice, and always keeps an own choice in browser storage; the website keeps the choice and maps /en to the kept or browser language (beta.1030, in RC5 v2.0.0-beta.1044). ADR-428 accepted 2026-12-27; chapter 3 EN/NL updated; browser tests red on the beta.1017 page and green now (lang-menu 9 of 9, i18n-remote-packs 13 of 13); bench beta.1044 unit 2 confirmed Italian by itself and English kept after reload; website PR 43 (fc7e044) live, check 26 of 26.
<!-- SECTION:FINAL_SUMMARY:END -->
