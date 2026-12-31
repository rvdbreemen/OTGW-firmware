---
id: "ADR-356"
title: "An OpenTherm stall hands the bus to the thermostat through the OTGW32 bypass relay"
status: "Proposed"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-241"
  - "ADR-354"
  - "ADR-355"
topics:
  - "opentherm"
  - "bypass-relay"
  - "fail-safe"
  - "stall"
aliases:
  - "relay fail-safe"
  - "OT stall hands bus to thermostat"
  - "GPIO47 relay"
components:
  - "OT-Direct supervisor"
  - "OTGW32 bypass relay"
symbols:
  - "PIN_BYPASS_RELAY"
  - "checkThermostatTimeout"
  - "loopOTDirect"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-356 An OpenTherm stall hands the bus to the thermostat through the OTGW32 bypass relay

## Status

Proposed, 2026-12-18.

## Status History

```yaml
status_history:
  - date: 2026-12-18
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal (coordinator order 2026-12-18, relaying Robert; no release decision)
    changed_via: adr-kit
```

## Context

Terms: OT (OpenTherm), GPIO (general purpose input output pin), ISR (interrupt service routine), PIC (the microcontroller of the classic gateway), ESP (the ESP32-S3 chip), SAT (the smart autotune thermostat), WDT (watchdog timer), AC (acceptance criterion), MCI (master communication interval), CPU (central processing unit), IRAM (instruction random access memory), RAM (random access memory), OTGW (OpenTherm Gateway), TASK (the prefix of a backlog task id), TX (transmit).

On the OTGW32 the ESP is the gateway between the thermostat and the boiler. If the OT engine stalls, nothing answers the thermostat and nothing reaches the boiler, and there is no defined state for the line. The OpenTherm specification v4.2 says that in Low Power mode the idle state of the master is the low voltage level (p.17) and that a low voltage level with no valid frame for at least 5 seconds is the software short-circuit condition, which the boiler may take as a heat demand (p.24); the master should communicate at least every 1 s plus 15 % (p.26-27). That reading is a deduction from the specification; the line level during a stall was not measured, and whether a given boiler implements the feature is not known.

Facts at origin/dev dbfc8b4c3 (read, not run):

