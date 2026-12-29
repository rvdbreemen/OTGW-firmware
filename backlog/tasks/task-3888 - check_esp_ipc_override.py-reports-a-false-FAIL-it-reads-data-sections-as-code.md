---
id: TASK-3888
title: 'check_esp_ipc_override.py reports a false FAIL: it reads data sections as code'
status: Done
assignee: []
created_date: '2026-12-26T10:30:16Z'
updated_date: '2026-12-29T20:32:52Z'
field_updated_at:
  status: '2026-12-29T20:32:52.404Z'
  content: '2026-12-29T20:32:52.404Z'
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
  - at: '2026-12-29T20:32:52Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3, 4]}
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
- [x] #1 On the ELF of beta.944 the check goes from FAIL to PASS, and it reports a stack of 1280 B
- [x] #2 On an ELF with the prebuilt IPC code (1024 B) the check still reports FAIL
- [x] #3 The ELF that is checked does not change (same sha256 before and after), and the temporary copy is removed, also after an error
- [x] #4 The test of the script covers the case with these sections, first red on the old script
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-29 otgw-docs: fix merged to dev facb67103 (fix(tools): ignore .xt.prop/.xt.lit data in check_esp_ipc_override; scripts/check_esp_ipc_override.py + new tests/test_check_esp_ipc_override_3888.py). On the beta.944 ELF the check goes from FAIL to PASS and reports the 1280 B stack (stack argument 1280, 0x500); the prebuilt IPC ELF (1024 B) still reports FAIL; the input ELF sha256 is unchanged (checked in the test) and the temporary copy lives in a tempfile.TemporaryDirectory (removed also after an error); the new test covers the case, red on the old script. AC1-AC4 ticked.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Done 2026-12-29: facb67103 fixes the false FAIL in check_esp_ipc_override.py (.xt.prop/.xt.lit data ignored, objdump on a temp copy); test_check_esp_ipc_override_3888.py: beta.944 PASS 1280 B, prebuilt 1024 B FAIL, input ELF unchanged.
<!-- SECTION:FINAL_SUMMARY:END -->
