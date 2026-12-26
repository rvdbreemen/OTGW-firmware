---
id: "ADR-380"
title: "While SAT is enabled it refuses every outside heating command, hot water stays free (amends ADR-179)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-179"
  - "ADR-217"
  - "ADR-248"
  - "ADR-413"
topics:
  - "sat"
  - "external commands"
  - "setpoint ownership"
aliases:
  - "refused commands"
  - "SH= refused"
components:
  - "SAT"
  - "command queue"
symbols:
  - "satBlocksExternalCommand"
  - "satOwnsControlSetpoint"
  - "satNoteExternalRefused"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-380 While SAT is enabled it refuses every outside heating command, hot water stays free (amends ADR-179)

## Status

Accepted, 2026-12-23.

Amended by ADR-413 (Accepted 2026-12-26): with SAT on the MQTT topic `otgw32/room_setpoint` is refused too, and SAT clears an old `BS=` or topic value when it is switched on, so for `BS=` "Values from before stay" no longer holds.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's decisions of 2026-12-23 at 19:10 and 19:25"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive 19:42 on 2026-12-23: 'Ja, accepteren (Recommended)'"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: SAT (Smart Autotune Thermostat), the heating control in the firmware; PIC (programmable interface controller), the chip of the classic gateway; NEE (Dutch for "no") in a quote.

SAT controls the boiler while it is enabled. ADR-179 gave it the control setpoint: a `CS=` from anyone else is refused. TASK-1695 (2026-11-07) widened that to seven commands on every channel: CS, CH, MM, C2, H2, TT and TC. Robert then chose to leave `SH=` free, with the hot water commands.

Other heating commands still pass. The clearest conflict is `SH=`, the highest flow temperature (MsgID 57): SAT sends it too (`SATcontrol.ino:422-424`), and an `SH=` from outside replaces the limit that SAT set.

Robert decided on 2026-12-23, interactive:

- 19:10, on the question whether SAT must also refuse other heating commands from outside, except those for hot water: "Ja, weigeren. En NEE, het gaat niet langs Sergeant D."
- 19:25, on the list with SH, SM, CE, CL, CC, MH, M2 and BS: "Alle acht, ook SH (Recommended)". The question said that this changes the choice of 7 November for SH.

"Robert" is the maintainer. OT-Direct is the ESP32-S3 interface that talks OpenTherm itself. Line numbers are at origin/dev deb2301e3, in `src/OTGW-firmware/`.

## Decision

While SAT is enabled, eight more commands from outside are refused, on every channel and on both boards: SH, SM, CE, CL, CC, MH, M2 and BS.

| Command | What it does | PIC 6.6 (`gateway.asm`) | OT-Direct (`OTDirect.ino`) |
|---|---|---|---|
| `SH=` | highest flow temperature, MsgID 57 | `:4160` | `:4821` |
| `SM=` | summer mode, a bit of MsgID 0 | `:4519` | `:5008` |
| `CE=` | cooling on or off, a bit of MsgID 0 | `:4404` | `:5035` |
| `CL=` | cooling level, MsgID 7 | `:4412` | `:5048` |
| `CC=` | the same as CL= | does not exist | `:4787` |
| `MH=` | operating mode of circuit 1, MsgID 99 | `:4424` | `:5076` |
| `M2=` | operating mode of circuit 2, MsgID 99 | `:5208` | `:5100` |
| `BS=` | room setpoint for the boiler, MsgID 16 | `:4258` | `:4716` |

1. **One list, one place.** `satBlocksExternalCommand()` (`OTGW-firmware.h:514`) gets the eight. The four places that call it need no other rule:
   - the command queue, so MQTT (Message Queuing Telemetry Transport), the REST interface and the stored boot commands (`OTGW-Core.ino:4124`);
   - the REST interface, which answers 409 (`restAPI.ino:500`);
   - port 25238 on a PIC board (`OTGW-Core.ino:7128`, ADR-217);
   - the OT-Direct command handler, which also gets port 25238 there and answers `NG` (`OTDirect.ino:4627`).
2. **"Enabled" is the test, as in ADR-179.** The refusal also holds while SAT has handed the boiler back because a measurement is missing.
3. **SAT's own commands pass**, because they carry the `satOwn` mark. That includes its `SH=`.
4. **Still free:** hot water (HW, SW, BW, MW), the outside temperature (OT), ventilation (VS), the clock (SC), and everything that reads or services the gateway.
5. **Nothing changes with SAT off.** Every command is accepted then.
6. **Visible, as today.** A refused command is counted and named in `/api/v2/sat/status` (`ext_cmd_refused`, `ext_cmd_last_refused`) and logged on telnet.