- There is no stall watchdog for the OT engine. `checkThermostatTimeout()` and the offline logic run inside `loopOTDirect()` and stop with it; the task watchdog only watches the loop task, which keeps running during an OT stall (OT timing analysis of 2026-12-17, section e). A stall can come from the network gate in front of `loopOTDirect()` (TASK-3521) or from a slow loop.
- Two relay code paths exist and only one is compiled. The `HAS_BYPASS_RELAY` path (`OTDirect.ino:1467-1470`, mode writes `:3570-3614`, mode `OTD_MODE_BYPASS`, setting `bHasBypassRelay`) drives the pin high for bypass and low otherwise, but the macro is defined nowhere in the build (the only other hits are `0` in host tests), so that code compiles out on every build and is not the reference. The live path is `HAS_OTGW32_RELAY_DRIVE` (`boards.h:112`, TASK-3450): at an OT-Direct boot, on a board profile with the relay capability, `OTDirect.ino:1472-1483` writes GPIO 47 high, which is pass-through; `otdModeFromSetting()` maps bypass to gateway there (`:160-167`). Robert decided (interactive 08:40 on 2026-12-18, relayed by the coordinator, verbatim): "Ik wil het zo implementeren als het nu is. Op dit moment doet de firmware de relais al goed instellen op het moment dat die boot. Ik wil dezelfde instelling overnemen voor deze functie." So this feature uses the level the boot code already writes and invents no polarity. Earlier (interactive, about 01:02 the same day, verbatim): "HIGH = doorgang". Both are his statements; nobody has verified them on the schematic.
- The OTGW32 has a relay on GPIO 47 (`PIN_BYPASS_RELAY`, `boards.h:94`). TASK-3450 drives it high at boot (pass-through, `OTDirect.ino:1472-1483`). A released relay (pin low, or the chip in reset) connects the thermostat and the boiler directly, called bypass. That the released state is bypass is deduced from the pass-through statement and from the code comment that copies it from the OT-Thing project. The OT Thing OTGW32 port says in its `hwdef.h` that GPIO 47 is "not connected on Nodo" while its code still switches the pin (`otcontrol.cpp:312`); Robert and the tester say the relay exists. The schematic was not read.
- **The relay is optional** (added 2026-12-23). Robert, interactive 19:18, on the question whether the relay connects the thermostat straight to the boiler when the OTGW32 has no power: "Ja, rechtstreeks". At 19:22 he added (recorded by the coordinator, verbatim): "Dat laatste is alleen zo als er ook daadwerkelijk een relais gebruikt wordt, dat is optioneel namelijk. En in oudere hardware versie v1.0 was het geen optie. In versie 1.1 kan het wel, maar is het een "hack" dus geknutsel achteraf. Alleen de nieuwere versies van de PCB ondersteunen het relais, maar nog altijd optioneel. Software technisch zit de aansturing er wel in voor alle versies, maar dat is zonder het relais natuurlijk onvoldoende." So a unit without the relay has no bypass at all: without power, or during a stall, the thermostat does not reach the boiler. Driving GPIO 47 does nothing there. The sentences in this ADR that say "the OTGW32 has a relay" hold only for a unit on which it is fitted.
- A reset or crash releases the relay by design, so a reboot is already a fail-safe; a live stall is not covered.
- ADR-223 (gateway mode answers temperature overrides to the thermostat only) and ADR-241 (master mode relays thermostat writes) say nothing about the relay; a stall release applies in gateway and monitor mode with a thermostat, where the thermostat can talk to the boiler directly. Neither ADR conflicts; the existing bypass mode (a user choice, not a stall reaction) is the closest existing state and the supervisor must report and restore around it instead of adding a second meaning.
- A supervisor that runs in the loop cannot rescue a stalled loop, and a supervisor inside the stalled engine task cannot see its own stall. It needs a separate context (a timer interrupt, or a task of its own with a heartbeat from the engine).

## State on 2026-12-31

Read at origin/dev a078e99a6, not run. Nothing of the supervisor is built; only the relay write at boot is (`OTDirect.ino:1996-2008`, TASK-3450).

