---
id: TASK-3222
title: >-
  GitHub #708: config file to override MQTT auto discovery parameters
  (force_update for the outside temperature sensor)
status: To Do
assignee: []
created_date: '2026-12-03T15:44:00Z'
updated_date: '2026-12-18T19:50:11Z'
labels:
  - github
  - needs-maintainer-ok
milestone: 2.1.0
dependencies: []
ordinal: 1226000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
https://github.com/rvdbreemen/OTGW-firmware/issues/708 by MarkC1210. Feature request: an override file so single entities get extra discovery parameters, in particular force_update: true, because Home Assistant ignores an unchanged outside temperature and SAT then sees it as stale. Maintainer decision needed (scope, ADR-077 streaming discovery). Check first whether a plain force_update for the temperature sensors is enough, without a general override file.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-18 (Claude, 1.x triage): no discovery row sets force_update on 1.x or dev. A general override file conflicts with ADR-146 and the ESP8266 heap margins; smallest option is a per-row forceUpdate flag for Toutside (and maybe Tr) behind a setting, default off; user workaround: own HA YAML mqtt sensor on the same stat_t with force_update: true. Maintainer decision stays open. See docs/reviews/2026-12-18-1x-github-issues-voorstellen.md.
<!-- SECTION:NOTES:END -->
