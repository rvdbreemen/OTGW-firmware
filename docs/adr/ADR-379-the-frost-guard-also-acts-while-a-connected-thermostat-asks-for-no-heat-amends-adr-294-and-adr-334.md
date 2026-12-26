---
id: "ADR-379"
title: "The frost guard also acts while a connected thermostat asks for no heat (amends ADR-294 and ADR-334)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-293"
  - "ADR-294"
  - "ADR-334"
  - "ADR-344"
  - "ADR-381"
  - "ADR-398"
  - "ADR-423"
topics:
  - "frost protection"
  - "thermostat connected"
  - "room temperature"
aliases:
  - "frost guard"
  - "vorstbeveiliging"
components:
  - "SAT frost guard"
symbols:
  - "satFrostGuardDecide"
  - "satFrostGuardService"
  - "satFrostRoomTemp"
  - "satFrostUserCsInForce"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-379 The frost guard also acts while a connected thermostat asks for no heat (amends ADR-294 and ADR-334)

## Status

Accepted, 2026-12-23.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's decision of 2026-12-23 (interactive, 18:41)"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 19:18 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

The frost guard (ADR-294) asks the boiler for a flow of 30 C (CS=30 with CH=1) when the room is at 6.0 C or lower, and stops at 7.0 C. It acts only when SAT (the Smart Autotune Thermostat) is off or has handed the boiler back (ADR-334), and only when no thermostat is seen on the bus. It does not use the room temperature that a thermostat reports.

Robert, 2026-12-23, interactive:

- 18:37: "De thermostaat als die aangesloten is telt wel degelijk mee."
- 18:41, asked whether the guard may also act while a thermostat is connected that asks for no heat: "vorstbeveiliging, ja als de temperatuur lager dan 6C wordt, dan schakelt de vortbeveigliging in."
- 18:42: "[...] voor de vorstbeveiliging met duidelijke melding op de webpagina dat de vorstbeveiliging ingeschakeld is." Release 2.0.0.
- 18:56, "2. Ja. 3. Ja", to two questions: may the guard work in spite of a user CS= below 8, with the user's value put back at 7 C, and may it act while SAT has handed the boiler back to a connected thermostat because a measurement is missing. The consequence for a holiday home (see Consequences) was in the same message.
- 19:06: "Ja, neem beide voorstellen over in adr 379 en taak 3772." The two proposals are points 8 and 9 below; the drawback of point 8 was told with them.

This changes the condition "no thermostat" of register entries 460, 461 and 608. The values of entry 485 (6 C, 7 C, no setting) stay.

Facts, by reading origin/dev deb2301e3:

- **What the thermostat asks is visible in its own frames only.** While a CS= is in force both boards replace CH enable (MsgID 0) and the control setpoint (MsgID 1) on the way to the boiler: the PIC in `readstatus` and `ctrlsetptuser` (`gateway.asm` 6.6 `:2712-2742`, `:2814-2820`), OT-Direct in `otdRelayedStatusHB()` (`OTDirect.ino:1685-1695`). The thermostat's original frame still arrives as a T line on both (`OTDirect.ino:2471`). The stored values can come from the replaced frame, for the room temperature too when RT= is used; the code comment at `OTGW-Core.ino:6408-6413` says so for MsgID 16.
- **CH enable is the switch, the setpoint is not.** The specification gives CH enable priority: with that bit 0 no heat is asked, even with a setpoint above zero (v4.2 `:1581-1582`).
- **Local captures agree.** In captures from two households with a thermostat that switches (about 207000 pairs of T frames, bench replays not checked for) CH enable off goes with setpoints of 6 to over 30 C. CH enable on goes with 20 C or more in over 99 % of the frames. The rest is 10 C or lower, for at most three frames in a row. In a third household CH enable was off all the time, with 10 C.

## Decision

The frost guard acts when the room is at 6.0 C or lower and no request for heat reaches the boiler: SAT is off or has handed the boiler back, no user CS= of 8 or higher is in force, and a connected thermostat, if there is one, asks for no heat or is overruled by a user CS= below 8.

