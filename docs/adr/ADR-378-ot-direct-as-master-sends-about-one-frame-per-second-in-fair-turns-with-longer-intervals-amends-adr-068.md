---
id: "ADR-378"
title: "OT-Direct as master sends about one frame per second, in fair turns with longer intervals (amends ADR-068)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-068"
  - "ADR-224"
  - "ADR-241"
  - "ADR-333"
  - "ADR-354"
  - "ADR-410"
  - "ADR-440"
topics:
  - "ot-direct"
  - "scheduler"
  - "message-interval"
aliases:
  - "MI= default"
  - "slow sending"
components:
  - "OTDirect"
symbols:
  - "scheduleMasterRequest"
  - "otMinIntervalMs"
  - "OT_STATUS_INTERVAL_MS"
  - "otdAltScheduleIndex"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-378 OT-Direct as master sends about one frame per second, in fair turns with longer intervals (amends ADR-068)

## Status

Accepted, 2026-12-23.

Amended by ADR-440 (Accepted 2027-01-02): the rows of MsgID 3, 127, 93, 94 and 95 leave the poll table; intervals, queue and the order of turns do not change.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's public decision of 2026-12-23 to slow down the sending"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 19:10 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "First Must changed, status unchanged: no wait for Sergeant D. Robert, typed in the otgw-dev-2 session at 02:20 (2026-12-24T01:20:08Z and 01:20:42Z): 'Ik heb dat rustiger zenden goedgekeurd, Sergeant D gaat niet over de techniek, maar over SAT.' and 'Dus ik kies ervoor om Sergeant D niet te vragen, implementeer het. En meld het bij hem, en als hij dan nog opmerkingen heeft, dan kunnen we dat alsnog verwerken.'"
    changed_via: "edit by otgw-architect"
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Point 1 gets a deadline for MsgID 0, status unchanged. Robert, interactive 00:54 on 2026-12-25 (2026-12-24T23:54:46Z), on the question whether the boiler status on the OTGW32 may go first once it is 3 s old: 'A: voorrang na 3 seconden (Recommended)'"
    changed_via: "edit by otgw-architect"
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "The known exception of a command queue that is never empty is accepted, status unchanged. Robert, interactive in the coordinator session, 2026-12-25 07:38 (2026-12-25T06:38:43Z): 'Accepteren (Recommended)'"
    changed_via: "edit by otgw-architect"
