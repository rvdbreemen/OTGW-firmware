---
id: "ADR-328"
title: "Derived dashboard collections and copies of the PocketBase data fall under the 30-day retention and the 7-day deletion, enforced in PocketBase (amends ADR-302)"
status: "Accepted"
date: "2026-12-06"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-342"
topics:
  - "remote telemetry"
  - "privacy"
  - "data retention"
  - "deletion on request"
  - "telemetry dashboard"
aliases:
  - "derived telemetry retention"
  - "pb_data copy retention"
  - "dashboard collections retention"
components:
  - "Retention and deletion rule for derived dashboard collections"
  - "Maximum age of copies of the collection point data"
symbols:
  - "dash_hot"
  - "dash_series"
  - "dash_decode_cache"
  - "dash_unit_stats"
  - "dash_audit"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-328 Derived dashboard collections and copies of the PocketBase data fall under the 30-day retention and the 7-day deletion, enforced in PocketBase (amends ADR-302)

## Status

Accepted, 2026-12-06. Guideline-level (ADR-080) until the server check named under Verification exists. Amends
ADR-302 decisions 4 and 5; ADR-302 itself is not edited. Known residual risk, accepted with it: the `dash_audit`
operator addresses (see Consequences).

## Status History

```yaml
status_history:
  - date: 2026-12-06
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, coordinator order 19:32; Robert chose today (interactive 19:3x, relayed by the coordinator) to keep dash_hot and dash_series inside the same PocketBase"
    changed_via: adr-kit
  - date: 2026-12-06
    status: Accepted
    changed_by: "User: Robert van den Breemen (interactive, by 20:03)"
    reason: "Robert, interactive (AskUserQuestion), relayed by the coordinator 20:03: \"Accepteren (Recommended)\". Asked with the text: derived collections are records deleted in the same transaction, PocketBase-side purge, 7-day pb_data copies, de-registration as now, the audit-address caveat named."
    changed_via: adr-kit lifecycle
```

## Context

ADR-302 (Accepted) promises three things about the data on the collection point, the self-hosted PocketBase on
Robert's network-attached storage (NAS):

- decision 4: "The collection point deletes every record older than 30 days. The period is fixed, not configurable
  per gateway, and verified on the server, not only configured."
- decision 5: "The deletion covers every record and the device record, within 7 days."
- Exceptions: "None."

ADR-302 does not say whether data that the telemetry dashboard derives from the uploads is a "record", and it says
nothing about copies of the database. Both now exist. Robert chose today (interactive 19:3x, relayed by the
coordinator at 19:32) that the dashboard keeps one day of full-resolution decoded telemetry (`dash_hot`, 10-minute
zlib chunks, kept 26 h) and 60 s rollups (`dash_series`, 30 days) inside the same PocketBase, with no separate store.

Facts, read in this session. The labels FACT (opened or run in this session) and INFER (derived, not opened or run)
mark each claim:

- FACT. The only server-side retention is `tools/remote-telemetry/pocketbase/pb_hooks/retention.pb.js:5-10`
  (origin/dev 641a16284): a cron at minute 17 runs `DELETE FROM batches WHERE created < cutoff`. It touches no
  other collection.
- FACT. The dashboard repository (OTGW-dashboard, `HEAD` e24bc84) deletes on request through hooks in
  `pocketbase/pb_hooks/otgw_dash_routes.pb.js`: `delete-day` (:60-76) and `delete-all` (:78-90) delete only from
  `batches` (and write an audit row) inside their transaction. `deregister` (:106-137) also deletes
  `dash_unit_stats`, `dash_decode_cache` and `dash_aggregates` in the same transaction; uncommitted edits in that
  repository (read 19:3x, not on `HEAD`) add `dash_series` and `dash_hot` to `deregister` and `remove-tombstone`.
- FACT. For `delete-day` and `delete-all` the derived rows are removed by the dashboard service (`_forget_decoded`,
  named in the uncommitted `docs/HANDOFF.md` section 16), in a separate call after the hook. A crash between the
  two calls leaves derived rows of deleted batches.
- FACT. The 30-day purge of derived rows runs in the dashboard's hourly job (`app/dashboard/jobs.py:217-222` on
  `HEAD`: `dash_unit_stats`, `dash_job_runs`, `dash_guard_events`, `dash_decode_cache` by `created`, and
  `dash_aggregates` after 2 days) and is written through the `/api/otgw-dash/commit` hook (:169-201). It runs
  only while the dashboard container runs. `dash_audit` and `dash_state_events` are in no purge list.
- FACT. `dash_audit` rows hold the telemetry ID, the action, the counts and `client_ip`, `forwarded_for` and
  `user_agent` of whoever pressed the button (`pocketbase/pb_hooks/otgw_dash_lib.js:36-53`; the migration
  `1764800004_dash_audit.js:6` calls them "operator (LAN) addresses, not unit addresses").
