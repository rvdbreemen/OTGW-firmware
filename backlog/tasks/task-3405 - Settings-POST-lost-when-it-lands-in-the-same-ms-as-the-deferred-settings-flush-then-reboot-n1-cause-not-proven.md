---
id: TASK-3405
title: >-
  Settings POST lost when it lands in the same ms as the deferred settings
  flush, then reboot (n=1, cause not proven)
status: To Do
assignee: []
created_date: '2026-12-11T10:15:10Z'
labels:
  - settings
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1339000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Evidence n=1 from the bench ledger of build 2.0.0-beta.601+a8883b7: a POST of satweatherenable=true landed in the same millisecond as a deferred settings flush that was already running; /ReBoot followed 5 s later; after the boot the setting was false. The earlier POST in the same sequence survived. Cause not proven. HYPOTHESIS, not a finding: the flush writes a snapshot of the settings taken before the new value was applied, or a dirty flag is cleared after the flush while the POST set it during the flush, so the later write is lost and the reboot reads the old file. This task first explains from the code whether a lost update is possible, then reproduces it, and only then changes code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Explain from the code (file:line, opened in the session) whether a settings POST that arrives while the deferred settings flush is running can be lost: where the flush takes its data, where the dirty flag is set and cleared, and which task runs each step. Answer yes, no or not provable, with the citations. The architect reads it first.
- [ ] #2 A host test or bench reproduction that fails on the current code (same sequence: POST during a running flush, then reboot, then read the setting), or a written reason why none can exist. No src change before this AC and the one above are done.
- [ ] #3 Fix with the same reproduction green, the old-code run and the fixed-code run both quoted, python evaluate.py --quick with no new FAIL, the firmware commit with its own prerelease bump, and a bench run by the bench-tester through the coordinator.
<!-- AC:END -->
