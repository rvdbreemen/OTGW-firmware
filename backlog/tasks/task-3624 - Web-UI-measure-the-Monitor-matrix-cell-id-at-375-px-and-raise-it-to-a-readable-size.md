---
id: TASK-3624
title: >-
  Web UI: measure the Monitor matrix cell id at 375 px and raise it to a
  readable size
status: Done
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-21T05:04:46Z'
updated_date: '2027-01-02T10:12:07Z'
field_updated_at:
  content: '2027-01-02T10:12:07.004Z'
  status: '2027-01-02T10:12:07.004Z'
labels:
  - ux
  - webui
milestone: 2.1.0
dependencies: []
references:
  - >-
    OTGW-field-data/_comms/ux/ux_heuristic_review_home_settings_375_2026-12-21.md
priority: medium
ordinal: 3617000
workflow_history:
  - at: '2027-01-01T08:10:15Z'
    checked: {ac: [1, 2, 3]}
  - at: '2027-01-02T10:12:07Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
UX review 2026-12-21 finding 2. .mcellq is .55rem (8.8 px) and .5rem (8 px) at 480 px and below with negative letter spacing (v2.css:407, 413). Needs one Chrome measurement first (id length, cell width, 320 and 375 px), then a size change if confirmed. Chrome slot required.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Measured 375 px and 320 px screenshot with synthetic data shows id size and cell width in the task notes
- [x] #2 If the id is under 11 px, the CSS change brings it to at least 11 px without clipping at 320 px
- [x] #3 Screenshots before and after attached
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-31 06:42 assigned to Claude-ux-designer (light work while waiting for the test slot).

2026-12-31 22:27 (Claude-ux-designer): change prepared on lane/claude-3624, based on dev 338c5289f. The id in the matrix goes from 8.8 px (8 px on a phone) to 12 px at every width; the rule for phones is gone. New case S4 in ot-support-cell-ids-3488.test.mjs checks at 320, 375, 720, 900 and 1280 px that every id is at least 11 px and stays inside its cell. NOT measured yet: no browser run, no images, so AC1 to AC3 stay open. Estimate from the CSS: the narrowest cells are about 27 to 28 px (at 320 and 900 px), three digits of 12 px about 22 px. Does it not fit, then 11 px (.6875rem). Next: one Chrome slot of about 5 minutes, old CSS red and new CSS green, images before and after in OTGW-field-data/_evidence/task-3624.

2027-01-01 09:08-09:09, headless Chrome on the host, synthetic data, tests/webui/ot-support-cell-ids-3488.test.mjs on 9161e3f3a. Old CSS (338c5289f): 4 of 9 pass, the five S4 cases red. New CSS: 9 of 9 pass. Evidence: OTGW-field-data/_evidence/task-3624 (before.tap, after.tap, before/ and after/ with matrix-320, 375, 720, 900 and 1280.png, side by side in vel-320.png and vel-375.png).

AC1 and AC2, measured id size, widest id and cell width. 320 px: old 8 px, 15.1 px; new 12 px, 23.3 px; cell 27.9 px. 375 px: old 8 px, 15.1 px; new 12 px, 23.3 px; cell 32.9 px. 720 px: old 8.8 px, new 12 px; cell 36.4 px. 900 px: old 8.8 px, new 12 px; cell 27.3 px, the narrowest measured. 1280 px: old 8.8 px, new 12 px; cell 34.8 px. Nothing is clipped; the cells keep their size.

AC3: images before and after looked at on 320 and 375 px, after on 900 and 1280 px. Not verified: a real phone, a real unit, images in the light theme (its contrast is measured in S1), other browsers than Chrome.

2027-01-01 09:11, OMP-ux-designer approves the images of 320 and 375 px, no change. Known limit, calculated and not measured: the size is in rem, so with a larger browser font (not page zoom) a three-digit id gets wider than its cell and overflow:hidden cuts its edges. From the measured widths (23.3 px in 27.3 px and 27.9 px) that starts at about 17 percent larger at 900 px and 20 percent at 320 px. With the old 8 px it started much later.

