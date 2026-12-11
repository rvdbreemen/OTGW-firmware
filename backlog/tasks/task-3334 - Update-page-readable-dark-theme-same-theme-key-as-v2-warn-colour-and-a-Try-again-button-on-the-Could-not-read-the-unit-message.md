---
id: TASK-3334
title: >-
  Update page: readable dark theme, same theme key as v2, warn colour and a Try
  again button on the 'Could not read the unit' message
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-09T06:36:55Z'
updated_date: '2026-12-11T14:46:54Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1298000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the ux review of TASK-3320 (OTGW-field-data/ux-3320-review-2026-12-09/FINDINGS.md), every claim re-checked in the source: (1) update.html has html.dark box backgrounds (#2b2b2b, .note #3a3a3a, .warn #4a4020) but no body text or page colour, so text stays black on dark boxes: contrast 1.48 to 2.05:1 (recomputed from the hex values); (2) update.html:22 reads localStorage 'theme' only, v2.js:2249 writes 'otgw-theme', v2.html:16 reads both; (3) #unitInfo (update.html:98) is a blue note also when the read failed, only the line below is amber; (4) the failure line says 'Reload this page to try again' with no control (update.html:857). LOW: role=status/alert on the two messages, a 'try n of 3' while waiting, clearer auth and not-JSON sentences.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Dark theme on /update: body text and page background are set, links readable; recomputed contrast of text on every dark box is at least 4.5:1 (test on the real update.html)
- [x] #2 update.html picks the theme from otgw-theme, then theme, like v2.html (red test on the real page: otgw-theme=dark gives html.dark)
- [x] #3 A failed unit read shows #unitInfo in the warn style and offers a Try again button that runs the read again; success clears the warn style (red test on the real page)
- [x] #4 #unitInfo has role=status and the failure note role=alert; auth and not-JSON sentences say what to do; screenshots before and after at 320 px and desktop, dark and light, synthetic data
- [x] #5 python evaluate.py --quick no new FAIL; prerelease bumped with bin/bump-prerelease.sh; tests one file per call
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-09 otgw-webui. Every ux claim re-checked first: (2) update.html:22 read only 'theme'; v2.js:2249 writes 'otgw-theme'; v2.html:16 reads both. (1) update.html had html.dark box backgrounds (lines 31, 55, 57) and no body text/page colour; recomputed contrast of the rendered colours in Chrome: unit note 1.85, warn note 2.05, summary 1.48, link on #2b2b2b 1.51 (ux: 1.85/2.05/1.48/1.51, same). (3) #unitInfo was class note also on failure. (4) the failure line told the user to reload by hand. FIX in update.html: theme read otgw-theme then theme then prefers-color-scheme (like v2.html); html.dark body #1e1e1e/#e6e6e6, links #8ab4f8; dark buttons for #ghCheck/#ghCancel (they inherit the text colour: found by my own first attempt, which made 'Look for a newer release' 1.07:1) and dark disabled state; #unitInfo gets class warn and role=status, failure note role=alert plus a Try again button (id unitRetry, #oneRetry is the run-failure button) that calls preflight(); clearer auth and not-JSON sentences. NOT DONE: ux LOW 6 ('try 2 of 3' while waiting) needs a progress hook through snapshot/readInfo and its tests; left out, small follow-up if wanted. EVIDENCE: new tests/webui/update-page-dark-retry-3334.test.mjs, 5 tests on the real page. RED on origin/dev update.html (OTGW_UPDATE_HTML=update-old.html): 4 of 5 fail ('otgw-theme=dark gives html.dark', 'unitNote contrast 1.85 ... warnNote 2.05, summary 1.48, link 1.51', '#unitInfo is a warning when the read failed: note'). GREEN on the fix: 5/5. Mutant without the dark button rule: fails 'ghCheck contrast 1.07', so the check bites. Other update tests, one file per call: update-auto-return 4/4, update-github-source 18/18, update-github-ui 10/10, update-manual-unchanged 5/5, update-orchestrator 50 pass 11 skipped (same 11 skipped without my change), update-preflight-page-3320 3/3, update-snapshot-retry-3320 8/8. Screenshots (synthetic fake unit, before = origin/dev, after = fix): OTGW-field-data/ux-3334-2026-12-09/{before,after}-{dark-320,dark-1280,failed-320,light-1280}.png. evaluate --quick: 104 pass 0 warn 0 fail. Bump beta.581 -> beta.582 (this lane also holds TASK-3333 at beta.581; dev TASK-3253 also took beta.581, so rebase and re-bump after its push). Not verified: a real unit or phone, real screen reader, the timeout case on screen, a build, a bench.

