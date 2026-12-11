---
id: TASK-3421
title: Prove the slider release to POST path on a real mouse and a real phone
status: To Do
assignee: []
created_date: '2026-12-11T17:08:56Z'
updated_date: '2026-12-11T17:09:20Z'
labels:
  - webui
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1355000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up from TASK-3414 and TASK-3415 (both Done on dev 3d3635756), created on the coordinator's order of 2026-12-11. Not a stable blocker. The Max flow setpoint slider POSTs when the pointer is released (the change event of the range input). That path was proven neither on a unit nor in the page tests. On the unit, the bench-tester's headless drag ended at 61 and releasing gave no POST; only one arrow key to 60 gave a POST. In the page tests (tests/webui/sat-max-setpoint-3414.test.mjs) the test dispatches the change event itself instead of driving a pointer. otgw-webui tried real mouse events through CDP (Input.dispatchMouseEvent) against the fake page; the pointer never reached the slider, because the hit test at the slider centre returned the main element. He dropped that attempt, so the release to POST path stays unproven until a real pointer is released on a real slider and the POST is seen. Source: the Final Summaries of TASK-3414 and TASK-3415 and the coordinator's relay of otgw-webui's findings. Likely causes of the missed hit test, from otgw-webui, labelled likely and not proven (no test that opens the group or sets the flags was run): (1) #satMaxSlider sits in a details group that is closed in the markup (src/OTGW-firmware/data/v2.html:419 is <details class="grp" data-grp="sat-maxflow" id="satMaxGrp"> without an open attribute, the slider itself is on line 423; whether script opens the group by default was not checked), so the group has to be opened first, as the bench-tester also had to. (2) The SAT onboarding overlay #satOnbBack is created in src/OTGW-firmware/data/v2.js:9794 and is guarded at :9775 and :9780; per otgw-webui it is fixed with z-index 200 and covers the page (the fixed position and the z-index were not re-opened by otgw-docs). It stays away only when the fake settings carry sat_onboarded and ui_onboarded true (read at v2.js:9770 and :9526) and the settings load before the SAT page opens. A tall window (1400 by 2400) puts the slider on screen. Plan idea from otgw-webui: a real mouse drag through CDP on a page with the onboarding flags set, plus a real phone check by the bench-tester. otgw-webui has an experiment diff (a tap test and a 12 step drag test) in his scratch folder, not in the repo, and hands it over once this task exists.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A browser test with real pointer events (mouse down, a drag in steps, mouse up through CDP) reaches #satMaxSlider on the real page, with the details group #satMaxGrp opened and the fake settings carrying sat_onboarded and ui_onboarded true before the SAT page opens, and ends in exactly one POST with the released value; the test is red when the change handler is removed (a mutant) and green on the real drag
- [ ] #2 otgw-bench-tester repeats the drag on a desktop mouse and on a real phone (one real touch release is enough on the phone) and records, per run, the released value and whether one POST followed
- [ ] #3 The limits are stated in the Final Summary: which browser and which device the real runs used, what the page test with CDP pointer events does not cover (for example a real finger on a real touch screen), and that the onboarding overlay and the closed group were handled by the test set-up
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs: otgw-webui's experiment diff (tap test and 12 step drag test) is in his scratch folder and is handed over to whoever picks this task up; it is not in the repo. The milestone is 2.1.0 and the priority low by the coordinator's order; TASK-3414 and TASK-3415 stay Done.
<!-- SECTION:NOTES:END -->
