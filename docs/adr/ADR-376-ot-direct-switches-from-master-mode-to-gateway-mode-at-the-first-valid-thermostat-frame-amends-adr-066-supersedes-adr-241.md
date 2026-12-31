---
id: "ADR-376"
title: "OT-Direct switches from master mode to gateway mode at the first valid thermostat frame (amends ADR-066, supersedes ADR-241)"
status: "Accepted"
date: "2026-12-23"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes:
  - "ADR-241"
superseded_by: null
related:
  - "ADR-064"
  - "ADR-066"
  - "ADR-223"
  - "ADR-224"
  - "ADR-241"
  - "ADR-243"
  - "ADR-333"
  - "ADR-334"
  - "ADR-360"
  - "ADR-354"
topics:
  - "ot-direct"
  - "master-mode"
  - "gateway-mode"
  - "thermostat-detection"
aliases:
  - "late thermostat"
  - "thermostat connected after boot"
components:
  - "OTDirect"
symbols:
  - "applyOTDirectMode"
  - "loopOTDirect"
  - "otdModeFromSetting"
  - "otdReleaseRemoteWrites"
  - "resetTransientState"
  - "otdOwnFramesAllowed"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-376 OT-Direct switches from master mode to gateway mode at the first valid thermostat frame (amends ADR-066, supersedes ADR-241)

## Status

Accepted, 2026-12-23.

## Status History

```yaml
status_history:
  - date: 2026-12-23
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal, on Robert's orders of 2026-12-23 (interactive, 17:05 and 18:41)"
    changed_via: adr-kit
  - date: 2026-12-23
    status: Accepted
    changed_by: "Robert van den Breemen (decision, interactive answer to the coordinator, 2026-12-23 18:48), recorded by Agent: Claude (otgw-architect)"
    reason: "Accepted: Robert, 2026-12-23, interactive, 18:48, verbatim 'A. Ja B. Ja. C. Ja' (B: accept ADR-376 with the sharpening of point 9); read in the coordinator transcript by otgw-architect"
    changed_via: adr-kit lifecycle
  - date: 2026-12-23
    status: Accepted
    changed_by: "Robert van den Breemen (decision, interactive answer to the coordinator, 2026-12-23 18:48), recorded by Agent: Claude (otgw-architect)"
    reason: "Superseded by ADR-376, accepted by Robert on 2026-12-23: no thermostat is served in master mode any more, so there is nothing left to relay"
    changed_via: adr-kit lifecycle
```

## Context

Terms used below: SAT (Smart Autotune Thermostat), DHW (domestic hot water), MQTT (Message Queuing Telemetry Transport), RAM (random access memory), WRITE (an OpenTherm write message).

OT-Direct is the ESP32-S3 OpenTherm (OT) interface that talks to the boiler itself, without the PIC (the programmable interface controller of the classic gateway). In gateway mode it sits between thermostat and boiler. In master mode it is the only OT master: it polls the boiler on its own schedule and answers a connected thermostat itself.

ADR-066 decides between the two once, at boot. With gateway mode stored and `bAutoDetect` on, `initOTDirect()` listens 5 s for a thermostat; without a frame it runs master mode for that boot, without storing it (`OTDirect.ino:1988-2011`). A thermostat that appears later is served by master mode until a reboot or a manual switch (`:3417-3424`). ADR-066 records that as a trade-off and rejects continuous detection.

A field report on 2.0.0-beta.750 shows the cost: OTGW32 powered first, thermostat about 20 s later, boiler last. The gateway kept sending its own frames next to the thermostat, and answered the thermostat itself. The log fits master mode; it starts after boot, so it does not prove whether auto-detect or a stored setting chose it.

The PIC decides this continuously: a thermostat that returns clears its `NoThermostat` flag at run time and stops the PIC's own frames (`gateway.asm` 6.8 `:1757-1765`).

Robert, 2026-12-23, interactive:

