---
id: TASK-3658
title: >-
  Agent docs: AGENTS.md, Copilot instructions, /flash and three old procedures
  follow the hard rules
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T23:21:19Z'
updated_date: '2026-12-21T23:29:07Z'
labels:
  - docs
  - process
  - agentic
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3644000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Findings F10 and F13. AGENTS.md told Codex to run python build.py and forbade all HTTPS; the Copilot instructions named a PIC function that no longer exists; /flash, the translate skill, otgw-device-verify and the Copilot Discord prompt built or flashed by themselves. The /flash part closes TASK-2962. Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13. Robert approved the six improvements in the Cowork session, 2026-12-22: "Ik ben akkoord, voer ze uit".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 AGENTS.md and the Copilot instructions name the build wrappers, addCommandToQueue() and the TLS rule of ADR-218
- [x] #2 /flash is a pointer to the bench-tester and runs no build or flash (TASK-2962)
- [x] #3 The translate skill and its workflow name the 640 KiB LittleFS partition and ask for a bench run; otgw-device-verify uses OTA first; the Copilot Discord prompt ends with a backlog task
- [x] #4 Core block, SAT block and dash tests pass
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: python build.py and the blanket HTTPS ban are gone from AGENTS.md; the Copilot file names addCommandToQueue(). AC2: /flash is a pointer, disable-model-invocation kept. AC3: 640 KiB checked against partitions_otgw_esp32.csv (spiffs 0xA0000); the other texts changed as described. AC4: core block, SAT block (2 skipped) and dash tests OK. The 42 test files that read a changed file: 40 pass, 2 fail the same way on unchanged dev in this cloud checkout (rcssmin missing, a g++ difference). Not verified: no Codex or Copilot session was run with the new text.
<!-- SECTION:FINAL_SUMMARY:END -->
