---
id: TASK-3136
title: >-
  Remote telemetry: user text and docs (what is sent, retention, deletion,
  opt-out)
status: In Progress
assignee:
  - '@otgw-docs'
created_date: '2026-11-27T19:04:00Z'
updated_date: '2026-12-03T17:26:00Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1187000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's order (relayed by the coordinator 2026-11-27 19:5x): remote telemetry in the next beta (target Sat 28 Nov 20:00), opt-in, off by default, PSRAM boards only, experimental. Governing: ADR-218 (outbound TLS, PSRAM only), ADR-263 (PSRAM buffers), ADR-268 (one recorder, diagRec retired), ADR-299 (opt-in ask), and the new remote telemetry data-contract ADR (Proposed, otgw-architect, tonight). Existing work on lane-poc-merge: TASK-2937, 2984, 3001, 3010, 3026, 3092. Owner: otgw-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A docs page in plain words: what is collected, what never, where it is stored (EU, self-hosted), 30 days retention, how to delete and opt out, experimental, PSRAM boards only
- [ ] #2 Release notes line for the beta; consent dialog links to the page; tests/test_docs_no_em_dash.py green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 18:50 otgw-docs: guide, FAQ and register are on origin/dev (beta.522); updated for the post-beta.522 no-PSRAM card (38b269b9f) and a Proposed-ADR section (ADR-315, ADR-317; not in code). AC1 met (guide). AC2 open: release notes line exists in beta.522; the consent dialog does not link to the guide (no reference in v2.js), that is a web UI change for otgw-ux-designer, not docs.
<!-- SECTION:NOTES:END -->
