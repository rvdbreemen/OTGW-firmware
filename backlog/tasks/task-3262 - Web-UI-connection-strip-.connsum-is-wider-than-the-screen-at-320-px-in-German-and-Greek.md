---
id: TASK-3262
title: >-
  Web UI: connection strip (.connsum) is wider than the screen at 320 px in
  German and Greek
status: To Do
assignee: []
created_date: '2026-12-04 19:46'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1246000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-04 while checking TASK-3227 on bench .76 (beta.542), not caused by it. At a 320 px viewport the connection strip #connStrip .connsum overflows: its right edge is at 340 px in German and 319 px plus padding in Greek (screen 320 px), so the page scrolls sideways. English and Dutch fit. Measure with the CDP check of TASK-3225 (data in OTGW-evidence-3227-bench/results.json, over field of rtel-de-noid-320 and rtel-el-noid-320).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 At 320 px and 375 px in EN, NL, DE and EL the connection strip stays inside the viewport and the page has no sideways scroll (headless Chrome test on the real v2.js/v2.css, red on the old CSS, green on the fix)
<!-- AC:END -->
