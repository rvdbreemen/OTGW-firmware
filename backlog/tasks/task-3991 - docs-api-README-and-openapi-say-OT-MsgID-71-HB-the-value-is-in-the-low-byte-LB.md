---
id: TASK-3991
title: >-
  docs/api README and openapi say OT MsgID 71 HB; the value is in the low byte
  (LB)
status: Done
assignee:
  - '@claude-docs'
created_date: '2026-12-31T05:39:00Z'
updated_date: '2026-12-31T07:45:00Z'
labels:
  - bug
dependencies: []
priority: low
field_updated_at:
  content: '2026-12-31T07:40:53.270Z'
workflow_history:
  - at: '2026-12-31T07:40:53Z'
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-dev (2026-12-31). docs/api/README.md (vent_setpoint) and docs/api/openapi.yaml say 'OT MsgID 71 HB'. The value is in the low byte: OpenTherm specification 4.2, PIC 6.8, TASK-1831. Change HB to LB in both files (docs only, no firmware).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/api/README.md and docs/api/openapi.yaml describe MsgID 71 as LB (low byte), matching OpenTherm 4.2 / PIC 6.8 / TASK-1831.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 07:32 assigned to Claude-docs as light docs work.

2026-12-31 Claude-docs: HB changed to LB in docs/api/README.md:1529 and docs/api/openapi.yaml:2822, the only two places in docs/api. Checked against OpenTherm 4.2 (ID 71, W, LB), pic-firmware-6.8-spec.md:164 (LB := VS= value, HB := 0) and OTDirect.ino:4978 and the VS= handler (value in the low byte). Tests: test_openapi_yaml_parses, test_docs_no_em_dash, test_manual_generated. Docs only, no firmware.

2026-12-31 07:44 landed by Claude-docs (6a486bf3c): docs/api/README.md:1529 and docs/api/openapi.yaml:2822 HB -> LB; 7 test OK.
<!-- SECTION:NOTES:END -->
