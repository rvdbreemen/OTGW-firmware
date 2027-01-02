---
id: "ADR-437"
title: "Every registration has a removal date: 1 February 2027 for those from before 2.0.2, and 24 months after the report for the others (amends ADR-401 and ADR-431)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-431"
  - "ADR-401"
  - "ADR-442"
topics:
  - "registration"
  - "privacy"
  - "dashboard"
aliases:
  - "registrations from before 2.0.2"
  - "removal date of a registration"
components:
  - "Registrations on the collection point"
  - "Dashboard count of gateways"
symbols:
  - "registrations"
  - "purgeRegistrations"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-437 Every registration has a removal date: 1 February 2027 for those from before 2.0.2, and 24 months after the report for the others (amends ADR-401 and ADR-431)

## Status

Accepted, 2026-12-30.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert accepted it: direct message 1587883635376263340 (\"Q6. A.\"), 2026-12-30 17:22:40 UTC, in reply to 1587883170450112545, where A was: accept ADR-437 56c2dbb88, a new clean registration replaces the old rows, and the links in ADR-401 and ADR-431 may be written"
    changed_via: adr-kit lifecycle
```

## Context

Registration means that the browser of the user sends a short, fixed list about the gateway to the maker of the firmware (ADR-401). v2.0.1 also registered gateways whose user had pressed nothing. ADR-431 ends that in 2.0.2, and its point 9 removes every registration from before 2.0.2 from the server once, after that release.

Robert came back to point 9 on 2026-12-30 (UTC):

| Time and source | His words | What it decides |
|---|---|---|
| 16:15:15, private message on Discord 1587866671874572421 | "Publicatie van 2.0.2 is expliciet hierbij gegeven. Met verwijdering van server-registraties van alles pre-2.0.2, behalve de Remote Telemetry. Het gaat alleen om de unit registratie, omdat daar iets fout gegaan was in verkrijgen van toestemming." | Remove, only the registrations, not remote telemetry |
| 16:22, passed on by OMP-Coordinator | Not known to this record | Do not remove at once but mark. Marked gateways stay out of the counts until they register again. Remove after three releases |
| 16:24, passed on by OMP-Coordinator | Not known to this record | One month after the release of 2.0.2 in place of three releases |
| 16:26, passed on by OMP-Coordinator | Not known to this record | Only dates, no count of releases or months: every registration gets a registration date and a removal date. From before 2.0.2: 2027-02-01. New: two years after the registration. A clean new registration moves the date. An automatic job removes what has expired. Remote telemetry stays out of it. The change of the database comes after the release of 2.0.2, with a check of the numbers |
| 16:27, passed on by OMP-Coordinator | Not known to this record | Confirms the dates. A check every day removes what has a removal date before today, and logs it. Devices, recordings and telemetry are never removed by it |
| 16:29, quoted by OMP-Coordinator | "Bij herregistratie op een later tijdstip werkt de backend dan ook de datums bij, als die het ontvangt van de units." | A later registration of a known gateway moves its dates |
| 16:31, passed on by OMP-Coordinator | Not known to this record | The server fills in both dates and never trusts a date from the unit. A report from before 2.0.2 gets 2027-02-01; only 2.0.2 or later gives two years |

How the server works now (repository OTGW-dashboard, origin/master 9dff48d):

- Every report is a row of its own in `registrations`, with the telemetry ID, the firmware version, the place rounded to 0.1 degree and the hardware. `created` holds the time of the report. Nobody can change a row over the network.
- The dashboard counts a gateway once per ID and takes its newest row (`newest_rows()`, `app/dashboard/registry.py`). A gateway that registers on 2.0.2 sends a complete new row and does not need its old ones.
- A job in PocketBase, every hour, removes all rows of an ID 24 months after its last report (`purgeRegistrations()`, `pocketbase/pb_hooks/otgw_dash_lib.js`).

## Decision

Every registration on the server has a removal date, and a daily check in PocketBase removes it when that date is before today: 2027-02-01 for a registration from before 2.0.2, and 24 months after the report for every other one.

**Decision Maker:** Robert van den Breemen, 2026-12-30, as in the table. How it is built, and what happens to older rows in points 3 and 4, is worked out by Agent: Claude (otgw-architect).

1. **Two dates per registration.** A registration date and a removal date, both filled in by the server. A date that the sender adds is ignored: anyone may add a row. For the rows that are there, the registration date is `created`.
2. **Which date.** From before 2.0.2, its betas included as in ADR-431 point 9: 2027-02-01. From 2.0.2 on: the registration date plus 24 months. A row goes at the first check after its date, so the first group goes on 2 February 2027 (UTC). The version in the row decides, never the fact that a date is missing: an old row and a new report of v2.0.1 have no dates either. A version that cannot be read counts as from before 2.0.2.
3. **A later registration updates the gateway.** When a report of 2.0.2 or later comes in for a gateway that is known, its registration date becomes the time of receipt and its removal date 24 months after that. The values of the new report replace the old ones, also when the gateway was registered before 2.0.2. No older row of that gateway stays behind, so nothing that was sent without a press on a button gets two more years. The server does this in one step (transaction).
4. **A report from before 2.0.2 never changes a clean registration.** v2.0.1 can still send one after the release. It gets 2027-02-01, and a registration of 2.0.2 or later of the same gateway keeps its values and its dates. After that day the next check removes such a report.
5. **The numbers.** A gateway without a row of 2.0.2 or later stays out of every number, chart and map of registrations until it registers again, as passed on at 16:22. A gateway that also sends remote telemetry still counts as a gateway with telemetry.
6. **Remote telemetry does not change.** Recordings, device records and what is made from them have their own terms and are not touched.
7. **Once, for the rows that are there.** After the release of 2.0.2 one change of the database gives every existing row its date. OMP-Coordinator and Robert check the numbers per group first, and Robert says yes to that change. From then on the check works by itself, also for the rows of 2027-02-01.
8. **The check.** It runs in PocketBase and not in the dashboard, as ADR-401 asks, so that it also works while the dashboard is stopped. The job that is there runs every hour, which is more than the daily check that Robert asked for, so it can stay in that job. It logs how many rows went, per removal date, and no IDs.
9. **Removal on request stays as it is,** within 7 days (ADR-401).

## What this changes in other decisions

- **ADR-431 point 9:** "is removed from the server once" after the release of 2.0.2 becomes 2027-02-01. Which registrations it is about does not change, those through remote telemetry included. The answer to its second open question changes in the same way. The note that the release notes say that the registrations of v2.0.1 "will be removed" gets the date.
- **ADR-401 point 5:** a gateway still stays registered until 24 months after its last report. New is that a later report replaces the earlier ones. For registrations from before 2.0.2 the date replaces the 24 months.
- **ADR-401 point 6:** "Nobody changes a row" stays for everybody who sends or reads. The server itself now does: at a later registration, and once for point 7.

Everything else stays, also that answers from before 2.0.2 no longer count (ADR-431 point 10).

## Decision Contract

### Must

- Set both dates in the server, for every report.
- Compare versions as numbers, with a beta before its release: 2.0.10 is later than 2.0.2, and 2.0.2-beta.9 is earlier than 2.0.2.
- Keep the old rule of 24 months for a row without a removal date, so that a row is never kept forever.
- Apply the date to copies and backups as ADR-328 says. A copy put back after 2027-02-01 loses the expired rows at the next check.
- Say in the release notes of 2.0.2 that registrations from before 2.0.2 go on 1 February 2027, and how to have one removed earlier.

### Must Not

- Use a date from the sender.
- Give a report from before 2.0.2 a later removal date than 2027-02-01.
- Change the database for this before 2.0.2 is released and Robert has said yes to it.
- Remove or change devices, recordings or anything else of remote telemetry in this check.

### Exceptions

- A gateway that goes back to v2.0.1 after a clean registration keeps counting, on its row of 2.0.2 or later.

### Verification

Guideline-level (ADR-080): no gate of its own. TASK-3963 holds the criteria. Tests in OTGW-dashboard, red on the code of today:

- New rows of 2.0.1, 2.0.2-beta.9 and an unreadable version get 2027-02-01; 2.0.2, 2.0.10 and 2.1.0-beta.1 get 24 months. A date sent along is ignored.
- The check on 2027-02-01 removes nothing; on 2027-02-02 it removes only the expired rows and logs the number. A gateway that registered again keeps its registration.
- A gateway from before 2.0.2 that reports with 2.0.2: one registration, with the new values, received now, 24 months. A later version moves the dates again. When that step fails halfway, the old registration is still there.
- A gateway with a registration of 2.0.2 that sends a report of 2.0.1 keeps its values and dates.
- The change of point 7 gives every row a date, gives the same result when it runs twice, and can be taken back.
- Only rows of 2.0.1: not counted, not in a chart, not on the map. After a report of 2.0.2: counted once.
- Recordings and device records are the same before and after.

## Alternatives Considered

- **Remove everything at once after 2.0.2 (ADR-431 point 9, and the message of 16:15).** The server then keeps no data that was sent without a press on a button. There is no time to update first and no way back. Replaced by Robert.
- **Wait for three releases, or for 30 days after the release.** The day then depends on when releases come, and somebody has to keep count. Replaced by Robert with a fixed date.
- **Keep the older rows, each with its own date.** Nothing has to be changed at a new report. Not chosen: Robert wants the registration itself updated.
- **Keep the older rows and give them the new date too.** Not chosen: it keeps what was sent without a press on a button for two years longer.
- **No field, only a rule in the job.** The job could work out the date from the version and `created`. Less to build. Not chosen: Robert asked for a date in every record, and a date in the row can be checked before anything is removed.

## Consequences

**Benefits**

- Anyone can see per row when it goes, and the numbers can be checked before the day comes.
- One fixed day, which can be named in the release notes.
- Less old data: one registration per gateway, with its last report.

**Trade-offs**

- The server keeps data of users who never pressed a button, among it a place rounded to about 11 km, until 1 February 2027. Robert named as the reason for the removal that something went wrong in getting permission. That reason also holds for keeping the data. Nobody has assessed this legally.
- The number of registered gateways in the dashboard drops to almost zero on the day of the change, and grows again with the updates.
- The server no longer knows which versions a gateway had before.
- Adding a report needs no login. Who knows the ID of a gateway can replace its registration with false values. Today a false row also wins in the count, but the real one stays.
- The database, the hook, the job and the dashboard all change.

**Risks and mitigations**

- *Risk:* a wrong date removes good registrations without anybody looking, and a gateway reports only once per version. *Mitigation:* the numbers per group before the change, a full copy of the database first, and the tests above.
- *Risk:* 2.0.2 comes later than planned and users have less time. *Mitigation:* none needed: who updates after 1 February 2027 registers with a complete new row.
- *Risk:* somebody still carries out the removal that was approved earlier. *Mitigation:* TASK-3963 says that this no longer holds.

## Open Questions

None.

## Related Decisions

- **ADR-431**: amended, see above.
- **ADR-401**: amended, see above.
- **ADR-429**: unchanged. With remote telemetry on, the gateway registers by itself after the update.
- **ADR-328**: copies and backups follow the removal.

## References

- TASK-3963 (this change), TASK-3974 (the dates for the rows that are there), TASK-3955 (the two buttons).
- OTGW-dashboard: `app/dashboard/registry.py`, `pocketbase/pb_migrations/1764800008_registrations.js`, `pocketbase/pb_hooks/otgw_dash_lib.js`, `pocketbase/pb_hooks/otgw_dash_retention.pb.js`.

## Enforcement

Guideline-level (ADR-080): no gate yet, see Verification.
