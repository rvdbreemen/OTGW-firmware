---
id: TASK-4009
title: 'Home: say ''measured'' with ΔT while Flow or Return shows an override'
status: To Do
assignee:
  - '@claude-ux-designer'
created_date: '2026-12-31 19:30'
updated_date: '2026-12-31T19:31:00Z'
labels:
  - ux
milestone: 2.1.0
dependencies:
  - TASK-3976
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Depends on TASK-3976. While an override is active for Flow (MsgID 25) or Return (MsgID 28), Home shows the override as the large value, but ΔT is still the difference of the two measured values (example Flow 52.0 (measured 45.0), Return 38.0, ΔT 7.0). Calculation stays; only the label changes. Places in v2.js at 6a531d989: lines 4087 (aDt), 4185 (bDt) and 4236 (row ΔT). Existing text home.ovr_measured can probably be reused. Milestone 2.1.0. Design by Claude-ux-designer, build by Claude-webui.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 While Flow or Return has an active override, ΔT shows that it is made from measured values, with the same word as next to the other overridden values, in all three places.
- [ ] #2 The value of ΔT stays the measured flow minus the measured return, with and without an override.
- [ ] #3 Without an override on Flow and Return, ΔT looks the same as before the change.
- [ ] #4 The text fits at 320, 375, 768 and 1280 px, light and dark, in English, German and Greek: no overlap and no sideways scroll.
- [ ] #5 A browser test covers criteria 1 to 3 and is red on the old v2.js.
<!-- AC:END -->
