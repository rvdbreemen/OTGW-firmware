---
id: TASK-3212
title: >-
  EPIC: OTGW telemetry dashboard on the NAS (own container next to PocketBase,
  LAN only, plain HTTP, no login)
status: To Do
assignee: []
created_date: '2026-12-02T22:14:00Z'
updated_date: '2026-12-02T22:48:00Z'
labels:
  - telemetry
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1037000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-02. Separate project OTGW-dashboard (own folder/repo, own Dockerfile). A container beside PocketBase on the Synology serves a web app that reads the PocketBase backend on the NAS itself. Plain HTTP, LAN only, no login. Works in Firefox, Safari and Chrome. The container builds the web app (multi-stage) and unpacks the data it shows; nothing stays in the container longer than 30 days, same retention as the backend. Views: overview (device IDs, data per unit, total); per-device pause/resume and delete-all plus block/unblock of the ID; device zoom with day selector, decoded frames and dataset zoom; charts like the ones Sergeant D asks for in Discord; Europe map with approximate location per device. UI design comes first (ux-designer). Open questions for Robert by DM: where the approximate location comes from (the consent text names what is sent), what pause means (server stops storing vs unit stops sending), no map tiles from the internet.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 design: UI design approved by Robert (overview, device page with day selector and dataset zoom, charts, Europe map, controls) as clickable HTML mockups on synthetic data
- [ ] #2 research: what Sergeant D asks for in Discord is listed with message links; open-source options (Grafana, Metabase, PocketBase UI, charting and map libraries incl. offline Europe outline) compared and the choice recorded
- [ ] #3 container: separate Dockerfile builds the app in a build stage and ships a slim runtime stage; runs on the NAS beside PocketBase; HTTP only; reachable on the LAN only (no port forward, not behind the tunnel); evidence from the NAS
- [ ] #4 retention: nothing older than 30 days stays in the container (cache, exports, temp); test shows the purge and the same cut-off as the backend
- [ ] #5 controls: per device pause, resume, delete-all-now, block, unblock; block stops further storage for that ID; each action proven against the real PocketBase
- [ ] #6 views: overview totals, per-device statistics, day selector, decoded frames, dataset zoom, charts, Europe map; each shown with screenshots on synthetic data in Firefox, Safari (or WebKit) and Chrome
- [ ] #7 privacy: no external requests from the page (no CDN, no map tiles, no fonts); LAN-only exposure verified from outside the LAN
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-02 23:5x otgw-architect, decisions relayed by the coordinator (Robert DM 1577814542954532865 and CLI 23:42; I did not read the DM text myself): (1) build our own app on decode_all.py with uPlot/Chart.js, d3-geo and a Natural Earth outline cut at build time (Grafana runner-up; Metabase/Superset out). (2) Pause/block per device = PocketBase stops storing; a unit-side stop is a separate task (milestone 2.1.0). (3) Map: dot at the weather lat/lon the unit already sends, rounded to 0.1 degree; units without it show 'location unknown'. The fallback, Cloudflare country header (recommended) or GeoIP, each needs a consent-text raise accepted by Robert first; GeoIP also conflicts with the no-IP decision. (4) No IP stored: PocketBase logs.logIP=false is live on the NAS (bench-tester, OTGW-field-data/_comms/pocketbase_logip_off_2026-12-03/); old rows are purged only on Robert's yes. (5) Retention: same rule as the backend (created < now-30 d, hourly). Still open: the read path (recommend an own dashboard auth collection, least privilege); whether a server-side pause refuses (403) or accepts and drops; and the README-vs-firmware block conflict (README:19-20 says the gateway turns its opt-in off; RemoteTelemetryDevice.h:1574-1588 only pauses). Records: OTGW-dashboard/docs/adr/ADR-001 (Proposed) and OTGW-field-data/_comms/dashboard_architecture_options_2026-12-03.md.
<!-- SECTION:NOTES:END -->
