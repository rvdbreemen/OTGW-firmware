---
id: TASK-3295
title: >-
  Web UI: credit links in the location dialog and SAT credit line get a 44 px
  touch target
status: Done
assignee:
  - '@claude'
created_date: '2026-12-06T23:32:58Z'
updated_date: '2026-12-07T06:26:08Z'
labels:
  - webui
dependencies: []
ordinal: 1258000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3249 AC4 (Robert 2026-12-06: enlarge the credit link). 3249 fixed .wx-credit a with padding-block 16px and margin-block -16px (1d658af23). The links in .loc-credit a and .sat-credit a still have padding-block 4px. Design the same no-shift form with evidence.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 SAT weather card credit link (.sat-credit a) is at least 44 px high as a touch target; the credit line may move +8 px once (margin-top 16 px) while weather shows; the location dialog credit stays 23 px as a known deviation, recorded (Robert, interactive, 2026-12-07 05:47, 'Alleen SAT-kaart (Recommended)'); test red on old CSS, green on the fix
- [x] #2 Widths 320 and 375 px light and dark: no horizontal scroll, no neighbouring control under the padded box; screenshots with synthetic data
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 05:5x Robert (interactive, 05:47, via coordinator): AC1 = 'Alleen SAT-kaart (Recommended)'. Rewritten AC1 to apply: SAT weather card credit link >= 44 px, +8 px layout shift once allowed (only while weather shows); location dialog credit deliberately small, 23 px, residual risk low (attribution link). Why: the 3249 form (padding-block 16px, margin-block -16px) measured on the dialog overlaps the last result row by 8 px, the primary button by 6 px and the two credit links by about 32 px (sentences wrap onto two lines at 320 and 375); on the SAT card it overlaps the Change location button by 8 px, solved by .sat-credit margin-top 8 to 16 px. Context only, not the reason: WCAG 2.2 AA 2.5.8 needs 24 px and exempts inline links; 44 px is AAA. Evidence: tests/webui/credit-hit-area-3295.test.mjs, fix pass 10 fail 0, old data pass 5 fail 5 (SAT subtests at box 23 px), chrome 0 before and after; failed first attempt and runs in OTGW-field-data/ux-3295-2026-12-07/. Dialog test is a documented measurement (logs known deviation), not enforced. NOT measured: device render of the SAT card, screenshots, build.

2026-12-07 07:2x pushed ebb5c3e21 (beta.567, rebased over 89c2f0e47; git diff 7949644f9 HEAD over src, scripts, platformio.ini = empty, so the pushed src equals the benched build 567+7949644). Bench .63 (ledger 07:17): link box 102 x 47 px in 375/320 light/dark, no overlap with Change location, no sideways scroll, view buttons 52 px, computed margin-top 16 px on .sat-credit. Gap button to credit measured 66 px (375) and 80 px (320), not 16: the 16 px is the margin above the credit measured from the PRECEDING element, not from the button. Between them sit #satCoords (inline span after the button, v2.html:459, shows 'lat, lon' or the no-location text, v2.js:8429) and #satLocHint (div, margin-top 8px, v2.html:460, hidden unless satLocHintKind returns ha, ha_weather_loc or hint, v2.js:8662-8673, and then wraps over one or two lines at narrow widths); so gap = coordinates/hint height + 8 px + 16 px. Any 'credit sits 16 px under the button' wording in my screenshots or notes means from the previous element. I did not read the hint content on the bench unit; the explanation of 66/80 px is from the code, not measured. NOT measured: comparison against the 566 binary (the +8 px container growth was only emulated), dialog credit, Home credit, nl/de/el, 1400 px, a clean device screenshot.

2026-12-07 07:3x AC1 rewritten to the SAT card scope by Robert's decision (interactive answer 'Alleen SAT-kaart (Recommended)', 2026-12-07 05:47, relayed by the coordinator; original text: Location dialog credit links and .sat-credit links at least 44 px as a touch target without moving the layout). Ticked with: test credit-hit-area-3295 red on old data (5 fail) and green on the fix (10 pass), plus bench .63 ledger 07:17 on 567+7949644: link box 102 x 47 px in 375/320 light/dark, no overlap with Change location, no sideways scroll. Dialog credit 23 px = known deviation recorded. AC2 left unticked: SAT card part has test + screenshots + bench; ticking is the coordinator's/bench-tester's call because the dialog part is a documented measurement only.

