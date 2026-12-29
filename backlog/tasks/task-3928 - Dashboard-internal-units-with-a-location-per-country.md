---
id: TASK-3928
title: 'Dashboard (internal): units with a location per country'
status: To Do
assignee: []
created_date: '2026-12-29T10:38:16Z'
updated_date: '2026-12-29T10:38:46Z'
field_updated_at:
  content: '2026-12-29T10:38:46.532Z'
labels:
  - dashboard
  - rest-api
milestone: 2.1.0
dependencies: []
priority: medium
type: feature
ordinal: 3882000
workflow_history:
  - at: '2026-12-29T10:38:37Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert asked for the country breakdown of the units in the internal dashboard. dashboard-builder computed a snapshot today from GET /api/units: lat/lon rounded to 0.1 deg (the unit's own weather location), point-in-polygon against Natural Earth 50m admin-0 (file in OTGW-field-data/_scratch/ne_50m_admin_0_countries.geojson), snapshot 2026-12-29 10:27 CET: 20 units, NL 12, UK 3, BE 1, DE 1, PL 1, IT 1, GR 1.

Robert decided (DM 1587419196701151374, 2026-12-29 ~11:50), verbatim: "Alleen intern dashboard". So this is for the INTERNAL dashboard only, NOT the public dashboard or static site.

Scope: compute the counts locally in the dashboard's hourly aggregation (no external API); vendor a small public-domain Natural Earth admin-0 geometry inside the dashboard repo (e.g. 50m simplified); expose an aggregate endpoint and an internal-only panel/table with the label "Units with a location per country". Current state only: location = unit weather location rounded to 0.1 deg (~ +/-5 km), no history; deregistered, blocked and 0,0 units excluded; border rounding caveat shown; no unit ids or coordinates in the output. Also note: the 1 point near the Humber sits 0.003 deg outside the 50m coast and needs the same assignment rule as the other points.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Hourly aggregation computes the country counts locally from the stored unit locations (no external API call) and uses a vendored public-domain Natural Earth admin-0 geometry inside the dashboard repo.
- [ ] #2 An aggregate endpoint and an internal-only panel/table show the counts, labelled "Units with a location per country"; the route is internal-only and not reachable from the public dashboard or static site.
- [ ] #3 The panel shows the current-state caveats: location = the unit's own weather location rounded to 0.1 deg (~ +/-5 km), no history, deregistered/blocked/0,0 units excluded, and the border rounding caveat.
- [ ] #4 Tests: point-in-polygon including a border case (the Humber point 0.003 deg outside the 50m coast follows the same assignment rule), 0,0 exclusion, aggregate-only output (no unit ids or coordinates), internal-only routing; red on the old/absent code and green on the new code.
- [ ] #5 No public exposure: the endpoint and panel are internal only, as Robert decided (DM 1587419196701151374: "Alleen intern dashboard").
- [ ] #6 The 2026-12-29 10:27 CET snapshot is reproduced (20 units: NL 12, UK 3, BE 1, DE 1, PL 1, IT 1, GR 1), and the docs note names the method and its limits.
<!-- AC:END -->
