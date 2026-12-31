---
id: TASK-4001
title: >-
  Document who builds and publishes: no separate build agent; publish zips only
  after soak PASS + ledger row (Robert 2026-12-31)
status: Done
assignee: []
created_date: '2026-12-31 09:32'
updated_date: '2026-12-31T09:34:00Z'
labels:
  - process
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked (DM 1588124813573095485, 10:18): is there a separate agent that builds? If not, add it to the build instructions to publish builds after soak. Fact: no separate build agent; the developer (Claude-dev / Claude-dev-2, or the task owner) builds via build.bat/build.sh under the build lock (one build at a time); OMP-Docs lands/commits/pushes; OMP-bench-tester flashes and runs AC/soak; zips/announcements are published only after soak PASS + ledger row (alpha/beta/stable, no zip publication before soak). Update docs/guides/agent-build-and-bench.md, OTGW-field-data/_comms/daily_release_train.md and collaboration_rules.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/guides/agent-build-and-bench.md, _comms/daily_release_train.md and collaboration_rules.md state who builds, who lands/pushes, who flashes/soaks, and that zips/announcements are published only after soak PASS + ledger row.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 09:31 pushed on dev 6eca07c4b; _comms/daily_release_train.md and collaboration_rules.md updated in field-data.
<!-- SECTION:NOTES:END -->