- FACT. Robert's privacy rule (TASK-3010, quoted in ADR-302), verbatim:
  `geen persoonlijke data in pocketbase, dus IP, Mac, SSID, BSSID, Name, Email`.
- FACT. Full copies of `pb_data` are taken before every migration (`docs/HANDOFF.md:269` and `:282`: `cp -a pb_data
  pb_data.bak-20261204`; `:331` asks for the next one; `docs/migration-approval-2026-12-04.md:23` uses a database
  backup copy). `:294` keeps `pb_data.bak-20261204` "until the coordinator says to remove them". `:270`: no Hyper
  Backup task, `pb_data/backups` empty, a snapshot schedule of the volume could not be excluded.
- INFER, not checked on the NAS. `pb_data.bak-20261204` holds the batches that were live on 2026-12-04, back to
  about 2026-11-04. On 2026-12-06 its oldest records are therefore already past 30 days, and a deletion on request
  done on the live database after 2026-12-04 does not reach it.

## Decision

Every row that is built from a gateway's uploads is a record under ADR-302, every copy of the collection point
data has a maximum age, and PocketBase itself enforces both, whether or not the dashboard runs.

1. **Derived and cache collections are records.** `dash_hot`, `dash_series`, `dash_decode_cache`,
   `dash_unit_stats` and `dash_aggregates`, and every later collection the dashboard fills from decoded uploads,
   fall under the 30-day retention and the 7-day deletion on request. The `delete-day`, `delete-all` and
   `deregister` hooks delete the matching derived rows of that telemetry ID in the same transaction as the
   batches: all of it or none of it.
2. **Copies of the collection point data.** A full copy of `pb_data` (the copy before a migration, a manual copy,
   a NAS backup or snapshot of the share) is deleted within 7 days of being made, unless the telemetry is left out
   of it (`batches` and the derived collections emptied in the copy). Robert's choice (Open Question 1,
   2026-12-06, interactive, before 19:41, relayed by the coordinator at 19:41): "7 dagen (Recommended)".
3. **What survives a de-registration.** Everything stays as it is now. Robert's choice (Open Question 2,
   2026-12-06, interactive, before 19:41, relayed by the coordinator at 19:41): "C: laten zoals nu". The tombstone
   (the `devices` row with `blocked`, the `dereg:<id>` marker) and the `dash_audit` and `dash_state_events` rows
   stay, with no purge and no end date; the audit rows keep `client_ip`, `forwarded_for` and `user_agent`. The
   conflict this leaves is named under Consequences.
