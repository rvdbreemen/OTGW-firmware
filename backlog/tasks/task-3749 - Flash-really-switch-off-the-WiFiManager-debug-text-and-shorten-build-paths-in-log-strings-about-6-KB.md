---
id: TASK-3749
title: >-
  Flash: really switch off the WiFiManager debug text and shorten build paths in
  log strings, about 6 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:57:24Z'
updated_date: '2026-12-29T19:44:26Z'
field_updated_at:
  content: '2026-12-29T19:44:26.019Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies:
  - TASK-3797
ordinal: 3708000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
(a) WM_NODEBUG is defined in networkStuff.h:41 and does not reach the library; as a build flag it removes at least 3441 B. (b) -fmacro-prefix-map removes about 2617 B of build paths from log strings. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Setup portal and one reconnect work as before on the bench
- [ ] #2 The image holds no absolute build path
- [ ] #3 App image size (.ino.bin) before and after on the same commit base is recorded
- [ ] #4 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-24: milestone from 2.1.0 to 2.0.0, after RC2. Robert, interactive in the coordinator session, read back 02:05: "Ja, na RC2 in 2.0.0 (Recommended)".

2026-12-24 otgw-architect: first of the clean-up builds after TASK-3797 and before TASK-3798, because build paths make the image size differ per worktree. Build it alone.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
