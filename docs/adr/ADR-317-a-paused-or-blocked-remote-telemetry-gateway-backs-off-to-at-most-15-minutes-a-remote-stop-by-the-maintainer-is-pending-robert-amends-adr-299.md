---
id: "ADR-317"
title: "A paused or blocked remote telemetry gateway backs off to at most 15 minutes; a remote stop by the maintainer is pending Robert (amends ADR-299)"
status: "Proposed"
date: "2026-12-03"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-299"
  - "ADR-302"
  - "ADR-315"
topics:
  - "remote-telemetry"
  - "backoff"
  - "blocked-gateway"
  - "remote-stop"
  - "consent"
aliases:
  - "pause backoff cap"
  - "blocked gateway poll interval"
  - "remote stop and resume"
  - "TASK-3213 P4 P5 P6"
components:
  - "Remote telemetry retry backoff while paused or blocked"
  - "Maintainer-side stop and resume of a gateway (pending)"
symbols:
  - "BACKOFF_PAUSE_MAX_MS"
  - "BACKOFF_MAX_MS"
  - "backoffMs"
  - "remoteTelemetryBlocked"
  - "REMOTE_TELEMETRY_REFRESH_MS"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-317 A paused or blocked remote telemetry gateway backs off to at most 15 minutes; a remote stop by the maintainer is pending Robert (amends ADR-299)

## Status

Proposed, 2026-12-03.

Part A (the 15 minute cap) describes code that is committed on a lane (5d34836cf, not on `dev` yet, not benched).
Part B (remote stop and resume) is **pending Robert's answers** and decides nothing yet.

## Status History

```yaml
status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-03 18:02, TASK-3213 P6; P4/P5 pending Robert)
    changed_via: adr-kit
```

## Context

Terms: OTGW (OpenTherm Gateway), PB (PocketBase, the collection point on the NAS), NVS (non-volatile storage),
UI (user interface), HTTP (Hypertext Transfer Protocol), DM (Discord direct message), TASK (a backlog task id).

ADR-299 (Accepted 2026-11-26) says, under Must Not: "Let the collection point change the opt-in. A blocked gateway
stays opted in: it pauses and backs off (up to 60 min), and `ask` stays false."

Robert's six-point recorder specification (relayed by the coordinator on 2026-12-03 00:10, analysed in the TASK-3213
notes by otgw-poc-dev; Robert's own message *not seen* by otgw-architect) asks for:
- P3 pause on the server: only the server stops storing, the unit keeps logging into its ring;
- P4 remote stop: the unit also stops recording;
- P5 resume: the same field set back, picked up at the next poll;
- P6 poll the remote status about every 15 minutes.

What the code does (*read* at 5d34836cf, lane commit for TASK-3213 P2 and P6, "Go go go" relayed from Robert's DM):
- A connected unit already re-reads its device record every 15 minutes (`REMOTE_TELEMETRY_REFRESH_MS`,
  `RemoteTelemetryDevice.h:984`).
- A unit that is not connected learns a block or its lifting only through a login probe. The wait between probes is
  `backoffMs()` (`RemoteTelemetryPolicy.h:31-35`): 1, 2, 4, ... minutes, capped by `capMs`, each wait spread at random
  over 50 to 100 % of its base.
- Before 5d34836cf the cap while paused was `BACKOFF_PAUSE_MAX_MS` = 60 minutes, so a lifted block could take up to an
  hour to be noticed. 5d34836cf sets it to 15 minutes (`RemoteTelemetryPolicy.h:27`), equal to `BACKOFF_MAX_MS`
  (`:26`), used at `RemoteTelemetryDevice.h:1653`.
- The PB device collection protects the maintainer's fields (`blocked`, `verified`, `mode`, `flags`, `mode_until`,
  `mode_note`) with `@request.body.<field>:isset = false` in both `createRule` and `updateRule`
  (`tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:10-22`). The `blocked` reply is a
  hook (`pb_hooks/blocked.pb.js`) that answers 403 "otgw-blocked" on login, refresh, own-record update and batch create.

