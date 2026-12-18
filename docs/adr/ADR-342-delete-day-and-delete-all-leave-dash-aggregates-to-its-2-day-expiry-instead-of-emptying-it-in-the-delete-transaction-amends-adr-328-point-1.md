---
id: "ADR-342"
title: "delete-day and delete-all leave dash_aggregates to its 2-day expiry instead of emptying it in the delete transaction (amends ADR-328 point 1)"
status: "Rejected"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
topics:
  - "remote-telemetry"
  - "dashboard"
  - "retention"
  - "deletion"
aliases:
  - "dash_aggregates on delete"
  - "ADR-328 point 1 aggregates exception"
components:
  - "dash_aggregates delete exception"
symbols:
  - "forgetDerived"
  - "purgeDerived"
  - "AGGREGATES_KEEP_MS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-342 delete-day and delete-all leave dash_aggregates to its 2-day expiry instead of emptying it in the delete transaction (amends ADR-328 point 1)

## Status

Rejected, 2026-12-18.

Guideline-level (ADR-080): checked by the tests of the private OTGW-dashboard repository
(`tests/test_pb_derived_retention.py` at commit `3959216`), no `evaluate.py` gate in this repository. It amends
ADR-328 (Accepted) for one collection; ADR-328's text is not edited, only its frontmatter `related` list names this ADR (adr relate).

## Status History

```yaml
status_history:
  - date: 2026-12-11
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-18
    status: Rejected
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive in the coordinator CLI 2026-12-18 11:23 (relayed): \"Rejected, reden D20b 14 dec (Aanbevolen)\". Reason: his own decision D20b of 2026-12-14 reversed it; dashboard commit 3b7ef4c (delete-day and delete-all clear dash_aggregates in the hook transaction) is live in dashboard 0.12.1 (188c873), so ADR-328 point 1 holds again. Second reader: Opus agent adr342-reviewer. His 11:17 acceptance wish lapsed."
    changed_via: adr-kit lifecycle
```

## Context

