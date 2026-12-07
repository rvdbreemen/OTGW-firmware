---
id: TASK-3262
title: >-
  Web UI: connection strip (.connsum) is wider than the screen at 320 px in
  German and Greek
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T19:46:00Z'
updated_date: '2026-12-07T00:29:49Z'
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
- [x] #1 At 320 px and 375 px in EN, NL, DE and EL the connection strip stays inside the viewport and the page has no sideways scroll (headless Chrome test on the real v2.js/v2.css, red on the old CSS, green on the fix)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red: tests/webui/connsum-fits-phone-3262.test.mjs on origin/dev CSS (64808e5a3): 7 pass, 1 FAIL: 320 px de, label 'Alle Verbindungen in Ordnung' + '· Verbindung ›' ends at 339.8 px, viewport 320 (matches the 340 px of the report). The fake device shows the 'issues' label, so the test also puts in the real 'degraded' and 'all_ok' strings of each pack (en: v2.js) and checks all three.

Fix (v2.css only): .connstrip min-width:0 max-width:100%; .connsum flex:0 1 auto, min-width:0, max-width:100%, white-space:normal (a long label wraps to two lines, min-height 44 stays), .connsum .go nowrap so '· Verbindung ›' stays together. Green: same test 8/8 (320 and 375 px, en nl de el, three labels each: pill inside viewport, scrollWidth = viewport, height >= 44). Neighbours one file per call, Chrome 0 afterwards: lang-menu 7/7, home-status-states 6/6, connection-map-text-fits 3/3, update-chip-install-phone 2/2. evaluate.py --quick 104 passed, 0 failed. Screenshot de 320 (synthetic fake device) viewed: two-line label, suffix on the right. v2.css +270 B raw, +118 B gz (82057->82327, 19097->19215, line endings normalised). Not verified: a real phone, Greek at 319 px+padding on a real device (here el all_ok fits at 320).

2026-12-07 bench evidence for 560+d01b544 (otgw-bench-tester 01:29, ledger OTGW-field-data/_builds/2.0.0-beta.560+d01b544.md lines 01:12, 01:25, 01:27; I tick nothing from it, AC1 rests on my headless test): OTA on .63, headless Chrome 320 px light, real device, issue state '2 connection issues': #connStrip right edge 277/300/303/284 of 320 (en/nl/de/el), documentElement scrollWidth = clientWidth = 320. NOT covered on device: 375 px, OK-state pill (.63 has no thermostat/boiler), the red/green run (that is my test connsum-fits-phone-3262, 8/8 red on old CSS, green on fix). Lane since rebased onto origin/dev 711c0c13b as beta.562; behaviour unchanged, label/githash changed by rebase only.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: connection strip wraps inside the viewport (v2.css .connstrip/.connsum). Evidence: tests/webui/connsum-fits-phone-3262.test.mjs 8/8 (320 and 375 px, en/nl/de/el, three labels), red on old CSS (DE 320 px right edge 339.8), green on the fix; bench .63 d01b544 320 px on device: right edge 277/300/303/284 of 320, no sideways scroll. Pushed as part of 6f3f20e38 (beta.562). Not verified: OK-state pill on a real device, 375 px on a device.
<!-- SECTION:FINAL_SUMMARY:END -->
