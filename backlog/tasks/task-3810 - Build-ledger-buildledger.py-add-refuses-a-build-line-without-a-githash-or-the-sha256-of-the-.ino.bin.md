---
id: TASK-3810
title: >-
  Build ledger: buildledger.py add refuses a build line without a githash or the
  sha256 of the .ino.bin
status: In Progress
assignee:
  - '@otgw-docs'
created_date: '2026-12-24T08:18:33Z'
updated_date: '2026-12-24T14:47:08Z'
field_updated_at:
  content: '2026-12-24T14:47:08.734Z'
  status: '2026-12-24T14:47:08.734Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
references:
  - scripts/buildledger.py
priority: medium
ordinal: 3766000
workflow_history:
  - at: '2026-12-24T08:18:34Z'
    status: To Do
  - at: '2026-12-24T14:47:08Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
python scripts/buildledger.py add <build> <who> build "<fact>" writes any text. Only check --for publish looks if the build lines name a githash, the .ino.bin and its sha256 (check_for_publish()). A build line without the checksum is then found at the moment of publishing (seen on 2026-12-23, from the retro of that day). The add command must refuse such a line at once and say what is missing.

Robert, interactive in the coordinator session, answer received about 08:57 on 2026-12-24: "Logregel weinig geheugen, Bouwlogboek controleert, Eén regel voor getallen" (all three small tasks chosen).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 add with type build and a fact without a githash, without .ino.bin or without a sha256 prefix writes nothing, ends with an error code and names what is missing with one good example line
- [ ] #2 A complete build line is written as before, and the other line types are not checked
- [ ] #3 add and check --for publish use one shared rule for what a complete build line is
- [ ] #4 A test in tests/test_buildledger.py is red on the old script and green on the new one, one case per missing part
- [ ] #5 A guide or skill that shows a build line shows a complete one
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. One rule build_line_problems() in scripts/buildledger.py, used by add() and check_for_publish(). 2. Tests per missing part, red on the old script, green on the new one. 3. Complete example line in docs/guides/agent-build-and-bench.md. No open source search: a few lines of project rule.
<!-- SECTION:PLAN:END -->
