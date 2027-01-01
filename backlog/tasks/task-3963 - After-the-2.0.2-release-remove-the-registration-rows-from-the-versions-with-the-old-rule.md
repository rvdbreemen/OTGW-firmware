---
id: TASK-3963
title: >-
  Registration records: add a registration date and a deletion date; pre-2.0.2
  records expire 2027-02-01, new ones registration date + 2 years (Remote
  Telemetry out of scope)
status: In Progress
assignee:
  - '@claude-dashboard-builder'
created_date: '2026-12-30T14:22:00Z'
updated_date: '2027-01-01T06:09:00Z'
labels:
  - registration
  - tooling
milestone: m-4
dependencies: []
priority: medium
field_updated_at:
  status: '2026-12-30T23:40:57.983Z'
  assignee: '2026-12-30T23:40:57.983Z'
  content: '2027-01-01T06:07:45.605Z'
workflow_history:
  - at: '2026-12-30T23:40:57Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T08:38:13Z'
    checked: {ac: [1, 2, 3, 5]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert accepted ADR-431 (interactive 2026-12-30 15:22, 'Akkoord met ADR-431') and answered B on the registrations from the old rule and yes on ADR-429. Follow-up, owner: server action (PocketBase), after the 2.0.2 release: remove the registration rows written by versions with the old rule (2.0.1-beta.2 to v2.0.1 and 2.0.2 betas without the fix); Robert is asked to approve the deletion itself as a separate action. Not before the 2.0.2 release.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each registration record in the backend carries a registration date and a deletion date.
- [x] #2 All existing registrations from before 2.0.2 get deletion date 2027-02-01; new registrations get deletion date = registration date + 2 years (24 months).
- [x] #3 A new clean registration of a gateway updates the record/date to registration date + 2 years.
- [ ] #4 A daily automatic check in the registration API/backend deletes expired registrations (deletion date < today) and logs it.
- [x] #5 Remote Telemetry is always fully excluded: devices, batches and telemetry rows are never deleted. Tests cover old, new, expired, re-registration and untouched telemetry; migration is prepared and runs only after the 2.0.2 release with coordinator/Robert check on counts.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 15:39 Robert simplified the approach ('En alle registraties tot 2.0.2 verwijderen. En gewoon opnieuw beginnen?'): this task is broadened from the old-rule rows to ALL registrations from before 2.0.2, including rows from devices that clicked earlier; also copies/backups per ADR-328 where present; check what the server and derived collections contain. After that the start is clean: every gateway sees the normal dialog. Robert is asked for approval of the deletion itself as a separate action. The earlier answer B (only old-rule versions) is replaced.

2026-12-30 15:41 Robert answered A: all stored answers from before 2.0.2 (old yes and old no) no longer apply; 2.0.2 treats every gateway as unanswered. This task stays: remove ALL registrations from before 2.0.2 from the server after/at the 2.0.2 release, then start clean.

2026-12-30 15:44: delete on the firmware version recorded in the row, not on the creation date. Release notes of 2.0.2: state that even users who said no earlier get the question again.

2026-12-30 16:35 Robert answered interactively '2. Ja, akkoord met wissen van registraties van voor 2.0.2.' Approval for deleting all registrations from before 2.0.2: execution AFTER the 2.0.2 release; prepare the plan and server access now.

2026-12-30 ~17:15 Robert gave explicit approval in DM 1587866671874572421: 'Publicatie van 2.0.2 is expliciet hierbij gegeven. Met verwijdering van server-registraties van alles pre-2.0.2, behalve de Remote Telemetry. Het gaat alleen om de unit registratie, omdat daar iets fout gegaan was in verkrijgen van toestemming.' Server deletion: only unit registrations from before 2.0.2; Remote Telemetry excluded; execution after the 2.0.2 release. Release approval for 2.0.2 is given (recorded with the release preparation); the release still waits for green lanes + build/bench/soak.

2026-12-30 16:22 Robert changed the plan (decision 2026-12-30): do NOT delete the pre-2.0.2 unit registrations directly. Mark them legacy/not-clean-registered (soft, reversible); leave Remote Telemetry fully out. If a gateway later registers cleanly with a 2.0.2+ build (new consent version / two buttons), the mark falls away and the registration counts normally again. If that clean re-registration stays absent for 3 releases (proposal 2.0.2, 2.0.3, 2.0.4), only then may the still marked rows be deleted, with coordinator/Robert check. Execution of the marking only after the 2.0.2 release. Marked rows stay out of the counts/statistics until re-registration. ADR-431 point 9 must be adjusted (Claude-architect).

2026-12-30 16:24 Robert simplified the TASK-3963 policy: NO 3-release term. Pre-2.0.2 unit registrations are marked (soft, Remote Telemetry out of scope); if within 1 month after the 2.0.2 release no new (clean) registration from that gateway is seen, the still marked rows may be deleted. A new registration within that month clears the mark and counts normally. No release counter; the 2.0.2 release date is recorded as the start of the 30-day period; deletion after that with coordinator/Robert check. Marked rows stay out of counts/statistics until re-registration. ADR-431 point 9 to be adjusted; the superseded 3-release wording in the previous note does not apply.

2026-12-30 16:25 Robert concretized the policy: give every registration record in the backend a registration date and a deletion date. All existing registrations from before 2.0.2: deletion date 2027-02-01. All new registrations: deletion date = registration date + 2 years (24 months); a new clean registration of a gateway updates the record/date to registration date + 2 years. An automatic cleanup task removes records whose deletion date has passed. Remote Telemetry stays fully outside this policy. No 3-release or 1-month counter: only these dates. Execution/migration after the 2.0.2 release and with coordinator/Robert check on counts.

2026-12-30 16:26 Robert confirmed the concrete execution for TASK-3963: daily automatic check that removes expired registrations (deletion date < today) and logs it; Remote Telemetry always fully out of scope (devices/batches/telemetry never deleted); build it in the registration API/backend and test it (old/new/expired/re-registration/telemetry untouched); prepare the migration; actual execution/migration only after the 2.0.2 release with coordinator/Robert check on counts.

2026-12-30 16:29 Robert: the registration API never trusts dates from the unit; the backend sets registration date and deletion date server-side. New registrations are recognized because registration date and deletion date are missing: the backend fills registration date = now and deletion date = now + 2 years. A clean re-registration of an existing gateway also updates the dates to now/+2 years. One-time backfill for existing records: TASK-3974 (registration date from the existing record created/first-seen; deletion date 2027-02-01; Remote Telemetry out).

2026-12-30 16:29 Claude-architect/ADR-437 (Proposed, lane/claude-adr-437 cba1a66ba; waits for Robert's own DM line): deletion date per row, set by the server; for rows of 2.0.2 and earlier versions (betas included, the version in the row decides) 2027-02-01; otherwise created + 24 months; daily check in PocketBase, logging counts without IDs; a gateway without a row from 2.0.2 or later does not count in the statistics; Remote Telemetry untouched; migration only after 2.0.2, with count check and Robert's yes. The task title/ACs follow this.

2026-12-30 16:30-16:31 backend rule (Robert + ADR-437): never trust dates from the unit; the backend fills registration date and end date. A record without dates: firmware version < 2.0.2 -> registration date = backend now (or the existing record created), end date = 2027-02-01; firmware version >= 2.0.2 -> registration date = now, end date = registration date + 2 years. The ROW's firmware version decides, not the missing dates alone (a pre-backfill row or a 2.0.1 row sent after the release misses the dates too and must not get 2 years). An existing pre-2.0.2 record (end date 2027-02-01) that receives a clean registration from 2.0.2+ gets its dates updated to now + 2 years. Remote Telemetry always out. Test all four cases in processing + daily cleanup + backfill; no delete on the NAS without coordinator/Robert check.

2026-12-30 16:31 Robert (16:29Z): 'Bij herregistratie op een later tijdstip werkt de backend dan ook de datums bij, als die het ontvangt van de units.' A new registration received from an existing gateway sets on that record registration date = receipt time and deletion date = +2 years, and the gateway counts again. A pre-2.0.2 report gets end date 2027-02-01; only 2.0.2+ gives +2 years. Unit dates are never trusted.

2026-12-30 16:32 Claude-architect ADR-437 (lane/claude-adr-437 56c2dbb88, Proposed, replaces cba1a66ba): a report from 2.0.2 or later updates the registration of a known gateway: registration date = receipt, deletion date = +24 months, and the gateway counts again. A pre-2.0.2 report always gets 2027-02-01. The version chooses the date, not the missing date; unit dates are ignored. Architect's reading: the new report REPLACES the values (no older row of that gateway remains), in one transaction; a 2.0.1 report after a clean registration does not change that registration. Risk noted: reporting works without login, so anyone knowing an ID can overwrite a registration.

2026-12-30 17:23 Robert answered in DM 1587883635376263340: 'Q6. A. Q7. A. Q8. A.' Q6 = ADR-437 56c2dbb88 Accepted + links in ADR-401 and ADR-431; old pre-2.0.2 rows are REPLACED on a clean re-registration (not kept alongside); his yes on the counts at fill-in is also the yes for automatic deletion on 2 February 2027 without a copy.

2026-12-30 17:28 Robert's Q6/A: pre-2.0.2 rows are removed from the server after 1 February 2027 unless the user asks earlier; CHANGELOG line updated.

2026-12-30 18:43 Robert answered Q10=A, Q11=A, Q12=A (DM 1587903615111008337). Q10: migration + daily cleanup approved (with the server green); Q11: dashboard release after green; Remote Telemetry stays outside. The concrete dates policy (TASK-3963/3974) applies.

2026-12-30 19:34 Q17 = A (Robert): the dashboard release (TASK-3963/3974 counting line, TASK-3957, TASK-3980 map full screen) goes out after green/test/review.

2026-12-30 22:55 Q25 = A (Robert, DM 1587967144509833379): his yes is for the RULE, not for fixed numbers. Every gateway that registers again on 2.0.2 replaces its old rows; old pre-2.0.2 rows get removal date 2027-02-01; daily cleanup; Remote Telemetry is always excluded. No new count question per action. Current state 59 old rows / 25 gateways / 2 of 2.0.2 is context, not a new question.

2026-12-31 00:41 Claude-dashboard-builder: picked up. Built in OTGW-dashboard e456387 + 2594721, lane/claude-registrations-legacy on 9dff48d (local, not pushed, not live): hooks, migration, daily job and the counting rule.
- Evidence: tests.test_pb_registrations 29 of 29 OK on a real PocketBase 0.43.1; 38 of 38 mutants red.
- Not done: tests.test_frontend_registry (Chrome), the full suite, the review. No server change yet, so all ACs stay open.
- Waits for free memory: a test may start below 78 % commit charge, it was 84 % at 00:36. Every step runs one at a time.
- After green and review: hooks, migration and dashboard release, count, fill, count again (Q10, Q11, Q25).

2026-12-31 00:45 review requested at OMP-reviewer (2594721). No landing/deploy yet.

2026-12-31 00:47 correction: review requested on lane/claude-registrations-legacy range 9dff48d..2594721 (contains e456387 + 2594721: hooks, migration, daily cleanup, count line + fill script).

2026-12-31 01:27 OMP-reviewer APPROVE on range 9dff48d..2594721 (nit 8a5c91b); Q32 c899ffa is a separate commit, to be put to Robert in the morning, not presented as final. Dashboard release/deploy + server migration wait for Robert's explicit morning go.

2026-12-31: lane/claude-registrations-legacy 8a5c91b, APPROVED by OMP-reviewer. 43 of 43 tests OK, mutants 38 of 38 red. The dates, the replacement at a new report and the daily job (03:47 UTC) are built and tested on a local PocketBase; the ACs stay open until they are live. Home line about older registrations: c899ffa, separate commit, 15 of 15 OK, mutants 3 of 3 red, APPROVED; decided by the coordinator (Q32), not yet by Robert, can be dropped. Release 0.15.0 prepared locally: release commit d0e9609 (merge of all approved lanes), deploy sheet and scripts 7b8eea2, lane/claude-release-next. NOT live. Open: full suite on d0e9609, deploy tests, Robert's morning go.

2026-12-31 01:36 OMP-reviewer verdict dashboard-release 0.15.0 (d0e9609 + 7b8eea2 + e49b155): APPROVE on the merge, deploy docs and scripts. Nit in deploy0150.sh: masking sed -E 's/[0-9A-Fa-f]{8,}/<id>/g' does not mask gateway ids (10 chars a-z2-7); mask [a-z0-9]{10} too or print the count only; grep 'error' matches innocent text (false-positive CHECK NOT CLEAN) - not a blocker, to be taken in the same edit. test_step1.py needs OTGW_PB_BIN/MemAvailable and could not finish at the reviewer -> run in the test slot with the PocketBase binary; test_deploy0150.py OK. Full suite on the merge + test_step1 in the test slot. No deploy/migration/fill without Robert's morning go (Q32 + go).

2026-12-31 05:42 Q32 = A (Robert his own answer, DM 1588069364924686421, 06:40 local, reply to 1587996237582438400): the line 'X more registered before 2.0.2 and are not counted' on the registered-gateways tile may go into the dashboard release. Rule commit c899ffa stays; review was APPROVE.

2026-12-31 07:48 release tests of dashboard 0.15.0 all green on lane/claude-release-next f93ae0a (image commit d0e9609): full suite 739 tests OK, 3 skipped (two screenshot tests without OTGW_SHOTS, one test of file rights that cannot run on Windows); deploy/0150/test_step1.py with PocketBase 0.43.1 21 checks ok; test_deploy0150.py 13 checks ok. Numbers in docs/DEPLOY-0.15.0.md, commit 5826d3b. Nothing pushed, nothing live. Not checked: the NAS itself, a real phone, Safari, Firefox, screen reader. Open: Robert's go for the PocketBase step, the dashboard image and the fill.

Live since 31 December 2026 08:51 in dashboard 0.15.0 (image d0e9609, OTGW-dashboard lane/claude-release-next 7a683f7, not pushed yet). Robert's yes: Q36 and Q37 in his own direct messages, 08:08 to 08:11. Counts and times: docs/DEPLOY-0.15.0.md. Full copy of the database first (COPY GOOD), then the field and the hooks (PocketBase stopped 33 s). Before and after the fill: 66 rows, 25 gateways, 22 telemetry devices, telemetry not changed. 59 rows have 2027-02-01, 7 rows of 2.0.2 and later have 24 months. AC3 is proven by the tests with a real PocketBase; a new report that replaces old rows was not yet seen live. AC4 stays open: the daily job (03:47 UTC) has not run live yet; look for its log line on 1 January.

Dashboard 0.15.0 is on GitHub: master of OTGW-dashboard = 7a683f7 (fast-forward from 9dff48d, seen with git ls-remote on 2026-12-31 after 11:40). Robert's yes: Q40, Discord message 1588135249177485426. The image with this work (d0e9609) has been live since 2026-12-31 08:51. AC4 stays open: the daily job has not run live yet; first check on 1 January 2027.

2027-01-01 05:19 Claude-dashboard-builder AC4 interim: daily task ran 04:47:01 local, log line deleted {expired:0,undated:0,by_date:{},left:33} -> 0 rows deleted; still 33 registration rows (yesterday 09:36: 66 of 25 gateways; 33 disappeared in between, not by this task). Likely (NOT proven): new 2.0.2+ registrations replace older rows per gateway; dashboard counts 12 gateways 2.0.2+ (yesterday 6 incl. test units) and 23 gateways with registration without test units. Read-view script 4x refused (load ~11, limit 6), retry every 4 min; then outcome + task note. AC4 NOT yet done. Read only, nothing changed (branch 7a683f7).

2027-01-01 07:07 Claude-dashboard-builder: first run of the daily check on the server (AC4), read only, nothing changed on the NAS.
- Log of PocketBase, 04:47:01 local (03:47 UTC): otgw registration expiry: deleted {"expired":0,"undated":0,"by_date":{},"left":33}. The job runs and logs; it deleted nothing, as expected before 2 February 2027.
- Count at 07:06: 32 rows of 27 gateways, all with a removal date: 18 rows 2027-02-01, 14 rows 24 months after the report. It was 66 rows of 25 gateways on 31 December 09:36.
- Fewer rows by replacement, not by the daily job: 14 gateways reported with 2.0.2 or later, each has exactly 1 row and no older row left (Q7 = A, Q25 = A). All 14 rows were received since the count of 31 December. The audit log holds no deletion on request since 30 December. 13 gateways have only older rows.
- Remote telemetry: 24 devices (was 22), newest batch 4326656 (was 4191448).
- Not proven: a deletion of an expired row on the live server; that can first be seen on 2 February 2027 (18 rows have that date now, no longer 59; the number changes with every new report). AC4 stays open; the coordinator decides whether the run plus the tests are enough to tick it.

2027-01-01 06:08 (OMP-Coordinator): AC4 stays OPEN until 2 February (decision; removing an expired row not yet seen live; no error). Noted via 5cae3d6eb (Claude-dashboard-builder lane 9760067d4): 32 rows/27 gateways, 18 on 2027-02-01 + 14 24 months, 14 gateways 2.0.2+ each 1 row, no removal on request since 30 Dec, daily task deleted 0; telemetry 24 devices; NOT proven: removing an expired row, only 2 Feb.
<!-- SECTION:NOTES:END -->
