---
id: TASK-3888
title: 'check_esp_ipc_override.py reports a false FAIL: it reads data sections as code'
status: To Do
assignee: []
created_date: '2026-12-26T10:30:16Z'
labels:
  - tooling
  - build
milestone: 2.0.1
dependencies: []
priority: low
ordinal: 3844000
workflow_history:
  - at: '2026-12-26T10:30:20Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/check_esp_ipc_override.py proves on a built ELF that the IPC tasks get a stack of 1280 B (ADR-225). On beta.944 it reports FAIL although the build is right. According to otgw-architect objdump takes the sections .xt.prop and .xt.lit into account and then shows data as code; otgw-architect also showed that the 1280 B stack is in beta.944. otgw-docs did not repeat that.

Proposed repair (otgw-architect): remove these sections from a temporary copy of the ELF and run objdump on the copy. The ELF of the build itself is not touched.

Why: a check that fails on a good build teaches people to ignore it. The repair may not make it blind: an ELF with the old stack has to stay red.

Decision: Robert, typed in the coordinator session, 2026-12-26 11:18: "Ja allebei", after RC3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 On the ELF of beta.944 the check goes from FAIL to PASS, and it reports a stack of 1280 B
- [ ] #2 On an ELF with the prebuilt IPC code (1024 B) the check still reports FAIL
- [ ] #3 The ELF that is checked does not change (same sha256 before and after), and the temporary copy is removed, also after an error
- [ ] #4 The test of the script covers the case with these sections, first red on the old script
<!-- AC:END -->