- 17:05: "Als je een thermostaat aangesloten ziet dan MOET je stoppen zelf berichten te genereren als in standalone mode. Dan moet je gelijk omschakelen naar het volgen van de thermostaat. Oftewel dan sta je in gateway of in monitor mode. Maar niet in master / standalone mode."
- 17:35, asked whether this also holds for a master mode the user chose in the settings: "Alleen als de firmware koos".
- 17:54, on how the modes should work: "master mode met een ketel en een thermostaat met SAT uitgeschakeld, dan schakelen we om naar gateway mode en laten de thermostaat de ketel aansturen", and with SAT (the Smart Autotune Thermostat) on: "Dan luistert de firmware naar de thermostaat en dan volgt SAT de ingestelde ruimte temperatuur en laten we de thermostaat weten wat nodig is. [...] Dus ook in dit geval schakel je om naar een soort gateway modus."
- 18:41, which replaces the answer of 17:35: "ja zelf ingestelde master mode, moet omschakelen naar gateway mode zodra er een thermostaat gezien wordt op de open therm bus/aansluiting."

Master mode has a second gap with a thermostat connected. When SAT hands the boiler back (outside or flow temperature missing) it stays enabled, so master mode still ignores the thermostat's setpoint (`:4246`), and the frost guard stays off because a thermostat is seen. Nobody controls the heating then. ADR-334 assumes that the thermostat does; that is true in gateway mode.

What makes this more than a call to the mode switch:

- Every switch out of master mode runs `resetTransientState()` (`:3955-4027`), which clears all command state. Only a switch between gateway and monitor mode keeps it (`:4041-4044`, TASK-1839). The stored HW=, SW=, SH=, UI= and ventilation values come back only at boot (`:2017-2024`).
- The setpoint that SAT pushes with TC= is sent only when its target changes (register entry 16), so a reset would lose it until the next change.
- ADR-360 point 3 wants one write of MsgID 100 = 0 when a thermostat appears. ADR-223 forbids a write of MsgID 16 or 100 for TT=/TC= in gateway mode, and for that reason the code flushes the command queue at every mode change (`otdFlushCmdQueue`, TASK-1752). A late thermostat is both a new thermostat and a mode change.
- `resetTransientState()` also clears the boiler value cache, on purpose (TASK-1807): values of a boiler that has gone, or of loopback mode, must not survive.

## Decision

In master mode, chosen by boot auto-detect or by the user, the first valid thermostat frame switches OT-Direct to gateway mode for the rest of that boot, before master mode handles the frame and with all command state kept.

