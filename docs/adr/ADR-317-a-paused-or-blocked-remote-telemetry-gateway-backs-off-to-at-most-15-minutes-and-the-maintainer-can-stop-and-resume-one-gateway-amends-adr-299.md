---
id: "ADR-317"
title: "A paused or blocked remote telemetry gateway backs off to at most 15 minutes, and the maintainer can stop and resume one gateway (amends ADR-299)"
status: "Accepted"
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
  - "ADR-353"
  - "ADR-419"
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

# ADR-317 A paused or blocked remote telemetry gateway backs off to at most 15 minutes, and the maintainer can stop and resume one gateway (amends ADR-299)

## Status

Accepted, 2026-12-03.

Part A (the 15 minute cap) describes code that is committed on a lane (5d34836cf, not on `dev` yet, not benched).
Part B (remote stop and resume) holds Robert's answers of 2026-12-03 (DM, relayed by the coordinator at 18:17) and
is approved for implementation (TASK-3213 P4/P5). Nothing of Part B is built or benched yet. Acceptance of this ADR
is a separate step after poc-dev's bench, with its own yes from Robert.

Amended by ADR-419 (Accepted 2026-12-26): Part A: a paused or blocked gateway waits at most 10 minutes, not 15. Part B: a stopped gateway checks every 10 minutes.

## Status History