1. **"The thermostat asks for heat"** means: CH enable (bit 0 of the master status) is on in its last own MsgID 0, and its last own MsgID 1 is above 10.0 C. 10 C is what the thermostats above send when they want nothing. If one of the two has not been received since the thermostat appeared, it counts as asking, so the guard keeps its hands off.
2. **Read from the T frames.** One hook next to the one for the room setpoint (`OTGW-Core.ino:6416`), with the same filter (thermostat frame, no parity error, no replay), stores CH enable, the setpoint and the room temperature as the thermostat sent them. That works on both boards and also while CS=30 is in force. The values are forgotten when the thermostat goes away; the room temperature keeps its 5 minutes.
3. **The thermostat goes first.** As soon as it asks for heat the guard sends CS=0 (exception: point 5). The hook makes the guard evaluate in the next pass instead of after at most 5 s. From the next frames on the boiler gets the thermostat's own values.
4. **Room temperature.** Order: the source the user chose, if that is BLE (Bluetooth Low Energy), external or thermostat; then the chosen BLE sensor, the external value, the thermostat's MsgID 24. Each is valid for 5 minutes, for the external value also when the setting `SATsensormaxage` is longer (TASK-3771 changes that setting for SAT). When two rooms differ, the first valid source in this order counts, not the coldest. The average over areas stays out (ADR-294).
5. **A user CS= below 8 no longer blocks the guard.** Such a value never expires on either board (`SATcontrol.ino:3038-3042`, `OTDirect.ino:1038-1042`) and asks for no heat. When the guard stops it sends the user's value back instead of CS=0, so "off" stays off. When the user sends the low value again while the guard is on, the guard repeats CS=30 at its next evaluation. While the low value is in force a request of the thermostat does not reach the boiler, so it does not stop the guard either; letting go would then turn the boiler off in a freezing house. A CS=0 from the user ends this. A user CS= of 8 or higher keeps the guard off for 130 s, as today.
6. **The web page says it.** With the guard on: that frost protection is on, with the room temperature and its source. With SAT off or handed back and no valid room temperature: that there is no frost protection, because no room temperature is known. `/api/v2/sat/status` keeps `frost_guard_active` and gets one field `frost_guard_state` with `active`, `active_no_room_temp` (point 8, shown as a warning), `ready`, `no_room_temp` or `off` (monitor mode, or SAT or a user CS= in control).
7. **Unchanged:** 6.0 C and 7.0 C, CS=30 repeated every 30 s, 60 s wait after boot, off in monitor mode, during a flash and while a hand-back is pending, and the fault stop of ADR-344. In monitor mode the gateway passes everything through, so the guard has no effect there; the page shows `off`.
8. **The room temperature falls away while the guard is on.** The guard goes on, but never longer than 6 hours after the last reading, and the page warns. Many sensors send only on a change, so a steady 5.9 C would otherwise stop the guard after 5 minutes, in the cold. A new reading counts at once: 7.0 C or more ends it, a lower one starts the 6 hours again. The thermostat, SAT, a user CS= of 8 or higher, a flash and monitor mode end it as in the points above. The code counts 5 h 55 min from the last evaluation with a valid temperature, because that temperature can be 5 minutes old by then. A guard that is off never starts without a valid reading.
9. **CH=1 is repeated together with CS=30, every 30 s.** Today only CS=30 is repeated (`SATcontrol.ino:3134`). A CH=0 from someone else stays in force on both boards until a CH=1: the PIC keeps it in `CHModeOff` (`gateway.asm` 6.6 `:4370-4378`, used in `:2712-2742`), OT-Direct in `otChModeOff` (`OTDirect.ino:4988-4991`, used in `:1674-1677`). The boiler then gets 30 C with CH enable off, so no heat, while the guard believes it is on. With the repeat that lasts about 35 s at most.

## Decision Contract

### Must

