---
id: TASK-3797
title: 'Build: a growth limit for the firmware image, checked at every build'
status: To Do
assignee: []
created_date: '2026-12-24T01:23:08Z'
updated_date: '2026-12-29T19:44:44Z'
field_updated_at:
  content: '2026-12-29T19:44:44.022Z'
labels:
  - flash-size
  - build
  - tooling
milestone: 2.1.0
dependencies: []
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
  - ADR-390
priority: high
ordinal: 3753000
workflow_history:
  - at: '2026-12-24T01:23:09Z'
    status: To Do
  - at: '2026-12-24T01:31:10Z'
    checked: {ac: [9]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the build only warns when the image is almost full, so 59.9 KB came in between beta.521 and beta.777 without anybody noticing. New: scripts/check_flash_growth.py with scripts/flash_growth_baseline.json, built like scripts/check_static_ram.py, and called by build.py after check_app_size.py. A task that needs room adds one small file scripts/flash_allowances/TASK-NNNN.json (bytes, reason, who agreed). One file per task avoids merge conflicts. At each public beta the files are folded into the baseline. First task of the image clean-up: no firmware source changes. TASK-3749 comes soon after it, because build paths are in the image and make its size differ a little per worktree. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, zo invoeren (Recommended)". The question said: every build compares with the previous one; over 1 KB the coordinator must agree; over 4 KB an equal saving or Robert's OK is needed; after every clean-up the limit goes down.

Starting situation: Robert agreed to growth for all RC2 work that was already running, as long as the image stays under 97.5 % (2,364,211 B). Robert, interactive in the coordinator session, 2026-12-24 02:25 (2026-12-24T01:25:15Z): 'Ja, voor heel RC2 tot 97,5% (Recommended)'. Every RC2 task writes down its growth. Above 97.5 % he is asked again. The agreement ends with RC2; the text of ADR-390 does not change.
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
- [x] #9 ADR-390 is accepted by Robert before the push.
- [ ] #10 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
- [ ] #11 Every RC2 task that let the image grow stands in the first commit with its measured bytes, as an allowance file or in the note of the first baseline, with Robert's words of 2026-12-24 02:25. The first baseline is a build that contains this RC2 work, so the growth is not counted twice.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC9: ADR-390 is accepted. Robert, interactive in the coordinator session, 2026-12-24 02:16: "ADR-387 (Recommended),ADR-388 (Recommended),ADR-389 (Recommended),ADR-390 (Recommended)". Accepted on dev since 52bbcdcb4.

2026-12-25 otgw-dev: From the split of beta.883 against beta.861 (2026-12-25): the app image grew 7344 B with seven tasks in one build. The six reason files in scripts/flash_allowances/ (TASK-2038, 3339, 3771, 3812, 3832, 3833; commit 75f724479, on dev with beta.883) add up to 5530 B. With TASK-3831 (about 180 B, under the 256 B that need a file) and about 1630 B that cannot be assigned to one task, the total is 7340 B. A check that compares the sum of the files with the real growth would therefore say FAIL on this build, although every task above 256 B has its file. The repair is to raise the baseline to beta.883 at its public beta. The coordinator agreed to that on 2026-12-25 at 01:00. Evidence: OTGW-field-data/_comms/size-883_2026-12-25.md and size-883-symbols_2026-12-25.txt. The figures per task are estimates.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