ADR-328 point 1 (Accepted 2026-12-06) lists `dash_aggregates` among the derived collections and says that the
`delete-day`, `delete-all` and `deregister` hooks delete the matching derived rows of a telemetry ID in the same
transaction as its batches (`ADR-328:114-118`). Its Must line (`:137-138`) and its route test (`:158-159`, "no
derived row of that ID and range remains") say the same.

What was built differs for this one collection. The facts below are read at commit `3959216` of the private
OTGW-dashboard repository (2026-12-11, merged into its master):

- `forgetDerived()` (`pocketbase/pb_hooks/otgw_dash_lib.js:71-84`), called inside the `delete-day` and `delete-all`
  transactions (`otgw_dash_routes.pb.js:75`, `:91`), deletes the unit's rows of `dash_unit_stats`,
  `dash_decode_cache`, `dash_series` and `dash_hot` and its `wm:` and `rl:` watermarks. It leaves `dash_aggregates`
  alone on purpose (`otgw_dash_lib.js:63-67`).
- `dash_aggregates` holds one row per job run. The job runs every 15 minutes (`app/dashboard/jobs.py:2`, `:110`) and
  writes one JSON (JavaScript Object Notation) blob with the fleet sums and one entry per unit, with its counts, label, firmware, board and map
  location (`jobs.py:413-416`, `:256`). The landing page and every unit page are served from the newest row. A row
  cannot be cut per unit (`otgw_dash_lib.js:195-197`).
- Emptying the table on a delete of one unit blanked the landing page and every unit page (404) until the next job run
  had finished. Two tests in `tests/test_app.py` found it on the first version of the lane (relayed by the
  coordinator from dashboard-builder and recorded in the dashboard's `docs/HANDOFF.md` section 36; one source, not
  rerun here).
- Rows expire after 2 days in two places: the dashboard job deletes rows created more than 2 days ago
  (`jobs.py:243`), and the PocketBase cron `otgwDerivedRetention` of ADR-328 point 4, hourly at minute 37
  (`otgw_dash_retention.pb.js:7`), deletes rows whose `generated_at` is more than 2 days old
  (`otgw_dash_lib.js:96`, `:106`), with or without the dashboard.
- `deregister` and `remove-tombstone` still empty the whole table in their transaction (`otgw_dash_routes.pb.js:130`,
  `:164`).
- `3959216` is built and tested but not deployed on the NAS (the network-attached storage that runs
  PocketBase). Its deploy waits for a full TASK-3354 window 2
  (Robert's answer to D20a, "A: na venster 2", question 12, batch returned 14:25; `docs/HANDOFF.md` section 36 at
  dashboard master `47a4502`).

Robert's decision: asked to leave `dash_aggregates` alone on a delete (as built) or to empty it in the same
transaction (D20b), he answered "A: zoals gebouwd" (2026-12-11, interactive in the coordinator session, question 13,
batch returned 14:25, relayed by the coordinator).

ADR-328 is Accepted and therefore immutable, and its Decision, Must line and Verification line contradict the code for
`dash_aggregates`. A reviewer or agent who applies ADR-328 literally would flag `3959216` or "repair" it back. Hence
this amendment.

## Decision

`delete-day` and `delete-all` leave `dash_aggregates` untouched; its rows expire 2 days after they were generated, by
the dashboard job and by the PocketBase cron of ADR-328 point 4. Every other part of ADR-328 point 1 stands.

1. **What changes in ADR-328.** For `dash_aggregates` only, and only for `delete-day` and `delete-all`: the point 1
   sentence, the Must line "Delete the derived rows of a telemetry ID in the same transaction as its batches" and the
   route test "no derived row of that ID and range remains" are read with "except `dash_aggregates`".
2. **What stays.** `dash_aggregates` is still a record under ADR-302 (30-day retention, deletion within 7 days). The
   other derived collections still go in the delete transaction. `deregister` and `remove-tombstone` still empty
   `dash_aggregates` whole in their transaction. That difference is deliberate and covered by Robert's "zoals
   gebouwd": do not align one with the other without a new decision.
3. **The bound.** Figures derived from deleted batches stay in `dash_aggregates` until the youngest row that holds them
   is more than 2 days old and a purge has run. The parts:
   - rows generated up to the delete, plus at most one job run that read the batches before the delete and commits
     after it (on the NAS an ok run took 161.0 s on average and at most 382.5 s in the 100-run TASK-3354 baseline, and one ok
     run took 784 s on 2026-12-11, dashboard `docs/HANDOFF.md` section 34 at `47a4502`; the run time does not delay the cron's purge, because the row's `generated_at` is the run's start, `jobs.py:123`, `:125`, `:148`, `:256`);
   - the 2 days of `AGGREGATES_KEEP_MS` (`otgw_dash_lib.js:96`);
   - the purge lag: at most 15 minutes for the dashboard job, at most 1 hour for the cron.
   In total about 2 days and 1 hour (estimate from the parts above, not measured), inside the 7 days of ADR-302
   decision 5 (`ADR-302:134`). The unit page shows the old figures until the next job run replaces the newest row, at
   most 15 minutes plus one run.

## Decision Contract

### Must

- Leave `dash_aggregates` untouched in the `delete-day` and `delete-all` transactions.
- Expire `dash_aggregates` rows 2 days after `generated_at` from the PocketBase cron, independent of the dashboard,
  with the same limit as the dashboard job.
- Keep every other derived delete of ADR-328 point 1 inside the delete transaction.

### Must Not

- Keep `dash_aggregates` rows longer than 2 days: a longer limit breaks the bound of Decision 3.
- Use this exception for any other collection. Per-unit data that a delete leaves behind outside `dash_aggregates` is
  a breach of ADR-328 point 1.

### Exceptions

- None.

### Verification

- Dashboard repository, `tests/test_pb_derived_retention.py` at `3959216`: `:189` (`delete-all`) and `:204`
  (`delete-day`) assert that the aggregate row stays; `:255` asserts that it stays when the delete rolls back;
  `test_02` (`:96-112`) asserts that the cron removes the aggregate row of 3 days and keeps the one of 1 day; `:148`
  asserts that the hook's limit equals the dashboard job's.
- NAS, after the deploy of `3959216`: the cron's log line `otgw derived retention: deleted {...}`
  (`otgw_dash_retention.pb.js:10`) at minute 37, with a `dash_aggregates` count (the line keys each count by collection name, `otgw_dash_lib.js:113`), quoted in the deploy notes. Not yet
  verified: the cron has not run on the NAS.

## Alternatives Considered

- **Empty `dash_aggregates` in the delete transaction (ADR-328 point 1 as written, option B of D20b).** Not chosen:
  every delete of any unit blanks the landing page and every unit page until the next job run. Robert chose A.
- **Rewrite the newest aggregate row without the unit inside the delete transaction.** Not chosen: the row holds fleet
  sums that include the unit, so the hook would have to recompute the dashboard's aggregate (`jobs.py:389` onward) in
  JavaScript, a second implementation to keep equal to the first, and it needs a dashboard release. Robert chose "as
  built".
- **Record the departure as a note in ADR-328 or in the README only.** Not chosen: ADR-328 is Accepted and immutable,
  and a note cannot change its Must line. The contract would keep saying the opposite of the code.

## Consequences

**Positive:**

- A delete of one unit no longer blanks the dashboard of every unit.
- The contract matches the code: a reviewer who reads ADR-328 together with this amendment does not flag `3959216`.

**Negative:**

- Figures derived from deleted batches, and the unit's entry in the rows (counts and the map location taken from the
  decode cache, `jobs.py:413-416`, or the device record (TASK-3343)), stay for about 2 days and 1 hour after a delete (Decision 3). *Mitigation:*
  inside the 7 days of ADR-302; the dashboard routes and its login are LAN-only (local area network,
  `otgw_dash_lib.js:162`).
- Until `3959216` is deployed, only the dashboard job expires the rows, and it stops with its container (ADR-328
  Context). *Mitigation:* the deploy plan of `docs/HANDOFF.md` section 36; the bound holds from the deploy on.
- `deregister` and `remove-tombstone` still blank every page until the next job run. *Mitigation:* none in this ADR;
  Robert accepted that state ("Known and accepted state", `docs/HANDOFF.md` section 36); TASK-3408 (an empty state
  instead of 404) would handle the symptom, but it is not started: per `docs/HANDOFF.md` section 36 it waits for a new word from Robert.

## Open Questions

- [ ] Robert: acceptance of this amendment. His D20b answer "A: zoals gebouwd" accepted the behaviour; the record
  still needs his acceptance through adr-kit, in the session where he gives it.
- [ ] NAS evidence after the deploy of `3959216`: the first cron log line with an `aggregates` count (Verification).

## Related Decisions

- **ADR-328 (Accepted)**: amended for `dash_aggregates` in point 1, its Must line and its route test; everything else
  unchanged.
- **ADR-302 (Accepted)**: decision 5, deletion within 7 days, the bound this exception stays inside.

## References

- Private OTGW-dashboard repository, commit `3959216` (2026-12-11): `pocketbase/pb_hooks/otgw_dash_lib.js:63-67`,
  `:71-84`, `:96`, `:106`, `:162`, `:195-197`; `pocketbase/pb_hooks/otgw_dash_routes.pb.js:75`, `:91`, `:130`, `:164`;
  `pocketbase/pb_hooks/otgw_dash_retention.pb.js:7`, `:10`; `app/dashboard/jobs.py:2`, `:110`, `:243`, `:256`,
  `:413-416`; `tests/test_pb_derived_retention.py:96-112`, `:148`, `:189`, `:204`, `:255`.
- `docs/HANDOFF.md` section 36 of the dashboard repository at master `47a4502` (status, deploy plan, known and accepted
  state).
- TASK-3291 (point 1, delete hooks), TASK-3292 (point 4, cron), TASK-3354 (deploy window), TASK-3408 (empty state).
- PocketBase cron jobs: https://pocketbase.io/docs/js-jobs-scheduling/
