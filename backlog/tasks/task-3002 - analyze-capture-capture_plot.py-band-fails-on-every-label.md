---
id: TASK-3002
title: 'analyze-capture: capture_plot.py --band fails on every label'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-21T12:38:00Z'
updated_date: '2026-12-06T23:16:31Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1126000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
capture_plot.py:169 does label, span = b.split('=', 1) if b.count('=') >= 2 else ('band', b). A label without '=' (count 1) falls to the else branch and fromisoformat gets 'Label=ISO'; a label with '=' (the documented example 'HW=0=ISO/ISO') splits at the first '=' and the span becomes '0=ISO'. Both raise ValueError. Seen 2026-11-21 on marceld91d's capture (92).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 --band 'Label=ISO/ISO' and the documented 'HW=0=ISO/ISO' both draw the band (split on the last '=' before the ISO span)
- [x] #2 A test on the real capture_plot.py argument parsing, red on the old code, green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 00:1x otgw-poc-dev. Reproduced on the old inline code: --band 'Label=ISO/ISO' (one '=') raises ValueError (Invalid isoformat string: 'Label=2026-11-05T21:22:26'); the documented 'HW=0=ISO/ISO' and a bare 'ISO/ISO' already worked, so only the one-'=' case was broken. Fix: parse_band() in capture_plot.py (split on the last '=', default label 'band'). tests/test_capture_plot_band.py: RED on the old code (4 errors, no parse_band), GREEN 4 of 4 after; test_analyze_capture_demand OK. End to end: capture_plot.py on the marceld91d 24 h capture with --band 'Homey=ISO/ISO' and --band 'HW=0=ISO/ISO' wrote both PNGs and the overview shows both bands in the bottom lane (looked at the PNG), legend names the first label. NOT verified: more than two bands with long labels crowding the lane.
<!-- SECTION:NOTES:END -->
