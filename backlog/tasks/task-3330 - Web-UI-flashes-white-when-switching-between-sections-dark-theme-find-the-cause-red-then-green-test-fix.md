---
id: TASK-3330
title: >-
  Web UI flashes white when switching between sections (dark theme): find the
  cause, red-then-green test, fix
status: In Progress
assignee:
  - '@otgw-webui'
created_date: '2026-12-09T05:42:12Z'
updated_date: '2026-12-09T05:51:18Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1296000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's question (2026-12-07, first message of the session): 'Why does the latest build flashes white during switching between departement'. Departement = the top-level sections of the v2 UI (Home, Monitor, SAT, Settings, Advanced). Coordinator 2026-12-09: reproduce in the browser on .76 (beta.579+5466af9, same web UI as origin/dev), dark theme, read-only, one page at a time; cause first, then a red-then-green test on the real code. Includes the two stale v2.js comments (~8710 'Detect location', ~9334 'Latitude and Longitude stay below') left over from TASK-3284.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The cause of the white flash is established from evidence on the real UI (console, screenshots 320 px and desktop, dark theme) and written in the task notes before any fix
- [ ] #2 A test on the real v2.html/v2.js/v2.css fails on the current code for that cause and passes on the fix; no code change without it
- [ ] #3 Before/after screenshots (neutral data) at 320 px and desktop in the dark theme show no white frame when switching sections; the light theme is unchanged
- [ ] #4 The two stale comments in v2.js (about 8710 and 9334) are corrected in the same change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-09 otgw-webui, step 1 (cause search, nothing changed in code). Question text (Robert, 2026-12-07): 'Why does the latest build flashes white during switching between departement'. READ: top-level sections switch with showPage (v2.js:2271): '.page' toggles display none/block, no transition or animation; theme is set pre-paint from localStorage 'otgw-theme' (v2.html:12-22); html has no background, body background var(--bg) propagates to the canvas; no '#fff' background on a large container (only toggle knob v2.css:547 and slider thumbs 883-884). MEASURED (real v2.html/v2.js/v2.css in headless Chrome, fake device, dark theme set through localStorage, 1400x900): after each click 6-12 one-pixel screenshots at 3-5 points on screen (a 1x1 clip, so the compositor output is read, ~25 ms per sample): top-level sections sat, monitor, settings, advanced, home: 0 of 60 frames with a bright sample (max luminance 44 of 255; idle dark page 26); monitor sub-tabs mlog, mvalues, mstats, msupport, mgraph, mconn and advanced sub-tabs (PIC, Debug, File System, System): 0 of 6 frames bright each (max 50). Control: the same probe in the LIGHT theme reads 246-255 on every frame, so the probe does detect a white page. RESULT: NOT reproduced in this harness; a white frame between sections is not in the CSS/JS of this build as far as these 5 sample points can tell. NOT covered: the SAT page tab bar and the Settings page (the probe found no sub-tab selectors there), a real device over WiFi, a touch device (tap highlight: only one element has -webkit-tap-highlight-color transparent, v2.css:63; '.seg' and '.subtab' do not; unproven candidate for phones), a full page load or navigation (/update, reload), a browser other than Chrome, OS dark mode with the theme on auto. Needs from Robert: browser and device, phone or desktop, which theme setting, and which switch (top row, sub-tab row, or opening /update).

2026-12-09 step 2 (extended measurement, still no code change; probes in the session scratchpad, not committed). Same method as step 1 (1x1 compositor pixels at 5 points, 6 frames per switch, dark theme, real v2.html/js/css, fake device). DESKTOP 1400x900: sections sat/monitor/settings/advanced/home, SAT views simple/control/technical/settings: 0 of 66 frames bright (max luminance 58). PHONE 375x800 with CDP touch emulation and real touchStart/touchEnd taps: 6 of 66 frames bright, all on Monitor: elementFromPoint at the bright sample (75,320) is the text of button#logPause (rgb 195,224,212 = a glyph pixel of the Pause label on a dark button), the same 6/6 on every frame, so it is a static text pixel of the probe and not a flash; every other switch 0/6 (max 47). TAP HIGHLIGHT: computed -webkit-tap-highlight-color on .seg, .subtab and .satview-btn is rgba(0,0,0,0.18) (a dark overlay), so on a dark page it darkens and cannot read as white: the earlier candidate is NOT supported by this measurement (not measured on a real phone, the compositor overlay is not in a screenshot). STILL NOT COVERED: the Settings page rail (0 rail items rendered, the fake device does not serve /api/v2/settings), a real device over WiFi, a full page navigation (/update, reload), other browsers (Firefox, Safari), OS dark with theme on auto, a real phone. STATUS: cause UNPROVEN; no red test possible yet. Waiting for Robert's answer (browser and device, phone or desktop, theme setting, which switch).

2026-12-09 step 3 (Settings rail, no code change). Fake GET /api/v2/settings with 10 keys (system, mqtt, ntp, sat groups): the rail renders 4 items. Settings section plus the 4 rail items plus Home, dark theme, same 1x1-pixel method (6 frames per switch): desktop 1400x900 0 of 36 frames bright (max 26); phone 375x800 with touch taps 0 of 36 (max 58); tap-highlight on #setRail button is rgba(0,0,0,0.18) like the other tab buttons. SUMMARY OF ALL MEASUREMENTS (steps 1-3), dark theme, real v2 files, fake device: top-level sections, SAT views, Monitor sub-tabs (6), Advanced sub-tabs (4), Settings rail (4): no white frame; the only bright sample (Monitor at 375 px) is the glyph of the Pause button, a probe artefact. METHOD: Chrome headless via tests/webui/lib/page-harness.mjs, theme set through localStorage otgw-theme, after each click 6 one-pixel Page.captureScreenshot clips at 5 fixed points (compositor output, about 25 ms per sample), bright = luminance above 100; control: light theme reads 246-255. COVERED: sections, SAT views, Monitor and Advanced sub-tabs, Settings rail, desktop and a 375 px phone viewport with touch events. NOT COVERED: a real device over WiFi, a full page navigation (/update, reload, first paint), Firefox, Safari, OS dark mode with theme on auto, a real phone, frames shorter than about 25 ms. CANDIDATE tap-highlight: NOT supported (dark overlay). STATUS: cause UNPROVEN, TASK-3330 stays In Progress, lane wt-ba-flash kept (task file only, uncommitted), no fix without a red test. Next step needs Robert's answer: browser and device, phone or desktop, theme setting, which switch.
<!-- SECTION:NOTES:END -->
