---
id: TASK-3635
title: >-
  test_ino_prototype_hoisting misses a function signature that uses a type from
  a header included later in the sketch
status: To Do
assignee: []
created_date: '2026-12-21T10:56:28Z'
labels:
  - tooling
  - tests
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3627000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Gate gap, found by a review in TASK-3522 (fixed there before any build). The PlatformIO ino converter (platformio/builder/tools/pioino.py, PROTOTYPE_RE at :28-37, append_prototypes at :191-221) hoists a prototype of every left-margin function above the first function of the merged sketch, blind to the preprocessor. A function such as static void otdPadCopy(OTPadStats& out) in OTDirect.ino takes a type from OTTimingStats.h, which is included only at OTDirect.ino:86, far below the hoisted prototype: the build fails with 'OTPadStats has not been declared', also in a stable build, because the hoisting ignores the #if around the function. tests/test_ino_prototype_hoisting.py only looks at types DECLARED in an .ino (TYPE_RX over the merged sketch, :69-70), so it stayed green. Requested by otgw-dev on the coordinator's order, 2026-12-21. Citations are otgw-dev's; not opened by otgw-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The test goes red on a left-margin .ino function whose signature names a type declared in a project header that is not included before the first function of the merged sketch; shown red on a planted case and green on dev
- [ ] #2 No false alarm on the current tree: types from headers included at the top of OTGW-firmware.h stay fine
- [ ] #3 The failure text names the known safe patterns: a void pointer argument, or an own declaration before the definition
<!-- AC:END -->
