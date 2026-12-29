---
id: TASK-3798
title: >-
  Flash: -gdwarf-4 on the link line, so the linker can remove leftover no-op
  instructions, about 14.5 KB
status: To Do
assignee: []
created_date: '2026-12-24T01:23:09Z'
updated_date: '2026-12-29T19:44:45Z'
field_updated_at:
  content: '2026-12-29T19:44:45.633Z'
labels:
  - flash-size
  - build
milestone: 2.1.0
dependencies:
  - TASK-3797
references:
  - OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md
priority: medium
ordinal: 3754000
workflow_history:
  - at: '2026-12-24T01:23:10Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Item A1 of the ranked list. The link step gets no debug format, uses DWARF 5, and the linker then leaves a 3-byte no-op before most calls. 4,874 of them were counted in the 777 image. pioarduino-build.py:121 has -gdwarf-4 for compiling, LINKFLAGS at :134 has no -g flag. PlatformIO puts -g flags from build_flags in the compile flags only, so this needs a small extra script. No source changes. All addresses move. Own build, nothing else in it. It is not proven: safeboot has the flag and few no-ops, but is not an LTO build. Source: OTGW-field-data/_builds/audit-777-flash/RANKED_LIST_2026-12-24.md. The sizes are calculated from the 777 image, nothing was built. Not before RC2 is out. Robert, interactive in the coordinator session, read back in the transcript (2026-12-24 02:05, 2026-12-24T01:05:36Z): "Ja, na RC2 in 2.0.0 (Recommended)" on the group of 20 safe items.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Size: the .ino.bin of the base commit and of this change on that same commit are built and recorded in the ledger with githash, sha256 and bytes. The difference stands next to the calculated 14,500 B. When less than half of that is found, the linker map explains why before anything lands.
- [ ] #2 The number of "or a1,a1,a1" before call8 is counted in both ELF files.
- [ ] #3 A verbose build shows -gdwarf-4 on the link command.
- [ ] #4 addr2line on a known address and the decoding of one core dump work with the new ELF.
- [ ] #5 If the image does not get smaller, the flag does not land and the task closes with the measured numbers.
- [ ] #6 The baseline of TASK-3797 is lowered in the same change.
- [ ] #7 The ledger has a soak line for the binary that lands; one soak may cover all tasks of the same train.
- [ ] #8 python evaluate.py --quick shows no new FAIL and every test that names a changed file or symbol passes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Measured 2026-12-24, two builds in one worktree on 98274a528, nothing flashed, nothing pushed. Without the flag: 2342640 B, sha256 22538cca837e8a524426f963e8b915341ce9edeaf53dc4955feab1533d2e7bca. With -gdwarf-4 on the link step: 2328960 B, sha256 2d5c2edd96c4b98ad6a92e04b2aa893acbd3152d4691add0a7d02dd1792c2d30. Difference: 13680 B smaller (calculated: about 14500 B). nop+call8 instructions: 16431 without, 11510 with.

Source lines: addr2line finds the lines in both ELF files, for example setup() at OTGW-firmware.ino line 453. It often misses the first address of a call, so give the address twice and read the last answer: xtensa-esp32s3-elf-addr2line -e firmware.elf 0xADDRESS 0xADDRESS. otgw-architect compared all 9537 functions: addr2line and gdb find a line for the same 7643, in both builds. otgw-heap repeated it for setup() in both builds. Why the first address is missed is not known.

Evidence: OTGW-field-data/_builds/audit-777-flash/measure-3798, and the ledgers beta.783+98274a5 and beta.783+0d9967b. AC4 stays open: its second half needs a core dump of a build with this flag, after RC2.

Milestone from 2.0.0 to 2.0.1. Robert, interactive in the coordinator session, read back 19:20 on 2026-12-24, on the question about the savings that are not built yet: "Alleen de flashtaken". No lane or commit with code for this task was found on that day.

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.1.0 (large or feature work).
<!-- SECTION:NOTES:END -->