2026-12-07 07:3x AC1 rewritten to the SAT card scope by Robert's decision (interactive answer 'Alleen SAT-kaart (Recommended)', 2026-12-07 05:47, relayed by the coordinator; original text: Location dialog credit links and .sat-credit links at least 44 px as a touch target without moving the layout). Ticked with: test credit-hit-area-3295 red on old data (5 fail) and green on the fix (10 pass), plus bench .63 ledger 07:17 on 567+7949644: link box 102 x 47 px in 375/320 light/dark, no overlap with Change location, no sideways scroll. Dialog credit 23 px = known deviation recorded. AC2 left unticked: SAT card part has test + screenshots + bench; ticking is the coordinator's/bench-tester's call because the dialog part is a documented measurement only.

Bench-tester 2026-12-07 07:20, device check of beta.567+7949644 on .63 (OTA 07:12, ino.bin sha256 6f2656417d7a7cf771bb8e95, settings diff empty); ledger OTGW-field-data/_builds/2.0.0-beta.567+7949644.md. Measured on the SAT Weather card (#satWeatherCredit, visible in Control and Technical views) at 375 and 320 px, light and dark: credit link box 102 x 47 px, no overlap with the Change-location button, document scrollWidth equals clientWidth (no horizontal scroll), view buttons 52 px, card height 345 px (375) and 359 px (320).

NIET gemeten: 566-vergelijking +8 px (alleen geëmuleerd met inline margin-top 8 px en link zonder padding op de 567-pagina: kaart 337 (375) en 351 (320) tegen 345 en 359, dus +8 px; geen 566-binary), dialoog-credit in de location dialog (niet gemeten op dit device; de bekende afwijking is 23 px), Home-credit op deze build, nl/de/el, 1400 px, geen schone device-screenshot (PNG's bedekt door de 'No boiler detected'-dialoog en een BLE-toast).

Afstand knop tot credit gemeten 66 px (375) en 80 px (320), niet 16 px; ux verklaart dit uit de code (coords-span, hint-div en 16 px marge vanaf het voorgaande element), geen defect volgens de coordinator. AC-status: geen AC door mij getikt. AC1 noemt ook de location-dialog-links (niet device-gemeten) en 'test red on old CSS' (developer); AC2 vraagt screenshots met synthetic data (niet geleverd). De device-cijfers hierboven zijn bewijs voor de .sat-credit-helft van AC1 en voor 'geen horizontale scroll / geen overlap met de knop' van AC2; wie de AC tikt moet de rest zelf afdekken of een waiver van Robert quoten.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 (rewritten to the SAT card scope by Robert, interactive 2026-12-07 05:47, 'Alleen SAT-kaart (Recommended)'): .sat-credit a gets display:inline-block, padding-block 16px, margin-block -16px and .sat-credit margin-top 16px (+8 px once while weather shows), pushed ebb5c3e21 as beta.567. Evidence: credit-hit-area-3295 test red on old data (5 fail, link box 23 px) and green on the fix (10 pass); bench .63 ledger 07:17 on 567+7949644: link box 102 x 47 px in 375/320 light/dark, no overlap with Change location, no sideways scroll. AC2: synthetic screenshots before and after, light and dark, 320 and 375 px, in OTGW-field-data/ux-3295-2026-12-07/ (before-sat-*, after-sat-*), plus the same bench measurement (no scroll, no overlap, 4 combos); dialog credit has no padded box (documented, 23 px, known deviation recorded). Gap button to credit 66/80 px on the bench is from #satCoords/#satLocHint, margin 16 px is from the previous element. NOT measured: 566-binary comparison (+8 px only emulated), dialog credit on the device, Home credit, nl/de/el, 1400 px, a clean device screenshot.
<!-- SECTION:FINAL_SUMMARY:END -->
