---
id: TASK-3271
title: >-
  Telemetry dashboard: PocketBase service-account token expires after 24 h and
  the dashboard goes blank (re-login only on 401, PB answers 403)
status: To Do
assignee: []
created_date: '2026-12-04T22:05:00Z'
labels:
  - telemetry
  - dashboard
dependencies: []
priority: high
ordinal: 1253000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Production bug found 2026-12-04 ~21:27Z. The dashboard logs in once; the dashboard account token lives 86400 s (pb_migrations/1764800000_dash_service_account.js). After it expired PocketBase treated requests as unauthenticated: requireDash answered 403 (otgw_dash_lib.js:88-89) and dash_* list reads came back empty. pbclient.py re-logged in only on 401, so guard, hourly job and every read failed until a container restart. Root cause: coordinator plus dashboard-builder2 log read 2026-12-04 23:01. Fix in the dashboard repo, lane lane/dash-fw-deregister, commit 5d36dce: re-login on 401 and 403 with one retry, proactive renewal at 80 percent of the token life from the JWT exp, one log line per login. Not deployed: deploy needs the coordinator slot; next expiry of the restarted container is about 23:02 CET on 2026-12-05.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A fake PocketBase with really expiring tokens makes the old client fail (403 for ever) and the fixed client recover (tests/test_pbclient_token.py, dashboard repo)
- [ ] #2 Mutants without the 403 branch and without the proactive renewal are red
- [ ] #3 Deployed to the NAS in the coordinator slot with the guard-disarm check and rollback, and the container shows a re-login line after the token passes 80 percent of its life
- [ ] #4 docs/HANDOFF.md states the token life, the renewal rule and how to read the login lines
<!-- AC:END -->
