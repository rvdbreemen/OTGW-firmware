---
id: TASK-4004
title: >-
  Manual ch03/ch04 (EN and NL) lag behind: update bar, the * mark, the end of
  TrOverride
status: Done
assignee:
  - '@claude-docs'
created_date: '2026-12-31T13:13:00Z'
updated_date: '2026-12-31T14:59:00Z'
labels:
  - docs
dependencies: []
priority: medium
field_updated_at:
  content: '2026-12-31T14:46:14.620Z'
workflow_history:
  - at: '2026-12-31T14:46:14Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-docs' 2.0.3 notes control (2026-12-31): manual ch03/ch04 in EN and NL do not yet describe the update bar, the * mark in the OT log and the end of TrOverride. Docs only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Manual ch03/ch04 (EN and NL) describe the update bar, the * mark and the end of TrOverride.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 Claude-docs: ch03 (update bar, the * mark) and ch04 (end of TrOverride, value of the override sensors) in EN and NL, MANUAL.md generated again. Every statement read in the code: v2.js updShowNotice (Install opens update#github, DIYLESS shows the USB text), update.html ghCheck/ghInstall (a second click installs), OToverrideMark.h, endOTOverride and the 60 s publish timer, MQTTHaDiscovery.cpp (MsgID 27 is the number entity). tests/test_manual_generated.py: 4 OK. Not verified: the texts beside a real gateway or a real Home Assistant.

2026-12-31 14:59 landed 375a81a13 on dev; test_manual_generated 4 OK; evaluate quick 0 failed; not verified against a real gateway/Home Assistant.
<!-- SECTION:NOTES:END -->