1. **When.** The running mode is master, `OTDenableslave` is on and a frame from the thermostat is pending, whoever chose master mode. "Valid" is what `handleSlaveRequest()` accepts (`:1470`): right parity and message type. ADR-066 already accepts one such frame at boot.
2. **Order.** The check comes before both master mode branches for a thermostat frame (`:3391`, `:3417`). The frame stays pending and gateway mode handles it. `state.otd.bThermostatConnected` is set at the switch, as boot detection does (`:1999`), not at the next one-second tick; otherwise the gateway's own frames could go on for up to 1 s (`otdOwnFramesAllowed`, `:1740`). A request already in flight may finish; its answer does not go to the thermostat.
3. **One place.** The switch runs through `applyOTDirectMode()`, as boot detection does, and stores nothing. The caller says that the state is kept. `applyOTDirectMode()` cannot derive that itself: a change from master to gateway chosen by the user still clears the state.
4. **State kept.** Overrides and write cache (CS=, C2=, MM=, SH=, SW=, VS=, BS=, RT=), HW=, CH=, SR= and response modifiers, the UI= list, the unknown-ID counters, IT=, OH=, a DHW push, and the CS=/C2= expiry clocks. The command queue is not flushed. Most queued values would survive a flush, because `enqueueWriteCommand()` (`:3567`) also stores them in the write cache and the override slot. One-shot commands would not: RR=, TP=, a counter reset (`:5117`, `:5695`, `:5626`), and the WRITE of MsgID 99 of HW=P (`:3664`), after which the push would wait until the thermostat happens to read MsgID 99. They now go out in a free slot, as in gateway mode.
5. **TT= and TC=.** An active override stays and becomes answer state. If it had been written to the boiler, `otdReleaseRemoteWrites()` runs first, so that the write slots of MsgID 16 and 100 are empty and a BS= or MQTT room setpoint is back in its slot; then the queued writes of MsgID 16 and 100 are dropped by id (`otCmdDropPendingWrite`), because the release itself queues them again; then the release-rule counters restart. Without that release the slot of MsgID 16 would keep replacing the thermostat's own room setpoint in gateway mode, and nothing would clear it, because `otdRemoteWriteStep()` runs in master mode only (`:3846`).
6. **MsgID 100.** ADR-223 wins at this switch: the queued write of MsgID 100 = 0 is dropped, and none is sent. MsgID 100 is a read-only data-ID for the master (OpenTherm specification v4.2, table row 100: `R -`), so a boiler has no defined use for the write.
7. **Boiler value cache.** Kept. The reason of TASK-1807 does not apply: master mode polled the same boiler over the same line until this moment, and loopback values cannot be in the cache, because entering or leaving loopback clears it. Clearing it would make `otDirectBoilerPresent()` (`:817`) false until the thermostat reads MsgID 3 or a slot is free, and SAT uses that function.
8. **No way back.** When the thermostat goes away, OT-Direct stays in gateway mode. After about 3 s its own frames start again (`:4137`) and a TT=/TC= override is forgotten, as today in gateway mode. They stop when the thermostat returns. The next boot detects again. Going back is not needed: without a thermostat gateway mode uses the same schedule and the same rule for CH enable as master mode (`:1740`, `:1757`, `:2809`), so SAT and CS= keep working. Two things differ until the next boot: a new TT=/TC= is not written to the boiler (`:3862`), and neither is a BS= given after the loss (`:4725-4742`); a BS= from before the switch still is.
9. **Choosing master mode while a thermostat is connected.** The choice is stored and not applied: OT-Direct runs gateway mode, coming from monitor mode too. This holds for GW=2 and GW=S (`:4107`) and for a saved setting (`:3369-3372`), and "connected" is `otdThermostatServed()`. Otherwise the change into master mode would clear all command state and the next frame, within about 1 s, would switch back with nothing left. The stored choice takes effect at the next boot, for as long as no thermostat frame arrives. The web UI says that gateway mode runs because a thermostat is connected, and offers no button to switch to the stored mode at that moment.
   With `OTDenableslave` off a choice for master mode is applied at once, also with a thermostat connected: the change closes the thermostat port (`:4083-4089`), so no next frame can switch back. A thermostat frame that was already pending is dropped and does not switch back either. `state.otd.bThermostatConnected` is cleared there: today the reset clears only `otThermostatSeen`, and after that `checkThermostatTimeout()` returns before it can clear the flag (`:4145-4148`), which would hold back the own frames in a later gateway mode (`:1740`).
   Switching `OTDenableslave` off while master mode already runs closes the port at once, with the same clean-up and with all other command state kept. Robert, 2026-12-23, interactive, 18:53: "JA", to "moet de OTGW32 de thermostaat meteen negeren als je de aansluiting uitzet terwijl hij al in master mode draait?" Today the setting is read only when master mode starts (`:1958`, `:4083`), and choosing master mode again does nothing when it already runs (`:3371`, `:4111`), so only a reboot would help. Switching it on again keeps working as today: the port opens the next time master mode starts, or at the next boot.
10. **Master mode is then a mode without a thermostat.** The code that serves a thermostat in master mode is no longer reached and is removed in a commit of its own: `handleMasterModeSlaveFrame()`, the relay of ADR-241 and the master mode branch of ADR-360 for a connected thermostat.
11. **Unchanged.** Monitor, bypass and loopback mode, and the PIC path.

## Decision Contract

### Must

- Switch before master mode handles the frame, so that a first WRITE of MsgID 1 does not become a CS override (`:4246-4255`).
- Set `state.otd.bThermostatConnected` at the switch.
- Go through `applyOTDirectMode()` with the state kept, and store nothing.
- Release a TT=/TC= that was written to the boiler, then drop the queued writes of MsgID 16 and 100, before gateway mode handles the first frame.
- Store a choice for master mode while a thermostat is connected, and do not apply it, unless `OTDenableslave` is off; then apply it at once.
- Close the thermostat port at once when `OTDenableslave` is switched off while master mode runs.
- Leave the stored mode as the user set it.

### Must Not

- Enter master mode, or clear command state for it, while a thermostat is connected and `OTDenableslave` is on.
- Flush the whole command queue at this switch (as ADR-360 already says for a presence change).
- Switch back to master mode when the thermostat goes away.
- Write MsgID 16 or 100 to the boiler for a TT=/TC= after the switch.
- Change what a switch chosen by the user (GW=, settings) keeps or clears.

### Exceptions

- `OTDenableslave` off: master mode closes the thermostat port (`:4083-4089`), so a thermostat is not seen and the unit stays in master mode. The default is on (ADR-243). A user who wants master mode with a thermostat wired can use it: switch it off first, then choose master mode, which starts at once; when master mode already runs, switching it off is enough (point 9). The thermostat then gets no answer.

