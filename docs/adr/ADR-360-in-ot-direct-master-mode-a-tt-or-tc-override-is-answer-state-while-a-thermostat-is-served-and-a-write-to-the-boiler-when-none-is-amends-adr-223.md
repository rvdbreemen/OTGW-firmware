---
id: "ADR-360"
title: "In OT-Direct master mode a TT= or TC= override is answer state while a thermostat is served and a write to the boiler when none is (amends ADR-223)"
status: "Accepted"
date: "2026-12-19"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-066"
  - "ADR-223"
  - "ADR-241"
  - "ADR-243"
  - "ADR-294"
  - "ADR-376"
topics:
  - "ot-direct"
  - "master-mode"
  - "thermostat-override"
  - "sat-push"
aliases: []
components:
  - "OTDirect"
symbols:
  - "otdRemoteOverrideReply"
  - "setRemoteOverride"
  - "clearRemoteOverride"
  - "onThermostatMsgID16"
  - "handleMasterModeSlaveFrame"
  - "checkThermostatTimeout"
  - "bThermostatConnected"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-360 In OT-Direct master mode a TT= or TC= override is answer state while a thermostat is served and a write to the boiler when none is (amends ADR-223)

## Status

Accepted, 2026-12-19.

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-19
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 12:55 (AskUserQuestion via the coordinator): \"Accepteren (Aanbevolen)\"; second readers adr360-reviewer and adr360-reader2 (2026-12-18)"
    changed_via: adr-kit lifecycle
  - date: 2026-12-25
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Addition: a TT=0 or TC=0 command in master mode without a thermostat always clears the flags at the boiler. Status and the rest unchanged. Robert, interactive in the coordinator session, 2026-12-25 15:17 (2026-12-25T14:17:17Z), on the points of the review of TASK-3571, the write of MsgID 100 among them: 'Alles repareren' (repair everything)"
    changed_via: "edit by otgw-architect"