```

## Context

OT-Direct is the ESP32-S3 OpenTherm (OT) interface that talks to the boiler itself, without the PIC (the programmable interface controller of the classic gateway). When it is the master, so in master mode or in gateway mode without a thermostat, `scheduleMasterRequest()` (`OTDirect.ino:2801`) sends its own frames.

It sends about as fast as the protocol allows. The default minimum gap (MI=) is 100 ms, and a calculation gives about 2.1 frames per second on average and up to 4.4. A field tester asked in #core-otgw-talk whether that is needed, because it "generates harder to follow, bigger logs". Robert answered (message 1585345408840761396, 2026-12-23T17:16:39Z): "No it's not needed. So let's slow down the sending."

What the sources say:

- **Specification v4.2.** The master communicates at least every 1 s, +15 % (1.15 s), and waits 100 ms after a conversation (`:1099-1101`, `:1116`). That limit is for any frame. No separate limit for MsgID 0 (status) was found, there or in v2.2. A master should not repeat the same message for more than one minute (`:978`).
- **PIC.** Without a thermostat it sends one message per second, in 16 fixed turns, with MsgID 0 in two of them and in unused user turns (`gateway.asm` 6.6 `:1549-1564`, `:1820-1838`).
- **ADR-068.** It sets 800 ms for MsgID 0, with two reasons. "MsgID 0 at least every 1000 ms" and "offline after 1100 ms" are not in the specification. The other reason is a margin for jitter of the cooperative loop, and that one still holds.

Only raising the gap does not work. MsgID 0 goes first whenever its 800 ms have passed (`:2842-2848`). From a gap of 800 ms it is due in every turn, and nothing else in the table is sent. A host run of the real scheduler by otgw-dev-2 shows it: 0 reads of the flow temperature (MsgID 25) in 600 s at 800, 1000 and 1275 ms, against 60 at 100 ms. The Smart Autotune Thermostat (SAT) then hands the boiler back after 60 s (ADR-333). A user can set such a gap today.

## Decision

When OT-Direct is the master it sends one frame of its own per default gap of 1000 ms, and the schedule entries share those turns by how overdue they are, with longer intervals.

1. **Precondition: fair turns.** Of the entries that are due, the one with the largest age divided by its interval goes first, MsgID 0 included. **One exception:** when MsgID 0 was sent 3 s ago or longer, it takes the next turn of the schedule. That is a deadline, not a standing first place: this way it gets at most one in three of all turns, and one in two of the schedule turns while commands keep waiting (point 5). `otdAltScheduleIndex()` (`:2949`) already does this in gateway mode. This repairs the defect above (TASK-3773) and lands first, or in the same build. It is a bug fix, not a part of this decision.
2. **Default gap: 1000 ms, was 100 ms.** Counted from the start of one frame to the start of the next, as today (`:2553`, `:2814`). Robert, 2026-12-23, interactive, 18:56: "Ja, je moet default naar 1000."; 19:02: "We gaan niet meten, we gaan gelijk van 100ms, naar 1000ms." There is no measurement beforehand. A frame may start at most 150 ms late before the time between two frames passes 1.15 s; today that is 350 ms in the worst case (status alone, 800 ms). The bench comparison after the build reports how often that happens.
3. **Never silent.** If no entry is due when the gap has passed, MsgID 0 is sent.
4. **Status changes do not wait their turn.** When a bit of the master status changes (heating, hot water, cooling), MsgID 0 is due at once and goes in the next free turn.
5. **Commands and schedule alternate** when both have work. Today the command queue always goes first; at one frame per second SAT's start-up flood would then take every turn.
6. **Start-up flood of SAT.** The gap is 500 ms while it runs (register entries 45, 141 and 142 ask for that speed on the PIC).
7. **Intervals.**

   | Entry | Today | New |
   | --- | --- | --- |
   | MsgID 0, status | 0.8 s | 2 s; 3 s until the unknown IDs are gone |
   | MsgID 25, flow temperature | 10 s | 10 s |
   | MsgID 28 and 17, return temperature and modulation | 10 s | 15 s |
   | WRITE of MsgID 1, control setpoint | 15 s | 15 s |
   | MsgID 18 (pressure) and the other writes | 10 s, 15 s | 30 s |
   | Other entries of the 10 s group | 10 s | 60 s |
   | Slow group | 60 s | 600 s |

8. **First round after a boot.** An entry that was never asked counts as due. After that round an ID that answered Unknown-DataID is asked again sooner, but never before a known value that is due. The rule of three answers (ADR-068) stays.
9. **MI=.** It keeps its meaning and its range of 100 to 1275 ms. A value above the default works as the default, because the specification allows no more than 1.15 s. PR=N reports the stored value.
10. **Existing units.** The update replaces a stored 100 with 1000, once. Every other stored value stays. A user who had chosen 100 sets it again, and that choice then stays. Robert, 18:56: "Een gebruiker die zelf MI=100 had gedaan, moet dat opnieuw instellen." It gets a line in the release notes and in `docs/BREAKING_CHANGES.md`.

## Decision Contract

### Must

- Tell Sergeant D about the slower status and the later flame status. Robert decided it on 2026-12-24, so dev does not wait for an answer; remarks can still be worked in.
- Land fair turns before the larger default gap, or in the same build.
- Keep the time between two frame starts within 1.15 s, apart from late starts by loop delay, which the bench comparison after the build reports.
- Reach every active entry at any accepted MI=.
- Send MsgID 25 often enough for SAT's limit of 60 s, also with a boiler that answers every ID and with one lost answer. The one exception is a command queue that is never empty, see the Consequences.
- Send a changed master status bit in the next free turn.
- Send MsgID 0 at most 3 turns apart, and at most 4 turns while commands wait: 3 s and 4 s at the default gap, plus late starts by loop delay.
- Keep the 100 ms wait after a conversation.

### Must Not

- Change the frames in gateway mode with a thermostat, except which value gets a free slot.
- Give one entry or the command queue fixed priority over all others. The 3 s deadline of MsgID 0 (point 1) is not such a priority.
- Change the three-answer rule, the table sizes, the queue size, the merging of queued commands or the peek before dequeue of ADR-068.

### Exceptions

- The boot handshake (`:1800-1875`) is not touched.

### Verification

Guideline-level (ADR-080): no CI gate of its own; host tests on the real scheduler and one bench run are the check. Apart from the probe in the Context nothing has run.

- Red today, green after the precondition: at MI=800, 1000 and 1275 MsgID 25 keeps coming.
- With a simulated clock: any two frame starts within 1150 ms; the longest time per entry as in the second table under Consequences, for both boilers, in the first 20 minutes and after them.
- A change of CH enable reaches the boiler in the next free turn, with a full command queue as well.
- `tests/test_otd_status_priority.py` now demands MsgID 0 within 1150 ms; it becomes "any frame within 1150 ms". `tests/test_otd_offline_retry.py` stays green.
- Settings: a stored 100 becomes 1000 once; 250 stays; 100 chosen after the update is still 100 after the next boot.
- Bench, after the build, at most 60 minutes on an OTGW32: the longest time between two frame starts and how often it passes 1150 ms, also during file system writes, web page loads and MQTT (Message Queuing Telemetry Transport) traffic; frames per second and the age per value, before and after.

## Alternatives Considered

- **A. Only raise MI=.** Rejected: only MsgID 0 would be sent.
- **B. Copy the 16 turns of the PIC.** Rejected: the table of OT-Direct has 105 entries and depends on what the boiler supports; fixed turns would need a second mechanism for the rest.
- **C. Keep the intervals and only make the turns fair at 1000 ms.** Rejected: there is more work than turns, so every interval would stretch, that of the flow temperature too.
- **D. Keep MsgID 0 at 800 ms.** Rejected: it would take nearly every turn.
- **E. MsgID 0 every 3 s all the time.** Rejected: SAT sees a flame or a hot water draw up to 4 s late instead of 3 s.
- **F. Move the engine to its own task first (ADR-354).** Not needed for this decision. It would remove the loop delay.
- **G. Measure first, and use 900 ms when frames start more than 150 ms late.** Rejected by Robert (19:02). 900 ms would allow 250 ms instead of 150 ms, at 4000 frames per hour instead of 3600.
- **H. Do nothing.** Rejected by Robert.

## Consequences

Average and longest time between two frames, in seconds. Calculated by otgw-dev-2 with a model (100 ms per conversation, a boiler with 22 known IDs, SAT on), not measured. The first three rows use the status interval of 2 s, the others 3 s.

| Value | Today | New |
| --- | --- | --- |
| MsgID 0 | 1 / 1 | 1.6 / 3 |
| MsgID 25 | 10 / 10 | 10 / 12 |
| MsgID 28 | 10 / 10 | 16 / 17 |
| MsgID 17 | 10 / 10 | 15 / 20 |
| MsgID 18 | 10 / 10 | 31 / 40 |
| WRITE of MsgID 1 | 15 / 15 | 15 / 20 |
| Slow group, longest | 61 | about 600 |

The table above was made before the deadline of point 1, for a normal boiler after the first round. Longest time between two frames with the deadline, in seconds:

| Value | First 20 min, normal boiler | First 20 min, boiler that knows every ID | After that, normal boiler | After that, boiler that knows every ID |
| --- | --- | --- | --- | --- |
| MsgID 0 | 3 | 3 | 3 | 3 |
| MsgID 25 | 15 | 21 | 12 | 17 |
| MsgID 28 | 22 | 29 | 17 | 24 |
| MsgID 17 | 23 | 29 | 17 | 24 |
| WRITE of MsgID 1 | 21 | 29 | 18 | 24 |
| MsgID 18 | 44 | 58 | 33 | 48 |
| 60 s group | 85 | 113 | 63 | 95 |
| Slow group | 604 | 851 | 605 | 860 |

Measured by otgw-dev-2 on 2026-12-25 with the real scheduler in a host test on a test clock (MI=1000, no delay in the loop), not on a gateway. "Normal" is a boiler with 18 entries in use; the other one answers all 105, and all 104 in the row of the slow group. Without the deadline MsgID 0 came up to 5 to 6 s apart in the first 20 minutes. With late starts (a loop pass of up to 140 ms) MsgID 0 stays at 3 turns, at most 3.31 s.

**The row of the slow group was measured again on 2026-12-26**, by otgw-dev-2 with the same host test. The gateway no longer reads MsgID 101 (solar storage status) by itself (TASK-3877), so the table of OT-Direct has 104 entries instead of 105. The turns then fall a little differently. The longest time in this row goes from 845 to 851 s, from 604 to 605 s and from 851 to 860 s. The pace is not lower: over 10 simulated hours the mean of the slow group goes from 636.0 to 633.0 s with a boiler that knows every ID, and stays 600.0 s with a normal boiler. The other rows are equal or a little lower with 104 entries, so they still show the numbers of 105.

One lost answer of MsgID 25 makes the time between two valid values 41 s at the longest, and 33 s after the first 20 minutes. SAT's limit is 60 s.

**Positive:**

- About half the frames, so shorter logs that are easier to follow, at the pace of the PIC.
- No accepted MI= can stop the flow temperature any more.
- With a large MI= the boiler gets varied messages again, not only MsgID 0 (specification v4.2 `:978`).

**Negative:**

- **Risk: a time above 1.15 s between two frames is not ruled out beforehand.** The margin for loop delay goes from 350 to 150 ms, and one earlier run showed a longest loop gap of 580 ms (ADR-354). What a boiler does then is not known; a short circuit counts only after 5 s without a valid frame (`:1015-1016`). If the bench comparison or a tester shows harm, a user can set a smaller MI= at once.
- SAT sees flame, hot water, fault, flow and return values later. A flame or a hot water draw shorter than about 3 s can be missed.
- **Known exception: a command queue that is never empty.** Accepted by Robert, interactive, 2026-12-25 07:38: "Accepteren (Recommended)". With a boiler that knows every ID, MsgID 0 then comes at most 4 s apart and MsgID 25 at most 44 s, against 34 s without the deadline. One lost answer of MsgID 25 makes that 88 s (66 s without the deadline), above SAT's limit of 60 s (ADR-333), so SAT then hands the boiler back. The main cost of that is that SAT's PID starts again; this was read in the code, not run with SAT. The slow group comes after up to 42 minutes instead of 10; every entry still gets its turn. With a normal boiler it is 20 s for MsgID 25, and 40 s with one lost answer. SAT itself does not send that much, from reading the code: it takes something outside that keeps sending different commands, more than one per 2 s. There is no field data on that.
- Values of the slow group on the web pages and in MQTT can be 10 minutes old.
- After a boot, every known value is read once in about 6 minutes, and the unknown IDs are gone after about 14 minutes instead of 3 (calculated with a status interval of 3 s).
- Twelve waiting commands take up to 24 s instead of about 3 s (estimate). The reasoning of ADR-068 on the queue size used about 800 ms per frame.
- The application specification v1.1f (2.1.1.2.4, 2.1.1.2.5) wants the control setpoint to follow the boiler temperature every 2 to 5 s during a burn when the boiler has no MsgID 14. The 10 s of MsgID 25 misses that today, and the longest time becomes 12 s.

## Open Questions

- [x] Robert: accept the whole text. The release is 2.0.0 (19:00: "taak 3774 gelijk in 2.0.0"). - **Answered 2026-12-23 by User: Robert van den Breemen:** Accepted by Robert, interactive 19:10 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named one message per second with fair turns, the later flame and fault status (1.6 s on average, 3 s at most, calculated) and the risk of more than 1.15 s between two frames.
- [x] Sergeant D, not asked yet: SAT would see the flame and the boiler status every 1.6 s on average and 3 s at the longest instead of every 0.8 s, the return temperature after 16 to 17 s instead of 10 s, and the flow temperature up to 12 s old instead of 10 s. Is that acceptable, or does the start-up or a flame change need a faster status? For comparison: in tester captures of five households with a thermostat the median time between two status reads was 3.0 to 6.9 s. That does not prove that it is good enough for a start-up. Advice: accept, with the 500 ms of point 6. - **Answered 2026-12-23 by User: Robert van den Breemen:** Explicitly deferred to the code by the option Robert chose at 19:10: 'De code kan gemaakt worden. Naar dev gaat ze pas na de vraag aan Sergeant D over de tragere vlamstatus, of na 24 uur zonder antwoord.' See the first Must. A different answer by Sergeant D leads to an amendment. **Replaced on 2026-12-24:** Robert dropped the wait, see the Status History.

## Related Decisions

- ADR-068: amended. Replaced: the 800 ms for MsgID 0 with its reason, and the fixed priority and drain time of the command queue. Everything else in it stays.
- ADR-354 (Proposed): its own task for the OT engine would remove the loop delay named under Consequences.
- ADR-333: followed; its limit of 60 s for the flow temperature sets the floor for MsgID 25.
- ADR-224: unchanged; its 30 s for the return temperature works in gateway mode with a thermostat.
- ADR-241: relayed frames for a thermostat in master mode outside this gap. ADR-376 (accepted, a future file on dev that lands before this one) removes that relay.

## References

- Plan and model: `plan-slow-sending_2026-12-23.md` by otgw-dev-2 (private field data folder), second read by otgw-architect on 2026-12-23.
- `src/OTGW-firmware/OTDirect.ino` and `settingStuff.ino` at origin/dev deb2301e3 for the line numbers above.
- `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`; `other-projects/OT-Spec/OT Application Functional Specification v1-1f.md:146-150`.
- PIC firmware 6.6: `other-projects/otgw-6.6/gateway.asm`; 6.8 has the same table and tick code.
- TASK-3774 (this decision), TASK-3773 (fair turns), both release 2.0.0.
- Robert: Discord message 1585345408840761396.
