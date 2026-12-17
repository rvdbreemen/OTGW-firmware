---
id: TASK-3521
title: >-
  Platform: platformModuleKind() reads the module type from eFuse (in-package
  flash/PSRAM capacity and package), ADR-354 item 8
status: To Do
assignee: []
created_date: '2026-12-17T21:53:35Z'
labels:
  - combo
  - hardware
dependencies: []
priority: high
ordinal: 1444000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-354 item 8 (Robert 2026-12-17: 'voeg eFuse uit lezing toe'). First record espefuse.py summary (read-only, via the bench-tester) for the bench LOLIN S3 Mini, S3 Mini Pro and OTGW32; then a helper in src/libraries/Platform/src/platform_esp32.h using esp_efuse_read_field_blob on the BLOCK1 flash/PSRAM capacity fields, 'unknown' when not burned; device/info chip_model_est from eFuse. Shared by TASK-3519 units and TASK-3520 (N8R8).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 espefuse summary of each bench module recorded in the task and ADR-354; host test maps those values to the module kinds; device/info shows the eFuse-based model on the bench units
<!-- AC:END -->
