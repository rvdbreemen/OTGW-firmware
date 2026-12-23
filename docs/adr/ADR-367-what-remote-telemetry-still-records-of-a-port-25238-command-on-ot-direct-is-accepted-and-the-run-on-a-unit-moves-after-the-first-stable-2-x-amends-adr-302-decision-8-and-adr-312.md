---
id: "ADR-367"
title: "What remote telemetry still records of a port 25238 command on OT-Direct is accepted, and the run on a unit moves after the first stable 2.x (amends ADR-302 decision 8 and ADR-312)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-302"
  - "ADR-312"
  - "ADR-326"
  - "ADR-385"
topics:
  - "remote telemetry"
  - "privacy"
  - "port 25238 bridge"
  - "residual risk"
aliases:
  - "TASK-3210"
  - "ADR-312 second residual"
  - "bridge bench decode"
components:
  - "OT-Direct bridge command echo in the recording"
  - "OT-Direct ring-full line in the recording"
  - "OT-Direct command result lines in the recording"
symbols:
  - "otDirectBridgeEvent"
  - "otdBridgeLine"
  - "remoteTelemetryMute"
  - "enqueueWriteCommand"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-367 What remote telemetry still records of a port 25238 command on OT-Direct is accepted, and the run on a unit moves after the first stable 2.x (amends ADR-302 decision 8 and ADR-312)

## Status

Accepted, 2026-12-23.

Guideline-level per ADR-080: it changes no code; it names what is still recorded and moves one proof on a unit. How far the
host tests cover the code it relies on stands per line under Verification.

## Status History