- **A boot or an update opens the same gap.** The updater that writes new firmware (the safeboot program, ADR-191) does not drive GPIO 47, so a fitted relay is released for as long as it runs and the thermostat talks to the boiler directly (Robert's statements of 2026-12-18 and 2026-12-23, not measured). On a unit without the relay the two are not connected in that time. A supervisor in the main firmware cannot help there, because the main firmware does not run.
- **A loop that is late is not a stall of 3 seconds.** The longest gap measured after the start is 2.43 s, under file uploads and settings saves on a bench without a boiler (ADR-354). That is under the proposed threshold of 3 s, but close to it. The threshold has to be checked again after TASK-3920, or the relay will switch on ordinary load.
- **A normal start has a longer gap than the threshold.** After the first frame, about 11 to 12 s after the boot, there is one gap of 4.8 to 5.9 s (beta.709 to beta.823; TASK-3618, where Robert accepted at most 7 s on 2026-12-23). A supervisor with a threshold of 3 s that is active from the first frame would release the relay at every start. It has to become active later.
- **The order stays: ADR-354 first.** It decides where the engine runs, and so where a supervisor can live that keeps running when the engine stops. If ADR-354 is rejected, the engine stays in the loop task and the supervisor needs a context outside the loop.
- **The setting is there, but does nothing.** `otdhasbypassrelay` is stored and returned by the web API, and the web UI hides its row (`data/v2.js:5661-5663`). This ADR would give it a meaning: "a relay is fitted".
- **Still nobody has measured a fitted relay.** The check needs a board that has one.

Advice: keep this ADR Proposed and do not build it. Take it up after the decision on ADR-354.

## Decision

Proposal (Proposed, not accepted; no release is decided; blocked by the remaining hardware checks below): in gateway mode with a thermostat present, a small supervisor outside the OT engine releases the bypass relay when no master frame was sent and no thermostat frame was relayed for more than 3 seconds while the engine should be running. The thermostat and the boiler then talk directly, so the boiler keeps seeing valid frames from the real thermostat. The supervisor re-engages the relay only after the engine has been healthy for a settling time (proposal 10 s of continuous frames), with at most one toggle a minute. It counts and exposes every release, the longest gap and the current relay state. In master mode (no thermostat) there is nothing to hand the line to; the answer there is never to stall (TASK-3521, ADR-354).

While the relay is in bypass, SAT has no control of the boiler; that is accepted, because the boiler then follows its own thermostat, and SAT must report "relay released" in its state instead of acting.

## Decision Contract

### Must

- The supervisor writes the relay pin through the same helper and the same named constant as the boot write (`OTDirect.ino:1472-1483`): high = pass-through, low = released. There is no second polarity and no second literal; the release (low) is the stall hand-over.
- Before ship (not before the first host test): the hardware owner confirms on the schematic and on the bench that the relay exists on GPIO 47, what an unpowered relay connects, the level compatibility of the two sides, the relay switching time and the glitch on the OT line while it switches.
- The supervisor runs in a context that keeps running when the loop and the OT engine stall, and it writes the pin with an IRAM resident write.
- A release and a re-engage are logged with the gap that caused them and counted; the relay never toggles more than once a minute.
- Boot, reset and crash end in the released (bypass) state, as today, on a unit with the relay fitted.
- Release the relay only on a unit whose owner has said that it is fitted; the default is "not fitted". The firmware has no way to see it. A setting for this exists in the code (`OTDhasbypassrelay`, `settingStuff.ino:1631`), but the path that uses it is not compiled.

### Must Not

- Run on a PIC board or in master mode with no thermostat.
- Fight the PIC path of the combo build (`HAS_OTGW32_RELAY_DRIVE` is for the OTGW32 only).
- Treat a short network drop as a stall: the supervisor watches frames, not the network.

### Exceptions

- None.

### Verification

- Bench, with a thermostat simulator and a boiler simulator, no real boiler: a forced 10 s stall (prerelease debug command that blocks the engine): the boiler side sees thermostat frames again within 3 s; the old build shows 10 s of silence. Record the relay click and the line with a logic analyzer; falsified if the glitch on the line during switching breaks a frame in flight and the loss is more than one conversation.
- Counters from TASK-3522 show the longest master frame gap and the number of releases over a 60 minute load run: zero releases without a forced stall.
- Host test of the decision rule (gap, settling time, toggle limit), red on a rule that toggles every second.

## Alternatives Considered

- **A. No fail-safe; rely on TASK-3521 and ADR-354 so the engine never stalls.** Simplest and probably enough for network and loop stalls; it does not cover a lock-up inside the engine or a hung interrupt. Recommended order: do this one last, after the numbers of TASK-3522 show how often stalls remain.
- **B. Reboot on a stall (watchdog on the OT task).** The released relay at reset gives bypass, but a boot takes seconds and the pin level during early boot is not verified. A stall of 10 s becomes an outage of 15 s or more. Rejected as the first answer; may remain as a last resort.
- **C. A hardware watchdog on the relay coil (a re-triggered monostable).** The cleanest, and it needs a board change that the shipped OTGW32 does not have. A note for a next hardware revision.
- **D. Do nothing.** A stall in Low Power mode holds the low level; some boilers may start heating. Accepted today for lack of a defined behaviour; this ADR exists to end that.

## Consequences

**Positive:**

- On a unit with the relay fitted, the boiler is not left without a valid frame for more than about 3 to 5 seconds in gateway mode when the engine stalls. A unit without the relay gains nothing.
- A defined, counted, testable behaviour on a path that today has none.

**Negative:**

- Relay wear and a line glitch at each toggle; bounded by the toggle limit, and rare by design.
- A new mode state (released by the supervisor) next to the user-selected mode and SAT; every state read must account for it.
- Needs hardware knowledge we do not yet have in the repository (schematic, relay type). Without it the ADR must not be accepted.
- Depends on a supervisor context that is itself reliable: a second thing that can fail, kept to a few lines on purpose.

## Open Questions

- [x] Polarity contradiction: a high pin means bypass in the `HAS_BYPASS_RELAY` path and pass-through in the OTGW32 path (see Context); settle with the schematic which is right for the OTGW32 relay and whether TASK-3450 needs a correction. - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Settled by Robert (interactive in the command line session, about 01:02 on 2026-12-18, relayed by the coordinator), his choice verbatim: HIGH = doorgang. On the OTGW32 GPIO 47 high is pass-through, so TASK-3450 is right and the HAS_BYPASS_RELAY polarity does not apply there. His statement, not verified on the schematic. The polarity is a board-specific constant.
- [x] Does the supervisor reuse `OTD_MODE_BYPASS` (a mode switch) or write the pin directly with its own state? - **Answered 2026-12-18 by Agent: Claude (otgw-architect):** Write the pin directly through the same helper and constant as the boot write. OTD_MODE_BYPASS is unreachable on the OTGW32 (otdModeFromSetting maps it to gateway, OTDirect.ino:160-167) and the HAS_BYPASS_RELAY path is not compiled. Follows Robert interactive 08:40 on 2026-12-18 (same setting as the boot).
- [ ] BLOCKER FOR SHIP (not for the first host test): schematic and bench check by the hardware owner. The OT Thing OTGW32 port (`other-projects/OT-Thing-OTGW32/Firmware/include/hwdef.h`, NODO block) says GPIO 47 is "not connected on Nodo"; Robert and the tester say the relay exists. To confirm: that the relay exists on that pin, coil polarity, what the unpowered relay connects, level compatibility of the thermostat and boiler sides, switching time and line glitch. Robert's decision of 08:40 fixes the level semantics, not these physical facts. **Update 2026-12-19:** Robert confirmed again, interactive 13:22 (asked by otgw-architect in the command line session), his choice verbatim: "Ja, GPIO 47, HIGH = doorgang (Aanbevolen)". That is his statement of the pin and the polarity; it is not a schematic or bench check, so the box stays open until otgw-bench-tester confirms the relay on a board. **Update 2026-12-23:** Robert said what the relay connects without power (thermostat straight to boiler), and that it is an option: not possible on board version 1.0, a modification afterwards on 1.1, supported on newer boards. The check therefore needs a board on which the relay is fitted.
- [ ] Which context hosts the supervisor (an interrupt-delivered timer or a task of its own); depends on ADR-354.
- [ ] Gap threshold (proposal 3 s; the longest gap measured under load after the start is 2.43 s, see the state on 2026-12-31), settling time (proposal 10 s), toggle limit (proposal once a minute).
- [ ] From which moment after a start the supervisor is active; a normal start has a gap of 4.8 to 5.9 s.
- [ ] How SAT reports and recovers when the relay is released.
- [ ] Release: not decided (Robert, 2026-12-18: no release decision for these proposals).

## Related Decisions

- **ADR-354**: the OT engine in its own task; the supervisor must not live in the same task.
- **ADR-241**: master mode relay of thermostat writes (a software relay; this ADR is the hardware relay).
- **ADR-355**: hardware-generated TX frames; independent.

## References

- `src/OTGW-firmware/OTDirect.ino:1405-1430` (relay at boot, TASK-3450), `:3568-3624` (`checkThermostatTimeout()`), `src/OTGW-firmware/OTGW-firmware.h:1086` (`PIN_BYPASS_RELAY` reserved pin).
- OpenTherm specification v4.2, p.17, p.24, p.26-27.
- Source analysis (local file): `OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md`, improvement 2 and section e.
- Tasks: TASK-3450, TASK-3521, TASK-3522.
- Review status (2026-12-18): one second-reader check (ADR text only) plus the author's own checks against the code and ADR-223 and ADR-241; not a full independent read. A full independent read happens when Robert chooses this ADR for a release.
