---
id: TASK-3212
title: >-
  EPIC: OTGW telemetry dashboard on the NAS (own container next to PocketBase,
  LAN only, plain HTTP, no login)
status: To Do
assignee: []
created_date: '2026-12-02T22:14:00Z'
updated_date: '2026-12-02T23:02:00Z'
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

2026-12-03 00:0x otgw-architect, additions from Robert (CLI, relayed by the coordinator 00:10, 00:30, 00:34), recorded in OTGW-dashboard ADR-001 (Proposed). (A) State model per device: one devices.state field written only by the dashboard. The states are active, paused (backend refuses uploads; the unit keeps a backlog in its ring, oldest dropped when full), stopped (the unit also stops recording, firmware TASK-3213) and blocked (data deleted, collection refused). The unit follows within about 15 min, at its next device-record read (RemoteTelemetryDevice.h:994); resume drains at about 20 messages per minute. To check in TASK-3213: Robert's 1 MB / 20 per minute against the 128 queue slots and the backend limit of 30 creates per minute. (B) Per-unit figures, overview row plus total row plus per-hour sparkline, and in the device zoom: (a) batches per hour = COUNT by hour of created (OT frames per hour from the decode cache, labelled as frames); (b) storage = SUM(length(payload)), stored base64, not the SQLite file size; (c/d/e) count and bytes with created >= now-24h/7d/30d. The 30-day purge (created < now-30d, hourly) makes (e) the whole retained set (30 d plus at most 1 h). Add a (device, created) index. (C) Delete this day, next to the day selector: one dashboard-only pb_hooks route that runs DELETE FROM batches WHERE device=? AND t0 in [day) in one transaction and returns count and bytes. The day is taken by t0 (recording time), in the unit's time zone if known from decoded data, else UTC, and the dialog names it. It is irreversible (no backup of the data volume). Confirm for a day: unit, date with time zone, batches and bytes; Cancel has default focus; no typing. Confirm for all of this unit: a larger dialog with totals, and a tick-box before the button enables; no typing.

2026-12-03 00:1x otgw-architect, Robert's additions (relayed by the coordinator 00:40 and 00:50), recorded in OTGW-dashboard ADR-001 (Proposed) and OTGW-dashboard/docs/statistics-catalog.md. (A) Statistics catalog: 22 statistics. Each one is labelled metadata-only (M) or needs decode (D), with formula, chart, who benefits and a privacy note. The top 10 for the first release: batches/hour, storage vs 30 d, liveness, seq gaps, firmware/board mix (all M), then frames per MsgID, the supported/DINV/UNK matrix per ID, the boiler fingerprint plus fleet support per ID, reconnect/reboot timeline, MQTT vs REST rate plus heap (all D, cached). The real-data check is gruijter beta.451, 30 h 50 min, 287,497 frames, 33 IDs: ID 5 DINV on every read; ID 24 and 115 always UNK; ID 14 UNK on 2,820 of 3,653 writes. The bench data (.63) has no boiler. Latency per ID is out of the first release: naive pairing gives the slot cycle (about 900 ms), not the boiler latency. (B) Hourly job in the container (minute 27, after the backend purge at :17). Pass 1 uses metadata only. Pass 2 decodes the new batches since the watermark into a per-unit-per-day cache. It writes aggregate.json atomically (tmp, fsync, rename) with generated_at; the UI shows 'updated hh:mm', amber after 2 h. The cache is purged with the 30-day rule. (C) The landing page reads only aggregate.json, with no decode and no backend query. It shows the Europe map, registered units, batches/h, MB/day, storage vs the 30-day window, growth trend, volume free space (statvfs on the data volume, not the whole NAS) and top talkers.

2026-12-03 00:0x otgw-architect, disk guard (Robert CLI, relayed by the coordinator 01:10), recorded in OTGW-dashboard ADR-001 (Proposed). The guard reads statvfs of the PocketBase data volume (mounted read-only in the dashboard container) every minute. It trips below 50 GB free and releases at 100 GB or more (hysteresis). One global flag in a single-row collection ingest_guard (on, since, free_bytes, checked_at, reason, snapshot), written only by the dashboard in one transaction. It is never written into devices.state, so every unit returns to exactly its own state; the snapshot of all unit states is kept for the record and the banner, and a change made during the guard wins. The hook refuses a batch upload when the guard is on OR the state is not active; login and the 15-min token refresh stay allowed. Reply code, from the firmware at 4bf290c67 (RemoteTelemetryPolicy.h classify/classifyReply): never 400, because the firmware releases a 400 record as stored and the data is lost. Guard, paused and stopped answer 503 (OUT_DOWN): the queue and the mode are kept, back-off 1-2-4-8-15 min with 50-100 % jitter. Blocked keeps 403 otgw-blocked (60-min back-off, and the remote mode is reset). No firmware change is needed. A failed reading never releases the guard. Recommended, open for Robert: fail closed when checked_at is older than 30 min. The landing page shows a banner with guard state, free GB, since, last reading, and a history of 30 days.
<!-- SECTION:NOTES:END -->