## Decision Contract

### Must

- Keep one predicate for all channels and both boards.
- Refuse in upper and lower case, as today.
- Update the REST 409 text in `docs/api/openapi.yaml`, the MQTT documentation, the manual and `docs/BREAKING_CHANGES.md`, with an example of an automation that stops working.
- Put Robert's decision in the register. It does not go to Sergeant D (Robert, 19:10).

### Must Not

- Refuse a hot water command.
- Refuse a command that SAT sends itself.
- Drop a command without counting it.

### Exceptions

- **Settings are not commands.** `OTDsummermode` and `OTDmaxchsetpoint` can still be saved while SAT is enabled. OT-Direct applies them at the next start (`OTDirect.ino:1914`, `:4576`); summer mode also at a gateway reset (`:3979`).
- **A connection on port 25238 that sent binary data while SAT was off** stays unfiltered until it closes (ADR-217).

### Verification

Guideline-level (ADR-080): no gate of its own; the host tests are the check. None has run yet.

- `tests/test_sat_command_delivery.py`: the eight, from outside with SAT enabled, are refused on the queue and in the OT-Direct handler. Red on the present code. `SH=70` moves from the free list to the refused list and stays in the list of SAT's own commands (`:301-302`, `:610-611`).
- `tests/test_bridge25238_sat_filter.py`: `SH=60` moves from the free lines (`:199`) to the dropped lines.
- `tests/test_rest_command_sat_refusal.py`: 409 for each of the eight.
- The same tests with SAT off: all eight pass. HW, SW, BW, MW, OT, VS and SC pass in both cases.
- Bench, one unit per board: SAT on, `SH=60` over REST and over port 25238: refused, the counter goes up, the frame log shows no MsgID 57 with 60. SAT off: accepted.

## Alternatives Considered

- **A. Leave `SH=` free, refuse the other seven.** Rejected by Robert (19:25). It is the one command that overwrites a value SAT sends.
- **B. Add only `SH=`.** Rejected by Robert. Summer mode, cooling and the operating mode could still work against SAT.
- **C. Refuse everything except a list of free commands.** Safer when a new command appears, but it would also stop service commands and tools that only read. Not chosen.
- **D. Accept the command and let SAT send its own value again.** Rejected: the boiler would switch between two values, and the user would see an accepted command without effect.
- **E. Do nothing.** Rejected by Robert (19:10).

## Consequences

**Positive:**

- While SAT is enabled the heating follows one source.
- The limit that SAT sets with `SH=` stays in force.
- A user sees why a command had no effect.

**Negative:**

- Automations and tools that send one of the eight stop working while SAT is enabled. They must turn SAT off first.
- **Values from before stay.** Summer mode, cooling, an operating mode or a `BS=` that was set before SAT was turned on stays in force and cannot be changed until SAT is off. SAT does not check for them.
- A stored boot command with one of the eight is refused when SAT is enabled at the start.
- `BS=` also sets the room setpoint for boilers that control on it; that is not possible while SAT is enabled.

**Not covered, on purpose:** `RT=` (room temperature for the boiler, OT-Direct and PIC 6.8) and `SB=` (the setback a PIC uses with an away contact) were not in the list that Robert was shown. They stay free.

## Open Questions

- [x] Robert: accept the whole text. - **Answered 2026-12-23 by User: Robert van den Breemen:** Accepted by Robert, interactive 19:42 on 2026-12-23 in the coordinator session: 'Ja, accepteren (Recommended)'. The question named the values set before SAT was turned on, RT= and SB= that stay free, and the two settings on OT-Direct.

## Related Decisions

- ADR-179: amended. Its refusal covers `CS=`; TASK-1695 added six commands and this decision adds eight. The owner rule and the test on "enabled" stay.
- ADR-217: unchanged. It leaves the list of commands to `satBlocksExternalCommand()`.
- ADR-248: unchanged. The Home Assistant climate entity sets SAT's own target, not a gateway command.

## References

- TASK-3781 (the work), TASK-1695 (the first seven commands), TASK-1970 (the REST answer).
- `src/OTGW-firmware/OTGW-firmware.h:511-525`, and the lines named above, all at origin/dev deb2301e3.
- PIC firmware 6.6: `other-projects/otgw-6.6/gateway.asm`, command table `:3711-3752`.
