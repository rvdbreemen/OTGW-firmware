---
id: "ADR-381"
title: "The frost guard also acts while SAT is in control and asks for no heat (amends ADR-379)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-294"
  - "ADR-334"
  - "ADR-344"
  - "ADR-379"
  - "ADR-423"
topics:
  - "frost protection"
  - "sat"
aliases:
  - "frost guard with SAT on"
components:
  - "SAT"
  - "frost guard"
symbols:
  - "satFrostGuardDecide"
  - "satFrostOwnerInput"
  - "satSendCS"
  - "satSendCH"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-381 The frost guard also acts while SAT is in control and asks for no heat (amends ADR-379)

## Status

Accepted, 2026-12-23.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's decision of 2026-12-23 at 19:18"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 19:58 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: SAT (Smart Autotune Thermostat), the heating control in the firmware; PIC (programmable interface controller), the chip of the classic gateway; PID (proportional, integral, derivative), the regulation in SAT; PWM (pulse width modulation), SAT turns the heating on and off in turns.

The frost guard asks the boiler for a flow of 30 C (CS=30 with CH=1) when the room is at 6.0 C or lower, and stops at 7.0 C (ADR-294, ADR-379). While SAT is in control the guard does nothing (`satFrostOwnerInput()`, `SATcontrol.ino:3049`). SAT itself has no rule for frost. With a low target it lets the room go below 6 C.

Calculated from the code, not measured. Heating curve coefficient 2.0, a room that is exactly known, only curve and P; the I and D parts, which can move the start, are left out:

| Target | System | Outside | SAT starts to heat at a room of about |
|---|---|---|---|
| 5 C | radiators | 5 / 0 / -5 / -10 C | -5.5 / 0.5 / 2.8 / 3.9 C |
| 5 C | underfloor | 0 C or higher | never |
| 10 C | radiators | 0 C | 9.0 C |

Three other states of SAT ask for no heat whatever the room temperature is: summer simmer, all valves reported closed, and a boiler fault.

Robert, 2026-12-23, interactive 19:18, asked whether the guard must also act while SAT is on and asks for no heat at 6 C or colder, with the example of 5 C, radiators and 0 C outside: "Ja, ook met SAT aan (Recommended)". The text of that option: an own task and ADR for 2.0.0, the boiler stays off at a boiler fault, and Sergeant D gets a notice.

"Robert" is the maintainer; Sergeant D is the designer of SAT. Line numbers are in `src/OTGW-firmware/SATcontrol.ino` at origin/dev deb2301e3.

## Decision

While SAT is in control, the frost guard is on and SAT asks for no heat, SAT sends CS=30 and CH=1 instead of its own values.

1. **The guard is on** by the rules of ADR-379: on at 6.0 C, off at 7.0 C, the same order of room sources, readings of at most 5 minutes old, and at most 6 hours without a reading once it is on. It does not use SAT's own room value, which can be an average over areas or an estimate.
2. **"SAT asks for no heat"** means one of these four:
   - the cold cutoff is in effect: the requested flow is at or below the cold setpoint (`:9378`);
   - the tolerance band has turned CH off (`:9273`);
   - summer simmer (`:9117`);
   - all valves are reported closed (`:9134`).
3. **The off phase of PWM is not one of them.** SAT is then heating in turns, and the guard leaves that alone. If the room gets too warm for SAT to ask for heat but is still below 7 C, point 2 applies and the guard takes over.
4. **What goes out:** CS is the higher of 30 C and SAT's own value, but never above SAT's maximum setpoint. CH is 1. The modulation stays what SAT sends in that state.
5. **SAT stays the only sender.** The guard sends no commands of its own while SAT is in control. The value is raised in the step that sends SAT's commands, so the 30 s repeat, the PIC repeat (`:757`) and the two refreshes between the ticks (`:1863`, `:2833`) carry the same value. Two senders would switch the boiler on and off in turn.
6. **What goes first,** in this order:
   - a hot water draw: SAT sends nothing then (`:8973`), and the guard waits;
   - a boiler fault: CS=10 and CH=0, the boiler stays off (ADR-344, `:9062`);
   - monitor mode and a flash: the guard is off.
7. **SAT's own control does not change.** PWM stays paused, the PID keeps running, and the time that only the guard heats does not count for the cycle verdicts, the learning and the fault messages about ignition. When SAT asks for heat again, its own values go out at the next tick.
8. **One guard, one state.** When SAT is turned on or off, or hands the boiler back, a guard that is on stays on. After the change the one who sends then repeats CS=30 and CH=1 at the first chance.
9. **The web page says it,** as in ADR-379 point 6. New: with SAT in control `frost_guard_state` is no longer always `off`. It can be `active`, `active_no_room_temp`, `ready` or `no_room_temp`. `active` means that the guard is on; when SAT itself is heating at that moment the page does not need to say more.

## Decision Contract

### Must

- Keep one guard state and one pure decision function for SAT on, SAT off and handed back.
- Raise the value in one place that all SAT senders pass, except the fault stop.
- Put Robert's decision in the register and give Sergeant D notice before the code is built.
- Build it after, or together with, the work of ADR-379 (TASK-3772).