```

## Context

OT-Direct is the ESP32-S3 OpenTherm (OT) interface that talks to the boiler itself, without the PIC (the programmable interface controller of the classic gateway). It has two modes. In gateway mode a thermostat sits on the bus and the gateway sits between thermostat and boiler, like the PIC. In master mode the gateway is the only OT master; a thermostat can still be connected, and the gateway answers its frames as if it were the boiler (`handleMasterModeSlaveFrame`, `OTDirect.ino:3712`).

A TT= or TC= override (temporary or continuous room setpoint, the commands that the Smart Autotune Thermostat (SAT) uses for its Push setpoint) behaves differently in the two modes (origin/dev 34e65d987):

- Gateway mode: answer state only (ADR-223). The thermostat's read of MsgID 9 gets the override value and its read of MsgID 100 gets the flags, through `otdRemoteOverrideReply` (`OTDirect.ino:1964`, called from `replyToThermostat` at `:2005`), which also sets `bMsgId9Answered` (`:2016-2019`). Nothing is written to the boiler, the thermostat's own write of MsgID 16 passes, and the release rule `onThermostatMsgID16` (`:3434`, PIC `roomsetptdiff` parity) lets the thermostat cancel the override once that flag is set (`:3445`). That rule is called from the gateway path only (`:2996`).
- Master mode: `setRemoteOverride` writes MsgID 16 and 100 to the boiler (`:3354`, TASK-500) and tells the thermostat nothing. ADR-223 point 4 kept it that way because with no thermostat nobody reads MsgID 9. A thermostat read of any id, MsgID 9 and 100 included, is answered from the boiler cache (read branch from `:3723`), so the override never reaches it.

OT-Direct already keeps its own thermostat-presence state: `checkThermostatTimeout()` (`:3640`, run every second in every mode, `:3048-3051`) sets `state.otd.bThermostatConnected` false after about 3 s without a thermostat frame (`timeoutMs`, TASK-1802) and then forgets a TT=/TC= override, as the PIC does on a disconnect (`:3677`, TASK-1804 A3). The signal uses `millis()` and runs on the loop task, like every writer of the override state.

On 2026-12-18 Robert reversed an earlier decision that master mode may ignore the thermostat completely. Discord #beta-testing message 1583441988760633539: "I agree with this. Let's keep the follow option and push option. Follow his suggestion." Interactive in the coordinator CLI, 12:29: "2.0.0: opties werken in master". So in master mode Push setpoint must show the SAT setpoint on the thermostat and Follow thermostat setpoint must adopt the setpoint the user dials, while the gateway keeps control of the boiler.

By the code, a thermostat read of MsgID 9 gets the boiler's own answer, also when that is Unknown-DataID (`getUnknownCount` at `:3733`), and the boiler can see MsgID 16 alternate between the TC= write and the thermostat's own write. Both writers use the one write-cache slot of MsgID 16 (`updateWriteCache(16, ...)` at `:3765` for the thermostat, `enqueueWriteCommand` at `:3363` for TC=) and the schedule resends the slot (`:2442-2448`). What is not identified is what could put the TC= value back into the slot again and again: SAT's TC= is event-driven (`SATcontrol.ino:906-939`), so repeated sends need a reset such as `satResetCmdCache` (`:662`). The code reading and that open source are not verified on hardware.

Follow needs no firmware change: the master handler logs the thermostat frame as T (`bridgeFrameToParser('T', frame)`), and `OTGW-Core.ino` feeds `satOnThermostatSetpoint` as on the PIC.

## Decision

In OT-Direct master mode a TT= or TC= override is answer state while a thermostat is served, and keeps today's write of MsgID 16 and 100 to the boiler while none is.

"Served" is `state.otd.bThermostatConnected` (with `otThermostatSeen`, see below): a thermostat frame arrived within the last 3 s. It is the presence state OT-Direct already keeps, it is the one that already ends the override (A3), and it turns false in the same tick on the way down, so the override and the signal agree when a thermostat goes away. On its own the flag is not enough: `resetTransientState()` clears `otThermostatSeen` (`:3489`) but not `bThermostatConnected`, and `checkThermostatTimeout` returns early while `otThermostatSeen` is false (`:3663`). After a runtime switch into master mode with the thermostat interface off (`bEnableSlave=false`, no more frames) the flag could stay true until a reboot, and every TT=/TC= would then be treated as served and do nothing. So served is `bThermostatConnected` together with `otThermostatSeen`, the two flags that `checkThermostatTimeout` itself works with. The 30 s wall-clock flag `state.otBus.bThermostatState` is not used: it would keep saying "served" for up to 27 s after A3 has ended the override, it follows `time(nullptr)` (a clock jump after NTP (network time protocol) sync can flip it) and it does not update while flashing.

1. **Served.** The master read branch answers MsgID 9 and 100 through `otdRemoteOverrideReply` with the same state arguments as gateway mode, always and not only while an override is active (the function returns the boiler answer unchanged when it has nothing to say), and sets `bMsgId9Answered` as the gateway path does. `setRemoteOverride` writes nothing to the boiler. The master write-16 branch also calls `onThermostatMsgID16`, so the thermostat's own write releases or accepts the override by the PIC rule of ADR-223 (counting starts after an answered MsgID 9 read, tolerance 0.25 C, the 4th mismatch releases). The thermostat's own write of MsgID 16 still goes to the boiler through the write cache, as today.
2. **Not served.** Unchanged: `setRemoteOverride` writes MsgID 16 and 100 to the boiler (ADR-223 point 4).
3. **A thermostat connects while an override is active** (an override set while none was served; `bThermostatConnected` turns true). It becomes answer state: the write overrides of MsgID 16 and 100 are dropped (`clearWriteOverride`, which also drops queued writes of those ids), the room value that a BS= or MQTT (Message Queuing Telemetry Transport) room_setpoint left is put back as the master branch of `clearRemoteOverride` does, one write of MsgID 100 = 0 is sent so the boiler keeps no stale flags, and the release-rule state restarts (`bMsgId9Answered`, `bAccepted`, `bHaveLastThermostat`, `mismatchCount`).
4. **The thermostat goes away while an override is active.** A3 already forgets the override at that moment (`:3677`); the master branch of `clearRemoteOverride` then runs only when the override had been written to the boiler (the flag `otRemoteOvrWritten`), so that the boiler writes and the room value are put back as today; an override that was only answer state leaves nothing on the boiler to undo. There is no step "write the override to the boiler" and the override is not kept.
5. **The master branch of `clearRemoteOverride`** (write of MsgID 100 = 0, room value back into the slot) runs only for an override that was written to the boiler (`otRemoteOvrWritten`). For an answer-state override, which is the case while a thermostat is served, TT=0 / TC=0, the release rule and a replacing TT=/TC= behave as in gateway mode: they only end the answer state (`otRemoteOverrideClearPending`, `:3398`).
6. **BS= and MQTT room_setpoint** (`:4224-4236`, `:2901-2905`) defer to a running override only while it holds the MsgID 16 slot, that is when it was written to the boiler (`otRemoteOvrWritten`). An answer-state override does not hold the slot, so they behave as with no override. They still share the slot with the thermostat's own write, as they do today without any override; this ADR does not change that.
7. **Reporting.** `otdRemoteOverrideListed()` now lists an override as the remote entry (REST overrides.remote and its count) while it is answer state, in master mode too, and not when it was written to the boiler, where the write slot shows it (test of TASK-3571).
8. **Unchanged:** gateway mode and the PIC; the control setpoint and central heating (CH) state that SAT sends to the boiler (the gateway keeps boiler control); the thermostat's MsgID 1 write that SAT owning the control setpoint already ignores (TASK-1150); the relay of thermostat writes (ADR-241 keeps MsgID 1, 16 and 24 on the local write-acknowledge and write-cache path).

**Addition of 2026-12-25 (TASK-3860): a TT=0 or TC=0 command can be repeated.** Point 5 sends the write of MsgID 100 = 0 only when the override is marked as written. When that one frame got lost, or the gateway restarted in between, the boiler kept the old flags and a second TT=0 did nothing. So a TT=0 or TC=0 command in master mode, while no thermostat is served, now always queues one write of MsgID 100 = 0. It does nothing more than that when no override is marked as written: the room value in the slot of MsgID 16 stays. The internal clears (a thermostat that goes away, the release rule) keep to point 5.

Two sentences above are older than the code. `resetTransientState()` no longer clears `otThermostatSeen` (TASK-1728). And the edge of point 3 hardly happens any more, because the first thermostat frame switches master mode to gateway mode (ADR-376).

SAT behaviour changes with this: Push (TC=) in master mode with a thermostat now follows the PIC rules that ADR-223 records for gateway mode, including that SAT does not re-push a refused setpoint (the register entries ADR-223 names, by number; Sergeant D decides SAT behaviour and is told).

## Decision Contract

### Must

- While a thermostat is served and an override is active, answer a master mode thermostat read of MsgID 9 and 100 through `otdRemoteOverrideReply` and set `bMsgId9Answered` there.
- Write no MsgID 16 or 100 for a TT= or TC= override while a thermostat is served.
- Call `onThermostatMsgID16` from the master write-16 branch.
- Derive "served" from `state.otd.bThermostatConnected` together with `otThermostatSeen` only; add no second presence signal.
- Keep the write of MsgID 16 and 100 for an override while no thermostat is served.
- Run the master branch of `clearRemoteOverride` and the "a running override keeps the slot" deferral of BS= and MQTT room_setpoint only for an override that was written to the boiler (`otRemoteOvrWritten`).
- Queue one write of MsgID 100 = 0 for every TT=0 or TC=0 command in master mode while no thermostat is served, also when no override is marked as written. Without such a mark, leave MsgID 16 alone.
- Handle the not-served to served edge of point 3 in one place, so the boiler does not keep both the write and the answer state for the same override. There is a window of up to 1 s: "served" turns true at the next one-second tick of `checkThermostatTimeout`, so a TT=/TC= set in that second is still written; the edge then drops that write and restarts the release-rule counters. In that second the thermostat already gets the override answer, because the master read branch answers MsgID 9 and 100 always (point 1). This is harmless and accepted.

### Must Not

- Change gateway mode, the PIC, or the control setpoint and CH state SAT sends to the boiler.
- Disable or hide Push setpoint or Follow thermostat setpoint in master mode (the grey-out of TASK-3567 is not shipped).
- Flush the whole command queue on a presence change (`otdFlushCmdQueue` stays for mode changes and GW=R, ADR-223); only the queued writes of MsgID 16 and 100 are dropped, by id, at the edge of point 3.
- Keep an override across a thermostat disconnect (A3 stays).

### Exceptions

- None.

### Verification

- Host tests of TASK-3571 AC1 to AC3, red on the current code and green on the fix, with gateway mode shown unchanged: master read of 9 and 100 answered from the override with `bMsgId9Answered` set; no write of 16 or 100 while served; the release rule from the master write-16 branch; the edge of point 3 including the restart of `bAccepted`; A3 on a thermostat loss in master mode; `clearRemoteOverride` and the BS= / MQTT room_setpoint gates while served and not served; the write kept while none is served. Test files in the TASK-3571 lane (uncommitted when this text was written): `tests/test_otd_master_override_3571.py` (a1 to a8 read answers, c1 and c2 the release-rule call) and `tests/test_otd_master_override_write_3571.py` (b1 to b12 write, edge, loss and gates). Not yet covered by a test: the stale-flag case above (a runtime switch into master with `bEnableSlave=false`), the window of up to 1 s, the reset of `bHaveLastThermostat`, and the A3 clear run through `checkThermostatTimeout` itself (b8 uses a plain clear).
- Source anchors at origin/dev 34e65d987: `OTDirect.ino:1964`, `:2005`, `:2016`, `:2996`, `:3354`, `:3434`, `:3640`, `:3677`, `:3712`, `:3765`.
- Bench by the bench-tester on an OT-Direct unit in master mode with a thermostat, at most 60 minutes: Push shows the SAT setpoint on the thermostat, Follow adopts a dialled setpoint, MsgID 16 on the boiler is the thermostat's own value. Not yet run.

## Alternatives Considered

- **A. Keep ignoring the thermostat in master mode** (the decision of 2026-12-18 10:13 and 11:22). Rejected: Robert reversed it (message 1583441988760633539 and 12:29).
- **B. Answer state always, also with no thermostat.** Rejected: nobody reads MsgID 9, so a TC= would do nothing and a master mode unit without a thermostat would lose its override (ADR-223 point 4, TASK-500). Answer state whenever `bEnableSlave` is on would break TT= on every master unit without a thermostat, since that setting defaults to true (ADR-243).
- **C. Use the 30 s flag `state.otBus.bThermostatState` as the served signal** (the frost-guard signal of ADR-294). Rejected: it disagrees with A3 by up to 27 s, it is wall-clock based and frozen while flashing, and an edge detector on it would be new state anyway. The 3 s OT-Direct signal exists, is on the loop task and already ends the override.
- **D. Write to the boiler and answer the thermostat.** Rejected: two writers share one write-cache slot of MsgID 16, and the boiler would be controlled by a value the thermostat may cancel.
- **E. Drop A3 in master mode and keep the override across a disconnect, writing it to the boiler after the loss.** Rejected: it departs from the PIC (`gateway.asm` Disconnect forgets the override) for no stated need, and ADR-223 sub-point 2 and the register entries it names say TC= behaves like the PIC.
- **F. A setting to choose the behaviour.** Rejected: no user asked for it, the served signal decides without one (YAGNI, you are not going to need it).

## Consequences

**Positive:**

- Push setpoint and Follow thermostat setpoint work in master mode as on the PIC, with the presence state OT-Direct already has and no new timer.
- A TC= no longer shares the MsgID 16 slot with the thermostat's own write while a thermostat is served; BS= and MQTT room_setpoint still do, as today.
- Master mode without a thermostat behaves as today.

**Negative:**

- The edge of point 3 touches the write overrides, the room value and one frame to the boiler, a code path that is new and needs its own tests. Mitigation: it reuses the pieces of the master branch of `clearRemoteOverride`.
- A thermostat that never reads MsgID 9 never releases the override (PIC parity, ADR-223), now also in master mode. Mitigation: TT=0 / TC=0 clear it, as on the PIC.
- What could repeat the TC= sends is not identified, so the end of the alternation is proven only by the bench.
- If the command queue is full at the edge of point 3, the one write of MsgID 100 = 0 is dropped, as on the TT=0 path today; the boiler then keeps the old flags until the next write of 100.
- In master mode the thermostat's reads of MsgID 9 and 100 are now always answered through `otdRemoteOverrideReply`, as in gateway mode (PIC parity): a boiler answer of Data-Invalid or Unknown-DataID becomes READ_ACK with 0, and the first MsgID 9 read after a clear is answered READ_ACK 0 once. Before, the thermostat got the boiler cache answer (Data-Invalid until the first 60 s poll after boot or GW=R, Unknown-DataID for a boiler that does not know the id). The Data-Invalid part ends with the first poll; the Unknown-DataID part stays (test a4).
- SAT behaviour changes in master mode; it needs Sergeant D's knowledge and a register entry for Robert's decision.

## Open Questions

- [x] Robert: accept this decision (served = the 3 s presence state, the edge of point 3, A3 kept, SAT behaviour in master mode as in the last paragraph of the Decision) after the second reader. -- **Answered 2026-12-19 by Robert (interactive, 12:55):** "Accepteren (Aanbevolen)", after two second readers (2026-12-18).
- [x] The test names of TASK-3571 are written under Verification (the files exist in the lane; the gaps are listed there).
- [x] Sergeant D is told that SAT's Push and Follow work in master mode with a thermostat, and Robert's decision is in the register before the code lands. -- **Done:** BlueFlame posted it in #dev-sat-mqtt on 2026-12-18 (message 1583462510420295731, 12:34:41Z, read back); Robert's decision is register entry 685 (OTGW-sat-decisions main 8c11f78).

## Related Decisions

- ADR-223: amended. Its point 4 ("master mode is unchanged") now holds only while no thermostat is served.
- ADR-241: amended. The master mode relay of thermostat writes is unchanged, but a thermostat write of MsgID 16 now also runs the release rule.
- ADR-066 and ADR-243: touched. The thermostat interface in master mode stays on by default; this ADR only decides what it is told while it is on.
- ADR-294: the 30 s thermostat-seen flag of the frost guard; this ADR does not use it (Alternative C).

## References

- TASK-3571 (the work), TASK-3567 (closed as superseded), TASK-500 and TASK-1751 (master mode override writes), TASK-1750 (MsgID 100 flags).
- `src/OTGW-firmware/OTDirect.ino:1964`, `:2005`, `:2016`, `:2996`, `:3354`, `:3401`, `:3434`, `:3640`, `:3677`, `:3712`, `:3765` (all at origin/dev 34e65d987).
- Discord #beta-testing 1583441988760633539; interactive 2026-12-18 12:29 (relayed by the coordinator).
