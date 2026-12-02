---
id: TASK-3212
title: >-
  EPIC: OTGW telemetry dashboard on the NAS (own container next to PocketBase,
  LAN only, plain HTTP, no login)
status: To Do
assignee: []
created_date: '2026-12-02T22:14:00Z'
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
