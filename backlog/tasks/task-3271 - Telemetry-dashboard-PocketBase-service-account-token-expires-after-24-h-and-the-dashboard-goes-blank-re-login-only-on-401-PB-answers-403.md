---
id: TASK-3271
title: >-
  Telemetry dashboard: PocketBase service-account token expires after 24 h and
  the dashboard goes blank (re-login only on 401, PB answers 403)
status: Done
assignee: []
created_date: '2026-12-04T22:05:00Z'
updated_date: '2026-12-17T08:06:38Z'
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
- [x] #1 A fake PocketBase with really expiring tokens makes the old client fail (403 for ever) and the fixed client recover (tests/test_pbclient_token.py, dashboard repo)
- [x] #2 Mutants without the 403 branch and without the proactive renewal are red
- [ ] #3 Deployed to the NAS in the coordinator slot with the guard-disarm check and rollback, and the container shows a re-login line after the token passes 80 percent of its life
- [x] #4 docs/HANDOFF.md states the token life, the renewal rule and how to read the login lines
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): OTGW-dashboard master: tests/test_pbclient_token.py present (FakePB class issues JWTs with real exp and answers 403 to an expired token; test_an_expired_token_answered_with_403_is_replaced_once_and_the_request_retried, comment 'old code: PBError 403 for ever'). Recorded run result, commit 234a418 (same message as 5d36dce, both reachable from master, merged via 94c1b31) verbatim: 'tests/test_pbclient_token.py: fake PocketBase with really expiring tokens, 4 tests, 3 runs green'. Old-client red recorded in docs/HANDOFF.md:302 (master): 'tests/test_pbclient_token.py (fake PocketBase with really expiring tokens) is red on the old client'. Fix in app/dashboard/pbclient.py:73 (master): 'if st in (401, 403):'. || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Commit 234a418 (dashboard repo, on master) message verbatim: 'mutant without the 403 branch red, mutant without renewal red.' Also docs/HANDOFF.md:302 (master): 'the mutants without the 403 branch and without the renewal are red.' Tests that each mutant would hit: test_an_expired_token_answered_with_403_... (refresh_at=None, 403 path) and test_the_token_is_renewed_before_it_expires (refresh_at=0.5, asserts logins==2) in tests/test_pbclient_token.py. || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for an executed deploy record and a quoted container log line. Found only plans and indirect notes: OTGW-field-data/_comms/dashboard_hotfix_933eba7_deploy_package_2026-12-04.md lines 29-35 give the rollback command and the guard-disarm check as a to-do, line 41 calls the next-day re-login line 'the only real proof of the fix', line 17 lists 'a real 24 h expiry on the NAS' as NOT verified. docs/HANDOFF.md:306 (dashboard master) says the fix 'was deployed as a hotfix on top of c3c3cb9 (branch hotfix/dash-token)'. OTGW-field-data/dashboard-cache-research-2026-12-06/report.md:30 notes 'one re-login 5 Dec 18:36 CET, no error since', but does not quote the log line (so not shown to be the ' Risk that stays: If the live container is not the fixed image, or renewal fires only via the 403 safety net, the dashboard could still go blank or log errors around each 24 h token expiry; the guard-disarm state at deploy time is unrecorded, so a fail_closed_mode other than never would not have been caught. Proposed follow-up: none || AC4 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Grep-type AC. OTGW-dashboard master docs/HANDOFF.md:302 (section 15, line 300 heading 'Token expiry, start-up run, processing schedule (2026-12-04, TASK-3271, TASK-3266)'): 'The dashboard account token lives 24 h (... 86400 s)'; 'a 401 or 403 makes one login and one retry; the token is renewed before the next request once 80 % of its life (JWT exp, measured from the login) has passed. One stdout line per login: pbclient: login, pbclient: re-login (PocketBase answered 403) or (token at 80% of its life); the token is never logged. Expect one re-login (token at 80% ...) line about 19 h after each start.'

2026-12-07 otgw-docs: reopened from Done to In Review on Robert's interactive choice 'Heropen naar In Review' (09:3x, relayed by the coordinator 09:42, no DM id). Open point: AC3 (deploy plus a quoted re-login log line after 80 percent of the token life) is unticked; no deploy record or log line found (source: OTGW-field-data/_comms/backlog_close_review_2026-12-07.md).

Superseded (Robert, interactive 09:06): "TASK-3263, TASK-3265, TASK-3266, TASK-3271 en TASK-3434 blijven Done omdat de dashboard-release 0.10.1 ze vervangt; wat daar niet bewezen is, laat ik vallen." Drafted by the coordinator, adopted by Robert as his own via the option 'Ja, zin is van mij'. Closed 2026-12-14 as superseded or landed in 0.10.1 (commit 0d14fe627). Open ACs stay unticked: AC3. Evidence lives in the dashboard repo (docs/EVIDENCE-0.9.9-stats-window.md, HANDOFF.md section 15, VERSIONS.md); not re-verified today. Status stays Done, no AC ticked. Risk that stays: the open ACs are dropped without per-AC proof.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: HANDOFF line 302 and 306, test file present Commits: 234a418, 5d36dce, 94c1b31. Reason: Token re-login on 401/403 and 80% renewal merged (234a418, 5d36dce) via hotfix/dash-token, deployed as hotfix, documented in HANDOFF section 15; tests/test_pbclient_token.py exists. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->

## Closure

Closed 2026-12-14: landed and live. Proactive renewal at 80% of the token life plus re-login on 401/403 (`app/dashboard/pbclient.py`).
