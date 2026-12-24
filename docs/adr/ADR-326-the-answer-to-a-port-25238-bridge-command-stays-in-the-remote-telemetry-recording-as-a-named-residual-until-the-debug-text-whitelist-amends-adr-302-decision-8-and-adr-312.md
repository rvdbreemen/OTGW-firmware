---
id: "ADR-326"
title: "The answer to a port 25238 bridge command stays in the remote telemetry recording as a named residual until the debug-text whitelist (amends ADR-302 decision 8 and ADR-312)"
status: "Accepted"
date: "2026-12-05"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-217"
  - "ADR-302"
  - "ADR-312"
  - "ADR-367"
  - "ADR-385"
topics:
  - "remote telemetry"
  - "privacy"
  - "port 25238 bridge"
  - "residual risk"
aliases:
  - "bridge answer residual"
  - "TASK-3210 point 3"
  - "response direction"
components:
  - "bridge answer in the recording"
symbols:
  - "remoteTelemetryEvResponse"
  - "remoteTelemetryMute"
  - "checkCommandResponse"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-326 The answer to a port 25238 bridge command stays in the remote telemetry recording as a named residual until the debug-text whitelist (amends ADR-302 decision 8 and ADR-312)

## Status

Accepted, 2026-12-05.

Guideline-level per ADR-080: it records an accepted residual and changes no code, so it has no gate of its own. The
mute call sites it names are pinned by the host tests listed under Verification.

## Status History

```yaml
status_history:
  - date: 2026-12-05
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-05
    status: Accepted
    changed_by: "User: Robert van den Breemen (DM 1578648391938871357)"
    reason: "Accepted: Robert van den Breemen answered verbatim 'A' in DM 1578648391938871357 (2026-12-05 06:45 local) to question DM 1578647078811205784 (A: accept as written, amends ADR-302 decision 8 and ADR-312, the whitelist covers debug text and EV_RESPONSE); option chosen earlier by 'a' in DM 1578644143171833867 to DM 1578643849155448973; recorded by Agent: Claude (otgw-architect)"
    changed_via: adr-kit lifecycle
```

## Context

