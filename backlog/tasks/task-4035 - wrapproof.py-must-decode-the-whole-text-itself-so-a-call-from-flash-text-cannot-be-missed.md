---
id: TASK-4035
title: >-
  wrapproof.py must decode the whole text itself so a call from flash text
  cannot be missed
status: Done
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01T15:16:00Z'
updated_date: '2027-01-01T15:41:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
field_updated_at:
  status: '2027-01-01T15:39:48.806Z'
  content: '2027-01-01T15:39:48.807Z'
workflow_history:
  - at: '2027-01-01T15:30:37Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T15:39:48Z'
    from: In Progress
    status: Done
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 15:16: change wrapproof.py so the stored script itself decodes completely (per section -b binary -m xtensa or per function) and a call from flash text cannot be missed; include the 3 mentioned small points (text order/padding bytes, flash address that is not a function start, xtensa objdump required); test red on the current script/image, green after. Owner @claude-dev-2; milestone 2.1.0. No blocker for image T (full decode confirmed: PROVEN stands; old run decoded only ~25.8% of .flash.text).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 wrapproof.py decodes all code in every loaded section; a test is red on the old script and green on the new one, and the same image gives the same PROVEN result.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Test first: a copy of image T with the address of the real disable function put into a literal of flash code that objdump leaves undecoded. The old script must say PROVEN (red).
2. The script makes its own copy of the ELF without .xt.prop and .xt.lit, disassembles that, and refuses to judge when a line has no instruction.
3. Padding inside a function: disassemble again from each branch target that is not at the start of an instruction.
4. Small points: a code address in flash without a function name is a fault and one in ROM gets a line in the output; jx and a branch in between count for calls through a register; the .eh_frame words no longer count as a use; the usage text names xtensa-esp32s3-elf-objdump.
5. The stored images A0 and T of TASK-3920 and T of TASK-4029 give the same answer as before.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:39, Claude-dev-2: done. wrapproof.py (OTGW-field-data/_evidence/task-3920/) no longer reads the output of objdump for the whole image. Who reaches the real functions is looked up at every byte address of every loaded section, for a call or jump and for the address as a value, so code that objdump leaves undecoded is searched too. What runs in the wrappers is decoded per function, from its start and from every branch target, in a copy of the ELF without .xt.prop and .xt.lit. Both ways come from bytes.py and tak.py of Claude-dev, which were written as a check on the old script; they are no longer an independent check of this one.

Test: try_wrapproof.py, 9 cases. Five of them are a copy of image T with one fault written into it: the address of the real function in a literal of undecoded flash code, a call behind a byte of padding, an address in flash code where no function starts, a wrapper that nobody uses, and a jump through a register. The old script said PROVEN to all five (try-wrapproof-old.txt), the new one refuses all five (try-wrapproof-new.txt). Image T of b6d2736 gives the same answer, PROVEN, with the same 20 functions in proof (c); image T of 8c3784d is PROVEN; A0 without the wrappers is refused as before. Not tested with a fault of its own: a register that is loaded on one branch and not on the other.

2027-01-01 15:40 landed on dev (lane f29b8ee19, task file only, applied as 1eec9e4fe): 9 cases old said PROVEN against 5 built-in faults, new refuses all 5; image T b6d2736 still PROVEN with the same 20 functions; T 4029 PROVEN; not separately tested: register on 1 of 2 branches. Note: bytes.py/tak.py of Claude-dev are no longer an independent check on this script.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: every byte address of the loaded code is searched (1,718,672 in image T), which is more than decoding it: an instruction behind padding cannot be missed. Five injected faults: old script PROVEN, new script NOT PROVEN. Image T of TASK-3920 keeps PROVEN with the same 20 functions. Evidence: OTGW-field-data/_evidence/task-3920/, files wrapproof.py, try_wrapproof.py, try-wrapproof-old.txt, try-wrapproof-new.txt and wrapproof-T-b6d2736-task4035.txt. No firmware changed.
<!-- SECTION:FINAL_SUMMARY:END -->