- Take the thermostat's request and room temperature from its own frames, never from the stored bus values.
- Release with CS=0 in the first pass after the thermostat starts asking for heat, unless a user CS= below 8 is in force.
- Put a user CS= below 8 back at the release.
- Keep one pure decision function, `satFrostGuardDecide()`, for both boards.
- Have Robert's decision in the register, and tell Sergeant D, before the code is built.
- Show on the web page that the guard is on.

### Must Not

- Act while the thermostat asks for heat, or while its request is not known, unless a user CS= below 8 overrules it.
- Start without a room temperature of at most 5 minutes old, or go on for more than 6 hours after the last reading.
- Add a setting, an MQTT (Message Queuing Telemetry Transport) topic or a Home Assistant entity (ADR-294).

### Exceptions

- **On/off thermostat on a PIC board.** It sends no frames, so the firmware sees no thermostat. The PIC then uses CS=30 instead of the maximum setpoint that the closed contact asks for (`:2802-2820`). That is so today; this decision does not change it.
- **PS=1 (summary mode) on a PIC board.** There are no T frames, so after 30 s the thermostat counts as absent and the guard can act over a request for heat. Also so today.
- **Second circuit (MsgID 8, CH2 enable).** Not counted; the guard works on the first circuit. None of the captures above uses it.

### Verification

Guideline-level (ADR-080): no CI gate of its own; host tests and one bench run per board are the check. None has run yet.

- `tests/test_sat_frost_guard.py`, extended, red on the present code. Room 5.9 C with a thermostat: CH off and 40 C: on. CH on and 10 C: on. CH on and 45 C: off. Only one of the two frames seen: off.
- The hook on the real parser: with CS=30 in force the T frame counts and the R frame does not, on lines of both boards; a parity error and a replayed line do not count.
- Guard on, thermostat starts asking: CS=0 in the next pass, and one CS=0 only.
- Rooms: BLE 8 C and thermostat 5 C: off. BLE older than 5 minutes: thermostat used, on. External value of 6 minutes old with a longer setting: not used. RT= in force: the thermostat's own value counts.
- Guard on at 5.9 C, then no reading: still on after 5 h 50 min, CS=0 after 6 h, never later. A reading of 7.0 C in between: off. A reading of 6.5 C: on, and the time starts again. Guard off and no reading: stays off.
- CH=0 from a user while the guard is on: CH=1 goes out with the next CS=30. Red on the present code.
- SAT handed back with a thermostat that asks nothing: on. SAT in control, or a fault stop: off.
- User CS=5, room 5.9 C: on. At 7.0 C: CS=5 is sent, not CS=0. CS=5 again while the guard is on: CS=30 at the next evaluation. CS=5 with a thermostat that asks for 45 C: the guard stays on. CS=0 from the user: the thermostat counts again and the guard lets go. CS=40: off.
- Bench, OTGW32 and Classic with S3: thermostat simulator with room 5 C and CH off, then CH on with 45 C. The boiler side shows 30 C and then 45 C. Screenshot of the page.

## Alternatives Considered

- **A. Only the setpoint (MsgID 1) as the request.** Rejected: the specification gives CH enable priority, and one household sends 20 to over 30 C with CH enable off.
- **B. Only CH enable.** Simpler, and right for nearly every captured frame. Rejected: a thermostat that leaves CH enable on with 10 C would block the guard for good.
- **C. Let go only when the thermostat asks for at least 30 C.** Rejected: the guard would then overrule a thermostat that asks for heat, for example 25 C for floor heating.
- **D. Wait some minutes without a request before acting.** Rejected: at 6 C or lower a guard that starts in a pause of a cycling thermostat does no harm, and it lets go when the request returns.
- **E. The coldest of all valid rooms.** Safer for a cold room, but one sensor in a cold place would heat a warm house, and SAT and the guard would then look at different rooms. Rejected.
- **F. Use the thermostat's room temperature only, and leave control to a connected thermostat.** Rejected by Robert (18:41).
- **G. A user CS= below 8 keeps blocking the guard until CS=0, as today.** Rejected by Robert (18:56): a forgotten CS=5 leaves the house without protection.
- **H. A user CS= below 8 counts for 130 s, as a value of 8 or higher does.** Rejected: a script that repeats CS=5 could let the house freeze.
- **I. Stop the guard when the room temperature falls away, as today.** Rejected by Robert (19:06), for the reason in point 8.
- **J. Do nothing.** Rejected by Robert.

