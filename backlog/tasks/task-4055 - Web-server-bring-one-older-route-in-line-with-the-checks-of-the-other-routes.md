---
id: TASK-4055
title: 'Web server: bring one older route in line with the checks of the other routes'
status: In Progress
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02T00:08:00Z'
updated_date: '2027-01-02T11:13:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: high
field_updated_at:
  status: '2027-01-02T07:23:44.163Z'
  content: '2027-01-02T08:25:35.029Z'
workflow_history:
  - at: '2027-01-02T07:23:44Z'
    from: To Do
    status: In Progress
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Details are with the coordinator. Check the 1.x line too. Owner @claude-dev-22; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Fix lands on dev for 2.1.0-beta.3, on release/2.x for 2.0.4 and on otgw-1.x.x for 1.x, shortly after each other, with no public report.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: fix this first (Robert); own task for the water total (TASK-4056); beta.2 publication goes on; backports still open (option A).

2027-01-02 fix ready for dev. Host test red on the old code and green with the fix (11 tests, 9 of 9 mutants caught), evaluate.py --quick 120 passed, 0 failed. Second reading by Claude-architect2: agreed, no open points. Not built yet and not run on a unit. The release/2.x version becomes 2.0.5, not 2.0.4. Evidence is with the coordinator.

2027-01-02 CHANGELOG line added for this line, text agreed with OMP-Coordinator as neutral.

2027-01-02 release 1.8.2: PUBLISHED https://github.com/rvdbreemen/OTGW-firmware/releases/tag/v1.8.2 (stable, 10 assets, not latest); tag v1.8.2 -> dba71c4cf; build e6d51e67f/0facf5a; app sha256 1d8c97555d7a94ab3f37ff418e668bb4eb5e57aed9750711c6a06496ea290e2b (787520 B); 75-min soak PASS 300/300; ledger publish-regel. 2.0.5 and 2.1.0 still to publish.
<!-- SECTION:NOTES:END -->