### Verification

Guideline-level (ADR-080): no CI gate of its own; the host tests below are the check. The results are kept in TASK-1728.

- Host test `tests/test_otd_late_thermostat_1728.py` (in the lane of TASK-1728), red on the present code and green on the fix: gateway mode at the first valid frame; that frame relayed; no own frame after it except one in flight; every state item of points 4, 5 and 7 kept; no WRITE of 16 or 100 for a TT=/TC= written before; the thermostat's MsgID 16 reaches the boiler unchanged; a BS= value still in its slot; a queued RR= and the WRITE of MsgID 99 of HW=P still in the queue.
- With SAT on: its CS=, MM= and CH=0 are in force on the first thermostat frames that carry MsgID 0, 1 and 14 after the switch, without SAT sending them again.
- The same with the thermostat frame already pending at the first pass of `loopOTDirect()`, so with the stored SW= and SH= still queued from boot (`:4575-4576`).
- The same with master mode stored, at boot with the thermostat connected and with a thermostat that appears later.
- GW=2 and a saved master mode while a thermostat is connected: the setting is stored, gateway mode keeps running, and CS=, HW= and SW= are still in force. From monitor mode: gateway mode runs.
- `OTDenableslave` off, thermostat connected, gateway mode running: GW=2 and a saved master mode both start master mode at once, and it stays, also with a thermostat frame pending at that moment.
- `OTDenableslave` switched off while master mode runs: the port closes at once, a thermostat frame that arrives or is pending does not switch, and CS=, HW= and SW= are still in force.
- Controls that must not switch: no thermostat, a frame with wrong parity, `OTDenableslave` off.
- Loss and return: gateway mode stays; thermostat gaps just under and just over 3 s.
- Bench, by the bench-tester on an OTGW32: gateway powered first, thermostat later, boiler last.

## Alternatives Considered

- **A. Never choose master mode at boot** (closest to the PIC). Rejected for now: it changes every unit without a thermostat. TT=, TC= and BS= would no longer be written to the boiler (`:3862-3870`, `:4735-4740`) and the boot handshake would not run (`:2031`).
- **B. The full reset of today at this switch.** Rejected: a user would lose settings because a cable was connected, and SAT's pushed setpoint would be gone until its next change.
- **C. Send the one WRITE of MsgID 100 = 0 after the switch.** Rejected: ADR-223 forbids it in gateway mode, it would need a free slot between the thermostat's frames, and the specification does not define it.
- **D. Clear the boiler value cache.** Rejected: see point 7.
- **E. Flush the whole queue, as every other mode change does.** Rejected: it loses one-shot commands that the user already got an answer for (point 4). ADR-223 is about MsgID 16 and 100 only.
- **F. Switch back to master mode when the thermostat goes away.** Rejected: a loose wire would make the unit go back and forth, and gateway mode already sends its own frames then.
- **G. Wait for a second valid frame.** Rejected: master mode would handle the first one, and it makes detection at run time stricter than at boot.
- **H. Only when the firmware chose master mode.** Robert's first choice (17:35), replaced by his answer of 18:41. A stored master mode with a thermostat would need its own rules for what the gateway takes over; the draft for that, proposed as ADR-377, is dropped and its number is not reused.
- **I. Apply a chosen master mode at once and let the next frame switch back.** Rejected: see point 9.
- **J. Do nothing.** Rejected by Robert (17:05).

## Consequences

**Positive:**

- The order in which thermostat and gateway get power no longer matters.
- A SAT hand-back after the switch gives the boiler to the thermostat, as ADR-334 assumes.
- No timer and no extra measurement: the check is a comparison on a frame that has already arrived. No new static RAM is expected; the build has to confirm it.

**Negative:**

