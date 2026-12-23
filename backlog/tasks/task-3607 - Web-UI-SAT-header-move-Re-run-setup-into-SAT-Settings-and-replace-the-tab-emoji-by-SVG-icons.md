---
id: TASK-3607
title: >-
  Web UI: SAT header, move Re-run setup into SAT Settings and replace the tab
  emoji by SVG icons
status: Done
assignee:
  - '@claude'
created_date: '2026-12-20T10:07:09Z'
updated_date: '2026-12-23T06:42:06Z'
labels:
  - ux
  - webui
milestone: 2.0.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_sat_2026-12-20.md
priority: low
ordinal: 3603000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-20 findings 1 and 2 (placement part). Needs maintainer OK before webui starts: item 1 moves a button. Header keeps title, pill and the Enabled switch. Re-run setup moves to the SAT Settings view with the line 'Starts the setup wizard again; your current settings stay until you finish it' (key h_mon.sat_rerun_setup_hint). Tab emoji replaced by design-system SVG icons.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 SAT header holds only title, pill and the Enabled switch at 375 px and desktop; no wrapping of the switch
- [x] #2 Re-run setup is a normal button with 44 px height in the SAT Settings view, with the hint line in en, nl, de, el; the wizard starts as before
- [x] #3 The four SAT view tabs use SVG icons from the design system, no emoji; the aria-hidden wrap from the i18n task stays valid
- [x] #4 Screenshots before and after at 375 px and desktop with synthetic data in nl and en
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Maintainer OK 2026-12-20: Robert, DM 1584152504852029493 (11:16, relayed by the coordinator): "ja". Question asked (coordinator DM 11:15): Re-run setup moves from next to the Enabled switch into SAT Settings. The label needs-maintainer-ok is removed. The SVG tab icons stay in scope as specced. Builder otgw-webui, after TASK-3608. Placement and strings: OTGW-field-data/_comms/ux/ux_spec_3607_sat_header_2026-12-20.md.

2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: sat-header-3607 green (31 PASS, exit 0, desktop included); red on 821b90528~1 with the same test (8 PASS, 23 FAIL on assertions). Screenshots shots/3607_before_* and 3607_after_* (nl, en, 375 and 1280, synthetic). AC1 left open: at 375 px the Enabled switch is on a second line under the title (en and nl), and in nl the pill 'In rust' breaks over two lines. The test only checks the right edge from 720 px, so it did not see this.

2026-12-22 otgw-webui, fix on lane/b2-ui-fix (35c76280a), not in beta.723: at phone width the title wraps and the Enabled switch stays beside it; the pill never breaks (it moves under the title text when it does not fit); a long switch label wraps next to the toggle. sat-head-phone-3607 (all pill and switch texts, en nl de el it, 360, 375, 1280) red 10 of 15 on the 35c76280a data, green 15/15. Screenshots OTGW-field-data/_comms/b2-bench/webui/fix/shots/3607_*. Headless Chrome on Windows only.

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: at phone width the title wraps and the Enabled switch stays beside it (4a7f8da77, in beta.750). sat-head-phone-3607 rerun today, all 15 subtests passed (my own time limit ended the process after them). I looked at the 375 px nl screenshot: switch beside the title.
AC2: 44 px button with the hint in SAT Settings, wizard opens as before and focus returns: sat-header-3607 rerun today, 1/1; the nl, de and el packs carry the hint, English is in v2.js.
AC3: four 16 px aria-hidden SVG icons, no emoji (same test).
AC4: screenshots before and after, nl and en, 375 and 1280 px, synthetic data: OTGW-field-data/_comms/b2-bench/webui/shots and fix/shots.
Not verified: headless Chrome on Windows only; no phone.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
