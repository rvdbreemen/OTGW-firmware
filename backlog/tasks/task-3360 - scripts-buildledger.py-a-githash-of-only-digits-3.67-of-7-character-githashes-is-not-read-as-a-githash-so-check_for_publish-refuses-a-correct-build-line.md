---
id: TASK-3360
title: >-
  scripts/buildledger.py: a githash of only digits (3.67 % of 7-character
  githashes) is not read as a githash, so check_for_publish refuses a correct
  build line
status: To Do
assignee: []
created_date: '2026-12-10T06:57:49Z'
updated_date: '2026-12-22T12:02:09Z'
labels:
  - tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1308000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/buildledger.py reads a githash with HEX = (?<![0-9a-zA-Z])(?=[0-9]*[a-f])[0-9a-f]{7,64}(?![0-9a-zA-Z]) (line 132). The lookahead demands at least one letter so that plain numbers such as 2169520 (a size) or 94.58 are not taken for hashes. A real githash of only digits has no letter, so hex_tokens() does not return it: check_for_publish then asks for "a githash (7-40 hex, or version+hash)" or "a sha256 prefix as a SECOND, different hex token" although the build line is right. Measured on this repository (git log --format=%H, 8656 commits): 318 have a 7-character prefix of only digits (3.67 %), 127 a 9-character prefix (1.47 %). Real examples: 4363172, 2166496, 8908583, and firmware commits 9388822, 5321237, 6620332. Found when a test fixture hash of 9 digits made one run of tests/test_buildledger.py fail (TASK-3358 fixture now redoes such a hash). Coordinator, 10 Dec 2026 07:57: make it a separate task, red first with a real all-digit hash. The githash width in the firmware is 7 (version.h _VERSION_GITHASH). Note the same limit applies to the same-binary rule of TASK-3358 when the benched or the release githash is all digits.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A build line with a real all-digit 7-character githash (4363172, 2166496 or 8908583 from this repository) and its sha256 prefix passes check_for_publish, bound (githash and sha given) and unbound; red first on the current HEX
- [ ] #2 Plain numbers in a build line (size 2169520, 94.58 %, 2169520 B) are still not read as a githash, and all tests in tests/test_buildledger.py stay green
- [ ] #3 The same-binary rule (TASK-3358) works when the benched or the release githash has only digits: test with one of the real hashes above
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