## Consequences

**Positive:**

- The house is also protected with a thermostat that is off, or set too low, and still reports its room temperature.
- A thermostat becomes a room source, so more units without a sensor have frost protection.
- One rule for all cases: it is 6 C or colder and no request for heat reaches the boiler.
- A sensor that is silent for a while no longer ends the protection, and a CH=0 no longer switches it off unnoticed.
- A forgotten low CS= no longer leaves the house without protection.

**Negative:**

- The guard heats against a deliberate choice: a holiday home with the thermostat at 5 C is held between 6 and 7 C and uses more gas. The only ways out are a thermostat that asks for heat itself, monitor mode, or no room temperature.
- A user who turns the boiler off on purpose with a low CS= gets 30 C at frost all the same.
- It comes before the frost protection of the thermostat itself when that starts below 6 C.
- The thermostat sees a flame it did not ask for. How each model reacts is not known.
- A thermostat that does not send MsgID 24 gives no protection by itself.
- A wrong low reading heats at 30 C until it is corrected, or for 6 hours when nothing follows it. In the same way the guard can heat a room that is warm by then.
- **A restart forgets that the guard was on.** Without a new valid reading it does not start again.
- When the thermostat asks for heat for a short time while there is no valid reading, the guard ends and does not come back until there is one.
- The guard does not put a user's CH=0 back when it stops. That is so today as well.
- A source that repeats a CS= of 8 or higher keeps the guard off, also when it sends CH=0 with it. That is so today as well.
- **SAT in control is not covered.** With a low target, no room temperature, summer simmer or closed valves SAT can let the room go below 6 C, and the guard does not act then. Robert decided at 19:18 that it must; that gets an ADR of its own.
- A source that reports only on change can be older than 5 minutes; then the next source counts, or a guard that is off does not start. The page says so.

## Open Questions

- [x] Robert: accept the whole text. - **Answered 2026-12-23 by User: Robert van den Breemen:** Accepted by Robert, interactive 19:18 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named on at 6 C and off at 7 C, also with a thermostat that asks for no heat, the 6 hours, CH=1 every 30 s, and as drawbacks the holiday home and the state lost at a restart.
- [x] Sergeant D: gets a notice of Robert's decision before the code is built. They can correct it. - **Answered 2026-12-23 by Agent: Claude (otgw-architect):** Explicitly deferred to the build: a notice, not a question, and the Must on it stays. The option Robert chose at 19:18 says: 'Het besluit komt in het register, Sergeant D krijgt bericht, daarna begint de bouw voor 2.0.0.'

## Related Decisions

- ADR-294: amended. Replaced: the condition "no thermostat on the bus", the exclusion of MsgID 24, and the rule for a user CS= below 8. The rest stays.
- ADR-334: amended. "A thermostat on the bus blocks the guard" becomes "a thermostat that asks for heat blocks the guard".
- ADR-344: unchanged; the fault stop wins while SAT is on.
- ADR-293: followed for the order of the sources, without the areas.
- ADR-376 (accepted, a future file on dev that lands before this one): with it, a connected thermostat always means gateway or monitor mode on OT-Direct. This decision does not depend on it.

## References

- TASK-3772 (the work), TASK-3771 (external room temperature valid for 5 minutes), TASK-3021 (the guard).
- Register entries 460, 461, 485, 608, 609, 639 and 658 (private register).
- `src/OTGW-firmware/SATcontrol.ino:3007-3152` (the guard), `:2898-2905` (thermostat room temperature), `OTGW-Core.ino:6404-6418`, `:6506-6508`, `OTDirect.ino:1674-1695`, all at origin/dev deb2301e3.
- `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:1581-1582`.
- PIC firmware 6.6: `other-projects/otgw-6.6/gateway.asm`.
