---
id: TASK-3852
title: 'Review PR #750: boot id and control revision on GET /api/v2/otgw/overrides'
status: To Do
assignee: []
created_date: '2026-12-25T08:54:21Z'
updated_date: '2026-12-27T08:22:20Z'
field_updated_at:
  content: '2026-12-27T08:22:20.952Z'
labels:
  - github
  - pr
milestone: 2.0.0
dependencies: []
references:
  - https://github.com/rvdbreemen/OTGW-firmware/pull/750
  - TASK-3627
priority: high
ordinal: 3808000
workflow_history:
  - at: '2026-12-25T08:54:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
An external draft pull request, https://github.com/rvdbreemen/OTGW-firmware/pull/750, by MrBambix, opened on 2026-12-24 against dev. It belongs to issue #737 and TASK-3627.

It adds a boot id and a control revision to GET /api/v2/otgw/overrides. It changes five firmware files, one of them new, and seven existing tests, and adds one test file.

Robert welcomed the change on 2026-12-22 for a release after 2.0.0, so the milestone is 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The pull request is reviewed against the four changes of the review by otgw-architect (OTGW-field-data/_comms/gh737_review_architect_2026-12-24.md)
- [ ] #2 The changes in the existing tests are reviewed: no test checks less than before without a reason
- [ ] #3 The tests and the build are green on the head of the pull request
- [ ] #4 Bench-tested by the bench-tester
- [ ] #5 Merged only after a yes of Robert for this pull request
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive in the coordinator session, 2026-12-27, 08:50, to the question when to merge PR #750 (code good, 4 test conflicts, extra RAM while 16 B is left, not built and not on a bench): "Toch in 2.0.0". The option said: it can go with RC5, but needs the conflicts solved, room in RAM, a build and a bench run. This replaces his earlier "not for 2.0.0". Milestone 2.1.0 to 2.0.0. It comes after RC4 (beta.1017). Nothing is ticked: the pull request is merged only when criteria 1 to 4 are met.

Robert, interactive in the coordinator session, 2026-12-27, 08:57, on PR #750 and the memory it needs: "Onderzoek wat P750 zo enorm veel geheugen kost voordat je überhaupt de volgende stap met Mersie doet leg mij dat uit en geef mij alternatieve hoe dit kunnen oplossen". So nothing is merged now: first the explanation of the memory cost and the alternatives go to Robert. The milestone stays 2.0.0 until he decides otherwise.

Robert, typed in the coordinator session, 2026-12-27, 09:06: "Om PR750 te mergen, moet de geheugen vrijgemaakt worden. Laat heap op zoek gaan naar geheugenruimte en laat hem op zijn minst 3 voorstellen doen hoe we dit kunnen oplossen. Wees agressief in je pogingen. En doe je best." The room comes from TASK-3755, TASK-3905 and TASK-3906, all for RC5. The pull request needs 24 to 40 B according to its review; 16 B is free now. Nothing is merged yet, and #5 still asks for his yes on this pull request.
<!-- SECTION:NOTES:END -->