- A boiler that did store the MsgID 100 flags of an earlier TT=/TC= keeps them. It also keeps the last MsgID 16 value until the thermostat writes its own.
- One stray frame with valid parity puts a unit without a thermostat in gateway mode until the next boot. Its own frames continue (after about 3 s), but TT=, TC= and BS= no longer reach the boiler by themselves. Mitigation: parity and type check; a reboot detects again.
- After the switch a CS= or MM= reaches the boiler in the thermostat's own writes or in a free slot, not on the gateway's schedule. That is normal gateway mode, but new for a unit that ran as master.
- **SAT can lose control about 60 s after the switch.** Master mode reads the flow temperature (MsgID 25) itself every 10 s (`:653`). In gateway mode it comes from the thermostat's own read or from a free slot, where a queued command and more overdue reads go first (`:2949`, `:2973-2983`). When it is older than 60 s, SAT hands the boiler back to the thermostat until a new value arrives (ADR-333). The boot grace of 360 s does not apply, because master mode did receive the value. This concerns a thermostat that reads MsgID 25 less than once per 60 s and leaves too few free slots. The same unit has this today when it boots with the thermostat connected. It looks rare: 51 tester captures from 5 households (about 676 hours, at least three thermostat types) show no gap over 60 s between the thermostat's own reads, the longest is 21 s; in the public equipment matrix 8 of 126 thermostat entries, 2 of them ventilation controllers, show no MsgID 25 (counted by otgw-dev-2 on 2026-12-23; the matrix shows whether an ID was seen, not how often). This ADR does not solve it: the slot of ADR-224 reads MsgID 28 only, and PM=25 is for PIC boards (`SATcontrol.ino:2142`).
- Loss of the thermostat is still judged on 3 s without a frame. The reported log has gaps close to that limit, so a slow or disturbed thermostat can still see own frames for a moment.
- A user who stored master mode to keep the boiler away from the thermostat loses that: the thermostat now controls the boiler, unless SAT or a CS= does. Mitigation: `OTDenableslave` off, a release note and a text in the web UI.
- SAT's Push setpoint changes from a write to the boiler to answer state at the switch, as register entries 286 and 685 describe for a connected thermostat. Sergeant D is told.
- The manual (`ch07-troubleshooting.md`, `ch11-otgw32-hardware.md`) tells users to restart after connecting a thermostat; that text changes with the code.

## Open Questions

- [x] Robert: accept this decision, with these choices in it: all command state is kept (point 4), no WRITE of MsgID 100 (points 5 and 6), the boiler value cache is kept (point 7), no way back until the next boot (point 8), a master mode chosen while a thermostat is connected waits for a boot without one, unless `OTDenableslave` is off (point 9), and the code for a thermostat in master mode is removed (point 10). **Answered 2026-12-23 by Robert van den Breemen (decision, interactive answer to the coordinator, 2026-12-23 18:48), recorded by Agent: Claude (otgw-architect):** Accepted by Robert, 2026-12-23, interactive, 18:48, verbatim "A. Ja B. Ja. C. Ja"; question B was: "ADR-376 accepteren, met de aanscherping hierboven?", the sharpening being the order for OTDenableslave in point 9.

## Related Decisions

- ADR-066: amended. Detection at boot stays; its rejection of continuous detection and its trade-off "a reboot or manual mode switch is required" no longer hold for a thermostat that appears later. It still holds in the other direction.
- ADR-064: amended. "All mode changes go through `setOTDirectMode()`" holds for changes by the user; the two automatic ones, boot detection and this switch, go through `applyOTDirectMode()` and are not stored.
- ADR-360: amended. Its case "master mode with a connected thermostat" no longer exists, so its point 3 no longer applies; points 5 and 6 above take its place. TT=/TC= without a thermostat stays as it decides. Register entry 685 (Push and Follow with a thermostat in master mode) is met by gateway mode. Its rule against flushing the whole queue on a presence change is followed.
- ADR-223: unchanged; this decision follows it. The full queue flush at the other mode changes (TASK-1752) stays.
- ADR-241: superseded; there is no thermostat left to relay for in master mode. ADR-243: unchanged; it keeps the thermostat port open, which this decision needs.
- ADR-334: its assumption for a hand-back holds after the switch. ADR-333 and ADR-224: unchanged; they cause the MsgID 25 consequence above.

## References

- TASK-1728 (the work), TASK-1716 (the first choice and the parking), TASK-1694 (auto-detect is not stored), TASK-1839 (state kept between gateway and monitor), TASK-1807 (cache cleared), TASK-3571 (ADR-360).
- `src/OTGW-firmware/OTDirect.ino` at origin/dev deb2301e3 for all line numbers above.
- OpenTherm specification v4.2, `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md:2463` (MsgID 100).
- PIC firmware 6.8: `other-projects/otgw-6.8/gateway.asm:1757-1765`; test `other-projects/otgw-6.8/tests/standalone-2.stc`.