2026-12-09 second-reader round (ux, update.html 63fec97bb, real page in headless Chrome). Closed: 4a focus: after Try again the button is removed by preflight(); preflight(fromUser) now puts the focus on the new Try again after a failed retry and on #unitInfo (tabindex -1) after a successful one; the first load does not steal the focus. 4b: #unitRetry shares the #ghCheck style (padding, border, margin-top 8 px; dark variant), measured 71x21 px before, now above 24x24 (WCAG 2.2 target size). 5b: live regions: #unitInfo stays role=status (static in the markup, present before any change) and announces the failure; the failure note no longer carries role=alert, so nothing is announced twice (a deliberate deviation from 'set the role before insert': there is no second alert any more); the button has aria-describedby to the note so the guidance is read on focus. TESTS: update-page-dark-retry-3334 extended (focus after a failed retry and after a successful one, no focus steal on load, size >= 24x24 and margin-top > 0, no alert in #oneWarn, aria-describedby): 5/5 green; red on the previous commit page (first assertion: alerts); each new check shown red on its own by four mutants of the fixed page (no button focus: active BODY; no #unitRetry style: 71,21,0 and contrast 2.1; no aria-describedby; no #unitInfo focus). update-snapshot-retry-3320: source locator 'function preflight()' -> 'function preflight(' (the new parameter), 8/8. Neighbours: preflight-page-3320 3/3, manual-unchanged 5/5, github-ui 10/10, auto-return 4/4. evaluate --quick 104/0/0. Screenshot after the round: OTGW-field-data/ux-3334-2026-12-09/after2-failed-320.png. NOT SEEN: real screen reader, a phone, a real unit. ONLY NOTED, NOT DONE (existing, not caused by this task): the disabled Update button is grey in dark, #ghInstall white on #2e9d57 is 3.46:1 in both themes; separate low task if wanted.

2026-12-09 08:06 coordinator accepted round 2 and the live-region choice. For the record, literally: a screen reader was NOT assessed (focus order, live region and aria-describedby are checked in the DOM of the real page in headless Chrome only, not heard through NVDA/VoiceOver/TalkBack). A failed unit read is announced through a polite live region (role=status on #unitInfo), not an assertive one: there is no role=alert in #oneWarn, so the announcement waits for the screen reader to finish its current speech.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Shipped on origin/dev as 304d8ecb7 and 3457573c6 plus note 5f5cbbcca (stack 178e48ea2, beta.599 to 603), benched as part of build 2.0.0-beta.602+1a955d8 on unit .76 (ledger OTGW-field-data/_builds/2.0.0-beta.602+1a955d8.md: bench-tester lines of 2026-12-11 for the page checks and for the file-chooser regression pass).
AC1 (dark contrast): tests/webui/update-page-dark-retry-3334.test.mjs on the real update.html, 5 tests; on origin/dev update.html 4 of 5 fail (unit note 1.85, warn note 2.05, summary 1.48, link 1.51 before); green on the fix, 5 of 5, a mutant without the dark button rule fails with ghCheck contrast 1.07, so the check bites. Hardware (.76, /update served by the unit, headless Chrome): dark at 1280 and 320 px unit line 9.11, summary 11.34, body 13.36, GitHub box 8.01, lowest link 6.72; light 19.26, 20.23, 21.0, 17.98, link 9.05; no sideways overflow at 320.
AC2: update.html reads otgw-theme, then theme, then prefers-color-scheme, like v2.html; red on origin/dev (otgw-theme=dark gave no html.dark), green on the fix; on .76 localStorage otgw-theme dark gives html.dark true and light gives false.
AC3: a failed unit read shows #unitInfo as class warn and a Try again button that runs the read again; success clears the warn style; red on origin/dev, green on the fix. On .76 (device/info answered 503 by an XHR wrapper inside the page): note warn, Try again 89 x 35 px with 8 px margin, click gives the unit line back, button gone, focus on #unitInfo, 0 exceptions in both themes.
AC4: #unitInfo has role=status, the failure note has no role=alert (a deliberate choice recorded in the notes and accepted by the coordinator: one polite announcement, nothing twice); auth and not-JSON sentences say what to do. Screenshots before and after (synthetic data) in OTGW-field-data/ux-3334-2026-12-09/ (before-dark-320, before-dark-1280, before-light-1280, before-failed-320, after-*, after2-* after the second-reader round).
AC5: python evaluate.py --quick 104 passed, 0 failed at the time of the change, 105 passed, 0 failed on the pushed stack; prerelease bumped with bin/bump-prerelease.sh; neighbours one file per call: update-auto-return 4/4, update-github-source 18/18, update-github-ui, update-manual-unchanged 5/5, update-orchestrator 71/71 with the artifacts (pushed stack), update-preflight-page-3320 3/3, update-snapshot-retry-3320 8/8. Pushed stack: 32 page files, 0 fail, 0 skipped. File-chooser regression on .76 (bench-tester, TASK-3384 AC5a, same page): a real flash through /update from 602 to 598 ran every step in order, 35 settle values each seen once, ended with the Done text, settings 169 keys before and after with no difference; n=1.
NOT verified: a real screen reader (focus order, live region and aria-describedby were checked in the DOM of the real page in headless Chrome only, not through NVDA, VoiceOver or TalkBack); a phone; the 503 cases on hardware are synthetic answers made inside the page. Not done, only noted: the progress text 'try 2 of 3' while waiting (ux LOW 6), the disabled Update button that is grey in dark, and #ghInstall white on green at 3.46:1 in both themes (existing, not caused by this task).
<!-- SECTION:FINAL_SUMMARY:END -->