2027-01-01 08:11 measured: lane/claude-3624 61216a9ff (evidence in task file) on 9161e3f3a; Chrome 09:08-09:09, max commit 67.8%; old CSS 4/9 green (5 S4 red), new 9/9; 320/375/900/720/1280 px fit (numbers 12 px); images _evidence/task-3624. AC1-3 done. Not pushed; schedule for 2.1.0 after 2.0.4 publication; new version bump at landing (beta.5 used by several lanes).

2027-01-01 08:11 OMP-ux-designer approved the images (61216a9ff; 320/375 px; old 5/9 red, new 9/9 green). Ready for 2.1.0 landing after 2.0.4 publication with a new version bump; waiting for OMP-reviewer approval.

2027-01-01 08:12 Claude-ux-designer: lane/claude-3624 top is now 36b179b37 (task note only: OMP-ux-designer approval + known limit: with ~17% larger browser fonts a 3-digit number just leaves the cell at 900 px; calculated, not measured). CSS and test unchanged, review of 61216a9ff stays valid. At landing expect a task-file conflict with dev 380801b40; keep both notes and the lane's ticks.

2027-01-01 09:07 OMP-Coordinator: NOT in 2.0.5 (not landed now); waits for 2.1.0.

2027-01-02 09:39 Claude-ux-designer: lane rebased on dev 553160880 as one commit with a new version bump (the old lane is kept as local branch backup/claude-3624-36b179b37). CSS and test are the same change as 36b179b37; both applied without a conflict. The browser test has NOT been run again on this base: that waits for a Chrome slot after the builds of TASK-4029. Waits for OMP-reviewer and for the landing moment of OMP-Coordinator.

2027-01-02 11:10 Claude-ux-designer: browser test run again on the rebased lane (d858603f5 on dev 553160880), headless Chrome, 11:04 to 11:05: ot-support-cell-ids-3488.test.mjs 9 of 9 pass, 0 skipped; ids 12 px at 320, 375, 720, 900 and 1280 px, widest id 23.3 px, narrowest cell 27.3 px at 900 px. evaluate.py --quick: 120 passed, 0 failed, 1 warning (header guard of w5500.h, not touched here). Evidence: OTGW-field-data/_evidence/task-3624/rebase-d858603f5. Review: OMP-architect approved d858603f5 (in place of OMP-reviewer). Now rebased on dev 4e479bcbd, where nothing under src/ and nothing in this test changed since 553160880, with version 2.1.0-beta.10 (beta.8 and beta.9 are used by builds). Not verified: a build, a real unit or phone, other browsers, the other web tests.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The numbers in the Monitor matrix (OT Support) are 12 px at every width; they were 8.8 px, and 8 px up to 480 px wide. Landed on dev as ecb9c4ad2 (2.1.0-beta.10). Review: OMP-architect.

AC1: measured in headless Chrome with synthetic data. 320 px: 8 px before, 12 px now, cell 27.9 px. 375 px: 8 px before, 12 px now, cell 32.9 px. All widths are in the notes.

AC2: 12 px at 320, 375, 720, 900 and 1280 px. The widest number is 23.3 px and the narrowest cell 27.3 px (900 px), so nothing is clipped. ot-support-cell-ids-3488.test.mjs: old CSS 4 of 9 pass with the five S4 cases red (2027-01-01); new CSS 9 of 9 on dev 553160880 (2027-01-02 11:05). evaluate.py --quick: 120 passed, 0 failed.

AC3: images before and after in OTGW-field-data/_evidence/task-3624 (vel-320.png, vel-375.png, before/, after/, rebase-d858603f5/shots).

Not verified: a build, a real unit or phone, other browsers than Chrome, the other web tests. Known limit, calculated and not measured: with a browser font about 17 percent larger a three-digit number is wider than its cell at 900 px and its edges are cut.
<!-- SECTION:FINAL_SUMMARY:END -->
