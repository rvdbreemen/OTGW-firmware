---
id: TASK-3295
title: >-
  Web UI: credit links in the location dialog and SAT credit line get a 44 px
  touch target
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-06T23:32:58Z'
updated_date: '2026-12-07T04:49:00Z'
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
- [ ] #1 Location dialog credit links and .sat-credit links are at least 44 px high as a touch target without moving the layout; test red on old CSS, green on the fix
- [ ] #2 Widths 320 and 375 px light and dark: no horizontal scroll, no neighbouring control under the padded box; screenshots with synthetic data
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 05:5x Robert (interactive, 05:47, via coordinator): AC1 = 'Alleen SAT-kaart (Recommended)'. Rewritten AC1 to apply: SAT weather card credit link >= 44 px, +8 px layout shift once allowed (only while weather shows); location dialog credit deliberately small, 23 px, residual risk low (attribution link). Why: the 3249 form (padding-block 16px, margin-block -16px) measured on the dialog overlaps the last result row by 8 px, the primary button by 6 px and the two credit links by about 32 px (sentences wrap onto two lines at 320 and 375); on the SAT card it overlaps the Change location button by 8 px, solved by .sat-credit margin-top 8 to 16 px. Context only, not the reason: WCAG 2.2 AA 2.5.8 needs 24 px and exempts inline links; 44 px is AAA. Evidence: tests/webui/credit-hit-area-3295.test.mjs, fix pass 10 fail 0, old data pass 5 fail 5 (SAT subtests at box 23 px), chrome 0 before and after; failed first attempt and runs in OTGW-field-data/ux-3295-2026-12-07/. Dialog test is a documented measurement (logs known deviation), not enforced. NOT measured: device render of the SAT card, screenshots, build.
<!-- SECTION:NOTES:END -->
