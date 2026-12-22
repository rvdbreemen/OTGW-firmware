---
id: TASK-3433
title: >-
  Dark file explorer: the horizontal scrollbar track under the file table is
  white at 320 px
status: To Do
assignee: []
created_date: '2026-12-12T07:48:59Z'
updated_date: '2026-12-22T12:03:26Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1366000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-12 while taking the TASK-3330 screenshots; not part of TASK-3330. With dark chosen in the v2 UI (localStorage otgw-theme = dark) on a light system the file explorer (data/FSexplorer.html, fsexplorer.css) opens dark: page background rgb(26,26,26). At 320 px the native horizontal scrollbar of the file table container (.fs-main, overflow-x auto, fsexplorer.css line 37) is drawn with a white track: pixels rgb(255,255,255), about 15 px high (rows 349 to 363 of the 320 x 760 screenshot), under the file list. The same strip is in the before picture of TASK-3330, so it is not caused by that fix. The Delete column also needs a sideways scroll at 320 px (the table is wider than its card). Screenshot: OTGW-field-data/webui-3346-2026-12-12/shots-3330/fsexplorer-after-320.png (run 2, light system emulated). Likely cause, NOT tested: neither FSexplorer.html nor fsexplorer.css declares color-scheme: dark for the dark theme (grep finds only the prefers-color-scheme media query), so Chrome draws light native scrollbars. Candidate fix: color-scheme dark on the dark theme selector, checked by a page test that reads the computed color-scheme in both themes. Not measured: other browsers, a real phone, the same strip in the light theme (expected normal).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A page test on the real FSexplorer.html reads the computed color-scheme: dark when the dark theme is on and light otherwise; it fails on the current file explorer and passes on the fix
- [ ] #2 A screenshot of the file explorer at 320 px in the dark theme (synthetic file list) shows no white scrollbar track under the file table; the light theme looks as before
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