```yaml
status_history:
  - date: 2026-12-03
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-03 18:02, TASK-3213 P6; P4/P5 pending Robert)
    changed_via: adr-kit
  - date: 2026-12-03
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, interactive 2026-12-03 23:35, in the otgw-architect session: 'Nu accepteren' (chosen before the bench of the rebased build; the bench stays an acceptance criterion of TASK-3213)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: OTGW (OpenTherm Gateway), SAT (Smart Autotune Thermostat), NAS (network-attached storage, the Synology box that runs PocketBase), PB (PocketBase, the collection point on the NAS), NVS (non-volatile storage),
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

There is no remote stop today: `mode`, `flags` and `mode_until` only select debug log categories; frames, events and
SAT ticks are always recorded (TASK-3213 notes, P4).

## Decision

**Part A (decided by this ADR once accepted).** While the upload is paused (a 403 "otgw-blocked", a gateway ID clash)
the retry wait doubles from 1 minute up to a cap of **15 minutes**, the same cap as for an unreachable collection
point, each wait spread at random over 50 to 100 % of its base. A pause or block set on the server, and its lifting,
is therefore noticed within about 15 minutes also by a unit that is already backing off. This replaces "(up to
60 min)" in the ADR-299 Must Not sentence quoted above. The rest of that sentence stands: the collection point never
changes the opt-in, and `ask` stays false.

**Part B (Robert's answers 2026-12-03, approved for implementation).** The maintainer can stop and resume one
gateway from the collection point. The user's opt-in, the consent text and `consent_ver` do not change.
- **PB:** a new bool `stopped` on the device record, protected like `blocked`: `@request.body.stopped:isset = false`
  in **both** `createRule` and `updateRule`, so a gateway can neither enrol as stopped nor clear its own stop. No
  hook: a stopped gateway still logs in (200) and refreshes every 15 minutes, so it learns the resume.
- **Unit, at the stop** (seen at a login or a 15 minute refresh): it captures nothing more for the upload and sends
  nothing. It remembers the first seq after the stop. The opt-in in NVS is not touched; the local recording (LAN only)
  keeps running if the user started one.
- **Unsent records from before the stop are kept** in the ring and sent after the resume (Q1, answer A).
- **Records captured during the stop are not sent** after the resume, also when a local recording put them in the
  ring: the upload sends the kept pre-stop records, then continues with the first record captured after the resume
  (Q3, answer A). The cursor never starts from a guessed seq (TASK-3217 R1, `remoteTelemetryUpStartFresh()`).
- **The gap is logged:** the first record after the resume carries a stop/resume marker that names the skipped seq
  range, so the server and the dashboard do not count it as loss (Q3, answer A).
- **A block beats a stop** (Q2, answer A): a blocked gateway gets 403 on every request; when both are set the gateway
  behaves as blocked.
- **UI:** the existing health `state` field is unchanged (off, connected, error or connecting; no new values, no pause
  enum). The health JSON gets three new fields: the bools `stopped` and `blocked` (`blocked` = the last login or upload
  answered 403 "otgw-blocked"), and `poll_minutes` (how often a paused, blocked or stopped unit asks again, in
  minutes; TASK-3213, poc-dev commit 9bf1a38c8 on lane-poc-nopsram).
  When both are set, blocked beats stopped: the gateway behaves as blocked. Shape decided by the
  coordinator on 2026-12-03 23:00 as an implementation detail inside the consent contract; Robert was not asked.

Robert's answers (one-letter replies by DM to the coordinator's questions; the messages themselves are *not seen* by
otgw-architect, the option texts below are the coordinator's relay of 2026-12-03 18:17):
- Q1 "A" (DM ref 1578092574797987842): keep unsent pre-stop records, send them after the resume.
- Q2 "A" (DM ref 1578096470886973493): blocked beats stopped.
- Q3 "A" (DM ref 1578097081686429891): records captured during a stop (for example a local recording) are not sent
  after the resume; the upload restarts after the last pre-stop record; the gap is logged with a stop/resume marker
  so it is not counted as loss.
- Whether there is a stop at all: the coordinator records Robert's answers to the design questions as approval of the
  stop for implementation (interpretation relayed; no separate yes seen by otgw-architect).

### Part B notes (otgw-architect)

- **Consent version.** ADR-302 decision 1: "A new text version asks again, once, also when the user said yes before."
  ADR-302 decision 2: "The list is versioned together with the consent text: a new category raises `consent_ver`."
  Neither decision asks for a new version when less is sent. The approved dialog text (`data/v2.js:137`) promises the
  user's own Off stops sending at once, and says nothing about the maintainer; a remote stop leaves that promise true.
  So no new version is needed **as long as the consent text and the field list stay unchanged**. If the stop is
  described in the dialog text itself, that is a new text version and asks every user again (decision 1); describe
  it in `docs/guides/remote-telemetry.md` instead. The local health fields (`state`, `stopped`, `blocked`, `poll_minutes`) are not sent fields.
- **The marker and the field list.** The stop/resume marker is a sent record, so it must fit the field list
  (`docs/telemetry/field-list.md`). The list already has `EV_PAUSE 44` with a fixed reason text (SENT). A marker that
  is an `EV_PAUSE` with a new fixed reason and the skipped seq range is no new category, so no new `consent_ver`
  (decision 2). A new event type is a field-list change that otgw-architect reviews first.

## Decision Contract

### Must

- Part A: `rtel::BACKOFF_PAUSE_MAX_MS` is 15 minutes; a paused unit's probe waits follow `backoffMs()` with that cap.
- Part A: the collection point never changes the opt-in in NVS (unchanged from ADR-299); `ask` stays false while paused.
- Part B: `stopped` is protected in both `createRule` and `updateRule` of the PB device collection.
- Part B: while stopped the unit captures nothing for the upload and sends nothing; after the resume it sends the
  unsent pre-stop records, skips every record captured during the stop, and sends one stop/resume marker naming the
  skipped seq range.
- Part B: a block (403 "otgw-blocked") takes precedence over a stop; with both set the gateway behaves as blocked;
  `state` keeps its existing values.

### Must Not

- Part A: wait longer than 15 minutes between probes while paused (the random spread only shortens a wait).
- Part B: change the opt-in, the consent text or `consent_ver` because of a remote stop.
- Part B: send a record captured during a stop, or start the upload cursor from a guessed seq.

### Exceptions

- None.

### Verification

- `tests/test_remote_telemetry_backoff.py` at 5d34836cf: the paused waits are capped at 15 minutes (red on the
  60 minute cap per the TASK-3213 notes; not re-run by otgw-architect).
- Bench (TASK-3213 AC #3): a block set and lifted on the server is noticed within 15 minutes by a unit in backoff.
- Part B: a host test on the real parser and gate (stopped=true captures nothing for the upload; red on today's
  code); a host test on the real ring code that a resume sends the kept pre-stop records and skips records captured
  during the stop (for example by a local recording), with a mutant that sends them; a PB `test_client.py` check that
  a gateway can neither create nor update `stopped`; the bench stop and resume on a unit (TASK-3213 AC #3).

## Alternatives Considered

- **Keep 60 minutes while paused.** A lifted block then takes up to an hour to take effect, against Robert's P6
  ("about every 15 minutes"). Rejected.
- **A shorter cap (for example 5 minutes).** Faster pick-up, but four or more logins an hour per paused gateway hit
  the PB hook for nothing. 15 minutes matches the refresh of a connected unit, so both paths answer within the same
  time. Rejected.
- **Part B: use `blocked` as the stop.** A blocked gateway gets 403 on every request and keeps capturing into its ring
  (P3); a stop should stop capture and keep the login working so the resume is seen. Different behaviour, so a
  separate field.
- **Part B: drop unsent pre-stop records at the stop** (plan option Q1 B). Rejected by Robert (Q1 A): no data loss.
- **Part B: send records captured during the stop after the resume.** Rejected by Robert (Q3 A): a stop means
  nothing from that period reaches the server.

## Consequences

**Positive:**

- A pause, a block and their lifting take effect within about 15 minutes in every service state.
- Part B gives the maintainer one switch per gateway without touching the user's consent, and loses no record that
  was captured before the stop.

**Negative:**

- A blocked gateway logs in up to 4 times an hour instead of once; each is refused by the PB hook. At the current
  number of gateways this is negligible; it grows with the number of blocked gateways.
- `BACKOFF_PAUSE_MAX_MS` and `BACKOFF_MAX_MS` are now equal; the two constants stay (minimal change), but the
  distinction no longer does anything.
- `docs/guides/remote-telemetry.md:73` still says "60 minutes while paused"; it is corrected when 5d34836cf lands
  on `dev`.
- The PB hook messages in `pb_hooks/blocked.pb.js` still say "telemetry opt-in off", which ADR-299 contradicts
  (the opt-in stays on). Wording only; corrected with the PB README in TASK-3213 step 6.
- Part B risks (otgw-architect review 2026-12-03, for the implementation):
  - *R-b, the PB rule.* A rule only on update lets a gateway enrol as stopped; a rule only on create lets it clear
    its own stop. *Mitigation:* both rules, and `test_client.py` proves both are refused.
  - *R-c, the seq gap.* PB keeps no history of `stopped`, so without the marker a later reader cannot tell a stop
    from a silent loss. *Mitigation:* the stop/resume marker (Q3 A); the dashboard reads it and does not count the
    range as loss.
  - *R-d, block and stop together.* *Mitigation:* the block wins (Q2 A); a blocked gateway cannot read `stopped`
    anyway (403 on login).
  - The skip after a resume needs an upper bound on the kept pre-stop records and a jump past the stop period in the
    upload cursor (ADR-315 ring); this is new cursor logic and gets its own compiled test with mutants.
- A stop set while the unit is in backoff is seen at the next probe, at most about 15 minutes later (Part A).

## Open Questions

- [x] Robert: is there a remote stop and resume (P4/P5) as proposed in Part B, with a separate `stopped` field? — **Answered 2026-12-03 by Robert van den Breemen (DM, one-letter replies to the coordinator, relayed), recorded by Agent: Claude (otgw-architect):** Yes, by plan approval: Robert answered the design questions Q1-Q3 of the plan, which the coordinator records as approval of the stop for implementation (coordinator 2026-12-03 18:17; interpretation relayed, no separate yes seen by otgw-architect). Also decided: a block beats a stop (Q2 'A', DM ref 1578096470886973493)
- [x] Robert (Q1 of the plan): on a stop, are unsent records in the ring kept and sent after the resume, or dropped? — **Answered 2026-12-03 by Robert van den Breemen (DM, one-letter replies to the coordinator, relayed), recorded by Agent: Claude (otgw-architect):** A: unsent records captured before the stop are kept in the ring and sent after the resume (Robert, DM ref 1578092574797987842, 'A', relayed by the coordinator 2026-12-03 18:17; message not seen by otgw-architect)
- [x] Robert: are records captured by a local recording during a stop sent after the resume, or skipped? — **Answered 2026-12-03 by Robert van den Breemen (DM, one-letter replies to the coordinator, relayed), recorded by Agent: Claude (otgw-architect):** A: records captured during a stop (for example by a local recording) are not sent after the resume; the upload continues after the last pre-stop record and the gap is logged with a stop/resume marker, so it is not counted as loss (Robert, DM ref 1578097081686429891, 'A', relayed by the coordinator 2026-12-03 18:17; message not seen by otgw-architect)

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