Terms: HTTP (Hypertext Transfer Protocol), API (application programming interface), MQTT (Message Queuing
Telemetry Transport), OTGW (OpenTherm Gateway), PR (the gateway's print-setting command, `PR=A` prints register A),
OT (OpenTherm), PIC (the gateway's Microchip microcontroller on the Classic), OT-Direct (the OTGW32, which
talks OpenTherm itself), REST (the device's HTTP API), DM (Discord direct message), TASK (a backlog task id). Port
25238 is the Classic serial bridge: a tool on the user's network types gateway commands such as `PR=A` into it.
Evidence labels: *read* = read in the source on `origin/dev` 01e20675f; *estimate* = reasoning, not measured.

ADR-302 decision 8 (Accepted 2026-11-27) says bridge traffic is not recorded, "in either direction". ADR-312
(Accepted 2026-12-03) amends that decision for the beta releases: its second residual, point 5, accepts that the
boiler's answer to a bridge command is recorded on both boards, and its follow-up (TASK-3210) has to "decide the
response direction" before the first stable 2.x release.

How the answer reaches the recording (*read*):

- `processOT()` (`src/OTGW-firmware/OTGW-Core.ino:6487`) handles a line with `:` in third place as a command answer.
  It writes it as an `EV_RESPONSE` text event (`remoteTelemetryEvResponse(buf, len)`, `OTGW-Core.ino:6659`), then
  prints it as a debug line (`Debugln(buf)`, `:6665`). The recorder takes both; the shared scrub runs on the text
  (`docs/telemetry/field-list.md:30`).
- The answer is not tied to the command that caused it. `checkCommandResponse()` (`OTGW-Core.ino:4304`) matches an
  answer against the command queue, but a bridge command does not go through that queue: its bytes go to the PIC
  through `enqueuePICTx()` (`OTGW-Core.ino` bridge path in `handlePICSerial()`, `:6873`), and a bridge command removes
  conflicting queue entries. So the queue match is no test of origin.
- The mute is a per-task flag, not a counter: two slots, one for the loop task and one for any other task
  (`RemoteTelemetryDevice.h:302-305`). The bridge reader (`handlePICSerial()`, loop-side per its comment at
  `:6876-6880`) and the answer handler (`drainOTFrameQueue()`, called from the loop, `OTGW-firmware.ino:1290`) run on
  the same loop task. The answer arrives some loop passes after the command, and `checkCommandResponse()` sets and
  clears the mute for every answer it logs (`OTGW-Core.ino:4317`, `:4325`). A mute opened at the bridge command would
  therefore be closed by the first answer of any source, and while open it would also hide the lines of every other
  command in that window.

Line numbers: TASK-3210 and ADR-312 cite `EV_RESPONSE` at `:6633` and `Debugln(buf)` at `:6639` (source of
2026-12-02). On `origin/dev` 01e20675f they are at `:6659` and `:6665`; `:4317`, `:4325` and
`RemoteTelemetryDevice.h:302-305` are unchanged.

## Decision

**Decision maker:** Robert van den Breemen (maintainer). The coordinator asked by DM 1578643849155448973
(2026-12-05T05:27:03Z, 06:27 local) about TASK-3210 point 3, with A "Accepteren als benoemd restrisico tot de
whitelist; ADR-302 besluit 8 aanpassen via adr-kit" and B "Herkomst bijhouden (mute-diepte + herkomst per commando),
eigen plan en test op de echte code", advice A. Robert answered verbatim "a" (lowercase) in DM 1578644143171833867
(2026-12-05T05:28:13Z, 06:28 local). The coordinator reports that BlueFlame read the Discord reply reference of that
message and that it answers DM 1578643849155448973; otgw-architect read both messages back through the Discord API on
2026-12-05, a read that does not show the reply reference. The "a" chose the option; this text still needs his
acceptance.

The answer to a port 25238 bridge command stays in the remote telemetry recording, on both boards, as a named
residual, until the whitelist for the debug text stream (ADR-312 condition 3) is in place:

1. No origin tracking is built for answers. The `EV_RESPONSE` event and the `Debugln(buf)` line stay as they are
   (`OTGW-Core.ino:6659`, `:6665`), scrubbed like any text.
2. This amends ADR-302 decision 8 ("in either direction") for the answer direction only. Bridge command text stays out
   of the recording as ADR-302 and ADR-312 say; the OT-Direct echo line and ring-full line remain TASK-3210 points 1
   and 2 under ADR-312.
3. This amends ADR-312 in two places: its second residual, point 5, is no longer "accepted for the beta releases" but
   accepted until the whitelist; and its follow-up item "decide the response direction" is decided here (option A).
4. The residual ends when the whitelist ships, under the condition of Open Question 2.

## Decision Contract

### Must

- Keep the consent text true: it says the data includes "commands sent to the boiler (also those typed into the
  gateway's network serial port)" (`dlg_sent`, `src/OTGW-firmware/data/v2.js:202`). The answers to those commands are
  gateway events of the same kind. No text change is needed while that sentence stays.
- Keep the mutes that ADR-302 decision 8 and ADR-312 rely on for the command direction (`OTGW-Core.ino:6959`, `:6988`,
  `:7000`; OT-Direct per ADR-312 points 1 and 2).
- State the residual in `docs/telemetry/field-list.md`: the `EV_BRIDGE_IN` row (`:53`) says "out of the first beta in
  both directions", which overstates for the answer direction; line 101 already names it as ADR-312's residual.

### Must Not

- Mute the answer path with a wider scope around a bridge command (the reason is in Context).
- Present the answer direction as closed in a release note, the field list or a support answer.

### Exceptions

- None.

### Verification

- No new gate: the decision keeps code as it is. The command-direction mutes stay pinned by
  `tests/test_bridge_debug_not_recorded_3135.py`, `tests/test_otd_ring_bridge_flag_3135.py` and
  `tests/test_bridge_line_never_queued_3194.py` (named by ADR-312 and the field list). *measured* 2026-12-05 by otgw-architect on 01e20675f: 10, 3 and 6 tests OK.
- TASK-3210 AC4 (bench decode, one OT-Direct and one Classic unit) shows the answer line present and the command
  text absent; it is outside this ADR and not run yet.

## Alternatives Considered

- **B. Origin tracking (a mute depth counter plus the origin per command).** Not chosen by Robert. It would take the
  answer out of the recording, but it touches the command and answer chain of the PIC and OT-Direct paths (a critical
  path, *read*), needs its own plan, a test on the real code and a bench run, for a small rest.
- **Leave ADR-312 as it is.** Its point 5 would end at the first stable while no design closes the answer path, and
  its follow-up would keep "decide the response direction" open after Robert decided it.
- **Drop answers from the recording altogether.** Not offered to Robert: answers to REST, MQTT and SAT commands are
  the evidence of what the gateway did, and the unit cannot keep those while dropping only bridge answers.

## Consequences

**Positive:**

- No code change (0 firmware lines) and no new risk on the unit; the open decision of TASK-3210 point 3 is closed.
  The command-direction mutes stay pinned: 19 tests in the three bridge test files, all OK on 01e20675f (18.7 s run time).
- Answers stay visible for diagnosis, from every source.

**Negative:**

- A bridge command whose answer carries a value the user set (for example a self-chosen label) puts that value in the
  recording, scrubbed by a blacklist (ADR-312). *estimate* by otgw-poc-dev, not measured. Answers carry values such
  as setpoints, ids and hex (ADR-312 point 5, read for the command table, not proven for every body).
- No whitelist follow-up task was found on `origin/dev` (search of `backlog/tasks` and `backlog/completed` for
  "whitelist", "allowlist" and "known format strings", 2026-12-05). ADR-312's Must says to create one; until it
  exists, "until the whitelist" has no task id.

## Open Questions

- [x] 1. Robert: acceptance of this text. His "a" chose option A; the text adds two things the DM did not spell out:
  it also amends ADR-312 (point 5 and its follow-up item), and it says what ends the residual (question 2).
  Options: (A) accept as written; (B) amend only ADR-302 decision 8 and leave ADR-312 unchanged; (C) do not accept.
  Recommendation: A, because ADR-312 already amends ADR-302 decision 8 for this case, and a second amendment that
  ignored it would leave two records that disagree on the end date.
  — **Answered 2026-12-05 by User: Robert van den Breemen (DM 1578648391938871357):** A: accept as written, amending ADR-302 decision 8 and ADR-312. Robert van den Breemen, verbatim 'A', DM 1578648391938871357 (2026-12-05T05:45:06Z, 06:45 local), a Discord reply to the coordinator's question DM 1578647078811205784 (A accept as written: amends ADR-302 decision 8 and ADR-312, the whitelist covers the debug text and EV_RESPONSE / B ADR-302 decision 8 only / C reject); reply reference read by BlueFlame via REST, message read back by otgw-architect
- [x] 2. Robert: what ends the residual. ADR-312 condition 3 scopes the whitelist to "the debug text stream". That
  covers the `Debugln(buf)` line, but `EV_RESPONSE` is a separate text event, not a debug line. Options: (A) the
  whitelist also covers the `EV_RESPONSE` text, so the residual ends with it; (B) the residual ends with the whitelist
  for the debug line only, and `EV_RESPONSE` stays a recorded answer (values, scrubbed) with no end date; (C) set the
  end at the first stable 2.x, as ADR-312 had it. Recommendation: A, so that one follow-up closes both channels and
  "until the whitelist" means the same for both; it widens the whitelist task.
  — **Answered 2026-12-05 by User: Robert van den Breemen (DM 1578648391938871357):** A: the whitelist also covers the EV_RESPONSE text, so the residual ends with it. Robert van den Breemen, verbatim 'A', DM 1578648391938871357 (2026-12-05T05:45:06Z, 06:45 local), a Discord reply to the coordinator's question DM 1578647078811205784 (A accept as written: amends ADR-302 decision 8 and ADR-312, the whitelist covers the debug text and EV_RESPONSE / B ADR-302 decision 8 only / C reject); reply reference read by BlueFlame via REST, message read back by otgw-architect

## Related Decisions

- **ADR-302 (remote telemetry in the normal build):** decision 8 amended for the answer direction.
- **ADR-312 (blacklist-scrub residual for the beta):** second residual point 5 and its follow-up item amended; its
  condition 3 (the whitelist) becomes the end of this residual.
- **ADR-217 (port 25238 bridge filter with SAT on):** unchanged; the bridge stays byte-transparent with SAT off.

## References

- TASK-3210 (point 3, AC3); ADR-312 second residual, points 1 to 5.
- DM 1578643849155448973 (question) and DM 1578644143171833867 (answer "a").
- Source on `origin/dev` 01e20675f: `src/OTGW-firmware/OTGW-Core.ino:4304-4325`, `:6487`, `:6659`, `:6665`,
  `:6873-6880`, `:6959`, `:6988`, `:7000`; `src/OTGW-firmware/RemoteTelemetryDevice.h:302-309`;
  `src/OTGW-firmware/OTGW-firmware.ino:1290`; `src/OTGW-firmware/data/v2.js:202`.
- `docs/telemetry/field-list.md:30`, `:53`, `:101`.
- OpenTherm Gateway command reference (the PR= commands typed into the bridge): https://otgw.tclcode.com/firmware.html