There is no remote stop today: `mode`, `flags` and `mode_until` only select DEBUG log categories; frames, events and
SAT ticks are always recorded (TASK-3213 notes, P4).

## Decision

**Part A (decided by this ADR once accepted).** While the upload is paused (a 403 "otgw-blocked", a gateway ID clash)
the retry wait doubles from 1 minute up to a cap of **15 minutes**, the same cap as for an unreachable collection
point, each wait spread at random over 50 to 100 % of its base. A pause or block set on the server, and its lifting,
is therefore noticed within about 15 minutes also by a unit that is already backing off. This replaces "(up to
60 min)" in the ADR-299 Must Not sentence quoted above. The rest of that sentence stands: the collection point never
changes the opt-in, and `ask` stays false.

**Part B (pending Robert's answers, decides nothing yet).** A maintainer-only remote stop and resume of one gateway.
The proposal on the table (otgw-poc-dev, `OTGW-field-data/_comms/plan_task3213_remote_stop_resume_2026-12-03.md`):
- PB: a new bool `stopped` on the device record, protected like `blocked` (a gateway can neither set nor clear it).
  No hook: a stopped gateway still logs in (200) and refreshes every 15 minutes, so it learns the resume.
- Unit: while `stopped` is true it captures nothing for the upload and sends nothing; the local recording (LAN only)
  is not affected; the opt-in in NVS is not touched. On resume capture and upload start again and the seq continues.
- UI: the health JSON gets `state` = run, paused or stopped.
- Consent: a remote stop sends less, not more, so it needs no new `consent_ver` (see Part B notes below).

When Robert has answered, Part B is completed here (or split into its own ADR) before this ADR is put up for
acceptance. If Robert rejects the remote stop, Part B is removed and Part A is accepted alone.

### Part B notes for the decision (otgw-architect)

- **Consent version.** ADR-302 decision 1: "A new text version asks again, once, also when the user said yes before."
  ADR-302 decision 2: "The list is versioned together with the consent text: a new category raises `consent_ver`."
  Neither decision asks for a new version when less is sent. The approved dialog text (`data/v2.js:137`) promises the
  user's own Off stops sending at once, and says nothing about the maintainer; a remote stop leaves that promise true.
  So no new version is needed **as long as the consent text and the field list stay unchanged**. If the stop is
  described in the dialog text itself, that is a new text version and asks every user again (decision 1); describe
  it in `docs/guides/remote-telemetry.md` instead. A new `state` value in the local health JSON is not a sent field.
- **Records captured while stopped.** If a local recording runs while the gateway is stopped, its entries go into the
  same ring (ADR-315). On resume the upload cursor would still point before them, so they would be sent. That stays
  within the user's consent (the user is opted in), but it contradicts "stopped means nothing is collected" and the
  reason for the stop (load or a misbehaving unit). The resume must move the cursor past entries captured during the
  stop (`remoteTelemetryUpStartFresh()`, TASK-3217), or the ADR must say they are sent.
- **The PB rule.** `stopped:isset = false` must be added to **both** `createRule` and `updateRule`, as for `blocked`;
  a rule only on update lets a gateway enrol with `stopped`, a rule only on create lets it clear its own stop.
  `test_client.py` must show both are refused.
- **Precedence.** A block (403 on every request) is stronger than a stop; the state shows paused when both are set.
- **Seq gap.** The seq continues after a resume, so the server sees a gap with no SEC_LOST. The dashboard must not
  count it as loss; PB keeps no history of `stopped`, so the gap is explained only by the device record's current
  value. A later reader of the data cannot tell a stop from a silent loss unless the first record after the resume
  says so.

## Decision Contract

### Must

- Part A: `rtel::BACKOFF_PAUSE_MAX_MS` is 15 minutes; a paused unit's probe waits follow `backoffMs()` with that cap.
- Part A: the collection point never changes the opt-in in NVS (unchanged from ADR-299); `ask` stays false while paused.

### Must Not

- Part A: wait longer than 15 minutes between probes while paused (the random spread only shortens a wait).
- Part B, if adopted: change the opt-in, the consent text or `consent_ver` because of a remote stop.

### Exceptions

- None.

### Verification

- `tests/test_remote_telemetry_backoff.py` at 5d34836cf: the paused waits are capped at 15 minutes (red on the
  60 minute cap per the TASK-3213 notes; not re-run by otgw-architect).
- Bench (TASK-3213 AC #3): a block set and lifted on the server is noticed within 15 minutes by a unit in backoff.
- Part B, if adopted: a host test on the real parser and gate (stopped=true captures nothing for the upload), a PB
  `test_client.py` check that a gateway can neither create nor update `stopped`, and the bench stop and resume.

## Alternatives Considered

- **Keep 60 minutes while paused.** A lifted block then takes up to an hour to take effect, against Robert's P6
  ("about every 15 minutes"). Rejected.
- **A shorter cap (for example 5 minutes).** Faster pick-up, but four or more logins an hour per paused gateway hit
  the PB hook for nothing. 15 minutes matches the refresh of a connected unit, so both paths answer within the same
  time. Rejected.
- **Part B: use `blocked` as the stop.** A blocked gateway gets 403 on every request and keeps capturing into its ring
  (P3); a stop should stop capture and keep the login working so the resume is seen. Different behaviour, so a
  separate field. Pending Robert.

## Consequences

**Positive:**

- A pause, a block and their lifting take effect within about 15 minutes in every service state.
- Part B (if adopted) gives the maintainer one switch per gateway without touching the user's consent.

**Negative:**

- A blocked gateway logs in up to 4 times an hour instead of once; each is refused by the PB hook. At the current
  number of gateways this is negligible; it grows with the number of blocked gateways.
- `BACKOFF_PAUSE_MAX_MS` and `BACKOFF_MAX_MS` are now equal; the two constants stay (minimal change), but the
  distinction no longer does anything.
- `docs/guides/remote-telemetry.md:73` still says "60 minutes while paused"; it is corrected when 5d34836cf lands
  on `dev`.
- The PB hook messages in `pb_hooks/blocked.pb.js` still say "telemetry opt-in off", which ADR-299 contradicts
  (the opt-in stays on). Wording only; corrected with the PB README in TASK-3213 step 6.

## Open Questions

- [ ] Robert: is there a remote stop and resume (P4/P5) as proposed in Part B, with a separate `stopped` field?
- [ ] Robert (Q1 of the plan): on a stop, are unsent records in the ring kept and sent after the resume, or dropped?
- [ ] Robert: are records captured by a local recording during a stop sent after the resume, or skipped?

## Related Decisions

- **ADR-299**: amended. Only "(up to 60 min)" in its Must Not sentence on a blocked gateway changes (Part A); the
  "stays opted in" rule is kept and, if Part B is adopted, extended to a remote stop.
- **ADR-302**: consent version and field list; Part B needs no new version as long as the text and list stay the same.
- **ADR-315**: one ring for the upload and the local recording; the upload cursor decides what a resume sends.

## References

- `src/OTGW-firmware/RemoteTelemetryPolicy.h:20-35` at 5d34836cf (`BACKOFF_PAUSE_MAX_MS`, `backoffMs`).
- `src/OTGW-firmware/RemoteTelemetryDevice.h:984`, `:1653` at 5d34836cf.
- `tools/remote-telemetry/pocketbase/pb_migrations/1763100000_otgw_recorder.js:10-24`, `pb_hooks/blocked.pb.js`.
- `src/OTGW-firmware/data/v2.js:137` (approved consent dialog text).
- TASK-3213 notes (Robert's six-point spec as analysed by otgw-poc-dev, steps P2 and P6).
- `OTGW-field-data/_comms/plan_task3213_remote_stop_resume_2026-12-03.md` (plan for P4/P5).