```yaml
status_history:
  - date: 2026-12-22
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3210 AC5, on the coordinator's order of 2026-12-22"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 19:29 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms: OTGW (OpenTherm Gateway); OT-Direct (the gateway talks OpenTherm itself, without a PIC); PIC (programmable interface controller, the microcontroller
of the Classic gateway); SAT (Smart Autotune Thermostat, the heating control in the firmware); MQTT (Message Queuing
Telemetry Transport); RAM (random access memory); OTD (OT-Direct, in log lines and file names); DEBUG (the prefix of the
macros that print a debug line); PSRAM (the extra memory of some ESP32-S3 modules, needed for the recorder); the bridge (TCP port
25238, on which a user or a program types gateway commands); mute (the firmware shows a debug line on telnet and keeps it
out of the recording).

ADR-302 decision 8 says that bridge traffic is not recorded by remote telemetry. ADR-312, "Second accepted residual",
listed on 2026-12-02 what was still open. It accepted those gaps for the beta releases only, and it says that the
follow-up task TASK-3210 (mute the echo, decide the response direction, decode a bridge command on one OT-Direct and one
Classic unit) must be Done before the first stable 2.x release.

### What is muted now

Read on origin/dev 9ff40aad4 on 2026-12-22. TASK-3210 numbers the echo and the ring-full line as points 1 and 2; ADR-312,
and this ADR, number them 3 and 4.

| ADR-312 point | State | Evidence |
|---|---|---|
| 1. OT-Direct, "Sending" and "OTD: cmd" lines | muted, not run on a unit | `OTDirect.ino:1535-1539`, `:4500-4504` |
| 2. Classic bridge command | not recorded, run on a unit | TASK-3210 note of 2026-12-07: a typed `GW=1` occurs 0 times in 189 events and 439 debug lines, its answer 2 times (relayed decode, not opened for this ADR) |
| 3. OT-Direct echo line | muted, not run on a unit | `OTDirect.ino:1443-1447`, commit 98d53bea0, public since v2.0.0-beta.574 |
| 4. OT-Direct ring-full line | muted for a bridge line, not run on a unit | `OTGW-Core.ino:4640-4645`, same commit |
| 5. The answer to a bridge command | recorded, accepted until the whitelist | ADR-326 |

No bridge event is written either: `EV_OTD_CMD` is skipped for a bridge line (`OTDirect.ino:4491`), a line that waits in
the ring keeps its bridge flag (`:4349`, `:4375-4378`), and `remoteTelemetryEvBridge()` does nothing
(`RemoteTelemetryDevice.h:846`).

### What is still recorded on OT-Direct

`handleOTDirectCommand()` ends its mute at `OTDirect.ino:4504`. The lines that it and its helpers print after that are
recorded for a bridge command too. ADR-312 and ADR-326 do not name them. The table holds what stays recorded on purpose.
Two places that print typed text are not in it: they are bugs, see "Two bugs that are repaired first".

| Line in `OTDirect.ino` | What it shows | Does the recorded answer (ADR-326) show the same? |
|---|---|---|
| `:3526` "OTD: CS -> MsgID 1 frame ..." | command letters and value, for CS, C2, CC, CL, SW, SH, MM, OT, VS, and in master mode BS, TT, TC | yes: the answer holds letters and value. One exception: `TT=0` in master mode writes back an earlier room value (`:3796`), a number that the answer does not show |
| `:3958-4005` "OTD: mode -> ...", `:5051`, `:5066` "full gateway reset" | the result of an accepted `GW=` | yes: the answer is `GW: ` and the typed character |
| `:871` "queue coalesced MsgID ..." | the frame, so the value, of a command that replaces a waiting one | yes: the answer holds letters and value |
| `:3750`, `:3757`, `:3807` "OVR-set / OVR-flags / OVR-clear ... dropped" | fixed text: a TT or TC in master mode met a full queue; no value | partly: the answer holds letters and value, not the drop |
| `:3518` "... command dropped (queue full)" | command letters, no value | in master mode BS, TT and TC still get their answer; the others get no answer from the handler |
| `:5005`, `:5311`, `:5507`, `:3595` "queue full, dropped frame ..." | the frame of a dropped RR, PM, RS, MH, MW or M2, with its number | no: a dropped command gets no answer from the handler |
| `:3609`, `:5576` the same text | the frame of a dropped hot-water push (`HW=P`) or TP | yes: both still get their answer |
| `:5216` "OTD: PR=Z unknown register" | the full command, one letter after `PR=` | no: the answer is `PR: BV`, without the letter |
| `:5036`, `:5042` "OTD: GW=P rejected", "not supported" | the full command | no: the answer is `GW: NG`, without the P |
| `:5629` "OTD: unknown cmd XY= (rejected)" | the first two characters, nothing after them | yes: the answer is `XY: NG` |

So what is recorded beyond the answers is small: commands that were refused or dropped, as letters and numbers. A longer
free text is not printed by these lines.

One line comes from another file: an accepted `GW=` saves the mode, and a changed mode is recorded as a setting change
(`OTDirect.ino:4022`, `settingStuff.ino:1706`). It shows a number, and the answer shows the same command. All other
commands of the handler save without such an event (`:4412`). Not searched further: other lines that other files print as a consequence of a command.

### Two bugs that are repaired first

Both are on OT-Direct and break ADR-302 decision 8. This ADR does not accept them. The repair is on dev
(8cc730915 in beta.728 and ca669f1eb in beta.729, both of 2026-12-22, contained in every tag from v2.0.0-beta.732 on). It is
proven on the host only; no run on an OT-Direct unit with a recorder.

1. The refusal line of SAT. While SAT is on, a refused heating command goes to `satNoteExternalRefused()`
   (`OTDirect.ino:4522`), after the mute has ended, and up to 12 typed characters were recorded. After 8cc730915 the call
   is muted for a bridge line, as on the Classic. A command from REST or MQTT stays recorded.
2. Three answers repeated the typed value unchanged: RM= (`:5445`), RS= (`:5508`) and DP= (`:5625`), at most 43
   characters (`:3537`). An answer is recorded as `EV_RESPONSE` (`OTGW-Core.ino:6828`) and as a debug line (`:6834`), and
   with MQTT on also as the MQTT message `event_report`. The recorder is in public betas since v2.0.0-beta.522.
   After ca669f1eb DP= takes 2 or 3 hex digits and answers 3; RS= takes only the 8 counter codes; RM= takes only 1 to 3
   decimal digits, a colon and 1 to 4 hex digits. DP= and RS= follow the PIC (`other-projects/otgw-6.8/gateway.asm:4311`,
   `:4984`); the PIC has no RM=. A valid RM= still repeats its argument: digits and a colon only.

### Two sentences in the record that were wrong

- ADR-312, second residual, point 5: "The answers carry values (setpoints, ids, hex), not typed text". It added "not proven
  for every body". For RM=, RS= and DP= on OT-Direct it was wrong.
- The question behind ADR-326 (DM 1578643849155448973, 2026-12-05) gave as reason for option A: "het antwoord is
  device-output, geen invoer van een gebruiker". Robert answered "a" on that basis. For the same three commands that reason
  was wrong. The question did name the risk of a command that returns a sensitive value.

The whitelist of TASK-3280 will not remove these lines. Its design (TASK-3280.2, W-A) replaces a text argument from RAM;
it keeps the fixed text, a label from flash, and numbers. These lines consist of exactly those parts.

The user is told: the consent text says that the data includes "commands sent to the boiler (also those typed into the
gateway's network serial port)" (`dlg_sent`, quoted in ADR-326).

### What Robert decided so far

- 2026-12-05, "A" (DM 1578639713001148497, relayed by the coordinator, in the TASK-3210 notes): the host test replaces the
  bench decode for the echo line and the ring-full line only.
- 2026-12-10, "Waiver, Known issue" (interactive 23:06, relayed by the coordinator, in the same notes): AC4 of TASK-3210,
  the bench decode. The notes name as the risk that the OT-Direct half is not proven on hardware at the 2.0.0 stable.
  They also say that the change of ADR-312 (AC5) is not covered.

So the run was waived for the task, but the term in ADR-312 still stands and needs its own yes. No OT-Direct unit on the
bench has PSRAM, so the run cannot be done there. The lines in the second table had not been put to Robert before 2026-12-23.

## Decision

What remote telemetry still records of a bridge command on OT-Direct is accepted as a named residual, and the decode on an
OT-Direct unit is no longer a condition for the first stable 2.x release.

1. The lines in the second table stay recorded, scrubbed like any debug text. This amends ADR-302 decision 8. The residual
   has no end date, because the whitelist does not remove these lines.
2. Points 1, 3 and 4 of ADR-312's second residual are muted in code and not run on a unit on OT-Direct. The first stable
   2.x release may ship in that state, with one line in its known issues. The run moves to TASK-3393 (milestone 2.1.0).
3. Point 2 (Classic) is closed by a run on a unit. Point 5 stays as ADR-326 says, with one correction: an answer carries
   the command letters and the checked value. The sentence "not typed text" of ADR-312 point 5 holds only from the build
   with the TASK-3210 repair of RM=, RS= and DP=.
4. ADR-312 condition 3, the whitelist for the debug text before the first stable 2.x release, does not change. TASK-3280
   is To Do on 2026-12-22.

## Decision Contract

### Must

- Name the OT-Direct state in the known issues of the first stable 2.x release: tested on the computer, not on a unit.
- Keep the mutes at `OTDirect.ino:1443`, `:1535`, `:4500` and `OTGW-Core.ino:4640`, the skipped event at
  `OTDirect.ino:4491`, the bridge flag in the ring (`:4349`, `:4375`), and `remoteTelemetryEvBridge()` without a write.
- Name the second table in `docs/telemetry/field-list.md` in the commit that records the acceptance.
- Keep the consent sentence about commands typed into the network serial port while these lines are recorded.

### Must Not

- Say in a release note, the field list or a support answer that nothing of a bridge command is recorded on OT-Direct, or
  that the OT-Direct part was proven on a unit before the run of TASK-3393.
- Print the text of a bridge command in a new line that is not muted.
- Answer a command with typed text that was not checked as a whole. One character is allowed.
- Read this ADR as a waiver of the whitelist (ADR-312 condition 3).

### Exceptions

- None.

### Verification

What the host tests cover. They were read for this ADR, not re-run.

| Line | Test | Limit |
|---|---|---|
| echo, ring-full | `tests/test_remote_telemetry_bridge_mute_real.py` compiles the real code of both, with mutants | does not run the DEBUG macros and `remoteTelemetryPrintf()`, which the ring-full line uses, nor real task switching |
| "Sending", "OTD: cmd", echo | `tests/test_remote_telemetry_bridge_text_not_recorded.py` | a check of the source text, it runs no firmware code |
| bridge flag in the ring | `tests/test_otd_ring_bridge_flag_3135.py` compiles the real ring | the command handler is a stand-in |
| Classic | `tests/test_bridge_line_never_queued_3194.py` | the Classic half only, a check of the source text |
| the lines in the second table | none | they are recorded on purpose under this ADR |
| the SAT refusal | `tests/test_remote_telemetry_bridge_mute_real.py` as extended in 8cc730915, with mutants | as the first row |
| RM=, RS=, DP= | `tests/test_otd_answer_no_typed_text.py` (ca669f1eb) compiles the real branches | compiled for the computer, with its `isdigit`, `isxdigit` and `strtoul` |

The first test was red on the code before the fix, per the TASK-3210 note of 2026-12-05. That note names the commit
5b58c9db8; the same change is on dev as 98d53bea0.

## Alternatives Considered

### Alternative A: mute the lines of the second table as well, before the first stable 2.x

A small change that keeps the promise of ADR-302 decision 8 more closely. Estimate (otgw-architect, not tried): 12 print
sites in `OTDirect.ino`, one helper that mutes when `otdBridgeLine` is set, about 30 lines, plus a source test with
mutants, a build and a bench regression run. The lines "mode -> ..." would stay, because they report a state. Not chosen as
the proposal: it hides letters and numbers that the recorded answer mostly shows anyway, and the bench still cannot show
the result on OT-Direct. A mute around the whole handler is no option: it is one slot per task, and
`checkCommandResponse()` clears it (ADR-326).

### Alternative B: keep ADR-312 as it is

The first stable 2.x release waits for a run on an OT-Direct unit with PSRAM. Not chosen: no such unit is on the bench, so
the release waits for hardware. The run would also find the lines of the second table, which then still need a decision.

### Alternative C: switch remote telemetry off on OT-Direct in the first stable release

Rejected: it removes field data from this board for a small residual that the consent text names.

## Consequences

**Positive:**

- The record says what is really stored, so a release note and the field list can be right.
- The first stable 2.x release does not wait for hardware that is not there.

**Negative:**

- Letters and numbers of a typed gateway command stay in the recording on OT-Direct, without an end date.
- The release can ship while nobody has seen an OT-Direct recording. If a mute fails on a real unit, the text of a typed
  command (for example `PR=A`) reaches the recording, scrubbed like any text.

**Risks and mitigations:**

- A task switch between mute and print could behave differently on a unit than in the host test. Mitigation: the mute is
  kept per task (`RemoteTelemetryDevice.h:303-309`), and TASK-3393 shows it on a unit. Remote telemetry is off by default
  and a recording is deleted after 30 days (ADR-299, ADR-302).

## Open Questions

- [x] 1. Robert: (A) accept this text; (B) mute the lines of the second table before the first stable 2.x, and move only
  the run; (C) keep ADR-312 as it is, so the release waits for the run. Recommendation: A, because the lines hold letters
  and numbers of gateway commands, the recorded answer shows most of them already, and the consent text names them.
  - **Answered 2026-12-23 by User: Robert van den Breemen:** A, by Robert, interactive 19:29 on 2026-12-23 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named the letters and numbers of commands, the consent text, and that the test on a unit comes after the stable.

- [x] 2. otgw-architect: replace the two lane commits by the commits on dev once the repair has landed. Acceptance waits for
  that.
  - **Answered 2026-12-23 by Agent: Claude (otgw-architect):** Done on 2026-12-23: 8cc730915 and ca669f1eb on dev. Apart from the version lines their source changes are the same as those of the two lane commits.

## Related Decisions

- **ADR-302** (remote telemetry in the normal build): this ADR amends decision 8 for the lines of the second table.
- **ADR-312** (blacklist-scrub residual): this ADR amends its second residual, points 1 to 4 and one sentence of point 5,
  and the term of its follow-up task. Condition 3 (the whitelist) is unchanged.
- **ADR-326** (the answer to a bridge command): its decision is unchanged and covers point 5; the reason given for it is
  corrected here for three commands.

## References

- TASK-3210 (the waivers, AC4 and AC5), TASK-3393 and TASK-3279 (two tasks for the run on an OT-Direct unit), TASK-3280 and
  TASK-3280.2 (the whitelist and its design).
- `docs/telemetry/field-list.md:103`: its sentence on what the answers show is corrected with this revision; its last
  sentence still calls the two OT-Direct lines a residual.
- Second reader of the first draft: the heap session, 2026-12-22. It found most lines of the second table.