4. **Retention runs in PocketBase.** A PocketBase cron hook, next to `retention.pb.js`, deletes the derived rows by
   the time of the data (not the row's creation time): `dash_hot` after 26 h, the others after 30 days. The
   dashboard job may purge earlier; it is not what keeps the promise.

## Decision Contract

### Must

- Treat every collection filled from decoded uploads as a record under the 30-day retention and the 7-day deletion.
- Delete the derived rows of a telemetry ID in the same transaction as its batches, in `delete-day`, `delete-all`
  and `deregister`.
- Purge the derived collections by data time from a PocketBase cron hook, independent of the dashboard.
- Delete every full copy of `pb_data` that still holds telemetry within 7 days of making it, and record its removal
  in the deploy notes.
- Keep the consent text true to point 2.

### Must Not

- Rely on the dashboard container for any retention or deletion promise.
- Keep a copy of `pb_data` "until further notice".

### Exceptions

- The tombstone of a de-registered unit, and the `dash_audit` and `dash_state_events` rows, which stay without a
  purge (point 3, Robert's "C: laten zoals nu").

### Verification

- A server test with the dashboard stopped: rows of every derived collection older than their limit are gone after
  the cron hook runs. Mutant: a hook that deletes only `batches` fails it.
- A route test: after `delete-day` and `delete-all`, no derived row of that ID and range remains, and an error
  injected after the batch delete rolls everything back. Mutant: derived deletes moved out of the transaction.
- A deploy checklist line per copy: when it was made, when it was deleted (`ls` of the NAS folder quoted).

## Alternatives Considered

- **Leave ADR-302 as it is and let the dashboard job purge.** Rejected: the promise breaks whenever the dashboard
  container is stopped or rolled back, and decision 4 asks for a check "on the server".
- **A separate store for the decoded data.** Rejected by Robert today: one PocketBase, no second store.
- **Copies kept 30 days.** Rejected as the proposal: a copy made on day D then holds records up to 60 days old,
  and a deletion request does not reach it for up to 30 days, against the 7 days of decision 5.
- **Copies kept 2 days.** Stricter (records at most 32 days old), but a migration fault found on day 3 can no
  longer be rolled back. Offered to Robert as an option.
- **Copies without telemetry only.** No extension of any period, but a rollback loses every upload up to the copy;
  the gateways' rings hold only hours (ADR-315). Offered to Robert as an option.

## Consequences

**Positive:**

- One rule for every row that comes from a gateway, checked in one place, also when the dashboard is down.
- A deletion request reaches the derived data and, within 7 days, every copy, without searching copies by hand.

**Negative:**

- With 7-day copies a record can exist in a copy for up to 37 days after its upload. The consent text says so in
  one sentence.
- **Residual conflict, left open by point 3 (not resolved by this ADR).** ADR-302 decision 3 and Robert's rule
  (`geen persoonlijke data in pocketbase, dus IP, Mac, SSID, BSSID, Name, Email`) say no IP addresses in
  PocketBase. `dash_audit` keeps `client_ip`, `forwarded_for` and `user_agent` of the operator (LAN, local area
  network, addresses of whoever pressed the button), with no purge and no end date, and the rows are linked to a
  telemetry ID. A `delete-all` or `deregister` request leaves those rows in place, so "every record" of decision 5
  does not cover them. Robert chose this on 2026-12-06 with these facts in front of him; it stays a conflict with
  the written rule until he closes it.
- *Follow-up that would close it, for Robert to pick up later:* "A new ADR amends ADR-328 point 3: `dash_audit`
  stops writing `client_ip`, `forwarded_for` and `user_agent`, the existing values are cleared, and audit rows are
  kept for 12 months with the telemetry ID, the action, the counts and the time; the consent text says so in one
  sentence." (This is option A of Open Question 2.)
- One more hook to deploy, with the usual PocketBase restart.

## Open Questions

- [x] Robert: how long may a full copy of `pb_data` with telemetry exist? (A) 7 days (proposed: matches the 7-day
  deletion bound; records at most 37 days old in a copy). (B) 2 days (at most 32 days; no rollback after day 2).
  (C) only copies without telemetry (no extension; a rollback loses all uploads). (D) 30 days (keeps a rollback a
  month; breaks the 7-day deletion, not recommended).
  — **Answered 2026-12-06 by User: Robert van den Breemen (interactive, before 19:41):** (A) 7 days. Robert's words: "7 dagen (Recommended)" (interactive, before 19:41, relayed by the coordinator at 19:41).
- [x] Robert: what survives a de-registration? (A) tombstone while needed, audit rows 12 months without addresses
  (proposed; consent text: "After a deletion we keep your telemetry ID, the date and how much was deleted for one
  year, as proof. If you asked us to refuse your gateway, its ID stays on a block list until you ask us to lift
  it."). (B) the same with audit rows 30 days (less proof of a deletion). (C) keep everything as today, addresses
  included (conflicts with "geen persoonlijke data in pocketbase, dus IP"; not recommended).
  — **Answered 2026-12-06 by User: Robert van den Breemen (interactive, before 19:41):** (C) keep everything as now, addresses included. Robert's words: "C: laten zoals nu" (interactive, before 19:41, relayed by the coordinator at 19:41). The residual conflict is named under Consequences.

## Related Decisions

- **ADR-302**: amended. Decisions 4 and 5 gain the derived collections, the copies and the server-side purge; the
  Exceptions entry "None" gains the tombstone. ADR-302 itself is not edited (Accepted).
- **ADR-315** and **ADR-268**: the gateway side (one ring, one recorder). Not changed; ADR-315 is why a rollback
  without telemetry cannot be refilled from the gateways.
- **ADR-317**: blocking a gateway deletes nothing; purging stays the separate `delete-all` and `deregister` routes.
- OTGW-dashboard `docs/adr/ADR-001` (Proposed, other repository): how the dashboard reads PocketBase. It must follow
  this ADR.

## References

- `tools/remote-telemetry/pocketbase/pb_hooks/retention.pb.js:5-10` (origin/dev 641a16284).
- OTGW-dashboard e24bc84: `pocketbase/pb_hooks/otgw_dash_routes.pb.js:60-90`, `:106-137`, `:169-201`;
  `pocketbase/pb_hooks/otgw_dash_lib.js:36-53`; `pocketbase/pb_migrations/1764800004_dash_audit.js:6`, `:22-23`;
  `app/dashboard/jobs.py:217-222`; `docs/HANDOFF.md:269-294`, `:331`; `docs/migration-approval-2026-12-04.md:23`.
- PocketBase hooks and cron jobs: https://pocketbase.io/docs/js-jobs-scheduling/
- Follow-up tasks (milestone 2.0.0): TASK-3291 (point 1, delete hooks in one transaction), TASK-3292 (point 4,
  PocketBase cron purge), TASK-3293 (point 2, delete `pb_data.bak-20261204` by 2026-12-11). Under point 3's "C" no
  task removes the audit addresses.
