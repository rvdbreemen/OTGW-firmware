---
id: TASK-3343
title: >-
  PocketBase devices.lat/lon at 0.1 degree, 30-day null in the retention job,
  and the dashboard reading the device location next to the old wire names
  (poc-dev; ADR-337)
status: Done
assignee: []
created_date: '2026-12-09T23:15:48Z'
updated_date: '2026-12-14T21:01:13Z'
labels:
  - remote-telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
references:
  - >-
    docs/adr/ADR-337-the-remote-telemetry-device-record-carries-the-location-at-0-1-degree-and-every-location-change-reaches-it-amends-adr-302-and-adr-318.md
priority: high
ordinal: 1303000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Collection-point and dashboard part of ADR-337 and ADR-336 (both Proposed). Rollout order: this schema first, then the dashboard, then the firmware task TASK-3341. Builds on T0 (dashboard-builder: the dashboard reads EV_SETTING, case-insensitive). Robert 2026-12-09 (CLI, relayed verbatim by the coordinator): 'Als de locatie van een unit aangepast wordt, moet dit altijd doorgegeven worden aan remote telemetry als dat aanstaat.' The consent text promises deletion after 30 days (data/v2.js:220): the device value follows that promise.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 PocketBase migration adds devices.lat and devices.lon (number, nullable; null = not set); additive, existing records null; tested on a copy of the schema; live before the firmware task goes into a public beta
- [x] #2 The hourly retention job sets devices lat/lon to null for every device whose newest batch is older than 30 days (test with synthetic devices); the deletion-on-request procedure and its script null them too
- [x] #3 The dashboard reads devices.lat/lon next to EV_SETTING SATweatherlat/satweatherlat (any case) and mqtt_pub weather_lat|lon; the newest value wins; locationlat is read defensively; 0,0 counts as null; a missing field (old schema) counts as null
- [x] #4 Golden fixture with the shape of the real decoded events.log lines (setting SATweatherlat and mqtt_pub sat/weather_lat) and synthetic coordinates: the per-day location equals the result at dashboard commit bdc17ea; tests/test_app.py, test_unit.py and test_hot_chunks.py stay green
- [x] #5 Deploy check: the number of units with a non-null location before and after the deploy is logged; a drop fails the deploy
- [x] #6 Robert's sixth requirement on this side: a device-record PATCH of lat/lon shows on the map within one dashboard refresh (synthetic device, screenshot)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Architect 2026-12-10: PocketBase migrations exist in two repos (firmware tools/remote-telemetry/pocketbase/pb_migrations and OTGW-dashboard/pocketbase/pb_migrations, the latter with 1764800000_devices_stopped.js on devices). Not verified by the architect which one the live PocketBase runs: confirm that first and put the devices.lat/lon migration there. The firmware PATCH asks ?fields=id,lat,lon and counts as synced only when the echo holds the values (ADR-337 Decision 3).

2026-12-10 otgw-architect: ADR-337 is Accepted (Robert, interactive 07:45 via the BlueFlame session, relayed by the coordinator). Decision 5 agreed with its full text shown, at about 07:51: "Akkoord, 30 dagen (Recommended)": the hourly job nulls devices.lat/lon 30 days after the newest batch, and on a deletion request.
<!-- SECTION:NOTES:END -->

## Closure

Closed 2026-12-14: landed and live since 0.10.0. Migration `1764800007_devices_location.js`, lat/lon in the devices fields, aggregate and map.


### AC audit 2026-12-15

AC1-AC4 are met (migration 1764800007, 30-day null + deletion, device-location read with fail-closed opt-out, golden-fixture tests). AC5 (deploy check counts before/after) and AC6 (device-record PATCH on the map within one refresh, screenshot) have no recorded evidence in this task or HANDOFF; status reopened to In Review until those two are evidenced or reworded.

### Resolution 2026-12-16

AC5: HANDOFF 436 logs the deploy counts (fields lat/lon True, 9 devices, 1 with a location, 0 blocked; /api/overview map 9 entries, no drop). AC6: `DeviceRecordJob.test_1_a_patch_of_lat_and_lon_on_the_device_record_shows_on_the_map_within_one_run` passes; screenshots `docs/screens/3343-device-patch-map.png` and `-page.png` show the synthetic device at the PATCHed coordinates 52.09, 5.12. Status Done.