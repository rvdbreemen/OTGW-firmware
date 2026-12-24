---
id: TASK-3797
title: 'Build: a growth limit for the firmware image, checked at every build'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:08Z'
labels:
  - flash-size
  - build
  - tooling
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
  - ADR-390
priority: high
ordinal: 3753000
workflow_history:
  - at: '2026-12-24T01:23:09Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the build only warns when the image is almost full, so 59.9 KB came in between beta.521 and beta.777 without anybody noticing. New: scripts/check_flash_growth.py with scripts/flash_growth_baseline.json, built like scripts/check_static_ram.py, and called by build.py after check_app_size.py. A task that needs room adds one small file scripts/flash_allowances/TASK-NNNN.json (bytes, reason, who agreed). One file per task avoids merge conflicts. At each public beta the files are folded into the baseline. First task of the image clean-up: no firmware source changes. TASK-3749 comes soon after it, because build paths are in the image and make its size differ a little per worktree. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, zo invoeren (Recommended)". The question said: every build compares with the previous one; over 1 KB the coordinator must agree; over 4 KB an equal saving or Robert's OK is needed; after every clean-up the limit goes down.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every esp32-combo build prints the .ino.bin size, the baseline and the difference. A growth of at most 256 B passes without a file.
- [ ] #2 Growth above the baseline plus the allowance files fails the build, after all artifacts are written, so a measurement build can still be used.
- [ ] #3 An allowance over 1024 B without the agreement of the coordinator fails. One over 4096 B fails without Robert's quoted words or the number of a task that saved as much.
- [ ] #4 The baseline can only go up by folding allowance files. A lower size can always be recorded.
- [ ] #5 The check also fails when a symbol from its list of forbidden symbols is in the ELF. The list starts empty and each clean-up task fills it.
- [ ] #6 Tests show red and green for each rule: 256 B, 1 KB, 4 KB, a raised baseline, a forbidden symbol.
- [ ] #7 The first baseline is the .ino.bin size of the dev build it lands on, with its githash. check_app_size.py keeps FAIL at 98 %.
- [ ] #8 The ledger line of a build names the bytes and the difference.
- [ ] #9 ADR-390 is accepted by Robert before the push.
- [ ] #10 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->
