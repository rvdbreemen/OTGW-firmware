---
id: TASK-4055
title: 'Web server: bring one older route in line with the checks of the other routes'
status: In Progress
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02T00:08:00Z'
updated_date: '2027-01-02T12:02:19Z'
field_updated_at:
  status: '2027-01-02T07:23:44.163Z'
  content: '2027-01-02T12:02:19.205Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-02T07:23:44Z'
    from: To Do
    status: In Progress
  - at: '2027-01-02T12:02:19Z'
    checked: {ac: [1]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Details are with the coordinator. Check the 1.x line too. Owner @claude-dev-22; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Fix lands on dev for 2.1.0-beta.3, on release/2.x for 2.0.4 and on otgw-1.x.x for 1.x, shortly after each other, with no public report.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: fix this first (Robert); own task for the water total (TASK-4056); beta.2 publication goes on; backports still open (option A).

2027-01-02 fix ready for dev. Host test red on the old code and green with the fix (11 tests, 9 of 9 mutants caught), evaluate.py --quick 120 passed, 0 failed. Second reading by Claude-architect2: agreed, no open points. Not built yet and not run on a unit. The release/2.x version becomes 2.0.5, not 2.0.4. Evidence is with the coordinator.

2027-01-02 CHANGELOG line added for this line, text agreed with OMP-Coordinator as neutral.

2027-01-02 release 1.8.2: PUBLISHED https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.2 (stable, 10 assets, not latest); tag v1.8.2 -> dba71c4cf; build e6d51e67f/0facf5a; app sha256 1d8c97555d7a94ab3f37ff418e668bb4eb5e57aed9750711c6a06496ea290e2b (787520 B); 75-min soak PASS 300/300; ledger publish-regel. 2.0.5 and 2.1.0 still to publish.

2027-01-02 published on all three lines, with other version numbers than the criterion names: v2.1.0-beta.7 (10:46, not beta.3), v1.8.2 (12:12) and v2.0.5 (12:28, not 2.0.4). Each tag contains the fix commit of its line (030887732, c5a1a3bdf, 33a148bab), checked with git merge-base. CHANGELOG text on all lines is the neutral one. Correction to the note on 1.8.2 above: that image was built from 0facf5a; e6d51e67f is the commit of 2.0.5.

Bench, from OMP-bench-tester: 1.8.2-beta.2+33ec8e9 on a loose ESP8266 board 10 of 10; 2.0.5+e6d51e6 on .63 (with a PIC) 8 of 8 and on .76 9 of 9, 224 of 224 settings kept, 76 min soak PASS on both (302 of 302 samples). 1.8.2+0facf5a soak PASS, 300 of 300. Ledgers: _builds/2.0.5+e6d51e6.md, _builds/1.8.2+0facf5a.md, _builds/1.8.2-beta.2+33ec8e9.md.

The host test is now in the repository: tests/test_pic_route_checks_4055.py. On dev e7d7918a0 11 of 11 green, on the code before the fix red (62 failures), 9 of 9 mutants caught. docs/api/README.md describes the route. Open: ADR-056 does not name this route; adding it needs the maintainer's own approval. Evidence: _evidence/task-4055/land-tests/.
<!-- SECTION:NOTES:END -->