### Must Not

- Send a CS= or CH= from the guard itself while SAT is in control.
- Heat while the boiler reports a fault.
- Start without a room temperature of at most 5 minutes old.
- Count the heat of the guard in what SAT learns.
- Add a setting, an MQTT (Message Queuing Telemetry Transport) topic or a Home Assistant entity.

### Exceptions

- **SAT handed the boiler back:** ADR-379 applies, not this decision.
- **The thermal-safe fallback** (`:9084`) sends a fixed setpoint with CH=1. That is heat, so the guard does not change it.

### Verification

Guideline-level (ADR-080): no gate of its own; host tests and one bench run per board are the check. None has run yet.

- `tests/test_sat_frost_guard.py`, extended, red on the present code. SAT on, target 5 C, room 5.9 C, outside 0 C: CS=30 and CH=1. At 7.0 C: CS=10 and CH=0.
- Each of the four states of point 2 at 5.9 C: CS=30, CH=1. Each of them at 6.5 C without the guard on: SAT's own values.
- PWM off phase with a request above the cold setpoint, room 5.9 C: SAT's own values.
- Fault bit set at 5 C: CS=10, CH=0, also in the repeats. Fault gone: CS=30 at the next tick.
- Hot water draw at 5 C: nothing sent. After it: CS=30.
- Between two ticks no other CS or CH value goes out: record all commands for 10 minutes.
- Guard on at 5.9 C, then SAT off, then SAT on: the boiler gets 30 C again within one control interval each time.
- No room temperature at all: SAT's own values, state `no_room_temp`.
- Bench, OTGW32 and Classic with S3: SAT on with target 5 C and an external room value of 5 C, then 7 C. The boiler side shows 30 C and then no request. Screenshot of the page.

## Alternatives Considered

- **A. Raise the lowest target of SAT, for example to 8 C.** Simpler. Rejected by Robert's choice: it does not help with summer simmer, closed valves or a lost room temperature.
- **B. Let the guard send its own commands next to SAT.** Rejected: SAT repeats CS=10 and CH=0, so the boiler would get two values in turn.
- **C. Let SAT hand the boiler back at 6 C, so that the guard of ADR-379 takes over.** Rejected: it ends SAT's control and resets it, and a connected thermostat would come in between.
- **D. Raise SAT's request inside the PID.** Rejected: the learning and the cycle verdicts would then count heat that SAT did not ask for.
- **E. Act in the off phase of PWM too.** Rejected: SAT is heating then; the guard would turn every pause into heat.
- **F. Ask Sergeant D first.** Offered to Robert as an option; Robert chose a notice.
- **G. Do nothing.** Rejected by Robert.

## Consequences

**Positive:**

- The same rule holds with SAT on and SAT off: at 6 C or colder the house gets heat, when a room temperature is known.
- An "away" target of 5 C no longer lets the house freeze.

**Negative:**

- A target below 6 C no longer does what it says: the room is held between 6 and 7 C, and that uses more gas.
- **With all valves closed the boiler heats against closed valves.** The boiler's own protection must then limit the flow temperature. The closed state comes from MQTT and has no time limit (`MQTTstuff.ino:715-720`), so it can also be old and wrong; that is why it does not block the guard.
- In summer simmer a wrong low reading starts the boiler.
- **No room temperature at the start means no guard.** SAT then heats on the curve alone. Calculated for radiators, that gives heat only below about -20 C outside with a target of 5 C, -12 C with 10 C and -2 C with 15 C. The page says that there is no frost protection.
- A boiler with a fault does not protect the house. The guard cannot change that.
- In PWM at a low request the room can stay below 6 C for a while; SAT raises its request when the room gets colder.
- A gateway restart forgets that the guard was on, as in ADR-379.

## Open Questions

- [x] Robert: accept the whole text, with closed valves and summer simmer included. - **Answered 2026-12-23 by User: Robert van den Breemen:** Accepted by Robert, interactive 19:58 on 2026-12-23 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named 6 C and 7 C, a boiler fault and hot water first, no protection without a room temperature, and closed valves with their MQTT report that can be old.
- [x] Sergeant D: gets a notice before the code is built. They can correct it. - **Answered 2026-12-23 by Agent: Claude (otgw-architect):** Explicitly deferred to the build: a notice, not a question, and the Must on it stays.

## Related Decisions

- ADR-379: amended. Its last sentence on SAT in control, and the meaning of `off` in point 6, are replaced here. The rest is used unchanged.
- ADR-294 and ADR-334: "SAT in control means the guard is off" no longer holds.
- ADR-344: unchanged. The fault stop wins.
- ADR-250 (tolerance band) and ADR-323 (PWM pause): unchanged. The guard only changes what is sent.

## References

- Register entries 460, 461, 485, 608, 639, 643 and 658 (private register).
- TASK-3772 (the guard of ADR-379). TASK-3780 (the work).
- `src/OTGW-firmware/SATcontrol.ino:723-845` (senders), `:3049-3135` (guard), `:8973-9150` and `:9374-9429` (control tick), at origin/dev deb2301e3.
