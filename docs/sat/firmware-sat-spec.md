# SAT specification (OTGW firmware)

This document describes SAT (Smart Autotune Thermostat) in the OTGW firmware as it is in the code today. It describes what the firmware does, not what it should do (it is not the target design).

This firmware is the leading SAT implementation; other implementations follow it.

- **Code version.** Commit `3e6b7e4b6`, firmware version 2.0.0-beta.895, dated 2026-12-25 (`version.h:10-11`). One later change is worked in: the fixed 45 °C setpoint after 2 hours without a room temperature is gone from the code (TASK-3871), so it is not described here. A second one: the periodic save of the PID state at most once per 15 minutes and only on a change, no such save before the clock is set, and a save at a planned restart (TASK-3872). A third one: a confirmed setpoint starts the periods of the two setpoint checks again (TASK-3911, beta.1032). The lines of both are cited by function name.
- **Citation convention.** A citation `file:line` or `file:line-line` points to that file at commit `3e6b7e4b6`. A bare file name such as `SATcontrol.ino:909` is relative to `src/OTGW-firmware/`. A path that starts with `src/`, `docs/` or `tests/` is relative to the repository root. A statement without a citation is not part of this specification. The appendix is an older record with its own line numbers.
- **Rank.** The recorded decisions of Sergeant D and Robert (`docs/sat/decisions/sergeant-d-corrections.md`, referred to by entry number) win over this text and over the code; where the code and a recorded decision disagree, the code is a bug (`docs/adr/ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md:141-146`). The firmware code, the SAT ADRs and this specification share the next rank (same lines). This text describes the commit above, so newer code wins over it.
- **Reading guide.** Each section has the same structure: purpose, inputs, behaviour in time order, formulas, constants and defaults, state kept, outputs, edge cases, and a final list "Not found in the code / unclear".

## Contents

1. [Start-up sequence and control loop timing (OTGW firmware)](#s1)
    - [Purpose](#s1-purpose)
    - [Inputs](#s1-inputs)
    - [Behaviour (step by step, in time order)](#s1-behaviour-step-by-step-in-time-order)
    - [Formulas](#s1-formulas)
    - [Constants and defaults](#s1-constants-and-defaults)
    - [State kept between passes](#s1-state-kept-between-passes)
    - [Outputs (to the boiler, to MQTT)](#s1-outputs-to-the-boiler-to-mqtt)
    - [Edge cases](#s1-edge-cases)
    - [Not found in the code / unclear](#s1-not-found-in-the-code-unclear)
2. [PID controller (OTGW firmware, as implemented)](#s2)
    - [Purpose](#s2-purpose)
    - [Inputs](#s2-inputs)
    - [Behaviour (step by step, in time order)](#s2-behaviour-step-by-step-in-time-order)
    - [Formulas](#s2-formulas)
    - [Constants and defaults](#s2-constants-and-defaults)
    - [State kept between passes](#s2-state-kept-between-passes)
    - [Outputs (to the boiler, to entities)](#s2-outputs-to-the-boiler-to-entities)
    - [Edge cases](#s2-edge-cases)
    - [Not found in the code / unclear](#s2-not-found-in-the-code-unclear)
3. [Heating curve and setpoint selection](#s3)
    - [Purpose](#s3-purpose)
    - [Inputs](#s3-inputs)
    - [Behaviour (step by step, in time order)](#s3-behaviour-step-by-step-in-time-order)
    - [Formulas](#s3-formulas)
    - [Constants and defaults](#s3-constants-and-defaults)
    - [State kept between passes](#s3-state-kept-between-passes)
    - [Outputs (to the boiler, to entities)](#s3-outputs-to-the-boiler-to-entities)
    - [Edge cases](#s3-edge-cases)
    - [Not found in the code / unclear](#s3-not-found-in-the-code-unclear)
4. [PWM, modulation and the suppression mechanism (OTGW firmware, as implemented)](#s4)
    - [Purpose](#s4-purpose)
    - [Inputs](#s4-inputs)
    - [Behaviour (step by step, in time order)](#s4-behaviour-step-by-step-in-time-order)
    - [Formulas](#s4-formulas)
    - [Constants and defaults](#s4-constants-and-defaults)
    - [State kept between passes](#s4-state-kept-between-passes)
    - [Outputs (to the boiler, to entities)](#s4-outputs-to-the-boiler-to-entities)
    - [Edge cases](#s4-edge-cases)
    - [Not found in the code / unclear](#s4-not-found-in-the-code-unclear)
5. [Boiler state, flame and cycle tracking (OTGW firmware, as built)](#s5)
    - [Purpose](#s5-purpose)
    - [Inputs](#s5-inputs)
    - [Behaviour (step by step, in time order)](#s5-behaviour-step-by-step-in-time-order)
    - [Formulas](#s5-formulas)
    - [Constants and defaults](#s5-constants-and-defaults)
    - [State kept between passes](#s5-state-kept-between-passes)
    - [Outputs (to the boiler, to entities)](#s5-outputs-to-the-boiler-to-entities)
    - [Edge cases](#s5-edge-cases)
    - [Not found in the code / unclear](#s5-not-found-in-the-code-unclear)
6. [Areas, presets, window detection and thermostat sync (OTGW firmware, as implemented)](#s6)
    - [Purpose](#s6-purpose)
    - [Inputs](#s6-inputs)
    - [Behaviour (step by step, in time order)](#s6-behaviour-step-by-step-in-time-order)
    - [Formulas](#s6-formulas)
    - [Constants and defaults](#s6-constants-and-defaults-table-name-value-unit-cit)
    - [State kept between passes](#s6-state-kept-between-passes)
    - [Outputs (to the boiler, to entities)](#s6-outputs-to-the-boiler-to-entities)
    - [Edge cases](#s6-edge-cases)
    - [Not found in the code / unclear](#s6-not-found-in-the-code-unclear)
7. [Solar gain, summer simmer, temperature history and health sensors (OTGW firmware)](#s7)
    - [Purpose](#s7-purpose)
    - [Inputs](#s7-inputs)
    - [Behaviour (step by step, in time order)](#s7-behaviour-step-by-step-in-time-order)
    - [Formulas](#s7-formulas)
    - [Constants and defaults (table: name | value | unit | citation)](#s7-constants-and-defaults-table-name-value-unit-cit)
    - [State kept between passes](#s7-state-kept-between-passes)
    - [Outputs (to the boiler, to entities)](#s7-outputs-to-the-boiler-to-entities)
    - [Edge cases](#s7-edge-cases)
    - [Not found in the code / unclear](#s7-not-found-in-the-code-unclear)
8. [Boiler I/O, DHW, limits and safety, configuration defaults (OTGW firmware, as implemented)](#s8)
    - [Purpose](#s8-purpose)
    - [Inputs](#s8-inputs)
    - [Behaviour step by step, in time order](#s8-behaviour-step-by-step-in-time-order)
    - [Formulas](#s8-formulas)
    - [Constants and defaults](#s8-constants-and-defaults)
    - [State kept between passes](#s8-state-kept-between-passes)
    - [Outputs to the boiler and to monitoring](#s8-outputs-to-the-boiler-to-monitoring)
    - [Edge cases](#s8-edge-cases)
    - [Not found in the code / unclear](#s8-not-found-in-the-code-unclear)
9. [Interfaces and features not covered above (OTGW firmware)](#s9)
    - [Purpose](#s9-purpose)
    - [Inputs](#s9-inputs)
    - [Behaviour (step by step, in time order)](#s9-behaviour-step-by-step-in-time-order)
    - [Formulas](#s9-formulas)
    - [Constants and defaults](#s9-constants-and-defaults)
    - [State kept between passes](#s9-state-kept-between-passes)
    - [Outputs (to the boiler, to monitoring)](#s9-outputs-to-the-boiler-to-monitoring)
    - [Edge cases](#s9-edge-cases)
    - [Not found in the code / unclear](#s9-not-found-in-the-code-unclear)

Appendix (historical record): [Missing-return start-up: verification record and comparison with the OpenTherm specification (TASK-1412.12, LL-018)](#appendix-verification)

---

<a id="s1"></a>

## Start-up sequence and control loop timing (OTGW firmware)

Source read: the OTGW firmware at commit `3e6b7e4b6` (2.0.0-beta.895). Bare file names are relative to `src/OTGW-firmware`.

Reading guide. This section describes what the firmware does. "Tick" means one run of the control body behind the control timer. "Pass" means one call of `satControlLoop()` from the main loop, which happens far more often than a tick. "Hand-back" means that SAT returns the boiler to the thermostat with `CS=0`, `CH=1`, `MM=T` (`SATcontrol.ino:909-915`).

---

<a id="s1-purpose"></a>

### Purpose

This section describes the SAT controller from power-on until it controls the boiler in steady state: the order of the start-up steps, the gates that hold SAT back, what is restored after a restart, when the first commands go out, and which timers run.

The most important facts:

1. **SAT is initialised once, near the end of `setup()`,** by `initSAT()` (`OTGW-firmware.ino:777`, `SATcontrol.ino:7103-7153`). `initSAT()` sends no `CS=` command. The only commands it can start are the priority messages `PM=3`, `PM=15`, `PM=48` (`SATcontrol.ino:7147-7152`).
2. **After a boot, SAT holds back its control commands for 60 s** (`SATcontrol.ino:4831`, `SATcontrol.ino:4846-4854`, `SATcontrol.ino:9135`). Then three gates can hold it longer: the OpenTherm link, the restart decision with the outside temperature, and the flow temperature (`SATcontrol.ino:9137-9140`, `SATcontrol.ino:4872-5004`).
3. **With a restored PID state and a fresh outside temperature no hand-back is sent at the restart decision.** Otherwise SAT first hands the boiler back. In both cases `TC=` goes out when "push setpoint" is on (`SATcontrol.ino:4875-4897`).
4. **The first pass through all gates after a boot runs the control tick at once** (`SATcontrol.ino:4994-4996`). The PID takes its start-up step in that same pass, before the tick (`SATcontrol.ino:9202`, `SATcontrol.ino:9207`), so the first tick works with a computed output.
5. **The control tick runs every `iControlInterval` seconds** (default 30 s, range 10 to 300 s; `SATtypes.h:577`, `settingStuff.ino:1456-1458`). The PID steps on its own 60 s timer (`SATpid.ino:50`, `SATpid.ino:482-504`).

<a id="s1-inputs"></a>

### Inputs

| Input | Where it comes from | Citation |
|---|---|---|
| SAT settings | settings file on LittleFS, read before `initSAT()` | `OTGW-firmware.ino:563`, `OTGW-firmware.ino:777` |
| Stored PID state and last outside temperature | `/sat_pid_state.json` | `SATcontrol.ino:4297`, `SATcontrol.ino:4351-4413` |
| Saved PWM flag | `/sat_pwm_state.json` | `SATcontrol.ino:4422`, `SATcontrol.ino:4429-4445` |
| Preset state | `/sat/sat_preset.json` | `SATcontrol.ino:2310`, `SATcontrol.ino:2327-2343` |
| Energy totals | `/sat_energy.json`, `/sat_energy_estimate.json` | `SATcontrol.ino:4505-4521`, `SATcontrol.ino:4535-4551` |
| Daily curve recommendation data | `/sat/sat_hcr.json` (migrated from `/sat_hcr.json`) | `SATcycles.ino:299-300`, `SATcycles.ino:1586-1599` |
| Heating curve self-tune window | `/sat_tune.json`, read when the tuner first starts | `SATcontrol.ino:8017`, `SATcontrol.ino:8324`, `SATcontrol.ino:8149-8157` |
| Wall clock (NTP) | needed before the PID state can be restored | `SATcontrol.ino:4379-4384` |
| Room temperature | simulation; else the chosen primary source, then BLE, multi-area average, external (MQTT or REST), OpenTherm `Tr` | `SATcontrol.ino:2968-3017` |
| Outside temperature | simulation; external; OpenTherm MsgID 27 (not 0.0); weather; OpenTherm 0.0; restored value. Each real value must be younger than 1 h | `SATcontrol.ino:3283-3305`, `SATcontrol.ino:3256` |
| Flow and return temperature | OpenTherm MsgID 25 (valid for 60 s) and MsgID 28 (300 s) or the board return sensor; 0.0 when not fresh | `SATcontrol.ino:3377-3383`, `SATcontrol.ino:3434-3445` |
| Flame, hot water, fault | OpenTherm status bits | `SATcontrol.ino:3475-3479`, `SATcontrol.ino:9231`, `SATcontrol.ino:9327` |
| Command interface (PIC or OT-Direct) | `hasOTCommandInterface()` | `OTGW-firmware.h:801-803` |

<a id="s1-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

#### Phase A: device boot up to SAT initialisation

In `setup()`, in this order:

1. Mount LittleFS (`OTGW-firmware.ino:542`).
2. Read all settings (`OTGW-firmware.ino:563`). A `SATenabled` value read from the file does not call `satDisable()` or clear a safety trip, because setup is not complete yet (`settingStuff.ino:1395-1403`).
3. Resolve the hardware mode (PIC or OT-Direct) and start WiFi. The order of the two depends on the board (`OTGW-firmware.ino:635-664`). The WiFi call takes a 240 s portal timeout (`OTGW-firmware.ino:447`). On OT-Direct, `initOTDirect()` runs in this step; in master mode it sends a boot status request to the boiler, so the gateway talks to the boiler before `initSAT()` (`OTGW-firmware.ino:648-653`, `OTDirect.ino:2060`, `OTDirect.ino:1829-1833`). The first own frame is time stamped and counts for the [boot silence](#s1-behaviour-step-by-step-in-time-order) (`OTDirect.ino:157-175`, `SATcontrol.ino:4837-4844`).
4. Start NTP, unless the device is in AP fallback (`OTGW-firmware.ino:676-677`). The next step follows without a wait for the clock (`OTGW-firmware.ino:676-681`).
5. Start telnet, mDNS, the web server, WebSocket and MQTT (`OTGW-firmware.ino:681-703`).
6. Reset the PIC and start the PIC stream and serial task (`OTGW-firmware.ino:743-750`).
7. Send the general PIC boot commands: on a PIC board with the boot commands option on, the user's configured command list (`OTGW-firmware.ino:766`, `OTGW-Core.ino:1610-1634`).
8. Start the file writer task, then run `initSAT()` (`OTGW-firmware.ino:776-777`).
9. Mark setup complete (`OTGW-firmware.ino:784`).

After `setup()`, the main loop calls `satControlLoop()` on every iteration in which no flash operation runs (`OTGW-firmware.ino:1413`, `OTGW-firmware.ino:1450`). The background tasks, which include OpenTherm handling, run later in the same iteration (`OTGW-firmware.ino:1462`).

#### Phase B: objects and initial values before `initSAT()`

- Runtime state: `bActive` false, control mode OFF, PID output 0, modulation 100, safety trip false, valves open true, last-sent command invalid (`SATtypes.h:191-197`, `SATtypes.h:260`, `SATtypes.h:283`, `SATtypes.h:294`, `SATtypes.h:445`).
- PID variables are zero or not a number, and no room temperature has been seen (`SATpid.ino:36-44`, `SATpid.ino:52-59`).
- Timers declared at file level are first due one interval after their declaration: control tick, 60 s statistics, 3 s suppression refresh, 5 s continuous refresh (`safeTimers.h:118-123`, `SATcontrol.ino:996-1005`).

#### Phase C: `initSAT()` step order

As written in `SATcontrol.ino:7103-7153`:

1. Reset the PID (`SATcontrol.ino:7105`, `SATpid.ino:195-218`). This also arms the PID start-up step.
2. Load the values that were on the boiler before SAT changed `SH=` or `SW=`, so a pending restore survives a restart (`SATcontrol.ino:7106`, `SATcontrol.ino:876-880`).
3. Restore the PID state and the last outside temperature, and record the result for the restart decision (`SATcontrol.ino:7107`). This restores nothing while the clock is not set; `setup()` does not wait for NTP, so the [deferred retry](#s1-behaviour-step-by-step-in-time-order) then does the restore (`SATcontrol.ino:4379-4384`, `OTGW-firmware.ino:676-681`, `SATcontrol.ino:9068-9072`).
4. Restore energy totals, estimated energy, preset state and curve recommendation data (`SATcontrol.ino:7108-7111`). From here on the state files may be rewritten from memory (`SATcontrol.ino:7112`, `SATcontrol.ino:4570-4578`).
5. Initialise the cycle tracker: flame recorded as off, flame-off start set to now, windows and counters empty (`SATcontrol.ino:7113`, `SATcycles.ino:320-376`).
6. Reset PWM, set SAT inactive with mode OFF, clear the safety trip and the counters, and invalidate the command cache (`SATcontrol.ino:7114-7126`, `SATcontrol.ino:672-682`).
7. Stamp the SAT start time (`SATcontrol.ino:7130`). No SAT command is sent here.
8. Initialise BLE scanning (`SATcontrol.ino:7134`).
9. Restart the control timer: next due time is now plus the interval (`SATcontrol.ino:7137`, `safeTimers.h:140-144`). The call passes no timer type, so the type becomes `SKIP_MISSED_TICKS` (`safeTimers.h:96`, `safeTimers.h:144`).
10. If SAT is enabled, restore the control mode: CONTINUOUS, or PWM when the saved PWM flag is on (`SATcontrol.ino:7139-7143`, `SATcontrol.ino:4471-4480`).
11. Start the `PM=3`, `PM=15`, `PM=48` requests: on a PIC board whether SAT is enabled or not, on an OT-Direct board only with SAT enabled (`SATcontrol.ino:7098-7101`, `SATcontrol.ino:7152`). On a PIC board they go one at a time: the next follows when the boiler answered or after 60 s, and missed ones are asked once more (`OTGW-Core.ino:4512-4573`). On OT-Direct all three are queued directly (`OTGW-Core.ino:4556-4563`). If the queue is busy on a PIC board there is no second start in this boot (`OTGW-Core.ino:4565-4566`).

#### Phase D: what is restored, and how

**PID state** (`SATcontrol.ino:4351-4413`):

1. No file: result "none" (`SATcontrol.ino:4353-4354`).
2. Parse the integral, D term, raw derivative, last error, last room temperature, derivative time, save time and outside temperature (`SATcontrol.ino:4360-4376`).
3. Clock not synced: skip and report "waiting for NTP" (`SATcontrol.ino:4379-4384`).
4. Restore the outside temperature when it is younger than 1 h (`SATcontrol.ino:4387-4395`).
5. No save time: discard the PID values (`SATcontrol.ino:4396-4399`). There is no maximum age for the PID values (`SATcontrol.ino:4400-4412`).
6. Restore the integral and raw derivative (`SATcontrol.ino:4405`, `SATpid.ino:126-137`), and the last error, last room temperature and derivative time (`SATcontrol.ino:4409`, `SATpid.ino:168-177`).

**Deferred retry.** On the first pass on which NTP time is set, `satLoadPidState()` runs once more (`SATcontrol.ino:9068-9072`). This happens before the enabled gate, so also while SAT is off. It updates the restart decision input only while no decision has been taken (`SATcontrol.ino:4856-4859`). The retry runs even when `initSAT()` already restored the state.

**Preset state** is applied over the loaded settings: active preset, the pre-preset target, the window-open target, and the live target when a preset or window switch held it (`SATcontrol.ino:2267-2292`). There is no age check.

**Control mode.** The saved PWM flag brings PWM back only through `initSAT()` with SAT enabled (`SATcontrol.ino:7139-7141`). The PWM phase starts fresh, with an entry mark that lets the first ON phase skip the off time (`SATcontrol.ino:4475`, `SATcontrol.ino:1921-1939`, `SATcontrol.ino:1771`). The flag is saved on gated passes while the mode is not OFF, as "off" while PWM is paused (`SATcontrol.ino:4483-4486`, `SATcontrol.ino:9146`), and at once when a pause starts (`SATcontrol.ino:1962`).

**Energy** totals are restored when the parsed value is 0 or more (`SATcontrol.ino:4517-4520`, `SATcontrol.ino:4546-4550`).

**Not restored:** PWM phase and timing (`SATcontrol.ino:1894-1913`), cycle history and counters (`SATcycles.ino:320-376`), the command cache (`SATcontrol.ino:7126`), the safety trip (`SATcontrol.ino:7117`).

#### Phase E: the first control passes and ticks

**E0. Every pass, and the gates.**

`satControlLoop()` does this around the control body (`SATcontrol.ino:8900-8920`): send queued log lines, save a changed preset state (at most once a second), zero the power reading while SAT is inactive, take over boiler limits from MsgID 15, run the control body, run the [frost guard](#s8), publish the core state and the climate state.

The control body `satControlLoopRun()` runs in this order. Each "stop" ends the body for that pass.

1. Apply a pending control reset, run the self-tune clock, restore after a simulation run, and repeat a hand-back that the command queue dropped (`SATcontrol.ino:9059-9064`).
2. Deferred PID restore (`SATcontrol.ino:9068-9072`), simulation boiler detection (`SATcontrol.ino:9078-9079`), and on an OpenTherm offline to online edge a command cache reset (`SATcontrol.ino:9084-9088`).
3. MQTT fallback step; stops when it lifts a takeover while the SAT setting is off (`SATcontrol.ino:9090`, `SATcontrol.ino:8797-8801`).
4. **Stop if SAT is disabled or a flash runs.** `satDisable()` is called if SAT was active. The main loop already skips `satControlLoop()` during a flash (`OTGW-firmware.ino:1413`, `OTGW-firmware.ino:1450`). If SAT is disabled and was not active, a restore still pending from before the restart is sent, at most every 5 s (`SATcontrol.ino:9095-9109`, `SATcontrol.ino:4606-4613`).
5. Retry a skipped MQTT publish, then simulation and thermal learning (`SATcontrol.ino:9114-9119`).
6. **Stop if the safety trip is set** (`SATcontrol.ino:9122-9123`).
7. **Stop during the 60 s boot silence** (`SATcontrol.ino:9135`).
8. **Stop while the OpenTherm link is lost** (`SATcontrol.ino:9137`).
9. **Stop while the restart or temperature gates hold** (`SATcontrol.ino:9140`).
10. Gated senders: `SH=` for a user-chosen maximum flow setpoint, `MI=500`, `PM=25`, `PM=28`, and saving the PWM flag (`SATcontrol.ino:9142-9146`).
11. Flame edge handling, cycle sampling, window statistics every 60 s (`SATcontrol.ino:9155-9177`).
12. PIC `CS` keepalive, `CS` delivery watch, start-up flood for a boiler without return temperature, PWM suppression refresh, continuous refresh, command resend (`SATcontrol.ino:9180-9195`).
13. PID service (`SATcontrol.ino:9202`), DHW setpoint sync (`SATcontrol.ino:9204`).
14. **Stop if the control timer is not due** (`SATcontrol.ino:9207`).

**Boot silence.** The 60 s count from the earlier of two moments: the `initSAT()` stamp, or, on OT-Direct without a thermostat served, the first frame the gateway itself sent (`SATcontrol.ino:4837-4844`, `OTDirect.ino:4231`). The gate is below the enabled gate, so it has no effect on a runtime enable later than 60 s after that moment (`SATcontrol.ino:9095`, `SATcontrol.ino:9135`, `SATcontrol.ino:4846-4853`). The `PM=` requests of `initSAT()`, the pending restore of step 4 (`SATcontrol.ino:9098-9100`) and the dropped hand-back repeat of step 1 are not behind this gate (`SATcontrol.ino:7152`, `SATcontrol.ino:9064`, `SATcontrol.ino:9135`). (Register entries 388, 395 and 703.)

**OpenTherm link gate** (`SATcontrol.ino:4751-4796`). Silence counts from the later of the last boiler reply and a base time (`SATcontrol.ino:4751-4756`). The base time is the first pass that reaches the gate, and it is moved forward by every pass on which SAT is disabled, a flash runs or the safety trip is set, and by every pass through the gate without a command interface, in simulation or in PIC `PS=1` mode (`SATcontrol.ino:4762-4773`, `SATcontrol.ino:9101`, `SATcontrol.ino:9122`). With no boiler reply for 30 s SAT hands back once through `satDisable()`, keeping PWM paused, and then stops every pass until a new boiler reply (`SATcontrol.ino:4744`, `SATcontrol.ino:4779-4795`). Simulation is exempt; PIC `PS=1` mode holds the current state (`SATcontrol.ino:4769-4773`). On a return the command cache is reset (`SATcontrol.ino:4789-4791`).

**Restart decision** (once per boot, `SATcontrol.ino:4875-4901`):

1. While the PID file waits for NTP, SAT sends nothing, at most until 60 s after the start moment above (`SATcontrol.ino:4818`, `SATcontrol.ino:4876-4878`). Because the boot silence lasts the same 60 s, this wait has passed when the gate is first reached after a normal boot.
2. The state is valid when the PID file was restored and a fresh outside temperature exists (`SATcontrol.ino:4879`).
3. Valid: no hand-back is sent (`SATcontrol.ino:4883-4885`).
4. Not valid: one hand-back `CS=0`, `CH=1`, `MM=T`; without a command interface the decision waits (`SATcontrol.ino:4880`, `SATcontrol.ino:4886-4892`).
5. In both cases, with "push setpoint" on, `TC=<target>` is sent now (`SATcontrol.ino:4897`).

**Wait for the boiler** (not in simulation): stop until one boiler reply has been seen since boot (`SATcontrol.ino:4902`).

**Outside temperature gate** (`SATcontrol.ino:4907-4942`): without a fresh value SAT hands back once (skipped when the boot hand-back still stands) and stops every pass. A boiler fault takes priority over this hand-back. When a value is fresh again, the command cache is reset.

**Flow temperature gate** (`SATcontrol.ino:4951-4988`): when the flow feed is not fresh, SAT hands back once and stops every pass, apart from its `PM=25` read. A flow that was never received is tolerated for 360 s after `initSAT()` (`SATcontrol.ino:4953-4955`, `SATcontrol.ino:3381`). A boiler fault takes priority. When the flow is fresh again, the cache is reset and the control tick is made due at once (`SATcontrol.ino:4980-4983`). See ADR-333 and ADR-344.

A hand-back from PWM at one of these three gates keeps the mode PWM and pauses it; from continuous the mode goes to OFF (`SATcontrol.ino:4666-4668`). See ADR-338 and ADR-371.

**What a gate hand-back does to the learned state.** All three gate hand-backs go through `satDisable()` (`SATcontrol.ino:4785`, `SATcontrol.ino:4918`, `SATcontrol.ino:4963`). That also resets the PID in memory and the curve recommendation data in memory (`SATcontrol.ino:4678`, `SATcontrol.ino:4682`). The zeroed PID state is written to the file only when a room temperature has been seen and the clock is set (`SATcontrol.ino:4784`, `SATcontrol.ino:4917`, `SATcontrol.ino:4962`). At the first pass through the gates after a boot no room temperature has been seen, because the PID service runs below the gates (`SATcontrol.ino:9202`). So a hand-back there keeps the file but drops the restored values from memory, and they are not read again after the one deferred retry (`SATcontrol.ino:9069-9071`). The outside and flow gates skip `satDisable()` while the boot hand-back still stands (`SATcontrol.ino:4916`, `SATcontrol.ino:4961`).

**Takeover.** On the first pass through all gates after the decision, the control timer is set due (`SATcontrol.ino:4994-4996`). With SAT enabled after a boot with SAT off, the decision has not been taken yet, so it runs at that enable, including the hand-back when the state is not valid (`SATcontrol.ino:9095-9109`, `SATcontrol.ino:4875-4893`). The enable also requests a control state reset, which the next pass applies before the decision: the restored integral and raw derivative (and the zone integrals) are zeroed, while the last error, last room temperature and derivative time stay (`settingStuff.ino:1406-1408`, `SATcontrol.ino:9059`, `SATcontrol.ino:3946-3951`, `SATpid.ino:183-192`). The decision can still count the state as valid, because it looks only at the result of the file load (`SATcontrol.ino:4879`).

**E1. PID start-up step** (`SATpid.ino:482-504`). The first call after a PID reset takes the step and restarts the 60 s timer (`SATpid.ino:484-490`). It reads the filtered room temperature, the effective target and the heating curve (`SATcontrol.ino:8860-8867`).

- **With a usable room temperature** it runs a full step (`SATpid.ino:401-437`): gains from the curve; integral and derivative update on top of the restored values. When the error is outside the 0.1 deadband the restored integral is halved once and held; inside it, `ki * error * 60` is added (`SATpid.ino:281-313`). See ADR-259 and [PID](#s2).
- **Without one** (none, out of range, or Fireplace mode) the output is the heating curve alone. A restored integral and raw derivative are kept (`SATpid.ino:233-249`, `SATcontrol.ino:2880-2883`). While no room temperature has been seen since the reset, every pass looks for one, and the first valid reading takes a step at once (`SATpid.ino:486`, `SATpid.ino:494-500`).

The first output that contains PID terms leaves D out (`SATpid.ino:453-458`).

**E2. First tick** (`SATcontrol.ino:9207-9760`), in order:

1. Set SAT active; mode OFF becomes CONTINUOUS and the tolerance band starts with demand on (`SATcontrol.ino:9214-9222`).
2. Hot water: update power and energy; if a draw runs, send only `MM=` (and keep the PWM schedule moving), publish and stop (`SATcontrol.ino:9228-9270`).
3. Read room, outside and target temperature; filter the room temperature with a 45 s time constant (`SATcontrol.ino:9281-9311`, `SATcontrol.ino:8820-8839`). A lost room temperature does not stop the tick (`SATcontrol.ino:9294-9303`).
4. Boiler fault: `CS=10`, `MM=<configured maximum>`, `CH=0`, PWM paused, stop (`SATcontrol.ino:9327-9340`). See [safety](#s8).
5. Window timer, pressure, sun elevation, solar gain, summer simmer (`SATcontrol.ino:9370-9381`). Summer simmer active or all valves closed: PWM paused, `CS=10`, `MM=<max>`, `CH=0`, stop (`SATcontrol.ino:9382-9412`).
6. Curve recommendation, modulation reliability, setpoint sync, flame and boiler status, PV boost (`SATcontrol.ino:9416-9440`).
7. Effective target, heating curve, PID output read from the held state and the current curve (`SATcontrol.ino:9442-9453`).
8. Zones, solar offset, clamp to 10 .. effective maximum; the result is the requested setpoint (`SATcontrol.ino:9460-9506`).
9. Cold cutoff latch, its minimum-burn hold for heat pump and hybrid, and the tolerance band (`SATcontrol.ino:9508-9550`).
10. Mode rules: maximum reached leaves PWM, overshoot switch, PWM schedule, PWM exits (`SATcontrol.ino:9554-9596`).
11. Control setpoint for the mode, clamp, modulation value (`SATcontrol.ino:9600-9638`). A cold cutoff in force sets the setpoint to 10 and pauses PWM (`SATcontrol.ino:9643-9659`).
12. Send `CS`, `MM`, `CH`, and `TC` when push setpoint is on (`SATcontrol.ino:9688-9701`). Without a command interface count a failure; after 5 the safety trips (`SATcontrol.ino:9703-9711`, `SATcontrol.ino:155`).
13. Save the PID state when 15 minutes passed since the last save, a stored value changed, the clock is set and a room temperature has been seen (`satPidPeriodicSave()`), log and publish (`SATcontrol.ino:9746-9759`).

**E3. The first burn (setpoint hold and modulation suppression).**

This applies with overshoot protection on (default, `SATtypes.h:605`). The details are in [PWM, modulation and suppression](#s4).

**PWM mode:**

1. A tick starts an ON phase. After a restart with the saved flag the first one does not wait for the off time (`SATcontrol.ino:1769-1789`). Without a flow temperature the schedule does nothing and keeps that entry mark (`SATcontrol.ino:1603-1612`); the setpoint is then what continuous mode computes, with the same lower limit while the flame is off (`SATcontrol.ino:1822-1826`).
2. Flame not lit: `CS` is the return temperature (flow temperature for a boiler without one) plus 18.0, at least the cold setpoint, then at least the minimum start setpoint, capped (`SATcontrol.ino:1297-1303`, `SATcontrol.ino:1312-1317`, `SATcontrol.ino:1840-1847`). With a return of 0.0 on a boiler that does not yet count as one without a return temperature, the previous `CS` is used, raised to at least the higher of the cold setpoint and the minimum start setpoint, capped (`SATcontrol.ino:1845`, `SATcontrol.ino:1332-1340`). See ADR-359. The schedule waits up to 600 s for the flame, then runs the ON timer anyway (`SATcontrol.ino:1747-1753`, `SATcontrol.ino:1279`).
3. The flame edge is seen on a pass (`SATcontrol.ino:9155-9161`); the schedule syncs the phase to it on a tick (`SATcontrol.ino:1670-1676`).
4. For `fModSupDelay` (20 s) from the flame edge a tick holds the same setpoint (`SATcontrol.ino:1355-1357`, `SATcontrol.ino:1849-1853`).
5. After that the setpoint is flow minus `fModSupOffset` (1.0), clamped (`SATcontrol.ino:1346-1351`, `SATcontrol.ino:1855-1857`). A 3 s refresh recomputes it between ticks and sends it when it changed (`SATcontrol.ino:1003`, `SATcontrol.ino:1863-1888`).
6. The refresh does not act outside a PWM ON phase, during fault or hot water, with valves closed or summer simmer, with the flame off, inside the delay, without a flow temperature, or when heating is off (`SATcontrol.ino:1866-1879`).
7. The OFF phase sends `CS=10` (on a PIC gateway where the setpoint did not reach the boiler before, SAT sends the calculated setpoint instead, in the tick and when the frost guard goes off, TASK-3945, TASK-3979) and `CH=0` (`SATcontrol.ino:1831-1834`, `SATchEnable.h:96-102`).

**Flame already burning when SAT starts in PWM:** the 20 s hold counts from the flame-on that the first gated pass records. Inside it, with no stored hold value, the tick keeps the previous `CS`, which is the requested setpoint when SAT has sent none; after it the flow minus offset applies (`SATcontrol.ino:1355-1357`, `SATcontrol.ino:1820`, `SATcontrol.ino:1849-1857`, `SATcycles.ino:1077-1090`).

**Continuous mode:** before the flame the same hold applies; with no return temperature yet the request is sent instead, raised to the same lower limit (`SATcontrol.ino:2810-2817`); for `fModSupDelay` after an ignition it is kept (`SATcontrol.ino:2818-2822`); until 60 s after the ignition the setpoint is the higher of the requested setpoint and flow minus `fModSupOffset` (`SATcontrol.ino:2824-2830`, `SATcontrol.ino:988`); then the continuous formula applies. A 5 s refresh recomputes it while the flame is on (`SATcontrol.ino:1005`, `SATcontrol.ino:2843-2865`). A flame that already burned when SAT came on is not counted as an ignition (`SATcontrol.ino:9156`, `SATcontrol.ino:9162-9166`).

**Boiler without a return temperature:** at a CH ignition a flood alternates the hold `CS` and `PM=25` for `fModSupDelay`: `CS` on even seconds, `PM=25` on odd seconds (skipped while a `PM=` chain is busy). Then it sends the after-delay `CS`. It needs a command interface, not a PIC (`SATcontrol.ino:2023-2086`).

Suppression timeline. `T` is the flame edge of a central heating ignition, with overshoot protection on:

```
before T   PWM ON phase started, flame not lit: CS = return (or flow) + 18      SATcontrol.ino:1297-1303, 1840-1847
             return reads 0.0, not (yet) a no-return boiler: previous CS,       SATcontrol.ino:1845
             raised to max(cold setpoint, minimum start setpoint)               SATcontrol.ino:1332-1340
             no flow temperature: no phase start, continuous setpoint           SATcontrol.ino:1603-1612, 1822-1826
             no flame within 600 s: the ON timer runs anyway                    SATcontrol.ino:1747-1753
           continuous, flame not lit: same hold                                 SATcontrol.ino:2810-2817
T          flame edge seen on a pass; CH ignition time recorded                 SATcontrol.ino:9155-9166
             no return temperature: flood CS / PM=25 starts                     SATcontrol.ino:2037-2086
T .. T+20 s   hold kept (PWM and continuous)                                    SATcontrol.ino:1849-1853, 2818-2822
T+20 s on  PWM: CS = flow - 1.0, refreshed every 3 s until the ON phase ends    SATcontrol.ino:1855-1888
T+20..60 s continuous: CS = max(requested, flow - 1.0)                          SATcontrol.ino:2824-2830
T+60 s on  continuous: flow-offset formula, refreshed every 5 s                 SATcontrol.ino:2833-2865
ends       flame off                                                            SATcontrol.ino:1873, 9158
           PWM OFF phase: CS=10 (option A: the calculated setpoint), CH=0         SATcontrol.ino:1831-1834
           hot water or fault: the refresh stops                                SATcontrol.ino:1866-1879
```

#### Phase F: steady state, timers and triggers

| Timer or trigger | Period or delay | Does | Citation |
|---|---|---|---|
| Main loop pass | every iteration | `satControlLoop()` | `OTGW-firmware.ino:1450` |
| Control tick | `iControlInterval`, 30 s | tick body | `SATcontrol.ino:996`, `SATcontrol.ino:9207` |
| PID step | 60 s, plus the start-up step | integral, derivative, error; zone PIDs | `SATpid.ino:50`, `SATpid.ino:482-504` |
| Window statistics | 60 s | 4 h and 24 h statistics | `SATcontrol.ino:1001`, `SATcontrol.ino:9174-9177` |
| PWM suppression refresh | 3 s | `CS` in the ON phase | `SATcontrol.ino:1003`, `SATcontrol.ino:1863-1888` |
| Continuous refresh | 5 s | `CS` with flame on | `SATcontrol.ino:1005`, `SATcontrol.ino:2843-2865` |
| `CS` repeat | unchanged value again after 29 s on a send, 31 s by the resend | keep the override alive | `SATcontrol.ino:728-732`, `SATcontrol.ino:844-845` |
| Dropped `CS` retry | 5 s | resend | `SATcontrol.ino:833-839`, `SATcontrol.ino:638` |
| `MM`, `CH` | on change, or again after 59 s | repair | `SATcontrol.ino:788-789`, `SATcontrol.ino:809-810` |
| PIC `CS` keepalive | after 31 s, for `CS` of 8 or more | repeat last `CS` | `SATcontrol.ino:755-771` |
| Preset state save | checked every 1 s | write on change | `SATcontrol.ino:2348-2356` |
| PID save | at most once per 15 minutes and only on a change, on a full tick | state file | `satPidPeriodicSave()` |
| Energy save | 3600 s; estimate at each 0.1 kWh when a rated power is set | energy files | `SATcontrol.ino:6609-6620`, `SATcontrol.ino:4494` |

`MM` and the Immergas `TP=11:12` go together (`SATcontrol.ino:792-799`). See ADR-207 and ADR-235.

**Timer behaviour.** When the control timer fires, the next due time is now plus the interval (`safeTimers.h:229-231`). A due time more than 10 intervals in the past does not fire; it is moved to now plus the interval (`safeTimers.h:192-200`). A due time set to "now" fires in the same pass (`safeTimers.h:192`).

**What triggers a tick:** the control timer (`SATcontrol.ino:9207`), which the takeover and the return of the flow temperature set due at once (`SATcontrol.ino:4983`, `SATcontrol.ino:4996`). The return of the OpenTherm link or of the outside temperature does not: the tick comes at its normal due time when that lies ahead, at once when the timer is at most 10 intervals overdue, else one interval later (`SATcontrol.ino:4789-4792`, `SATcontrol.ino:4934-4938`, `safeTimers.h:192-200`).

**Target temperature change.** A real change (0.05 or more) clamps to 5 to 30 °C, clears an active preset or window switch, and resets the PID integral, raw derivative and zone integrals on the next pass (`settingStuff.ino:1442-1447`, `SATtypes.h:515`, `SATcontrol.ino:3946-3951`, `SATpid.ino:183-192`). The handler does not make the control timer due (`settingStuff.ino:1433-1449`). A target that equals a preset value activates that preset (`SATcontrol.ino:4229-4234`).

**Interval change** restarts the control timer (`settingStuff.ino:1456-1458`).

**Enable and disable.**

- **Disable** (after setup): `satDisable()` (`settingStuff.ino:1396-1397`). It sets mode OFF, resets PWM and PID, saves the zeroed PID state (not in simulation, `SATcontrol.ino:4330`) and the energy totals, clears the curve recommendation data in memory, sends the hand-back, restores what SAT changed (`SH=`, `SW=`, `TC=0`), and resets the command cache (`SATcontrol.ino:4637-4716`, `SATcontrol.ino:909-915`). While a link, outside or flow hand-back stands, the hand-back is not sent a second time: only the restore of `SH=`, `SW=` and `TC=0` goes out (`SATcontrol.ino:4654`, `SATcontrol.ino:4691-4698`).
- **Enable at runtime:** the flag is stored, a safety trip is cleared and the control state reset is requested (`settingStuff.ino:1401-1408`). `initSAT()` is called from `setup()` only, so a runtime enable starts no `PM=` requests and no PWM restore (`OTGW-firmware.ino:777`, `settingStuff.ino:1401-1408`). The first tick sets CONTINUOUS (`SATcontrol.ino:9216-9217`). The control timer is only read by a pass that gets past the enabled gate (`SATcontrol.ino:9095-9109`, `SATcontrol.ino:9207`), so it fires at once when already due, or one interval later when its due time is more than 10 intervals old (`safeTimers.h:192-200`), unless the takeover of Phase E sets it due.
- **Disable and enable again in the same boot:** the restart decision and the takeover are one-time; once taken they do not run again (`SATcontrol.ino:4875`, `SATcontrol.ino:4994-4995`). The PID takes a new start-up step because the disable reset it (`SATcontrol.ino:4678`, `SATpid.ino:484-490`). The other gates apply as usual (`SATcontrol.ino:9135-9140`).
- **Follow thermostat at an enable:** the first enable that hears a thermostat can switch "follow thermostat" on once, and an enable with it on arms the adoption of the thermostat setpoint (`settingStuff.ino:1410-1428`).
- **Mode command:** `off` switches SAT off. Any other value is logged and ignored (`SATcontrol.ino:5041-5056`). SAT chooses continuous or PWM itself (ADR-305).

**MQTT fallback** (`SATcontrol.ino:8775-8805`): opt-in. When SAT is off, MQTT is enabled, was connected before and has been lost for more than 300 s, SAT takes over without changing the stored enable setting (`SATcontrol.ino:4615-4621`). It is lifted when MQTT returns or is switched off, the opt-in is off, or the user enables or disables SAT.

#### Phase G: boiler data updates (not a control tick)

- The main loop calls `satControlLoop()` before the background tasks that run OT-Direct, so a pass works with the data decoded before it (`OTGW-firmware.ino:1450`, `OTGW-firmware.ino:1462`).
- Decoded values are stored as they arrive: flow (MsgID 25) and return (MsgID 28) (`OTGW-Core.ino:5434`, `OTGW-Core.ino:5437`), the status bits (`OTGW-Core.ino:2707`, `OTGW-Core.ino:5588`), and the time of the last boiler reply (`OTGW-Core.ino:6730-6732`).
- New data does not make the control timer due by itself. A flame edge is handled on the pass that sees it (`SATcontrol.ino:9155-9167`), and a returning flow temperature makes the tick due (`SATcontrol.ino:4980-4983`).
- On a PIC board SAT asks for the flow temperature with `PM=25` when nothing else reads it, also while SAT is handed back for a missing flow (`SATcontrol.ino:2128-2150`, `SATcontrol.ino:4977`). Since 2.0.0-beta.1015 (after the pinned commit, ADR-383) OT-Direct in gateway mode reads it too, in the slot of a thermostat read that repeats (`otdRetSlotTaken()`).

#### Phase H: shutdown, disable and resume

- **Disable** hands the boiler back (unless a gate hand-back already stands) and saves a zeroed PID state (Phase F; `SATcontrol.ino:4677-4679`, `SATcontrol.ino:4691-4708`).
- **Safety trip** (5 ticks without a command interface) disables through `satDisable()` and stops later passes (`SATcontrol.ino:9703-9711`, `SATcontrol.ino:9123`). Enabling SAT again clears it (`settingStuff.ino:1401-1403`), and so does a restart (`SATcontrol.ino:7117`).
- **Flush** (REST or MQTT) resets the PID, saves the zeroed state and clears the cycle window (`SATcontrol.ino:5010-5017`, `restAPI.ino:1537-1539`, `MQTTstuff.ino:724-726`).
- **Filesystem update:** the update server writes the SAT state from memory back to the new filesystem, when that state was loaded before the update started; the PID state only when a room temperature has been seen (`OTGW-ModUpdateServer-esp32.h:921`, `SATcontrol.ino:4570-4578`).
- **Planned restart:** the settings and the PID state are saved and the file writer queue is emptied (`doRestart()`); other SAT state is not saved first. After the restart the files hold the last save.
- **Resume after a lost link, outside or flow temperature:** the command cache is reset and, when PWM was paused, it resumes (`SATcontrol.ino:4789-4791`, `SATcontrol.ino:4934-4942`, `SATcontrol.ino:4980-4986`, `SATcontrol.ino:9584-9586`).

#### Timeline

Times after a boot. `I` is the moment `initSAT()` runs; the time from power-on to `I` is not fixed.

```
I+0      initSAT: PID reset, restore files, PWM reset, mode OFF
         (PID file only when the clock is already set)                SATcontrol.ino:4379-4384
         if enabled: mode CONTINUOUS or PWM (saved flag)
         PM=3/15/48 requests (PIC: always; OT-Direct: if enabled)     SATcontrol.ino:7103-7152
I+...    passes: deferred PID restore once NTP is set                 SATcontrol.ino:9068-9072
         disabled: pending restore; frost guard after 60 s uptime      SATcontrol.ino:9098-9100, 3175-3176
I+60 s   boot silence ends (earlier on OT-Direct if the gateway       SATcontrol.ino:4837-4854
         sent a frame before I)
         link gate starts its 30 s window                             SATcontrol.ino:4764
         restart decision:                                            SATcontrol.ino:4875-4897
           restored PID file + fresh outside temp -> no hand-back
           otherwise                              -> CS=0, CH=1, MM=T
           push setpoint on                       -> TC=<target>
         no boiler reply yet -> wait (after 30 s: link lost)          SATcontrol.ino:4902, 4744
         no outside temp     -> hand-back, wait                       SATcontrol.ino:4907-4933
         flow stale          -> hand-back, wait                       SATcontrol.ino:4955-4978
           (no second send while the boot hand-back stands; else it
            also resets the PID in memory)                            SATcontrol.ino:4961-4963, 4678
           (never received: tolerated until I+360 s)
same pass, once all gates open:
         PID start-up step                                            SATcontrol.ino:9202
         first tick: CS, MM, CH (all sent, cache is empty)            SATcontrol.ino:9207, 9690-9694
then     tick every 30 s, PID step every 60 s

Branch: boot with SAT off, enabled later
boot     PIC: PM= requests; pending restore; frost guard after 60 s uptime    SATcontrol.ino:7098-7101, 9098-9100, 3175-3186
enable   flag stored, trip cleared, control reset requested                   settingStuff.ino:1401-1408
         (next pass zeroes the restored integral and raw derivative)          SATcontrol.ino:9059, 3946-3951
next     pass: boot silence already over; restart decision runs now           SATcontrol.ino:4875-4893
         first tick sets CONTINUOUS                                           SATcontrol.ino:9216-9217

Branch: boiler link lost and recovered
+30 s    without boiler reply: hand-back CS=0, CH=1, MM=T, PWM paused         SATcontrol.ino:4744, 4779-4785
         every pass stops                                                     SATcontrol.ino:4795
reply    command cache reset; the gates below the link gate run again         SATcontrol.ino:4789-4793
         next due tick sends CS, MM, CH                                       SATcontrol.ino:9207, 9688-9694
```

<a id="s1-formulas"></a>

### Formulas

**Effective target** (`SATcontrol.ino:8843-8848`): `fTargetTemp`, plus `fPvBoostAppliedC` while PV boost is active.

**Heating curve** (`SATcontrol.ino:1026-1038`, base offsets `SATcontrol.ino:135-137`): see [heating curve](#s3).

```
curve = 4*(target - 20) + 0.03*(outside - 20)^2 - 0.4*(outside - 20)
setpoint from base offset (20.0 underfloor, 27.2 otherwise) and coefficient
```

**PID** (`SATpid.ino:261-274`, `SATpid.ino:305`, `SATpid.ino:466`): `kp = 2.0 * curve / divisor` (4 underfloor, 3 otherwise), `ki = kp / 8400`, `kd = 0.04 * 8400 * kp`, output `= curve + P + I + D` rounded to 1 decimal.

**Room filter** (`SATcontrol.ino:8832-8836`): `alpha = dt / (45 + dt)`, `filtered += alpha * (raw - filtered)`.

**Outside temperature guard** (`SATcontrol.ino:8851-8855`): a value outside -40 to 50 is replaced by 10.

**Effective maximum** (`SATcontrol.ino:434-447`, `SATcontrol.ino:362-377`):

```
max = boiler MaxTSet, or 75 when below 30
max = min(max, system value (user choice, else 62 radiators, 50 underfloor, 40 heat pump), hard cap 80 / 50)
without a user choice: also min(max, fMaxSetpoint)
```

**Cold cutoff and CH** (`SATcontrol.ino:9508`, `SATcontrol.ino:9694`, `SATchEnable.h:96-102`): cut at or below the cold setpoint (28.2 radiators, 22.0 underfloor); heating resumes above cold plus 0.5 (radiators) or above cold (underfloor). `CH=0` when the cutoff is in force, the tolerance band paused heating, or PWM drives `CS` in its OFF phase.

**Continuous setpoint** (`SATcontrol.ino:2765-2792`):

```
flame off, flow <= 0 or > 100, or flow <= requested: requested
else floor = flow - fFlowOffset
  requested > previous CS: max(requested, floor)
  else:                    max(requested, min(floor, previous CS))
```

**Modulation** (`SATcontrol.ino:563-572`): continuous uses `iMaxRelModulation`; PWM uses 0, or the maximum for heat pump and hybrid. A heat pump or hybrid never gets 0 (100 instead), and a manufacturer quirk sets a minimum of 10.

<a id="s1-constants-and-defaults"></a>

### Constants and defaults

| Name | Value | Citation |
|---|---|---|
| `bEnabled` | false | `SATtypes.h:571` |
| `fTargetTemp` | 20.0 °C | `SATtypes.h:575` |
| `fHeatingCurveCoeff` | 2.0 | `SATtypes.h:576` |
| `iControlInterval` | 30 s (10 to 300) | `SATtypes.h:577`, `settingStuff.ino:1457` |
| Boot silence | 60 s | `SATcontrol.ino:4831` |
| Longest wait for NTP at the restart decision | 60 s | `SATcontrol.ino:4818` |
| OpenTherm link lost | 30 s | `SATcontrol.ino:4744` |
| Outside temperature valid | 3600 s | `SATcontrol.ino:3256` |
| Flow valid / never-received grace | 60 s / 360 s | `SATcontrol.ino:3377`, `SATcontrol.ino:3381` |
| Return valid | 300 s | `SATcontrol.ino:3382` |
| PID step | 60 s | `SATpid.ino:22`, `SATpid.ino:50` |
| Deadband | 0.1 °C | `SATtypes.h:508` |
| Room filter time constant | 45 s | `SATcontrol.ino:8822` |
| Valid room temperature | -10 to 50 °C | `SATcontrol.ino:2874` |
| Minimum setpoint | 10.0 °C | `SATcontrol.ino:140` |
| Cold setpoint radiators / underfloor | 28.2 / 22.0 °C | `SATcontrol.ino:141-142` |
| Cold hysteresis radiators / underfloor | 0.5 / 0.0 °C | `SATcontrol.ino:143-144` |
| `fModSupDelay` / `fModSupOffset` | 20 s / 1.0 °C | `SATtypes.h:589-590` |
| `fFlameOffOffset` | 18.0 °C | `SATtypes.h:602` |
| `fMinStartSetpoint` | 22 °C | `SATtypes.h:568`, `SATtypes.h:593` |
| `fFlowOffset` | 2.0 °C | `SATtypes.h:606` |
| `fPwmSwitchMargin` | 3.0 °C | `SATtypes.h:588` |
| `iMaxRelModulation` | 100 % | `SATtypes.h:585` |
| `fMaxSetpoint` | 65 °C | `SATtypes.h:650` |
| `iSensorMaxAgeS` | 300 s | `SATtypes.h:651` |
| `bDhwEnabled`, `bPushSetpoint`, `bMqttFallback`, `bFireplaceMode` | false | `SATtypes.h:594-601` |
| PWM wait for ignition | 600 s | `SATcontrol.ino:1279` |
| Command interface failures before trip | 5 ticks | `SATcontrol.ino:155` |

<a id="s1-state-kept-between-passes"></a>

### State kept between passes

| State | At start | Survives a restart | Citation |
|---|---|---|---|
| Settings | file or defaults | yes | `OTGW-firmware.ino:563` |
| PID integral, raw derivative, last error, last room value, derivative time | 0, then restored | yes | `SATcontrol.ino:4308-4343` |
| Last outside temperature | restored when under 1 h | yes (same file) | `SATcontrol.ino:4336`, `SATcontrol.ino:4387-4395` |
| PWM flag (PWM or not) | read at enable in `initSAT()` | yes | `SATcontrol.ino:4447-4463` |
| Preset state | restored | yes | `SATcontrol.ino:2313-2325` |
| Energy, curve data, self-tune window | restored | yes | `SATcontrol.ino:7108-7111`, `SATcontrol.ino:8149-8157` |
| Pre-SAT `SH=` / `SW=` values | from settings | yes | `SATcontrol.ino:873-880`, `SATcontrol.ino:4596-4602` |
| Control mode | OFF | only the PWM flag | `SATcontrol.ino:7116` |
| PWM phase and hold | cleared | no | `SATcontrol.ino:1894-1913` |
| Command cache | invalid | no | `SATcontrol.ino:672-682` |
| Cycle tracker and counters | empty | no | `SATcycles.ino:320-376` |
| Room filter | not seeded, also not reset by a disable | no | `SATcontrol.ino:8823-8831` |
| Cold cutoff and tolerance band latches | not cut, demand on | no | `SATcontrol.ino:9214-9222`, `SATcontrol.ino:9508` |
| Safety trip | false | no | `SATcontrol.ino:7117` |

The PID state file is written on a full tick at most once per 15 minutes and only when a stored value changed (`satPidPeriodicSave()`), by `satDisable()`, by a flush, and by `satPidSaveForRestart()` at a planned restart and around a filesystem update (`SATcontrol.ino:4679`, `SATcontrol.ino:5010-5017`). The periodic save and the save for a restart need a room temperature that has been seen, a set clock, and a saved state that was read back: before that they would overwrite a good file. What counts as a change: the integral, both derivatives, the last error and whether one is held, the last room temperature and the moment it appeared, and the outside temperature (2 decimals). The save time does not count. An outside temperature that stays equal is saved again when its measurement is 30 minutes newer than the saved one, because a restart takes it for 1 hour only. It is not written in simulation (`SATcontrol.ino:4330`). An ordinary restart saves the PID state, but no other SAT state, before it empties the writer queue (`doRestart()`).

<a id="s1-outputs-to-the-boiler-to-mqtt"></a>

### Outputs (to the boiler, to MQTT)

**To the boiler**, in start-up order:

| When | Command | Citation |
|---|---|---|
| `initSAT()` | `PM=3`, `PM=15`, `PM=48` | `SATcontrol.ino:7152` |
| SAT off at boot with a pending restore | `SH=`, `SW=` or `TC=0` restore | `SATcontrol.ino:4606-4613` |
| Restart decision, state not valid | `CS=0`, `CH=1`, `MM=T` | `SATcontrol.ino:4886-4892` |
| Restart decision, push setpoint on | `TC=<target>` | `SATcontrol.ino:4897` |
| Gate hand-backs (link, outside, flow) | `CS=0`, `CH=1`, `MM=T` | `SATcontrol.ino:4785`, `SATcontrol.ino:4918`, `SATcontrol.ino:4963` |
| User-chosen maximum flow setpoint | `SH=` on change and after a restart or hand-back | `SATcontrol.ino:411-431` |
| DHW control on | `SW=` on change and after a restart or hand-back | `SATcontrol.ino:8879-8894` |
| PIC board, boiler quirk or no return temperature for 300 s | `MI=500` once per boot | `SATcontrol.ino:2095-2108`, `SATcontrol.ino:2092` |
| PIC board, flow or return not read | `PM=25`, `PM=28` | `SATcontrol.ino:2128-2170`, `SATcontrol.ino:9145` |
| Each full tick | `CS`, `MM`, `CH` (send rules in Phase F), `TC` on target change | `SATcontrol.ino:9688-9701`, `SATcontrol.ino:940-955` |
| Disable, safety trip, fallback lift | hand-back plus restore; restore only while a gate hand-back stands | `SATcontrol.ino:4691-4708`, `SATcontrol.ino:9709`, `SATcontrol.ino:8798-8800` |
| SAT off or handed back for outside or flow, nobody asks for heat (a thermostat may be connected), room at or below 6 °C | frost guard `CS=30.0`, `CH=1` (not in the first 60 s of uptime) | `SATcontrol.ino:3080-3087`, `SATcontrol.ino:3164-3211`, `SATcontrol.ino:3039-3041` |
| SAT in control and asks for no heat (cold cutoff, tolerance band, summer mode, valves closed), room at or below 6 °C | SAT sends `CS=30.0` (or its own higher value), `CH=1` until 7 °C | `satFrostLifts()`, `satFrostLiftCS()` in `SATcontrol.ino` |

**To MQTT:** core state topics on every pass, on change, while MQTT is connected (`SATcontrol.ino:5785-5824`); the full SAT set on ticks and early tick returns (`SATcontrol.ino:9268`, `SATcontrol.ino:9759`).

<a id="s1-edge-cases"></a>

### Edge cases

1. **SAT disabled at boot.** No `CS`, `CH` or `MM` from the start-up sequence; the [frost guard](#s8) can send `CS=30.0` and `CH=1` after 60 s of uptime (`SATcontrol.ino:3175-3186`). A PIC board still gets the `PM=` requests (`SATcontrol.ino:7098-7101`). A pending restore is sent (`SATcontrol.ino:9098-9100`).
2. **No NTP.** The PID state is not restored, so the state counts as not valid and SAT hands back (`SATcontrol.ino:4380-4383`, `SATcontrol.ino:4879`). A restore that arrives later still loads the values (`SATcontrol.ino:9069-9071`); it overwrites the live integral and raw derivative (`SATpid.ino:126-137`).
3. **No PID file** (first boot): hand-back, then takeover when the boiler, outside and flow gates open (`SATcontrol.ino:4354`, `SATcontrol.ino:4879-4892`).
4. **Old PID file.** Restored whatever its age (`SATcontrol.ino:4396-4412`).
5. **Boiler silent after boot.** After the 30 s link window SAT runs `satDisable()`, which also resets the PID in memory and the curve recommendation data (`SATcontrol.ino:4779-4785`, `SATcontrol.ino:4678`, `SATcontrol.ino:4682`). With no room temperature seen yet the PID file is not rewritten (`SATcontrol.ino:4784`), but the restored values are not read again in this boot after the one deferred retry (`SATcontrol.ino:9069-9071`).
6. **No room temperature.** SAT heats on the heating curve; a lost room temperature does not trip (`SATcontrol.ino:9289-9303`, `SATcontrol.ino:9452-9453`).
7. **No outside temperature.** SAT does not control; it hands back and waits (`SATcontrol.ino:4907-4933`).
8. **No command interface.** A not-valid restart decision waits for one (`SATcontrol.ino:4880`). On the tick, five failures trip the safety (`SATcontrol.ino:9703-9711`).
9. **Flame already burning when SAT starts.** The first gated pass records a flame-on there (`SATcontrol.ino:9155-9161`, `SATcycles.ino:1077-1090`); it is not treated as a CH ignition (`SATcontrol.ino:9162-9166`). The PWM hold time still counts from that pass (`SATcontrol.ino:1355-1357`).
10. **Hot water at the first tick.** Only `MM=` is sent (`SATcontrol.ino:9238-9269`).
11. **Flash running.** The main loop does not call `satControlLoop()` (`OTGW-firmware.ino:1413`, `OTGW-firmware.ino:1450`).
12. **SAT enabled after a boot with SAT off.** The restart decision runs then; the saved PWM flag is not restored (`SATcontrol.ino:4875-4893`, `SATcontrol.ino:7139-7141`). The restored PID integral and raw derivative are zeroed by the enable (`settingStuff.ino:1406-1408`, `SATcontrol.ino:3946-3951`).
13. **Restored state valid, but the flow temperature is stale at the first pass** (and not covered by the 360 s grace). The hand-back resets the restored PID in memory; the file stays (`SATcontrol.ino:4883-4885`, `SATcontrol.ino:4955-4966`, `SATcontrol.ino:4678`).

<a id="s1-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. **Time from power-on to `initSAT()`** and the main loop rate are not fixed by the code.
2. **What the boiler or PIC does** between the restart and the first SAT command is outside this code.
3. **Outside temperature that is not a number:** the range guard does not catch it (`SATcontrol.ino:8853`). Whether a source can deliver it was not traced.
4. **Effect of `PM=3`, `PM=15`, `PM=48`, `PM=25`, `PM=28` and `MI=500`** inside the PIC or boiler is outside the SAT code.

---

<a id="s2"></a>
## PID controller (OTGW firmware, as implemented)

Source: OTGW-firmware, branch `dev`, commit `3e6b7e4b6` (2.0.0-beta.895). Bare file names are relative to `src/OTGW-firmware/`; paths that start with `src/libraries/` are relative to the repository root. This section describes what the firmware does, not what it should do.

<a id="s2-purpose"></a>

### Purpose

The PID controller turns the room temperature error into a correction on top of the heating curve. Its output is a flow temperature request in degrees: `output = heatingCurveValue + P + I + D`, rounded to 1 decimal (SATpid.ino:464-468). The control tick reads that output (SATcontrol.ino:9452-9453), passes it through the zone, solar offset and clamp steps (SATcontrol.ino:9460-9506) and uses the result to build the control setpoint for the boiler (SATcontrol.ino:9598-9624).

There is one main PID. Its state is held in file-level static variables (SATpid.ino:35-69). There is also a simpler PID per zone (extra room), for up to 4 zones (SATcontrol.ino:3955, SATcontrol.ino:4053-4112). The zone count is the number of extra rooms next to the main room, default 0 (SATtypes.h:661), range 0 to 4 (settingStuff.ino:1598-1601). A settings file from before this key existed keeps 1 (settingStuff.ino:818-827). Each zone computes its own heating curve from the zone setpoint and the shared outside temperature (SATcontrol.ino:4058, SATcontrol.ino:4089-4090).

The decisions behind the PID are recorded in ADR-197 (PID), ADR-204 (reset triggers) and ADR-259 (integral outside the deadband). The gain formulas, the rounding and the save and restore behaviour below differ from the text of ADR-197. The gains follow later register entries 666, 477 and 480, the rounding entries 482 and 490.

<a id="s2-inputs"></a>

### Inputs

| Input | Where it comes from | Citation |
|---|---|---|
| Room setpoint (effective target) | `settings.sat.fTargetTemp`, plus the PV boost while it is active | SATcontrol.ino:8843-8849 |
| Room temperature | `satGetRoomTemp()`. In simulation the simulated value. Otherwise: the chosen primary source first, then pinned BLE sensor, area average and external (MQTT/REST) sensor, then the thermostat (MsgID 24). A thermostat chosen as primary with a fresh reading skips the other sources. During an MQTT takeover a thermostat reading below -10 or above 50 is replaced by an estimate, if an earlier room temperature is known. A missing or stale thermostat reading is NaN, gets no estimate and gives none | SATcontrol.ino:2908-2916, SATcontrol.ino:2933-3017 |
| Usable room temperature | Not NaN, from -10 to 50, and fireplace mode off | SATcontrol.ino:2872-2883 |
| Room temperature filter | Time-based exponential average with a time constant of 45 s; the first reading seeds it. The PID step and the control tick share it | SATcontrol.ino:8820-8840, SATcontrol.ino:8864, SATcontrol.ino:9308-9311 |
| Room temperature change time | Not taken from the sensor. The firmware stamps the tick or step time when the filtered value differs by 0.001 or more from the last one seen | SATpid.ino:387-393, SATcontrol.ino:9310 |
| Heating curve value | `satCalcHeatingCurve(effective target, outside temperature)` | SATcontrol.ino:1026-1046, SATcontrol.ino:8865-8866, SATcontrol.ino:9445 |
| Outside temperature | In simulation the simulated value. Otherwise the first that applies: external push, MsgID 27 other than 0.0, weather service, MsgID 27 equal to 0.0, value restored from flash. Each must be younger than 1 h. With none, the raw MsgID 27 value is returned and marked invalid. A value outside -40 to 50 is replaced by 10.0 | SATcontrol.ino:3256, SATcontrol.ino:3283-3305, SATcontrol.ino:8851-8855 |
| Heating system | The setting; AUTO (the default) counts as radiators | SATcontrol.ino:301-308, SATtypes.h:572 |
| Heating curve coefficient | `settings.sat.fHeatingCurveCoeff`. It reaches the PID through the curve value only | SATcontrol.ino:1029-1037, SATpid.ino:267 |
| Deadband | Constant 0.1 degrees | SATtypes.h:508, SATpid.ino:283, SATpid.ino:324 |
| Integral freeze | Solar gain active and `bSolarFreezeIntegral` on | SATpid.ino:289 |

The flow temperature is not an input of the PID step (SATpid.ino:401).

The heating curve self-tune (on by default) can change the coefficient through the normal setting path (SATtypes.h:599, SATcontrol.ino:8183-8190). A coefficient change does not reset the PID (settingStuff.ino:1450-1455).

<a id="s2-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

**A. Creation**

1. The PID state is a set of static variables with initial values. The start-up step is pending, the D term is held back for the first output, and no room temperature has been seen (SATpid.ino:35-58).
2. The PID has its own 60 s timer, which skips missed ticks (SATpid.ino:50).

**B. Start-up (boot)**

1. `setup()` calls `initSAT()` (OTGW-firmware.ino:777). It first calls `satPidReset()` (SATcontrol.ino:7105). The reset sets error, integral, raw derivative, last room temperature and last curve value to 0, stamps the derivative time with `millis()`, marks the PID as not initialised, arms the start-up step and the first-output rule, and zeroes the published P, I, D, output, gains and raw derivative (SATpid.ino:195-218).
2. `initSAT()` then tries to restore the saved PID state (SATcontrol.ino:7107, SATcontrol.ino:4351-4413):
   - No file: nothing is restored (SATcontrol.ino:4353-4354).
   - Clock below 1000000 (not set): nothing is restored, and the result is "wait for NTP" (SATcontrol.ino:4379-4384).
   - No time stamp in the file: nothing is restored (SATcontrol.ino:4396-4399). There is no age limit (register entry 74).
   - Otherwise the integral and raw derivative are loaded into the PID, and the saved D and error into the published values (SATcontrol.ino:4401-4405). The restore also arms D = 0 for the next output (SATpid.ino:126-137).
   - The last error, last room temperature and derivative time are restored too, as long as no live step has run. With a saved temperature and derivative time the PID counts as initialised (SATpid.ino:168-177, SATcontrol.ino:4406-4409).
3. `initSAT()` sends no control setpoint. It notes the start time and sets the control timer to the configured interval (SATcontrol.ino:7128-7137).
4. `loop()` calls `satControlLoop()` (OTGW-firmware.ino:1450), which calls `satControlLoopRun()` (SATcontrol.ino:8908). On the first pass on which the clock is synced by NTP, the restore runs once more (SATcontrol.ino:9068-9072). This sits before the check whether SAT is enabled (SATcontrol.ino:9095).
   A boot subtlety: `settings.ini` is read before `initSAT()` (OTGW-firmware.ino:563, OTGW-firmware.ino:777). A stored target that differs from the default 20.0 by 0.0495 or more requests a partial reset while the file loads (settingStuff.ino:1441-1446). The request is only cleared when the loop applies it (SATcontrol.ino:3946-3950). So the integral and raw derivative restored at `initSAT()` are set to 0 again on the first loop pass (SATcontrol.ino:9059), before the retry of step 4 (SATcontrol.ino:9069-9071). In that case the retry after NTP sync is the restore that lasts.
5. With SAT enabled, the first 60 s after boot end every pass early, so no PID step runs (SATcontrol.ino:4831, SATcontrol.ino:4846-4854, SATcontrol.ino:9135). The 60 s start at `initSAT()`, or on OT-Direct hardware at the gateway's first own frame if that was earlier (SATcontrol.ino:4837-4843).
6. After that, further gates can still end the pass before the PID: a lost OpenTherm link (SATcontrol.ino:9137), and the restart step, which covers the boot decision, the wait for a first boiler reply, the outside temperature and the flow temperature (SATcontrol.ino:9140, SATcontrol.ino:4872-5004).
7. **First PID step.** On the first pass through all gates, `satPidService()` sees the pending start-up step, takes it at once and restarts the 60 s timer (SATcontrol.ino:9202, SATpid.ino:482-490):
   - With a usable room temperature it runs a full step (SATpid.ino:501). If the PID is not initialised, the step first sets last error, last temperature, last curve value and derivative time from the live values (SATpid.ino:409-417).
   - Without one, the output is the heating curve only (SATpid.ino:502). A restored integral and raw derivative are kept (SATpid.ino:233-242). Each later loop pass looks again, and the first usable reading takes a step at once and restarts the timer (SATpid.ino:486, SATpid.ino:494-500, register entry 115).
8. On the takeover pass after boot the control tick is made due at once (SATcontrol.ino:4994-4998). The first output that contains the PID terms has D = 0 (SATpid.ino:456-457, register entry 95).

**Late NTP.** The retry in step 4 also runs when NTP arrives after PID steps have already been taken. It then overwrites the live integral and raw derivative with the file content and arms D = 0 once more; the last error, temperature and derivative time stay live if a room temperature has been seen (SATcontrol.ino:9069-9071, SATpid.ino:126-137, SATpid.ino:170). The file cannot hold a periodic save of this boot by then: that waits until the saved state was read back (`satPidClockReady()`).

**C. Stepping and reading**

The PID state is moved by `satPidService()`, every 60 s. The control tick (default 30 s, range 10 to 300 s) only reads the output (SATpid.ino:482-504, SATcontrol.ino:9452-9453, SATtypes.h:577, settingStuff.ino:1456-1458). The timer skips missed ticks, so a stalled loop gives one step, not a burst (SATpid.ino:50).

`satPidService()` is not reached, and the PID does not step, in these cases, in this order:

1. The MQTT takeover is being lifted and SAT is not enabled (SATcontrol.ino:9090, SATcontrol.ino:8798-8801).
2. SAT disabled (SATcontrol.ino:9095-9109). During a flash update `loop()` does not call `satControlLoop()` at all (OTGW-firmware.ino:1413, OTGW-firmware.ino:1450).
3. Safety trip latched (SATcontrol.ino:9123).
4. Boot silence (SATcontrol.ino:9135).
5. OpenTherm link lost: no boiler reply for 30 s (SATcontrol.ino:9137, SATcontrol.ino:4744-4796).
6. The restart, outside temperature or flow temperature gate holds SAT back (SATcontrol.ino:9140, SATcontrol.ino:4872-5004).

The service runs before the control tick timer test (SATcontrol.ino:9202, SATcontrol.ino:9207). So the PID keeps stepping (register entry 111) during these states, in which the tick itself returns early:

| Tick path | Citation |
|---|---|
| Hot water active | SATcontrol.ino:9238-9269 |
| Boiler fault bit set: `CS=10`, `CH=0` | SATcontrol.ino:9327-9339 |
| Summer simmer | SATcontrol.ino:9382-9395 |
| All valves closed | SATcontrol.ino:9399-9411 |

A missing room temperature is not a stop. The tick goes on with the heating curve only (SATcontrol.ino:9294-9303, SATcontrol.ino:9452-9453).

On a normal control tick:

1. Room, outside temperature and target are read (SATcontrol.ino:9281-9283).
2. The room temperature is filtered and its change time noted (SATcontrol.ino:9308-9311).
3. Window timer, pressure, sun elevation, solar gain and summer simmer are updated (SATcontrol.ino:9369-9381).
4. The effective target and the heating curve are computed, and the curve is stored in `state.sat.fHeatingCurveValue` (SATcontrol.ino:9440-9446).
5. `satPidOutput(curveValue)` builds the output, or `satPidCurveOnly(curveValue)` when there is no usable room temperature (SATcontrol.ino:9452-9453).

One PID step (`satPidStep()`) does, in order:

1. `error = target - room`, rounded to 3 decimals. Positive means the room is too cold (SATpid.ino:403, SATpid.ino:76-79).
2. Note the change time of the room temperature and mark that a room temperature has been seen (SATpid.ino:404-407).
3. Initialise, if needed (SATpid.ino:409-417).
4. Compute the gains from the current curve value (SATpid.ino:420).
5. Update the integral, section E (SATpid.ino:423).
6. Update the derivative, section D (SATpid.ino:426).
7. Store error, integral, raw derivative, room temperature and curve value (SATpid.ino:428-436).

There is no minimum time gate and no unchanged-error gate in the step (SATpid.ino:401-437).

The zone PIDs take their step in the same pass, after the main step (SATpid.ino:503, SATcontrol.ino:4085-4091).

**D. Derivative update**, in the order the code checks (SATpid.ino:322-381):

1. Error inside the deadband (`|error| <= 0.1`): the derivative time is set to the last change time. The raw derivative keeps its value (SATpid.ino:334-338, register entry 28).
2. `tempDelta = roomTemp - room temperature of the previous step` (SATpid.ino:345, SATpid.ino:435, register entry 77).
3. `tempDelta` exactly 0: the derivative time is updated, nothing else (SATpid.ino:346-349).
4. `deltaTime = (change time - derivative time) / 1000` seconds. If `deltaTime <= 60`, stop. The derivative time stays; the previous temperature still moves on at the end of the step (SATpid.ino:351-355, SATpid.ino:435).
5. `rawDeriv = -tempDelta / deltaTime`. A rising room gives a negative value (SATpid.ino:359).
6. `|rawDeriv| >= 5.0`: clamp to plus or minus 5.0, store without filtering, stop (SATpid.ino:362-368).
7. Otherwise `alpha = deltaTime / (60 + deltaTime)`, `filtered = alpha * rawDeriv + (1 - alpha) * previous`, clamped to plus or minus 5.0 (SATpid.ino:372-380).

**E. Integral update** (SATpid.ino:281-314):

1. Solar gain active and freeze on: nothing changes, inside or outside the deadband (SATpid.ino:289).
2. `|error| > 0.1`: on the step on which the error leaves the deadband, the integral is multiplied by 0.5. While the error stays outside, it is held (SATpid.ino:294-298, register entries 329 and 333, ADR-259).
3. Otherwise: `integral += Ki * error * 60`, continuing from the held value. The 60 is a constant (SATpid.ino:303-305, SATpid.ino:22).
4. The integral is then clamped to plus or minus the curve value. This is the only bound, and it is applied only on an in-band step (SATpid.ino:311-312).

A Ki that rounds to 0 adds nothing; the clamp still applies (SATpid.ino:300-305).

**F. Between PID steps**

The output is computed on every control tick from the current curve: Kp and Kd are recomputed from it, while error, integral and raw derivative are the held values (SATpid.ino:445-468, register entry 28). So a change of target or outside temperature reaches the output on the next tick. A new room temperature reaches P, I and D only at the next step.

When the room temperature is lost during operation, the next call of `satPidCurveOnly()` sets the integral, raw derivative, P, I, D and published error to 0 and marks that no error is held (SATpid.ino:233-249). When the reading returns, there is no immediate step, because a room temperature has been seen before. The output stays on the curve until the next 60 s step (SATpid.ino:453, SATpid.ino:486).

**G. From PID output to requested setpoint** (SATcontrol.ino:9452-9506)

1. `pidOutput` is the PID output (SATcontrol.ino:9452-9453).
2. Zones are folded in (SATcontrol.ino:9460-9474), see "Zone aggregation".
3. Solar gain active and enabled, and heating mode not ECO: `fSolarSetpointOffset` is subtracted (SATcontrol.ino:9489-9491, register entry 118).
4. The value is clamped to [10.0, effective maximum] (SATcontrol.ino:9495-9505) and stored as the requested setpoint (SATcontrol.ino:9506).

The effective maximum is built as follows (SATcontrol.ino:434-446):

- the boiler's MaxTSet, or 75 when that is below 30;
- capped by the SAT maximum flow setpoint: the user's choice, or a default of 62 (radiators) or 50 (underfloor), fitted into the boiler's MsgID 49 bounds (20 to 80 without them) and capped at 80 or 50 (SATcontrol.ino:341-346, SATcontrol.ino:362-375);
- for a heat pump source without a chosen value, capped at 40 (SATcontrol.ino:379-386);
- capped at the hard maximum, 80 (radiators) or 50 (underfloor) (SATcontrol.ino:440-442);
- while the user has not chosen a value, also capped at the global maximum, default 65 (SATcontrol.ino:443-444, SATcontrol.ino:350-355).

What happens next belongs to the heating control and PWM sections. In short: a request at the maximum switches PWM to continuous (SATcontrol.ino:9554-9558), the PWM or continuous rule produces the control setpoint (SATcontrol.ino:9600-9610), which is clamped again (SATcontrol.ino:9613-9614), and the cold cutoff can replace it with 10.0 (SATcontrol.ino:9643-9658). The cold setpoint is 28.2 (radiators) or 22.0 (underfloor); radiators have 0.5 degrees of hysteresis, underfloor none (SATcontrol.ino:141-144, SATcontrol.ino:509-512, SATcontrol.ino:9508). A heat pump or hybrid can hold the effect of the cutoff until the flame has burned its minimum time (SATcontrol.ino:9511, SATcontrol.ino:325-329, ADR-350).

The heating mode (0 comfort, 1 ECO) changes this path in three places: ECO skips the zone aggregation (SATcontrol.ino:4135), limits the tolerance band input to the main room (SATcontrol.ino:9477-9478) and takes no solar offset (SATcontrol.ino:9489).

<a id="s2-formulas"></a>

### Formulas

**Error** (SATpid.ino:76-79): `error = roundf((target - room) * 1000) / 1000`.

**Heating curve** (SATcontrol.ino:1026-1045):

- `shape = 4 * (target - 20) + 0.03 * (outside - 20)^2 - 0.4 * (outside - 20)`
- `curveValue = base + (coeff / 4) * shape`, rounded to 0.1
- `base` is 20.0 for underfloor and 27.2 for radiators (SATcontrol.ino:135-136, SATcontrol.ino:455-460)

In the rest of this section `curveValue` is this full flow temperature, base included.

**Gains** (SATpid.ino:261-274):

- `divisor = 4` for underfloor, otherwise 3
- `Kp = round6(2.0 * curveValue / divisor)` (register entry 666; SATtypes.h:512)
- `Ki = round6(Kp / 8400)` (register entry 482)
- `Kd = round6(0.04 * 8400 * Kp)`, which is `336 * Kp` (register entries 477 and 480)

The gains are always automatic (SATpid.ino:261-274).

**Terms** (SATpid.ino:445-468):

- `P = round3(Kp * held error)`
- `I = round3(integral)`
- `D = round3(Kd * raw derivative)`, 0 on the first output with PID terms after a reset or restore
- `output = round1(curveValue + P + I + D)`
- With no held error: `P = I = D = 0` in the output

Rounding sends exact ties to the even digit (SATpid.ino:95-112). The held integral and raw derivative are not rounded; only the published values and the terms are (SATpid.ino:429-430, SATpid.ino:455-462, register entry 490).

**Integral** (SATpid.ino:289-312):

- frozen: unchanged
- `|error| > 0.1`: `integral = 0.5 * integral` once on leaving the band, then unchanged
- else: `integral = clamp(integral + Ki * error * 60, -curveValue, +curveValue)`

**Derivative** (SATpid.ino:345-380): see section D.

**Zone PID** (SATcontrol.ino:4038-4112), per zone:

- `curveValue` from the zone setpoint and the outside temperature
- `Kp = round6(2.0 * curveValue / divisor)` with the same divisors, `Ki = round6(Kp / 8400)` (register entries 668, 670, 671)
- the same deadband rule as the main integral: add and clamp inside, halve once on leaving, then hold
- `output = curveValue + Kp * held error + integral`, clamped to [10.0, SAT maximum flow setpoint]; no derivative term
- the integral step runs on the 60 s timer; the output is computed on the control tick
- before its first step a usable zone has held error 0 and integral 0, so its output is its curve value (SATtypes.h:137-141)
- the zone PID has no solar freeze

A zone is usable when room temperature and setpoint have been received, the last update is not older than the zone timeout, the room is within -10 to 50, the setpoint within 5 to 30, and the zone is not flagged off (SATcontrol.ino:4027-4036). The values arrive over MQTT as `sat/zone/<n>/room_temp` and `sat/zone/<n>/setpoint` (MQTTstuff.ino:1036-1046).

**Zone aggregation** (SATcontrol.ino:4131-4181):

- ECO: the main PID output is used unchanged.
- A zone counts when it is usable and its output is above the cold setpoint.
- Sort the counted outputs; `baseline = sorted[int(N * 0.75)]`, clamped to N - 1.
- `chosen = min(highest, baseline + 5.0)`, rounded to 1 decimal. With no counted zone, 10.0.
- `requested = max(main PID output, chosen)`.
- Overshoot cap: each counted zone more than 0.3 above its setpoint gives `cold + 10 - 4 * (room - setpoint)`. The lowest wins, is floored at the cold setpoint and rounded to 1 decimal. Then `requested = min(requested, cap)`.
- Computed from the formula: with at most 4 zones, `int(N * 0.75)` always picks the highest output, so the 5.0 headroom never binds.

**Worked example** (computed from the formulas, not from a measurement). Radiators, coefficient 2.0, target 20, outside 0:

- `shape = 20.0`, `curveValue = 27.2 + 0.5 * 20 = 37.2`
- `Kp = 24.8`, `Ki = 0.002952`, `Kd = 8332.8`
- Error +0.5 with a fresh integral: `P = 12.4`, `I = 0`
- If the filtered room rose by 0.1 in one change over 600 s, from a raw derivative of 0: `alpha = 600/660`, raw derivative `-0.0001515`, `D = -1.263`
- `output = round1(37.2 + 12.4 + 0 - 1.263) = 48.3`
- Inside the band with error +0.05, each step adds about 0.0089 to the integral

With coefficient 1.5 and the same inputs, `curveValue = 34.7` and `Kp = 23.133333`.

<a id="s2-constants-and-defaults"></a>

### Constants and defaults

| Name | Value | Citation |
|---|---|---|
| PID interval (timer, integral step, derivative minimum interval and filter constant) | 60 s | SATpid.ino:50, SATpid.ino:22 |
| Deadband | 0.1 degrees | SATtypes.h:508 |
| Room temperature change threshold | 0.001 degrees | SATpid.ino:389 |
| Raw derivative cap | 5.0 degrees per s | SATpid.ino:24 |
| Kp factor | 2.0 | SATtypes.h:512 |
| Kp divisor, underfloor / radiators | 4 / 3 | SATpid.ino:32-33 |
| Ki divisor | 8400 | SATpid.ino:26 |
| Kd factor | 0.04 (times 8400 = 336) | SATpid.ino:29, SATpid.ino:269 |
| Rounding: gains / terms and raw derivative / output | 6 / 3 / 1 decimals | SATpid.ino:267-269, SATpid.ino:454-466 |
| Room filter time constant | 45 s | SATcontrol.ino:8822 |
| Heating curve coefficient default / range | 2.0 / 0.1 to 5.0 | SATtypes.h:576, settingStuff.ino:1452 |
| Heating curve base, underfloor / radiators | 20.0 / 27.2 | SATcontrol.ino:135-136 |
| Target temperature default / range | 20.0 / 5 to 30 | SATtypes.h:575, settingStuff.ino:1443 |
| Target change that counts | 0.0495 degrees or more | SATtypes.h:515 |
| Control interval default / range | 30 s / 10 to 300 s | SATtypes.h:577, settingStuff.ino:1457 |
| Minimum setpoint | 10.0 | SATcontrol.ino:140 |
| Cold setpoint, radiators / underfloor | 28.2 / 22.0 | SATcontrol.ino:141-142 |
| Global maximum setpoint default | 65.0 | SATtypes.h:650 |
| Solar gain enable / freeze integral defaults | off / on | SATtypes.h:637, SATtypes.h:657 |
| Solar setpoint offset default | 2.0 degrees | SATtypes.h:639 |
| Solar gain minimum rise rate / sun elevation defaults | 0.6 degrees per h / 12 degrees | SATtypes.h:638, SATtypes.h:640 |
| Solar gain on and off hold | 600 s | SATcontrol.ino:8688, SATcontrol.ino:8701 |
| External room sensor maximum age default | 300 s | SATtypes.h:651 |
| BLE and thermostat room stale limit | 300 s | SATcontrol.ino:153-154 |
| Outside temperature validity | 1 h | SATcontrol.ino:3256 |
| Boot silence | 60 s | SATcontrol.ino:4831 |
| PID state file | `/sat_pid_state.json` | SATcontrol.ino:4297 |
| PID state periodic save | 900 s, only on a change | `SAT_PID_SAVE_MS` |
| Zone count default / range | 0 / 0 to 4 | SATtypes.h:661, settingStuff.ino:1600 |
| Zone timeout default / range | 300 s / 30 to 3600 s | SATtypes.h:662, settingStuff.ino:1602 |
| Zone percentile / headroom | 0.75 / 5.0 | SATcontrol.ino:4140, SATcontrol.ino:4163 |
| Zone overshoot margin / cooling headroom / cooling slope | 0.3 / 10.0 / 4.0 | SATcontrol.ino:4137-4139 |

<a id="s2-state-kept-between-passes"></a>

### State kept between passes

| State | Meaning | Saved in the file | After `satPidReset()` | Citation |
|---|---|---|---|---|
| `_pid_integral` | Accumulated integral, Ki already applied | `i` | 0 | SATpid.ino:38, SATpid.ino:199 |
| `_pid_inBand` | Last integral update was inside the deadband | no (a restore sets it true) | true | SATpid.ino:39, SATpid.ino:130, SATpid.ino:200 |
| `_pid_rawDerivative` | Filtered temperature slope, negated | `rd` | 0 | SATpid.ino:40, SATpid.ino:201 |
| `_pid_lastError` | Held error; NaN means none, output is the curve | `err`, or `null` | 0 | SATpid.ino:36, SATpid.ino:197, SATcontrol.ino:4315 |
| `_pid_lastRoomTemp` | Temperature of the previous step | `lt` | 0 | SATpid.ino:41, SATcontrol.ino:4318-4320 |
| `_pid_lastDerivativeMs` | Start of `deltaTime` | `dts`, as wall-clock time | now | SATpid.ino:43, SATcontrol.ino:4319-4320 |
| `_pid_initialized` | Previous temperature and time are valid | implied by `lt` and `dts` | false | SATpid.ino:44, SATpid.ino:176 |
| `_pid_startupPending` | Next service call steps at once | no | true | SATpid.ino:52, SATpid.ino:206 |
| `_pid_firstOutputPending` | Next output with PID terms has D = 0 | no | true | SATpid.ino:55, SATpid.ino:207 |
| `_pid_roomSeen` | A usable room temperature has been seen | no | false | SATpid.ino:58, SATpid.ino:208 |
| `_pid_roomTempSeen`, `_pid_roomTempChangedMs` | Last room temperature and when it appeared | no | unchanged | SATpid.ino:68-69, SATpid.ino:387-393 |
| Zone `fPidIntegral`, `fPrevError`, `bPidInBand` | Per zone integral, held error, band flag | no | not touched by `satPidReset()` | SATtypes.h:137-148 |

The file also holds `d` (Kd times raw derivative), a time stamp `ts`, and the outside temperature with its measurement time (SATcontrol.ino:4316-4317, SATcontrol.ino:3336-3345). A restored `d` only fills the published D value until the next output (SATcontrol.ino:4401, SATpid.ino:459-461).

**When the state is saved.** Never during simulation (SATcontrol.ino:4330). The write is queued to the file writer task (SATcontrol.ino:4341). Saving itself does not wait for a synchronised clock: `ts` is whatever `time()` returns, and below 1000000 the last temperature, the derivative time and the outside temperature are left out (SATcontrol.ino:4332, SATcontrol.ino:4318, SATcontrol.ino:3339). Once the clock is set, a restore rejects an existing file only when its time stamp is missing or zero, so such a save with a non-zero stamp replaces the older file and is restored later (SATcontrol.ino:4379-4399). Only the hand-backs for a lost OpenTherm link, a missing outside temperature and a missing flow temperature require a synchronised clock before they save (SATcontrol.ino:4784, SATcontrol.ino:4917, SATcontrol.ino:4962).

- at the end of a full control tick when 15 minutes have passed since the last save, a stored value changed, the clock is set and a room temperature has been seen (`satPidPeriodicSave()`);
- at a planned restart, when the clock is set and a room temperature has been seen (`satPidSaveForRestart()`); not while a firmware or filesystem image is being written, and not when the largest free memory block is under 4096 bytes: the file on flash then stays as it is (`doRestart()`);
- in `satPersistAllToFs()`, used after a filesystem update, under the same conditions as a planned restart (SATcontrol.ino:4570-4573, OTGW-ModUpdateServer-esp32.h:921);
- by `satDisable()`, after its reset, when its caller asks for it (SATcontrol.ino:4678-4679);
- by the flush command, after its reset (SATcontrol.ino:5014-5015).

**When the state is restored.** At `initSAT()` (SATcontrol.ino:7107), once after NTP sync (SATcontrol.ino:9069-9071), and when a simulation run ends, after a reset (SATcontrol.ino:8940-8949).

**Full reset (`satPidReset()`).**

| Trigger | Saved afterwards | Citation |
|---|---|---|
| Boot | no; a restore follows | SATcontrol.ino:7105-7107 |
| `satDisable()`: SAT switched off, MQTT takeover lifted, safety trip | yes, submitted for saving | SATcontrol.ino:4678-4679, settingStuff.ino:1397, SATcontrol.ino:8799, SATcontrol.ino:9709, OTGW-firmware.h:578 |
| OpenTherm link lost | only with a room temperature seen and NTP synced | SATcontrol.ino:4784-4785 |
| Outside temperature or flow temperature hand-back (not repeated when the restart hand-back is still in force) | same condition | SATcontrol.ino:4916-4919, SATcontrol.ino:4961-4964 |
| Flush (`sat/flush`, `POST /api/v2/sat/flush`), also clears the cycle window | yes, zeros | SATcontrol.ino:5010-5018, MQTTstuff.ino:724-726, restAPI.ino:1536-1539 |
| End of simulation | no; a restore follows | SATcontrol.ino:8947-8948 |

**Partial reset (integral and raw derivative to 0, all zone integrals to 0).** The request only sets a flag; the loop task applies it at the start of the next pass. Timers, last error, last temperature and start-up flags stay (SATcontrol.ino:3939-3952, SATcontrol.ino:9059, SATpid.ino:183-192, ADR-204).

| Trigger | Citation |
|---|---|
| `reset_integral` over MQTT or either REST path | MQTTstuff.ino:723, restAPI.ino:1531-1534, restAPI.ino:1768-1771 |
| Target temperature really changes (settings, REST, MQTT, adopted thermostat setpoint) | settingStuff.ino:1442-1447, SATcontrol.ino:2467 |
| Preset change, or preset cleared back to the saved target, that changes the target | SATcontrol.ino:2411-2419, SATcontrol.ino:2425-2427 |
| Window open switch to the Activity preset, and the restore on close, that change the target | SATcontrol.ino:2710-2718, SATcontrol.ino:2738-2741 |
| SAT switched from off to on | settingStuff.ino:1406-1408 |
| `satDisable()` (for the zone integrals) | SATcontrol.ino:4677 |

The PV boost changes the effective target without any reset (SATcontrol.ino:8843-8849, SATcontrol.ino:3673-3752).

A changed zone setpoint resets the integral of that zone only; the first setpoint of a zone resets nothing (SATcontrol.ino:4006). An unusable zone has integral and held error set to 0 (SATcontrol.ino:4018-4024, SATcontrol.ino:4056, SATcontrol.ino:4102).

Window detection is off by default (SATcontrol.ino:2689, SATtypes.h:603).

**Solar gain**, which can freeze the integral, works like this (SATcontrol.ino:8622-8711). It needs a sun elevation not older than 1 h and at or above the minimum. It turns on after more than 600 s of: smoothed room rise rate above the threshold, low boiler output (flame off, or a reported modulation of 20 % or less) and valves open. It turns off after more than 600 s below the rise rate threshold, or at once when the sun is too low or unknown, or when solar gain is disabled (SATcontrol.ino:8624-8630). Without a usable room temperature the state is left as it is (SATcontrol.ino:8637-8640). The state is updated only by a control tick that gets past the hot water, boiler fault and thermal fallback returns (SATcontrol.ino:9378), so during those the PID steps use the last value for the freeze.

<a id="s2-outputs-to-the-boiler-to-entities"></a>

### Outputs (to the boiler, to entities)

**To the boiler.** The PID sends nothing itself. The control tick sends `CS=`, `MM=` and `CH=` from the final values (SATcontrol.ino:9688-9694). An unchanged `CS=` is repeated after about 30 s; `MM=` and `CH=` go out on change and are repaired after about 60 s (SATcontrol.ino:723-745, SATcontrol.ino:785-816). Between ticks no new PID output is read. The PWM suppression refresh (3 s) uses the requested setpoint of the last tick only as a gate and takes its `CS` from the suppression setpoint (SATcontrol.ino:1878-1881). The continuous recompute (5 s) calculates from that requested setpoint (SATcontrol.ino:2857).

**To entities.**

| Topic or field | Value | Citation |
|---|---|---|
| `sat/pid_output` | Main PID output, before zones, offset and clamps | SATcontrol.ino:6009 |
| `sat/requested_setpoint` | Requested setpoint of the last tick, clamped to [10.0, SAT maximum] | SATcontrol.ino:6374-6378 |
| `sat/setpoint` | Final control setpoint | SATcontrol.ino:6007 |
| `sat/heating_curve` | Main heating curve value | SATcontrol.ino:6008 |
| `sat/target` | `settings.sat.fTargetTemp` | SATcontrol.ino:6010 |
| `sat/error`, `sat/pid_p`, `sat/pid_i`, `sat/pid_d` | 2 decimals | SATcontrol.ino:6013-6016 |
| `sat/pid_attributes` | JSON with `error`, `proportional`, `integral`, `derivative` | SATcontrol.ino:6018-6025 |
| `sat/raw_derivative` | 4 decimals | SATcontrol.ino:6027 |
| `sat/kp`, `sat/ki`, `sat/kd` | Current gains | SATcontrol.ino:6112-6114 |
| `sat/zone/<n>/active`, `output`, `error` | Per zone, only for a zone that has received data | SATcontrol.ino:4195-4215 |
| REST state listing `state.sat.*` | `heating_curve`, `pid_output`, `final_setpoint`, `error`, `pid_p`, `pid_i`, `pid_d` | restAPI.ino:2899-2905 |
| SAT status JSON | `heating_curve`, `pid_output`, `final_setpoint`, `error`, `pid_p`, `pid_i`, `pid_d`, `pid_curve_only`, `kp`, `ki`, `kd`, `raw_derivative`, `coefficient` | SATcontrol.ino:5458-5470 |

`pid_curve_only` is true while no error is held. The shown `pid_i` may then be a restored integral that is not part of the output (SATpid.ino:62, SATpid.ino:235-245).

<a id="s2-edge-cases"></a>

### Edge cases

1. **Error exactly 0.1.** The 3 decimal rounding keeps it inside the deadband. The integral treats `> 0.1` as outside and the derivative treats `<= 0.1` as inside (SATpid.ino:76-79, SATpid.ino:294, SATpid.ino:334).
2. **Error leaves the deadband.** The integral is halved once and held, so it stays part of the output (SATpid.ino:294-298, SATpid.ino:455).
3. **First out-of-band step after a restore.** A restore marks the integral as inside the band, so the first step outside halves the restored value (SATpid.ino:130, SATpid.ino:295).
4. **Frozen integral with a large error.** The freeze check comes first, so there is no halving while frozen (SATpid.ino:289-298).
5. **Curve gets lower while the error is outside the band.** The clamp to the curve value is applied only on in-band steps (SATpid.ino:294-312).
6. **D inside the deadband.** The raw derivative is held, but `D = Kd * raw derivative` still follows the curve through Kd (SATpid.ino:447, SATpid.ino:456, register entry 136).
7. **Room temperature lost.** The output is the curve value, without a trip. Integral and raw derivative are cleared, except before the first reading after boot or reset (SATpid.ino:233-249). The temperature and derivative time from before the loss are kept for the next derivative (SATpid.ino:233-249, SATpid.ino:345-355).
8. **Fireplace mode.** A working sensor is treated as unusable for control, so the same curve-only path applies (SATcontrol.ino:2880-2883, SATcontrol.ino:9295).
9. **No outside temperature.** The curve function has no "no value" branch, but SAT normally hands the boiler back through the outside temperature gate before the PID is reached (SATcontrol.ino:4907-4932, SATcontrol.ino:9140). A boiler fault bypasses that hand-back so that the fault stop can act (SATcontrol.ino:4915).
10. **SAT disabled at boot, enabled later.** The boot restore still loads the state, and the off to on switch then requests the integral and raw derivative to be cleared (SATcontrol.ino:7107, settingStuff.ino:1406-1408).
11. **Zones** can raise the requested setpoint above the main PID output, and lower it only through the overshoot cap (SATcontrol.ino:4170-4175).

<a id="s2-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. **Units and origin of constants.** The code does not name units for Ki and Kd, and does not explain where 8400 comes from (SATpid.ino:25-29).
2. **Writer of the zone off flag.** `bOff` is read (SATcontrol.ino:4030, SATcontrol.ino:4201), but no code that sets it was found.
3. **Values written and not read.** `_pid_previousError` and `_pid_lastCurveValue` are written and not read in SATpid.ino (SATpid.ino:433, SATpid.ino:436). The `force` argument of the integral update is not used (SATpid.ino:281-314).
4. **Outside temperature NaN.** The range check does not catch NaN (SATcontrol.ino:8853). Whether a source can deliver NaN was not checked for this section.
5. **Late NTP restore.** The code does not state whether overwriting a live integral and raw derivative is intended (SATcontrol.ino:9069-9071).
6. **Flash branch of the disabled gate.** The branch also tests `isFlashing()` (SATcontrol.ino:9095-9097), but `loop()` skips `satControlLoop()` while flashing (OTGW-firmware.ino:1413, OTGW-firmware.ino:1450). It can only run if the flag is set during a pass.

---

<a id="s3"></a>

## Heating curve and setpoint selection

Source: OTGW-firmware 2.0.0-beta.895, git HEAD 3e6b7e4b6. File names without a path are in `src/OTGW-firmware/`; paths that start with `src/libraries/` are relative to the repository root. This section describes what the firmware does, not what it should do. Anything the code does not show is listed in the last subsection.

<a id="s3-purpose"></a>

### Purpose

The firmware works out a boiler flow temperature in three layers, all inside one periodic control tick (SATcontrol.ino:9207, SATcontrol.ino:9445-9623):

1. **Heating curve.** A weather compensation value from the effective room target and the outside temperature (SATcontrol.ino:1026-1045, SATcontrol.ino:9445).
2. **Requested setpoint.** The curve plus the PID correction, raised to the zones output and limited by the zone overshoot cap, lowered by the solar offset and clamped to 10 and the effective maximum. It is the local variable `pidOutput`, stored in `_sat_requestedSetpoint` (SATcontrol.ino:9452-9453, SATcontrol.ino:9472-9474, SATcontrol.ino:9489-9491, SATcontrol.ino:9504-9506).
3. **Control setpoint.** What goes to the boiler as `CS=`. It follows from `pidOutput` by the continuous rule or the PWM rule, is clamped again, and the cold cutoff can force it to 10 °C (SATcontrol.ino:9604-9614, SATcontrol.ino:9654-9655, SATcontrol.ino:9690).

This section covers layers 1 and 2 and the continuous mode part of layer 3. The PWM rule is only summarised.

<a id="s3-inputs"></a>

### Inputs

| Input | Where it comes from | Citation |
|---|---|---|
| Room target | `settings.sat.fTargetTemp`, default 20 °C, clamped to 5 to 30 °C. Written by the setting, the MQTT and REST target commands, presets, the window logic, the restored preset state at start-up and follow thermostat | SATtypes.h:575, settingStuff.ino:1443, MQTTstuff.ino:678, restAPI.ino:1448, SATcontrol.ino:4225-4236, SATcontrol.ino:2290, SATcontrol.ino:2418, SATcontrol.ino:2426, SATcontrol.ino:2712, SATcontrol.ino:2740, SATcontrol.ino:2467 |
| Effective target (curve and PID) | the target, plus the PV boost while it is active | SATcontrol.ino:8843-8848 |
| Room temperature | `satGetRoomTemp()`, see the source order below; filtered with an exponential average, time constant 45 s | SATcontrol.ino:2968-3016, SATcontrol.ino:8820-8839 |
| Outside temperature | `satResolveOutsideTemp()`, see the source order below | SATcontrol.ino:3283-3305 |
| Heating system | `iHeatingSystem`, range 0 to 2; auto is treated as radiators | SATtypes.h:572, settingStuff.ino:1430, SATcontrol.ino:305-306 |
| Heating source | `iHeatingSource`, range 0 to 3; auto is treated as gas boiler. It does not change the curve | settingStuff.ino:1431, SATcontrol.ino:318-319, SATcontrol.ino:455-460 |
| Heating curve coefficient | `fHeatingCurveCoeff`, default 2.0, range 0.1 to 5.0, read on every curve calculation. The self-tune can change it | SATtypes.h:576, settingStuff.ino:1452, SATcontrol.ino:1029, SATcontrol.ino:8183-8189 |
| PID terms | stepped by `satPidService()` on a 60 s timer, read by `satPidOutput()` on every tick | SATpid.ino:482-503, SATpid.ino:445-468 |
| Zones (extra rooms) | 0 to 4, each with room temperature and setpoint over MQTT | settingStuff.ino:1600, MQTTstuff.ino:1043-1045 |
| Heating mode | 0 comfort, 1 eco. Eco skips the zone aggregation, limits the tolerance band to the main room and takes no solar offset | settingStuff.ino:1592, SATcontrol.ino:4135, SATchEnable.h:39, SATcontrol.ino:9489 |
| Maximum setpoint | the SAT ceiling `satGetMaxSetpoint()` and the effective maximum `satEffectiveMaxSetpoint()`, see Formulas | SATcontrol.ino:397-399, SATcontrol.ino:434-445 |
| Boiler flow temperature | OpenTherm MsgID 25 while fresh (valid window 60 s), otherwise 0.0 meaning missing | SATcontrol.ino:3377, SATcontrol.ino:3434-3437 |
| Valve state | `bValvesOpen`, default true, set by the MQTT sub-command `valves_open` | SATtypes.h:294, MQTTstuff.ino:738 |
| SAT on or off | `settings.sat.bEnabled`, default off | SATtypes.h:571, SATcontrol.ino:9095-9108 |
| Hot water active | OpenTherm slave status bit 2 | SATcontrol.ino:9231 |

**Room temperature source order.** In simulation the simulated value is used (SATcontrol.ino:2971-2980). Otherwise the setting `SATroomsource` names the primary source (settingStuff.ino:1630, SATtypes.h:547-552):

1. With primary `thermostat` and a valid thermostat value, the thermostat is used directly (SATcontrol.ino:2986-2987).
2. A primary of external, BLE or areas is tried first (SATcontrol.ino:2989).
3. Then the other sources in the order BLE, areas, external (SATcontrol.ino:2990-2993). BLE needs `bBleEnable` (SATcontrol.ino:2937), areas need `bMultiArea` and an area count (SATcontrol.ino:2947), external needs `bUseExternalTemp`, default off (SATcontrol.ino:2955, SATtypes.h:578).
4. Then the thermostat value, OpenTherm MsgID 24. Without any reading it is NaN and the room temperature counts as lost (SATcontrol.ino:2995, SATcontrol.ino:3013-3016).

The order is that of ADR-293. A room temperature is valid when it is a number from -10 to 50 °C (SATcontrol.ino:2872-2874). Fireplace mode makes it unusable for control: the PID is not used and the output is the curve alone (SATcontrol.ino:9295, SATcontrol.ino:9452-9453).

**Outside temperature source order.** In simulation the simulated value is used (SATcontrol.ino:3287). Otherwise the first of these (SATcontrol.ino:3294-3304); every source is valid for 1 hour (SATcontrol.ino:3256):

1. The external value (MQTT sub-command `outdoor_temp` or REST), accepted above -50 and below 100 °C (SATcontrol.ino:3294, SATcontrol.ino:3760, MQTTstuff.ino:763).
2. A fresh MsgID 27 value other than exactly 0.0 (SATcontrol.ino:3295).
3. A fresh weather value (SATcontrol.ino:3292-3293, SATcontrol.ino:3296).
4. A fresh MsgID 27 value of 0.0 (SATcontrol.ino:3297).
5. The value restored from the saved state after a restart (SATcontrol.ino:3298-3301, SATcontrol.ino:4387-4393).

If none of these exists there is no valid outside temperature (SATcontrol.ino:3302-3304). SAT then does not regulate: the boiler is handed back (SATcontrol.ino:4907-4933). Where a value is used anyway, one below -40 or above 50 °C is replaced by 10 °C (SATcontrol.ino:8853, SATcontrol.ino:9342).

**Staleness rules.**

| Source | Limit | Citation |
|---|---|---|
| BLE room sensor | 5 min | SATcontrol.ino:153, SATcontrol.ino:2938 |
| Area sensors | 5 min | SATcontrol.ino:173, SATcontrol.ino:3911 |
| Thermostat room temperature | 5 min since the last thermostat report | SATcontrol.ino:154, SATcontrol.ino:2911-2913 |
| External room temperature | `SATsensormaxage`, default 300 s, range 60 to 86400 s | SATcontrol.ino:2924, SATtypes.h:651, settingStuff.ino:1582-1583 |
| Outside temperature, every source | 1 h | SATcontrol.ino:3256 |
| Zones | `iZoneTimeoutS`, default 300 s, range 30 to 3600 s | SATtypes.h:662, settingStuff.ino:1602, SATcontrol.ino:4032 |

<a id="s3-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

#### At start-up

1. `initSAT()` runs from `setup()` (OTGW-firmware.ino:777). It resets the PID, loads the PID state file, the energy, preset and recommendation state, resets cycle and PWM state, sets the mode to off and clears the command cache (SATcontrol.ino:7105-7126).
2. The control timer is set to `iControlInterval` (SATcontrol.ino:7137).
3. If SAT is enabled, the mode becomes continuous, or PWM when the saved PWM flag is on (SATcontrol.ino:7141, SATcontrol.ino:4473-4475). `initSAT()` sends no `CS=` (SATcontrol.ino:7103-7153).
4. **Silence.** For 60 s nothing below this gate in the control pass runs. The count starts at the SAT init time or, on a board with direct OpenTherm, at the first own frame if that was earlier (SATcontrol.ino:4831, SATcontrol.ino:4837-4842, SATcontrol.ino:4846-4853, SATcontrol.ino:9135).
5. **State load.** Independent of the silence, the PID state file is loaded once more on the first pass with NTP time, also during the 60 s (SATcontrol.ino:9069-9071).
6. **OpenTherm watch.** The watch is first called when the silence ends, and its 30 s window counts from there. When the last boiler reply is 30 s old or there was none, and the window has passed, the boiler is handed back and SAT sends nothing more until a new reply (SATcontrol.ino:4744, SATcontrol.ino:4753-4756, SATcontrol.ino:4764, SATcontrol.ino:4779-4787, SATcontrol.ino:9137). Simulation, a PIC in PS=1 mode and a board without a command interface do not start a loss (SATcontrol.ino:4765-4773).
7. **Restart decision**, once, on the first pass after the silence (it does not wait for the 30 s window of step 6). The code holds the decision while the PID file waits for NTP, for at most 60 s from the same start point as the silence (SATcontrol.ino:4875-4878). Because the silence already lasts those 60 s, that hold has run out when the decision is first reached, so for this decision the PID state counts only if NTP was set by then. When NTP comes later, step 5 still loads the file over the live PID state (SATcontrol.ino:4831, SATcontrol.ino:4850, SATcontrol.ino:4875-4878, SATcontrol.ino:9069-9071). The state is valid when the PID state was restored and an outside temperature is fresh (SATcontrol.ino:4879). Valid: nothing is sent and SAT takes over on its first tick. Not valid: SAT waits for a command interface, then hands the boiler back with `CS=0`, `CH=1`, `MM=T` (SATcontrol.ino:4880-4893, SATcontrol.ino:909-912). With push setpoint on, `TC=` is sent in both cases (SATcontrol.ino:4897).
8. **Boiler reply.** The pass ends until a boiler reply was seen (not in simulation) (SATcontrol.ino:4902).
9. **Outside temperature.** Without a fresh value the boiler is handed back (not a second time when the restart hand-back still stands) and SAT waits (SATcontrol.ino:4907-4933). A boiler fault ends this hand-back so the fault stop can run (SATcontrol.ino:4915, SATcontrol.ino:4923-4930).
10. **Flow temperature.** Without a fresh flow temperature the same happens (SATcontrol.ino:4955-4978, ADR-333). A flow temperature never received is tolerated during the first 360 s after SAT init (SATcontrol.ino:3381, SATcontrol.ino:4953-4954). When it returns, the control tick is made due at once (SATcontrol.ino:4983).
11. **First PID step and first tick.** The first pass that gets through all gates after a boot makes the control timer due at once (SATcontrol.ino:4994-4996), takes the PID start-up step (SATcontrol.ino:9202, SATpid.ino:484-502) and then runs the first control tick in that same pass (SATcontrol.ino:9207). On the first active tick a mode still off becomes continuous (SATcontrol.ino:9214-9218).

The room target is a setting. The settings file stores the user's own target, never a preset value (settingStuff.ino:410). Until the first tick the published curve value is 0.0 (SATtypes.h:196).

The gates of steps 6, 9 and 10 also apply while SAT is running. While one of them holds, no tick runs and no curve is calculated (SATcontrol.ino:9137-9141). A boiler fault is the exception for steps 9 and 10: the pass then goes on to the fault stop (SATcontrol.ino:4915, SATcontrol.ino:4923-4930, SATcontrol.ino:4960, SATcontrol.ino:4969-4975).

After the boot takeover and after a returning flow temperature the next tick is due at once (SATcontrol.ino:4983, SATcontrol.ino:4996). The resume after an OpenTherm loss or a missing outside temperature only clears the command cache (SATcontrol.ino:4789-4793, SATcontrol.ino:4934-4936). The control timer is not read while a gate holds, and a timer read more than 10 intervals late does not fire but is set one interval ahead (safeTimers.h:197-199). So after a hand-back of more than 10 intervals (5 minutes at 30 s) the first tick of these two resumes comes one interval later.

#### When the heating curve is recalculated

- On every control tick that passes the early exits (SATcontrol.ino:9445).
- In `satPidGatherInputs()`, used by the 60 s PID service (SATcontrol.ino:8866).
- Per zone, with the zone's own setpoint (SATcontrol.ino:4058, SATcontrol.ino:4104).

`satCalcHeatingCurve()` writes no state (SATcontrol.ino:1026-1045). The published `state.sat.fHeatingCurveValue` is set only by the control tick, so it is the main room curve also with zones on (SATcontrol.ino:9446). There is no recalculation on an event: a new target or outside temperature reaches the control setpoint at the next tick.

The published curve keeps its old value on ticks that return early: hot water (SATcontrol.ino:9238-9269), boiler fault (SATcontrol.ino:9327-9339), summer simmer (SATcontrol.ino:9382-9395) and valves closed (SATcontrol.ino:9399-9411).

#### Periodic timers

| Timer | Interval | Citation |
|---|---|---|
| Control tick | `iControlInterval`, default 30 s, range 10 to 300; missed ticks are skipped (the interval change sets no timer type, which selects skip) | SATtypes.h:577, settingStuff.ino:1457-1458, SATcontrol.ino:7137, safeTimers.h:140-144 |
| PID step | 60 s; an extra step at once when the first room temperature arrives | SATpid.ino:50, SATpid.ino:485-499 |
| PWM suppression refresh | 3 s | SATcontrol.ino:1003, SATcontrol.ino:1863-1868 |
| Continuous clamp refresh | 5 s | SATcontrol.ino:1005, SATcontrol.ino:2843-2864 |
| `CS=` repeat | about 30 s (not during a fault or hot water) | SATcontrol.ino:636, SATcontrol.ino:831, SATcontrol.ino:844-845 |
| PIC `CS=` keepalive | 31 s since the last `CS=`, PIC boards, values of 8 °C or more | SATcontrol.ino:755, SATcontrol.ino:757-769 |

#### PID step (on its own 60 s timer, TASK-1368)

The PID internals belong to the PID section. What matters here:

1. With a usable room temperature `satPidStep()` runs; without one `satPidCurveOnly()` runs (SATpid.ino:501-502).
2. The error is target minus filtered room temperature, rounded to 3 decimals (SATpid.ino:76-78).
3. Gains come from the current curve value: `kp = 2.0 * curve / 3` (radiators) or `/ 4` (underfloor), `ki = kp / 8400`, `kd = 0.04 * 8400 * kp`, each rounded to 6 decimals (SATpid.ino:265-269, SATtypes.h:512).
4. The integral. With an error above the deadband of 0.1 °C it is halved once, when the error leaves the band, and then held. Inside the band it grows by `ki * error * 60` and is clamped to plus or minus the curve value (SATtypes.h:508, SATpid.ino:294-312). During solar gain with `bSolarFreezeIntegral` on, the integral is not touched (SATpid.ino:289).
5. The control tick does not step the PID. It reads `satPidOutput()`, which combines the current curve with the held error, integral and derivative, so a new curve value counts at the next tick (SATpid.ino:445-466).
6. Without a room temperature the output is the curve rounded to 1 decimal. If a room temperature had been seen before, the integral and raw derivative are cleared (SATpid.ino:233-248).

The zone PIDs advance in the same service call (SATpid.ino:503).

**Zone PID.** A zone counts when it is not off, has a room temperature and a setpoint, is not older than `iZoneTimeoutS`, has a room of -10 to 50 °C and a setpoint of 5 to 30 °C (SATcontrol.ino:4027-4035). A zone that does not count has its integral and held error cleared (SATcontrol.ino:4019-4024, SATcontrol.ino:4056). On the 60 s step it computes its own curve, `ki = kp / 8400`, and an integral with the same rules as the main one: clamped to plus or minus its curve inside the deadband, halved once outside (SATcontrol.ino:4056-4079). On the control tick its output is `curve + kp * error + integral` (no derivative), clamped to 10 and the SAT ceiling (SATcontrol.ino:4099-4111).

#### Control loop pass (every `iControlInterval`, 30 s by default)

Each pass of the main loop first runs the gates described under "At start-up" and the fast refreshes (SATcontrol.ino:9057-9204). With SAT switched off or during a flash, a running SAT is disabled and the control pass ends (SATcontrol.ino:9095-9108); the frost guard and publishing still run (SATcontrol.ino:8909-8914). A tripped SAT stops before the tick (SATcontrol.ino:9123). When the control timer is due (SATcontrol.ino:9207), in this order:

1. **Mark active** (SATcontrol.ino:9214-9218).
2. **Hot water.** No `CS=` or `CH=` is sent; `MM=` is set to the maximum for the draw, and in PWM mode the schedule still advances when the last request is above the cold threshold. The tick ends (SATcontrol.ino:9238-9269, SATcontrol.ino:8928-8931).
3. **Read** room, outside and target; filter the room temperature (SATcontrol.ino:9281-9311).
4. **Boiler fault flag** (slave status bit 0, ADR-347): PWM paused, `CS=10`, `MM=` maximum, `CH=0`, tick ends (SATcontrol.ino:9327-9339).
5. **Outside value out of range** becomes 10 °C (SATcontrol.ino:9342).
6. **Window timer, pressure, sun elevation, solar gain, summer simmer** (SATcontrol.ino:9370-9381).
7. **Summer simmer active** or **valves closed**: PWM paused (in continuous mode its state is reset), `CS=10`, `MM=` maximum, `CH=0`, tick ends (SATcontrol.ino:9382-9412).
8. **Recommendation samples** when the room temperature is valid (SATcontrol.ino:9416-9418).
9. **Boiler status updates and PV boost** (SATcontrol.ino:9422-9440).
10. **Effective target, curve, PID output** (SATcontrol.ino:9442-9453).
11. **Zone aggregation** and the tolerance band error (SATcontrol.ino:9460-9481).
12. **Solar offset**: subtracted from the request while solar gain is active and enabled, not in eco (SATcontrol.ino:9489-9491).
13. **Clamp** the request to 10 and the effective maximum (SATcontrol.ino:9495-9506).
14. **Cold latch**, the minimum burn hold and the tolerance band (SATcontrol.ino:9508-9550).
15. **PWM to continuous** when the request is at the effective maximum (SATcontrol.ino:9554-9555).
16. **Overshoot switch** to PWM (SATcontrol.ino:9572-9576), then the **PWM schedule** (SATcontrol.ino:9584-9587), then the **PWM exits** (SATcontrol.ino:9592-9596).
17. **Control setpoint** by the mode that now holds (SATcontrol.ino:9604-9610), clamped again (SATcontrol.ino:9613-9614).
18. **Modulation value** (SATcontrol.ino:9631-9637).
19. **Cold cutoff** (SATcontrol.ino:9643-9659).
20. **Send** `CS=`, `MM=`, `CH=`, and `TC=` when push setpoint is on (SATcontrol.ino:9688-9701). Without a command interface a counter counts up and at 5 SAT trips safety (SATcontrol.ino:9704-9710, SATcontrol.ino:155).
21. **Save** the PID state at most once per 15 minutes and only on a change, once a room temperature was seen and the clock is set (`satPidPeriodicSave()`).
22. **Self-tune sample**, telnet `SATTICK` line, MQTT publish (SATcontrol.ino:9722-9759). In that line `cs=` is SAT's own setpoint (`fFinalSetpoint`), not always the last `CS=` that went out: in a PWM pause with the calculated setpoint (ADR-433) and while the frost guard is on (ADR-381) it stays 10 or SAT's own value. `ch=` is the last `CH=` that was sent. `SATCSND` gives the `CS=` that was sent.

**Cold cutoff, hold and band** (ADR-199, ADR-311, ADR-322, ADR-250, ADR-350). The latch sets when the request is at or below the cold setpoint and clears only above the cold setpoint plus the hysteresis (0.5 °C radiators, 0.0 underfloor) (SATchEnable.h:71-73, SATcontrol.ino:143-144, SATcontrol.ino:9508). When it takes effect the control setpoint is 10 °C, PWM is paused and `MM` is the configured maximum (SATcontrol.ino:9654-9658, SATcontrol.ino:1985). For a heat pump or hybrid a cut that arrives while the burn is younger than the minimum burn (600 s heat pump, 180 s hybrid) is held until that time, the flame goes out, or hot water starts (SATcontrol.ino:325-328, SATcontrol.ino:1488-1491, SATcontrol.ino:1537-1561). The hold starts only on the tick where the latch sets and only while the last `CH` sent was 1; a request that is already cold at SAT start or on a resume acts at once (SATcontrol.ino:1542-1556, SATcontrol.ino:9214). While held in PWM the previous CS is sent, because the schedule is skipped (SATcontrol.ino:9584, SATcontrol.ino:1828-1829); in continuous mode the normal rule applies. The tolerance band only takes away `CH`: demand stops when every counted room is 0.1 °C or more above its target and starts again when one is less than 0.1 °C above it. A pause waits for the minimum burn and, once CH was off, lasts at least 600 s (SATchEnable.h:27-30, SATchEnable.h:49-52, SATcontrol.ino:9516-9533).

**Modulation value.** `satComputeMM()`: in PWM 0 for a gas boiler and the configured maximum `iMaxRelModulation` (default 100) for heat pump and hybrid; outside PWM the configured maximum. Heat pump and hybrid get 100 instead of 0, and the Geminox quirk floors at 10 (SATcontrol.ino:563-571, SATtypes.h:585). `MM=` goes out on a change or after about 60 s; for Immergas `TP=11:12=min(MM,80)` goes right before it (SATcontrol.ino:785-799).

#### Continuous-mode control setpoint rule

`satContinuousSetpoint(pidOutput, previousCS)` (SATcontrol.ino:2807-2835, ADR-359 for the pre-flame floors). The start rules (steps 1 and 2) apply when overshoot protection is on (default), there is no hot water and the request is above the cold threshold (SATcontrol.ino:2810, SATtypes.h:605). Steps 3 and 4 do not depend on them. In order:

1. **Flame off** (start rules): a hold value of return temperature (flow temperature for a boiler without one) plus `fFlameOffOffset` (18 °C), at least the cold setpoint and at most the SAT ceiling, then raised to `SATminstartsetpoint` (default 22). With no return value at all (and not known as a boiler without one), the request with a floor at the higher of cold and minimum start setpoint (SATcontrol.ino:2811-2816, SATcontrol.ino:1297-1318, SATcontrol.ino:1334-1337, SATtypes.h:602, SATtypes.h:568).
2. **First `fModSupDelay` seconds of a CH flame** (20 s; a flame that lit without hot water after SAT saw it off, SATcontrol.ino:9162-9168): the hold value from before the minimum start floor is sent, so that floor ends at flame-on; a boiler without a return temperature gets the hold recomputed from the live flow temperature (SATcontrol.ino:2815-2820). Without a hold value, the previous CS if above 10, else the request (SATcontrol.ino:2818-2822, SATtypes.h:589).
3. **Rest of the first 60 s of the flame:** `max(request, flow - fModSupOffset)`, offset 1.0 °C (SATcontrol.ino:2824-2829, SATcontrol.ino:988, SATtypes.h:590).
4. **Otherwise the flow clamp** `satApplyContinuous()` (SATcontrol.ino:2835). With overshoot protection off, the flame off, no hot water and the request above the cold threshold, its result also gets the pre-flame floor (SATcontrol.ino:2833-2834).

The flow clamp (SATcontrol.ino:2751-2792): flame off, no usable flow temperature, or flow not above the request gives the request (SATcontrol.ino:2765-2779). Otherwise `minAllowed = flow - fFlowOffset`. A request above the previous CS gives `max(request, minAllowed)`; else `max(request, min(minAllowed, previous CS))` (SATcontrol.ino:2785-2792). `fFlowOffset` is 2.0 °C by default, range 0.5 to 10 (SATtypes.h:606, settingStuff.ino:1509).

**Start-up flood** (a boiler without a return temperature, overshoot protection on). On a CH flame-on in continuous mode or in a PWM ON phase, with heating wanted and a fresh flow temperature, SAT sends one command per second for `fModSupDelay`: in turn `CS=` flame-off hold (flow plus `fFlameOffOffset`) and `PM=25` (skipped while another `PM=` is pending). Then it hands over to the continuous rule or the suppression value (SATcontrol.ino:2023-2045, SATcontrol.ino:2048-2087, SATcontrol.ino:9160, SATcontrol.ino:9186).

**Refresh between ticks.** In continuous mode with a burning flame the same rule is recomputed every 5 s from the last requested setpoint, clamped and sent. The refresh stays out during the start-up flood, a fault, hot water, closed valves, summer simmer and after a tick that commanded heating off (SATcontrol.ino:2843-2864).

**Previous CS** is `_sat_lastControlCS`: 0 after a disable or hand-back (SATcontrol.ino:4671), 10 after any heating-off: fault, summer simmer, valves closed, cold cutoff (SATcontrol.ino:1984, SATcontrol.ino:9330, SATcontrol.ino:9384-9385, SATcontrol.ino:9402, SATcontrol.ino:9657), otherwise the value of the last tick, refresh or start-up flood step (SATcontrol.ino:2066-2067, SATcontrol.ino:2079-2080). A pre-flame floor is not carried: the value from before the floor is kept (SATcontrol.ino:9616-9621, SATcontrol.ino:2861).

#### Cross-reference: PWM override (summary only)

`satApplyPWM()` (SATcontrol.ino:1816-1857). The duty is `(request - baseOffset) / (boilerTemp - baseOffset)` (SATcontrol.ino:1638-1640). Without a flow temperature the continuous flow clamp is used (SATcontrol.ino:1822-1826). During hot water or at or below the cold threshold the previous value is kept (SATcontrol.ino:1828-1829). OFF phase: 10 °C (SATcontrol.ino:1831-1833). ON phase with overshoot protection off: the previous value, raised to the pre-flame floor while the flame is off (SATcontrol.ino:1838). The no-flow branch gets the same floor before the flame (SATcontrol.ino:1825). With protection on: the flame off hold while waiting for ignition and during `fModSupDelay`, then `flow - fModSupOffset` (SATcontrol.ino:1840-1857, SATcontrol.ino:1346-1351).

<a id="s3-formulas"></a>

### Formulas

**Heating curve** (SATcontrol.ino:1029-1041, ADR-198):

```
diff       = outsideTemp - 20
shape      = 4 * (targetTemp - 20) + 0.03 * diff * diff - 0.4 * diff
curve      = round1(baseOffset + (coefficient / 4) * shape)
```

**Base offset** (SATcontrol.ino:455-460, SATcontrol.ino:135-136): 20.0 for underfloor, 27.2 for radiators and auto. The heating source does not change it.

**PID output** (SATpid.ino:454-466): `round1(curve + P + I + D)`, with P, I and D each rounded to 3 decimals. D is 0 on the first output after a reset. Without a held error P, I and D are 0.

**Requested setpoint** (SATcontrol.ino:9452-9505):

```
r = PID output, or the rounded curve without a room temperature
r = zone aggregate(r, zones)
r = r - solar offset            if solar gain active and enabled, not eco
r = clamp(r, 10, effective maximum)
```

**Zone aggregate** (SATcontrol.ino:4131-4180):

```
eco                      : r unchanged
counted zone             : usable and output above the cold setpoint
chosen                   = min(highest, output[min(int(n * 0.75), n - 1)] + 5.0)
zones                    = round1(chosen), or 10 when no zone counts
r                        = max(r, zones)
per counted zone with error below -0.3:
    c                    = cold + 10 - 4 * (-error)
cap                      = round1(max(lowest c, cold))
r                        = min(r, cap)   when there is a cap
```

With at most 4 zones `int(n * 0.75)` is always the highest output, so the 5.0 headroom never binds (derived from SATcontrol.ino:4163-4166).

**SAT ceiling** `satGetMaxSetpoint()` (SATcontrol.ino:362-399):

```
chosen = SATmaxsetpoint > 0
v      = SATmaxsetpoint if chosen, else 62 (radiators) or 50 (underfloor)
v      = clamp(v, boiler bounds of MsgID 49, else 20 to 80)
v      = min(v, 50 underfloor or 80 radiators)
if not chosen: v = min(v, global maximum)
if heat pump and not chosen: v = min(v, 40)
```

The global maximum is `fMaxSetpoint`, 65 °C when outside 30 to 80 (SATcontrol.ino:350-353). MsgID 49 bounds are used when the raw value is not 0, upper is above lower and at most 100 (SATcontrol.ino:341-345, SATtypes.h:560-561).

**Effective maximum** `satEffectiveMaxSetpoint()` (SATcontrol.ino:434-445):

```
m = boiler MaxTSet; if m < 30: m = 75
m = min(m, SAT ceiling, hard ceiling)
if not chosen: m = min(m, global maximum)
```

A chosen maximum is also written to the boiler as `SH=`: once after a restart (SATcontrol.ino:408), on a change, and again after a hand-back restored the old value. The heat pump cap of 40 is not part of `SH=` (SATcontrol.ino:411-425). An entered value from 1 to 19 is rejected (SATtypes.h:563).

**Cold setpoint** (SATcontrol.ino:464-468, SATcontrol.ino:141-142): 28.2 °C radiators and auto, 22.0 °C underfloor. The cold threshold is the cold setpoint, plus the hysteresis while latched (SATcontrol.ino:509-511).

**PV boost** (SATcontrol.ino:3673-3750): off by default. It starts when the surplus is at or above 1500 W for 120 s, the room temperature is usable and below 23 °C, and there is no safety trip, open window or hot water, adds 1.5 °C to the target, stops below 80 % of the threshold or at that room temperature, and after 240 min stops with a 30 min cooldown (SATtypes.h:671-676, SATcontrol.ino:3693).

**Worked examples** (computed from the formula with coefficient 2.0, not taken from the code):

| System | Target °C | Outside °C | shape | Curve °C |
|---|---|---|---|---|
| Radiators (27.2) | 20 | 10 | 7.0 | 30.7 |
| Radiators (27.2) | 20 | 0 | 20.0 | 37.2 |
| Radiators (27.2) | 20 | -10 | 39.0 | 46.7 |
| Radiators (27.2) | 21 | 0 | 24.0 | 39.2 |
| Underfloor (20) | 20 | 10 | 7.0 | 23.5 |
| Underfloor (20) | 20 | 0 | 20.0 | 30.0 |
| Underfloor (20) | 20 | -10 | 39.0 | 39.5 |
| Underfloor (20) | 21 | 0 | 24.0 | 32.0 |

Also computed: at target 20, coefficient 2.0 and P, I and D zero, the rounded curve reaches the cold setpoint at an outside temperature of about 16.0 °C (radiators) or 13.2 °C (underfloor), and the cold cutoff applies above that.

<a id="s3-constants-and-defaults"></a>

### Constants and defaults

| Name | Value | Citation |
|---|---|---|
| Curve reference temperature | 20.0 °C | SATcontrol.ino:137 |
| Curve factors (target, square, linear), divisor | 4, 0.03, -0.4, 4 | SATcontrol.ino:1033-1037 |
| Curve rounding | 1 decimal | SATcontrol.ino:1041 |
| Base offset underfloor / radiators | 20.0 / 27.2 °C | SATcontrol.ino:135-136 |
| Coefficient default, range | 2.0, 0.1 to 5.0 | SATtypes.h:576, settingStuff.ino:1452 |
| Minimum setpoint | 10.0 °C | SATcontrol.ino:140 |
| Cold setpoint radiators / underfloor | 28.2 / 22.0 °C | SATcontrol.ino:141-142 |
| Cold hysteresis radiators / underfloor | 0.5 / 0.0 °C | SATcontrol.ino:143-144 |
| Fallback when MaxTSet is below 30 | 75.0 °C | SATcontrol.ino:145 |
| Hard ceiling radiators / underfloor | 80 / 50 °C | SATcontrol.ino:150-151 |
| Default ceiling radiators / underfloor / heat pump cap | 62 / 50 / 40 °C | SATcontrol.ino:335-337 |
| Global maximum | 65.0 °C | SATcontrol.ino:152, SATtypes.h:650 |
| Minimum start setpoint default, range | 22, 10 to 80 °C | SATtypes.h:566-568 |
| Target default, range | 20, 5 to 30 °C | SATtypes.h:575, settingStuff.ino:1443 |
| Presets comfort / eco / away / sleep / activity / home | 21 / 18 / 15 / 16 / 10 / 18 °C | SATtypes.h:579-584 |
| Smallest target change that counts | 0.0495 °C | SATtypes.h:515 |
| Room filter time constant | 45 s | SATcontrol.ino:8822 |
| Replacement for an outside value out of range | 10 °C | SATcontrol.ino:8853 |
| PID deadband | 0.1 °C | SATtypes.h:508 |
| Zone count default, range | 0, 0 to 4 (a settings file from before the key keeps 1) | SATtypes.h:661, settingStuff.ino:822-823, settingStuff.ino:1600 |
| Zone overshoot margin / headroom / slope / output headroom | 0.3 / 10 / 4 / 5 | SATcontrol.ino:4137-4140 |
| Solar offset default, solar gain default | 2.0 °C, off | SATtypes.h:637, SATtypes.h:639 |
| Maximum relative modulation default, range | 100, 0 to 100 | SATtypes.h:585, settingStuff.ino:1467 |
| PID state save interval | 900 s, only on a change | `SAT_PID_SAVE_MS` |
| Daily median ring / intra-day ring (ESP32) | 30 days / 1440 samples | src/libraries/Platform/src/boards.h:209-210 |

<a id="s3-state-kept-between-passes"></a>

### State kept between passes

| State | Persisted? | Citation |
|---|---|---|
| Heating curve value | no | SATcontrol.ino:9446 |
| User room target, enabled, coefficient | yes, settings file | settingStuff.ino:405, settingStuff.ino:410-411 |
| Requested setpoint, previous CS | no, both 0 after a disable | SATcontrol.ino:4671-4672 |
| PID integral, D, raw derivative, held error, last temperature and its time, outside temperature | yes, `/sat_pid_state.json`, written off the loop task; not in simulation | SATcontrol.ino:4297, SATcontrol.ino:4308-4341 |
| Room filter | no | SATcontrol.ino:8823-8825 |
| Zone state | no | SATcontrol.ino:3930 |
| Cold latch, tolerance band | no | SATcontrol.ino:479-494 |
| PWM enabled flag (read at start-up; saved as off during a heating-off pause) | yes, `/sat_pwm_state.json` | SATcontrol.ino:1962, SATcontrol.ino:4422-4461 |
| Hourly error ring of the recommendation | no | SATcontrol.ino:6888-6890 |
| Daily median recommendation | yes, saved on each day change | SATcycles.ino:1697-1698 |
| Self-tune window and step history | yes, `/sat_tune.json`, `/sat_tune_steps.json` | SATcontrol.ino:8017, SATcontrol.ino:8040 |

**Loading the PID state.** The file has no age limit. It is loaded only with NTP time and needs a time stamp. The outside temperature in it is used only when younger than 1 h (SATcontrol.ino:4379-4412).

**What resets state.**

- A target change of 0.05 °C or more through `SATtargettemp` clears a preset and resets the integral, raw derivative and all zone integrals (settingStuff.ino:1444-1446, SATcontrol.ino:3946-3951). `satHandleTargetTemp()` accepts 5 to 30 and activates a preset when the value equals one (SATcontrol.ino:4225-4236).
- A preset or window change resets the same way when the target really changes (SATcontrol.ino:2362-2365, SATcontrol.ino:2419, SATcontrol.ino:2427, SATcontrol.ino:2717, SATcontrol.ino:2741).
- A changed zone setpoint resets that zone's integral only; the first setpoint of a zone resets nothing (SATcontrol.ino:4006).
- The same main reset runs on SAT off to on (settingStuff.ino:1406-1407) and on `reset_integral` from MQTT or REST (MQTTstuff.ino:723, restAPI.ino:1533, restAPI.ino:1769). The request is applied on the loop task at the start of the next pass (SATcontrol.ino:3939-3941, SATcontrol.ino:9059). These reset rules follow ADR-204.
- A change of control mode resets the PWM state (SATcontrol.ino:1923-1926).
- A disable or hand-back resets the whole PID, zone integrals, the daily median recommendation (in memory) and the previous CS. The hand-backs for an OpenTherm loss, a missing outside temperature and a missing flow temperature pause a running PWM; a switch-off, safety trip or lifted MQTT takeover ends it (SATcontrol.ino:4666-4682, SATcontrol.ino:4785, SATcontrol.ino:4918, SATcontrol.ino:4963; SATcycles.ino:1644-1651; ADR-338, ADR-371).
- The short-lived data flush resets the PID and saves it (SATcontrol.ino:5010-5017).

<a id="s3-outputs-to-the-boiler-to-entities"></a>

### Outputs (to the boiler, to entities)

**To the boiler:**

Command cadence: ADR-235 for `CS=`.

| What | Command | When | Citation |
|---|---|---|---|
| Control setpoint | `CS=%.1f` | on a change of 0.1, repeated after about 30 s; a dropped command is retried | SATcontrol.ino:723-744, SATcontrol.ino:829-845 |
| Maximum relative modulation | `MM=` | on a change or after about 60 s | SATcontrol.ino:785-799 |
| CH enable | `CH=1` / `CH=0` | same rule as `MM=`. 0 in the fault, summer simmer and valves-closed stops, when at or below the cold setpoint (unless the cut is held), when the tolerance band paused, or in a PWM phase that is off | SATcontrol.ino:808-811, SATcontrol.ino:9334, SATcontrol.ino:9391, SATcontrol.ino:9407, SATchEnable.h:96-102 |
| Maximum flow setpoint | `SH=` | only with a chosen maximum | SATcontrol.ino:411-425 |
| Thermostat display | `TC=` | with push setpoint on | SATcontrol.ino:9697-9698 |

The command cache is cleared when the OpenTherm bus comes back (SATcontrol.ino:9085-9086).

**To MQTT and the REST status:**

- `sat/setpoint` (final control setpoint), `sat/heating_curve`, `sat/pid_output` (PID output before zones and clamps), `sat/target` (without PV boost) (SATcontrol.ino:6007-6010).
- `sat/requested_setpoint`: the requested setpoint of the last tick, clamped to 10 and the SAT ceiling, not retained (SATcontrol.ino:6374-6378).
- `sat/max_setpoint`: the SAT ceiling, not the effective maximum (SATcontrol.ino:6370).
- `sat/outside_src`: sensor, weather or none. The restored value counts as none (SATcontrol.ino:6110, SATcontrol.ino:3317-3322).
- `sat/heating_curve_coeff`, `sat/control_interval` (SATcontrol.ino:6461-6462).
- Self-tune progress: `sat/curve_tune/running`, `window_hours`, `last_decision`, `last_reason` and the step history under `sat/curve_tune/steps/`; in the REST status the `curve_tune` object (SATcontrol.ino:6220-6241, SATcontrol.ino:5594-5598).
- Zone diagnostics when at least one zone is configured, only for zones that received data (SATcontrol.ino:9481, SATcontrol.ino:4198).
- The REST status carries `outside_src`, `heating_curve`, `coefficient` and `heating_curve_recommendation` (SATcontrol.ino:5457-5458, SATcontrol.ino:5470, SATcontrol.ino:5642).

**Heating curve recommendation** (advice only):

1. Hourly: once per hour, on a tick with a usable room temperature and SAT active, the PID error (target minus room) goes into a 24 slot ring. Below 6 samples: `insufficient`. A mean above 0.2 gives `increase`, below -0.2 `decrease`, else `hold` (SATcontrol.ino:6869, SATcontrol.ino:6874, SATcontrol.ino:6881-6925). Published as `sat/curve_recommendation` (SATcontrol.ino:6197).
2. Daily median: a sample per tick with a usable room temperature, the held PID error with its sign turned (room minus target). At each UTC day change the median is stored. Three days in a row below -0.5 give `increase`, above 0.5 `decrease`, else `hold` (SATcontrol.ino:9418, SATcycles.ino:1660-1697, SATcycles.ino:1718-1735, SATcycles.ino:297-298). Published as `sat/heating_curve_recommendation` (SATcontrol.ino:6210).

Neither writes the coefficient.

**Heating curve self-tune** (writes the coefficient; on by default, SATtypes.h:599; ADR-205 as amended, among others by ADR-260 and ADR-320).

- **Runs** while the option and SAT are on. Switching either off drops the window (SATcontrol.ino:8300-8305).
- **Sample** per control tick: the PID output clamped to 10 and the effective maximum, minus the curve (SATcontrol.ino:9734-9737).
- **Ticks left out**, first match: SAT not active, hot water, a diagnostic event, no sun elevation, sun at 12° or higher, PWM with a source other than gas boiler, CH on without flame (not gas PWM), modulation at or below the minimum while the room is not more than 0.1 too cold (not gas PWM), no room temperature, the room still settling after a target change (next line), the room more than 0.3 above the target while SAT asks for no heat (CH off: PWM pause, cold cutoff, band pause; ADR-434) (SATcontrol.ino:7482-7496, SATcontrol.ino:8348, SATcurveTune.h:25, SATcurveTune.h:32).
- **After a target change** of 0.5 C or more the ticks are left out until 2 hours have passed and the room is within 0.3 C of the target, for at most 4 hours. A new change starts the time again. Smaller changes are compared per hour. The first target after a start is no change, and nothing of this is saved (`satTuneSettling()` in SATcontrol.ino, SAT_CT_SETTLE_* in SATcurveTune.h; ADR-412, entry 707).
- **Hour** counts when SAT controlled the whole hour, the coefficient did not change, it had at least 75 % of the expected ticks, clean ticks are at least 90 % of the expected, and there is a signal (SATcontrol.ino:7599-7603, SATcontrol.ino:8247-8251, SATcurveTune.h:33, SATcurveTune.h:39).
- **Decision** after every counted hour, over the last 12 counted hours, when each has a day-part (local clock: night, morning, afternoon, evening) (SATcontrol.ino:7811-7823, SATcurveTune.h:65, SATcurveTune.h:71). The offset `E` is the mean over the day-parts of each part's median. No step with fewer than 12 hours or 2 parts, with `|E|` at most 1.0, when a part with 2 or more hours leans the other way, or when the phase verdict does not agree with `E`. The phases are warm-up and floating; a missing phase takes the verdict of the other, and floating votes only with at least 1 h of data (SATcontrol.ino:7727-7748, SATcontrol.ino:7686-7687, SATcurveTune.h:26, SATcurveTune.h:51, SATcurveTune.h:68-70).
- **Step** `clamp(0.8 * |E| / g, 0.05, 0.20)` with `g` a quarter of the mean shape; the result stays in 0.1 to 5.0 (SATcontrol.ino:7749-7755, SATcurveTune.h:30-31, SATcurveTune.h:76-78). After a step the window is emptied (SATcontrol.ino:7756, SATcontrol.ino:7705, SATcurveTune.h:80).
- **Without a clock** the older rule applies: 12 counted hours, the phase verdicts agreeing outside the band, a fixed step of 0.05 (SATcontrol.ino:7764-7782, SATcurveTune.h:17, SATcurveTune.h:28).
- **Applying** writes `SATcoefficient` and logs a status line (SATcontrol.ino:8280-8294). A coefficient change by anyone else empties the window (settingStuff.ino:1454, SATcontrol.ino:8326-8329).
- The window is read back once per boot, not in simulation (SATcontrol.ino:8324).

<a id="s3-edge-cases"></a>

### Edge cases

- **No outside temperature.** The boiler is handed back; the curve is not run on a default value (SATcontrol.ino:4907-4933).
- **MsgID 27 reports exactly 0.0.** A fresh weather value wins; without one the 0.0 is used (SATcontrol.ino:3295-3297).
- **Outside value out of range:** 10 °C (SATcontrol.ino:8853).
- **Room temperature lost.** Control continues on the curve alone, with a status line; there is no safety trip (SATcontrol.ino:9297-9303, SATcontrol.ino:9452-9453).
- **SAT switched off.** `CS=0`, `CH=1`, `MM=T`, and values SAT changed (`SH=`, `SW=`, `TC=`) are restored (SATcontrol.ino:4707-4708, SATcontrol.ino:901-913).
- **Request at or below the cold setpoint:** see "Cold cutoff, hold and band".
- **Request at or above the effective maximum in PWM:** continuous mode (SATcontrol.ino:9554-9555).
- **Paused PWM.** It resumes as PWM on the first tick with heating on again. After a restart during the pause SAT starts in continuous, because the saved flag is off (SATcontrol.ino:9584-9586, SATcontrol.ino:1989-1994, SATcontrol.ino:1962, SATcontrol.ino:4471-4475).
- **Solar offset** is applied before the clamp and the cold latch, so it can switch heating off (SATcontrol.ino:9489-9508).
- **Valves reported closed or summer simmer:** `CS=10`, `CH=0`, no curve and no control decision that tick (SATcontrol.ino:9382-9412).
- **Zones** never lower the main request except through the overshoot cap (SATcontrol.ino:4170-4174).
- **Rounding.** Curve 1 decimal, error 3, gains 6, P, I, D 3, PID output 1, `CS=` 1 (SATcontrol.ino:1041, SATpid.ino:78, SATpid.ino:267-269, SATpid.ino:454-466, SATcontrol.ino:734).
- **Heat pump.** Same base offset as radiators; default ceiling 40 °C until a maximum is chosen; cold cut held for the minimum burn (SATcontrol.ino:455-460, SATcontrol.ino:384, SATcontrol.ino:325-328).

<a id="s3-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. **Writer of `fMaxSetpoint`.** A search found no settings key or assignment besides the default (SATtypes.h:650), so the global maximum stays 65 °C.
2. **Room estimate in fallback mode.** The estimate is returned only when the thermostat value is outside -10 to 50 °C. A missing or old value is NaN, which fails both comparisons, so the estimate is not reached then (SATcontrol.ino:2999-3013). The code does not say whether that is intended.
3. **Stop paths and the modulation floor.** Fault, summer simmer, valves closed and the cold cutoff use the configured maximum without the heat pump, hybrid and Geminox floors of `satComputeMM()` (SATcontrol.ino:9333, SATcontrol.ino:9390, SATcontrol.ino:9406, SATcontrol.ino:1985). With `SATmaxmodulation` 0 or below 10 the value sent can be under those floors (settingStuff.ino:1467). ADR-347 records that how those floors apply to the stops is not decided.
4. **Daily median sample rate.** A sample is taken every tick (SATcontrol.ino:9418) into a ring of 1440 (src/libraries/Platform/src/boards.h:210). Computed: at a 30 s interval the ring holds the last 12 h of a day.
5. **Weather as outside source** depends on the weather module setting `bValid`; this section does not trace the fetch.

---

<a id="s4"></a>
## PWM, modulation and the suppression mechanism (OTGW firmware, as implemented)

Source: OTGW-firmware 2.0.0-beta.895, git HEAD 3e6b7e4b6. File names without a path are in `src/OTGW-firmware/`. This section describes what the firmware does, not what it should do.

Decisions behind this behaviour are recorded in ADR-305 and ADR-306 (mode switching and margin), ADR-235 (CS repeat), ADR-250, ADR-253 and ADR-343 (tolerance band), ADR-323 and ADR-347 (pause and resume), ADR-344 (boiler fault during a hand-back), ADR-350 (cold cut hold), ADR-359 (pre-flame floor), and ADR-333, ADR-338 and ADR-371 (hand-backs), in `docs/adr/`.

Reading guide:

- **Loop pass**: one run of `satControlLoopRun()` from the main loop (OTGW-firmware.ino:1450, SATcontrol.ino:9057).
- **Tick**: the part of a loop pass behind the control timer `timerSATControl` (SATcontrol.ino:9207). A tick takes one time stamp, `_sat_tickMs` (SATcontrol.ino:9212).
- **CS**, **MM**, **CH**: the commands `CS=` (control setpoint), `MM=` (maximum relative modulation) and `CH=1` / `CH=0` (central heating enable).
- **Modes**: OFF, CONTINUOUS and PWM (SATtypes.h:54). In PWM mode the phase is one boolean, `state.sat.bPwmFlameRequested`: true is the ON phase, false the OFF phase (SATcontrol.ino:1467, SATcontrol.ino:1579).

<a id="s4-purpose"></a>

### Purpose

The heating curve and PID give a requested flow setpoint (`pidOutput` in the code), clamped to 10 °C and the effective maximum and stored as `_sat_requestedSetpoint` (SATcontrol.ino:9504-9506). The control setpoint then follows from the mode:

- **Continuous mode**: the requested value, with a start-up rule around ignition and a clamp against the flow temperature while the flame burns (SATcontrol.ino:2807-2836, SATcontrol.ino:2751-2793).
- **PWM mode**: an ON/OFF schedule. OFF phase: CS = 10 °C (on a PIC gateway where the setpoint did not reach the boiler before, SAT sends the calculated setpoint instead, in the tick and when the frost guard goes off, TASK-3945, TASK-3979). ON phase (overshoot protection on, the default): a flame-off hold setpoint before ignition, then after a delay the **suppression** setpoint `flow - fModSupOffset` (SATcontrol.ino:1588-1791, SATcontrol.ino:1816-1857).

"Modulation suppression" in this firmware writes the control setpoint, not a modulation value (SATcontrol.ino:1346-1351, SATcontrol.ino:1887). Modulation is limited separately by MM, which is 0 in PWM mode for a gas boiler (SATcontrol.ino:563-571). The flag `bModSuppressed` is true when a tick returns the suppression setpoint (SATcontrol.ino:1818, SATcontrol.ino:1855-1857).

<a id="s4-inputs"></a>

### Inputs

| Input | Meaning | Source |
|---|---|---|
| Requested setpoint | Heating curve and PID after zones, solar offset and clamp | SATcontrol.ino:9489-9506 |
| Flow temperature | Boiler flow temperature (MsgID 25) while its feed is valid or reads a fresh zero, else 0.0. A sample is valid for 60 s | SATcontrol.ino:3377, SATcontrol.ino:3434-3438 |
| Return temperature | MsgID 28 or board return sensor while fresh (5 minutes), else 0.0 | SATcontrol.ino:3382, SATcontrol.ino:3441-3445 |
| Flame | Status bit 3 of the boiler status, or simulated | SATcontrol.ino:3475-3478 |
| Hot water active | `SlaveStatus & 0x04`, or a simulated draw | SATcontrol.ino:9228-9231 |
| Fault | `SlaveStatus & 0x01` | SATcontrol.ino:9327 |
| Valves open | `state.sat.bValvesOpen`, default true, set over MQTT | SATtypes.h:294, MQTTstuff.ino:738 |
| Effective maximum | Boiler MaxTSet, user or default ceiling, hard ceiling | SATcontrol.ino:434-447 |
| Heating source and system | AUTO means gas boiler and radiators | SATcontrol.ino:301-331 |

The PWM code takes the flame-on time from the cycle tracker. It is set to 0 at init and to the current time at every flame-on edge, hot-water flames included (SATcycles.ino:323, SATcycles.ino:1077-1090, SATcycles.ino:1492). Flame edges are detected on every loop pass that reaches that point, not only on ticks (SATcontrol.ino:9155-9161).

Settings used: `bOvershootProtection`, `fFlameOffOffset`, `fModSupDelay`, `fModSupOffset`, `fPwmSwitchMargin`, `fFlowOffset`, `fMinStartSetpoint`, `iMaxRelModulation`, `iCyclesPerHour`, `iHpCycleSeconds`, `iControlInterval` (SATtypes.h:574-655, see the constants table).

<a id="s4-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

#### 1. Start-up of the firmware (what PWM-related state exists before the first tick)

**Power-on.**

1. `initSAT()` runs from `setup()` (OTGW-firmware.ino:777). It initialises the cycle tracker (flame-off time = now, hourly PWM start ring empty) and resets PWM: OFF phase, idle, no stored hold (SATcontrol.ino:7113-7114, SATcycles.ino:320-333, SATcontrol.ino:1894-1912).
2. SAT is inactive, mode OFF, command cache empty. No SAT control command is sent here; the boot start time is taken (SATcontrol.ino:7115-7130). The boot `PM=` chain of step 5 is separate from SAT control.
3. The control timer is set to `iControlInterval` (SATcontrol.ino:7137).
4. If SAT is enabled, the control mode is restored: CONTINUOUS, then PWM if the saved flag in `/sat_pwm_state.json` is on (SATcontrol.ino:7139-7141, SATcontrol.ino:4429-4444, SATcontrol.ino:4471-4475). Entering PWM this way arms the "PWM entry" (first ON phase without an off wait) (SATcontrol.ino:1926-1938).
5. The boot `PM=` chain is started if a command interface exists and the board has a PIC or SAT is enabled (SATcontrol.ino:7098-7101, SATcontrol.ino:7152).

**Loop passes after boot (SAT enabled).**

6. **Silence, 60 s.** The pass stops at `satBootSilenceStep()` until 60 s have passed since the SAT start, or since the first frame of OT-Direct if that came earlier. Nothing below this step runs, so no SAT command, no flame-edge handling and no PWM (SATcontrol.ino:4831, SATcontrol.ino:4837-4853, SATcontrol.ino:9135).
7. **Decision**, on the first pass after the silence. The code has an NTP wait for the PID restore that ends 60 s after the boot count start. The silence counts 60 s from the same start and runs first, so this wait adds no time: without NTP time by then, the restored state is not valid (SATcontrol.ino:4818, SATcontrol.ino:4850, SATcontrol.ino:4875-4879, SATcontrol.ino:9135-9140). The restored state is valid when the PID state was restored and the outside temperature is fresh (SATcontrol.ino:4879). If valid, no release is sent. In both cases `TC=` is sent at the decision when push setpoint is on (SATcontrol.ino:4894-4897). If not valid, SAT waits for a command interface and sends the release `CS=0`, `CH=1`, `MM=T` (SATcontrol.ino:4880-4892, SATcontrol.ino:909-914).
8. **Gates.** SAT waits for a first boiler reply (not in simulation), then for a fresh outside temperature, then for a fresh flow temperature (with a boot grace). A missing outside or flow temperature ends the pass here. It hands the boiler back and pauses PWM, unless the boot release of step 7 still stands: then nothing more is sent and PWM is not paused (SATcontrol.ino:4890, SATcontrol.ino:4916-4919, SATcontrol.ino:4961-4964). A boiler fault lets the pass go on to the fault stop instead (SATcontrol.ino:4915, SATcontrol.ino:4960). The OpenTherm link watch of part 4a also runs from the end of the silence, before these gates (SATcontrol.ino:9137-9140).
9. **Takeover.** The control timer is made due at once (SATcontrol.ino:4994-4996).
10. **First tick.** `bActive` becomes true. A mode that is still OFF becomes CONTINUOUS (SATcontrol.ino:9215-9222). With the saved PWM flag, the first schedule step may start an ON phase without waiting for an off time (SATcontrol.ino:1622-1623, SATcontrol.ino:1769-1771).

#### 2. Every tick (default every 30 s)

A loop pass does the following, in this order. Each early return ends the pass.

1. Release retry, detection of OpenTherm coming online (clears the command cache), MQTT fallback (SATcontrol.ino:9064, SATcontrol.ino:9084-9090).
2. SAT disabled or flashing: `satDisable()` if active, return (SATcontrol.ino:9095-9108).
3. Safety tripped: return (SATcontrol.ino:9123).
4. Boot silence, OpenTherm link watch, restart step (SATcontrol.ino:9135-9140).
5. MaxTSet, `MI=500`, `PM=25` and `PM=28` steps, saving the PWM flag (SATcontrol.ino:9142-9146).
6. Flame edge: on flame off `bModSuppressed` is cleared; the cycle tracker and the no-return flood are told; a CH ignition stamps the continuous start time (SATcontrol.ino:9155-9166).
7. PWM phase telemetry, cycle sample (SATcontrol.ino:9168-9171).
8. PIC CS keepalive, CS delivery watch, flood step, suppression refresh (3 s), continuous clamp refresh (5 s), CS repeat (SATcontrol.ino:9180-9195).
9. PID service; return unless the control timer is due (SATcontrol.ino:9202-9207).

The control timer is re-set with `CHANGE_INTERVAL_SEC` without a timer type, which makes it skip missed ticks: the next due time is counted from now (SATcontrol.ino:7137, settingStuff.ino:1458, safeTimers.h:140-144, safeTimers.h:229-231).

A tick then runs in this order:

1. `bActive` true; OFF becomes CONTINUOUS (SATcontrol.ino:9214-9222).
2. **Hot water active** (SATcontrol.ino:9238-9269): the CS repeat is disarmed; the DHW guard time is stamped; if the mode is PWM and the last requested setpoint is above the cold threshold, the PWM schedule runs, so a phase change that is due takes place during the draw; only MM is sent (computed as outside PWM, SATcontrol.ino:8928-8931); return. No CS and no CH.
3. **Boiler fault**: PWM is paused, `CS=10`, `MM=` configured maximum, `CH=0`, return (SATcontrol.ino:9327-9339).
4. **Summer simmer active**, then **all valves closed**: PWM is paused, `CS=10`, `MM=` configured maximum, `CH=0`, return (SATcontrol.ino:9381-9411).
5. Heating curve, PID, zones and solar offset give the requested setpoint, which is clamped to [10, effective maximum] (SATcontrol.ino:9445-9506).
6. Cold cutoff latch and cold cut hold are updated (SATcontrol.ino:9508-9511).
7. Tolerance band: decides whether CH is held off because the rooms are warm enough (SATcontrol.ino:9514-9549).
8. First the at-maximum exit (PWM with the requested setpoint at or above the effective maximum becomes CONTINUOUS), then the overshoot switch, continuous to PWM (SATcontrol.ino:9554-9557, SATcontrol.ino:9572-9575).
9. If the mode is PWM and the cold cutoff is not latched: resume a paused PWM and run the schedule (SATcontrol.ino:9584-9586).
10. PWM exits (underheat, saturation) (SATcontrol.ino:9592-9595).
11. Control setpoint of the mode that is left after steps 8 to 10: `satApplyPWM()` or `satContinuousSetpoint()` (SATcontrol.ino:9601-9609), then clamped to [10, effective maximum] and stored as the previous CS (SATcontrol.ino:9613-9623). With a pre-flame floor the unfloored value is stored instead (SATcontrol.ino:9617-9621).
12. MM is computed (SATcontrol.ino:9632-9637). Then the cold cutoff: CS = 10, PWM paused (in another mode PWM is reset), MM becomes the configured maximum (SATcontrol.ino:9643, SATcontrol.ino:9654-9658, SATcontrol.ino:1980-1985).
13. Send `CS=`, `MM=`, `CH=`, then `TC=` if push setpoint is on (SATcontrol.ino:9688-9698).

#### 3. When PWM is used: automatic switching between continuous and PWM

All switching between CONTINUOUS and PWM goes through `satSetControlMode()`; boot and the first tick write OFF or CONTINUOUS directly (SATcontrol.ino:4473, SATcontrol.ino:7116, SATcontrol.ino:9216-9217). On a real change it resets PWM and the sustain timers, and arms the PWM entry when the new mode is PWM (SATcontrol.ino:1921-1938). The control mode cannot be chosen by the user: the `control_mode` command accepts only `off`, which disables SAT, and ignores every other value with a log line (SATcontrol.ino:5041-5058).

**PWM is entered by:**

| Trigger | Conditions | Citation |
|---|---|---|
| Sustained overshoot (tick) | Mode CONTINUOUS; requested setpoint above the cold threshold; CH not held off by the tolerance band; no hot water now or in the last 300 s; valves open and no summer simmer; flame on; flow temperature present; `flow >= requested + fPwmSwitchMargin` on every tick for at least 60 s | SATcontrol.ino:9572-9573, SATcycles.ino:1383-1423 |
| End-of-cycle verdict (flame off) | Mode CONTINUOUS at flame off and the cycle classified OVERSHOOT | SATcycles.ino:1057-1063, SATcycles.ino:1189, SATcycles.ino:1258 |
| Restore after a restart | Saved flag on | SATcontrol.ino:4471-4475 |

No entry depends on the boiler's MsgID 3 flags, and the overshoot switch applies to every heating source (SATcontrol.ino:9572-9573, SATcycles.ino:1383-1413). Neither the switch nor the end-of-cycle verdict looks at `bOvershootProtection` (SATcycles.ino:1383-1423, SATcycles.ino:1057-1063).

**The overshoot switch tick.** The mode change, the first schedule step and the first PWM CS all happen in that one tick (SATcontrol.ino:9572-9609). The flame burns, so the ON phase starts at once, without an off wait and without the hourly limit (SATcontrol.ino:1710-1713, SATcontrol.ino:1769-1789, SATcontrol.ino:1697-1703). With overshoot protection on and the flame lit longer than `fModSupDelay` (the normal case after 60 s of overshoot with the 20 s default), that tick sends `CS = flow - fModSupOffset`; MM is 0 for a gas boiler (SATcontrol.ino:1849-1857, SATcontrol.ino:563-571). Inside the delay it keeps the previous CS, because the mode change cleared the stored hold (SATcontrol.ino:1850, SATcontrol.ino:1904).

**PWM is left (to CONTINUOUS) by:**

| Trigger | Conditions | Citation |
|---|---|---|
| At the maximum (tick) | Requested setpoint `>=` effective maximum | SATcontrol.ino:9554-9557 |
| Sustained underheat (tick) | ON phase; above the cold threshold; heating demand; no hot water now or in the last 300 s; flame lit for at least 180 s; `flow <= requested - 3.0` for at least 180 s | SATcontrol.ino:9592-9593, SATcycles.ino:1437-1468 |
| Sustained saturation (tick) | Same gates except the flame and flow ones; underheat did not fire; computed off time is 0 for at least 300 s | SATcycles.ino:1477-1481 |
| End-of-cycle verdict (flame off) | A PWM cycle classified UNDERHEAT_PWM | SATcycles.ino:1064-1068 |

PWM also goes to OFF through `satDisable()` without "keep PWM": SAT switched off, a flash update, the lift of the MQTT fallback takeover and a safety trip (SATcontrol.ino:4666-4668, SATcontrol.ino:9095-9097, SATcontrol.ino:8796-8803, SATcontrol.ino:9705-9709, OTGW-firmware.h:578).

**PWM is paused, not left** (the mode stays PWM) by the heating-off stops and the hand-backs, see part 4a.

**Sustain timers.** The overshoot, underheat and saturation timers each hold a running flag and a start time. The first qualifying tick starts the timer; it fires on a later tick at least the limit after that start (SATcycles.ino:211-218). A tick that does not qualify clears it (SATcycles.ino:1408-1411, SATcycles.ino:1469-1470, SATcontrol.ino:9574-9575, SATcontrol.ino:9594-9595). A hot-water tick clears all three and stamps the 300 s guard; the drop of the hot-water bit, seen on any loop pass, stamps it again (SATcycles.ino:271-288, SATcontrol.ino:9150-9152).

**Cycle verdicts.** A cycle runs from flame on to flame off; fewer than 3 one-second samples is not a cycle (SATcycles.ino:29, SATcycles.ino:1163-1169). The percentiles below are taken over the tail of the cycle: at most its last 180 s, without the warm-up of up to 60 s (SATcycles.ino:1174-1180, SATcycles.ino:1202). The mode at flame off decides which rules apply (SATcycles.ino:1189). The verdict rules are (SATcycles.ino:944-985):

- unknown cycle kind: UNCERTAIN; hot water in the tail: UNCERTAIN; PWM idle: UNCERTAIN;
- PWM: no requested-setpoint error known: UNCERTAIN. 90th percentile of `flow - requested` at or below -3.0: UNCERTAIN if the cycle was shorter than 180 s or the request is below the cold setpoint, else UNDERHEAT_PWM. In the ON phase, shorter than 0.8 of the on time: SHORT. Else GOOD;
- continuous: no control error known: UNCERTAIN; 90th percentile of `flow - CS` at or above `fPwmSwitchMargin`: OVERSHOOT. Median at or below -3.0: UNDERHEAT, or UNCERTAIN below the cold setpoint. Else GOOD.

Only OVERSHOOT (continuous) and UNDERHEAT_PWM (PWM) change the mode (SATcycles.ino:1057-1068).

#### 4. The PWM state machine (`satPwmSchedule`, once per tick in PWM mode)

It runs on ticks in PWM mode (step 10 above, and in the hot-water branch). Per call:

1. Paused: return (SATcontrol.ino:1590).
2. **No flow temperature** (0.0): PWM is reset (idle), duty 0, return; a pending PWM entry stays armed (SATcontrol.ino:1601-1612). A flow feed that is not fresh hands the boiler back before any tick (part 4b), so this branch is reached with a fresh reading of 0.0 or during the boot grace; in simulation the flow is the simulated value (SATcontrol.ino:4944-4978, SATcontrol.ino:3434-3438). `satApplyPWM()` then returns the requested setpoint (the flow clamp of continuous mode, which does nothing without a flow temperature, not the start rule of part 7), raised to the pre-flame floor when no hot water, above the cold threshold and flame off (SATcontrol.ino:1822-1827, SATcontrol.ino:2772-2775).
3. **Boiler temperature BT** for the duty. In the ON phase: the live flow temperature, except within 30 s (plus 1 s slack) after the ignition of this phase, where a filtered value is used. In the OFF phase: the BT of the last ON tick. BT is at least base offset + 1 (SATcontrol.ino:1626-1639).
4. **Duty** from the requested setpoint, clamped to [0, 1] (SATcontrol.ino:1640-1644).
5. **Filter and flame sync.** If the flame burns in an ON phase and no ignition is recorded yet (and the code is not waiting), the ignition time is now. Inside the 30 s window the filtered BT is `0.3 x flow + 0.7 x previous`. If the code was waiting for ignition and the flame burns: waiting ends, the phase anchor and ignition time become now, and BT is seeded with the flow temperature (SATcontrol.ino:1653-1676). The duty of a call is computed before the filter update (SATcontrol.ino:1626-1644, SATcontrol.ino:1659-1664). At the default 30 s interval the tick 30 s after the flame sync therefore still uses the flow of the sync, and the filtered value it then stores is normally not used, because the next tick is past the window.
6. **On and off times** from the duty (see Formulas). Range 5 (`duty >= dutyMax`) keeps or starts the ON phase and returns; it has no expiry. A range 5 start from the OFF phase respects the minimum off time (600 s heat pump, else 0), except on a PWM entry or from idle; it does not check the hourly limit (SATcontrol.ino:1687-1707).
7. **ON phase** (SATcontrol.ino:1744-1761):
   - the tick that did the flame sync changes nothing else;
   - while waiting for ignition the phase holds for at most 600 s from its start; after that the ON timer counts from the start anyway;
   - once a flame was seen in this phase, the phase holds until the minimum burn after that flame: the larger of 180 s and the minimum on time (600 s for a heat pump) (SATcontrol.ino:1488-1491);
   - then, when the time since the anchor reaches the on time, the phase goes OFF and the anchor is set to now (SATcontrol.ino:1575-1583).
8. **OFF phase** (SATcontrol.ino:1762-1790): the stored hold is cleared. An ON phase starts when the on time is at least the minimum on time and either this is a PWM entry or the off time has passed since the anchor. The hourly limit can block it (logged once), except for a PWM entry with the flame already burning. A blocked start keeps the idle state and, for a PWM entry, keeps the entry pending (SATcontrol.ino:1776-1786). A PWM entry step that gives no ON phase (range 1 without flame) uses the entry up: the off wait applies after it (SATcontrol.ino:1622-1623, SATcontrol.ino:1714-1718, SATcontrol.ino:1769-1771).

**ON start** (SATcontrol.ino:1464-1481): phase ON, anchor = now. With the flame burning there is no ignition wait and BT is seeded. Without a flame the code waits for ignition. The start is counted in the hourly ring at most once per flame (SATcycles.ino:194-198); a start made while the tolerance band holds CH off is counted when CH is allowed again (SATcontrol.ino:1472-1474, SATcontrol.ino:1568-1572).

**Hourly limit.** The ring keeps start times of the last 3600 s (16 entries). The limit is 3 or 4 starts for gas boilers and hybrids; a heat pump has none (SATcontrol.ino:515-522, SATcycles.ino:56, SATcycles.ino:390-430). The ring is cleared only at init (SATcycles.ino:320-333).

On and off times are recomputed on every call, and phase changes happen only in a call, so a phase can end up to one control interval late (SATcontrol.ino:1743-1761, SATcontrol.ino:9207). An ON phase can run longer than computed for other reasons too: the ignition wait, the minimum burn, and ticks that return before the schedule (SATcontrol.ino:1750, SATcontrol.ino:1756).

#### 4a. Pause and resume

**Heating-off stops**: boiler fault, summer simmer, all valves closed and the cold cutoff (SATcontrol.ino:9330, SATcontrol.ino:9384, SATcontrol.ino:9402, SATcontrol.ino:9657). The pause (SATcontrol.ino:1954-1985):

1. marks heating off and, in PWM mode, saves the PWM flag as off;
2. ends a running ON phase (phase OFF, anchor = now);
3. clears the ignition wait, the hold and the suppression flag, and the sustain timers;
4. sets the previous CS to 10 and the published modulation value to the configured maximum.

In another mode it resets PWM instead (SATcontrol.ino:1980-1981). The stop itself sends `CS=10`, `MM=` and `CH=0` (part 2).

**Hand-backs**: OpenTherm loss (no boiler reply for 30 s), missing outside temperature and missing flow temperature (SATcontrol.ino:4744, SATcontrol.ino:4785, SATcontrol.ino:4918, SATcontrol.ino:4963). The OpenTherm loss always calls `satDisable()` with "keep PWM"; the two missing-temperature hand-backs do so unless the boot release still stands (SATcontrol.ino:4916, SATcontrol.ino:4961). In PWM mode this runs the same pause (SATcontrol.ino:4666-4667) and then differs: the previous CS and the requested setpoint are set to 0 and the heating-off mark is cleared (SATcontrol.ino:4671-4676). The boiler gets the release `CS=0`, `CH=1`, `MM=T`, which gives control back to the thermostat (SATcontrol.ino:4707-4708, SATcontrol.ino:909-914). In continuous mode the mode becomes OFF, and the first tick after the resume makes it CONTINUOUS again (SATcontrol.ino:4668, SATcontrol.ino:9216-9217). A boiler fault during an outside or flow hand-back ends that hand-back and the fault stop takes over (SATcontrol.ino:4923-4930, SATcontrol.ino:4969-4975).

After a flow hand-back the first tick comes at once (SATcontrol.ino:4983). The OpenTherm and outside-temperature resumes only reset the command cache, so the next tick comes from the running timer (SATcontrol.ino:4789-4791, SATcontrol.ino:4934-4936). A flame the thermostat lit during a flow hand-back does not move a paused OFF phase: it is cut until the off time is over, unless a PWM entry was still pending (SATcontrol.ino:4861-4870).

The pause ends on the first tick that reaches step 9 (SATcontrol.ino:9584-9586, SATcontrol.ino:1989-1994). The next ON phase follows the normal off time, or starts at once when a PWM entry was still pending. The off time counts from the pause when the pause cut an ON phase; a pause in an OFF phase keeps the older anchor (SATcontrol.ino:1963-1967). The saved flag becomes on again on the next loop pass that saves it (SATcontrol.ino:4483-4485). A restart during a pause restores CONTINUOUS. There is no setting that chooses the mode after a stop.

**Cold cutoff.** It latches when the requested setpoint is at or below the cold setpoint (28.2 °C radiators, 22.0 °C underfloor) and releases only above cold setpoint + hysteresis (0.5 °C radiators, 0 underfloor) (SATcontrol.ino:141-144, SATchEnable.h:71-73, SATcontrol.ino:9508). The "cold threshold" used by the other PWM gates includes the hysteresis while latched (SATcontrol.ino:509-512).

**Cold cut hold (heat pump and hybrid).** If the latch closes while the last sent CH was 1, the flame burns, no hot water runs and the burn is shorter than the minimum burn, the effects of the cut wait for the minimum burn (SATcontrol.ino:1537-1561, SATcontrol.ino:1551-1552). A hold can only begin on the tick the latch sets, and not after a start, a resume or a hot-water draw (SATcontrol.ino:1521-1527, SATcontrol.ino:1544-1548). While held, the cutoff does not clear CH (the tolerance band still can), the PWM schedule does not run, and PWM keeps the previous CS (SATchEnable.h:99-100, SATcontrol.ino:9584, SATcontrol.ino:1828-1829).

**Tolerance band.** CH is held off while the largest room error (target minus room) is -0.1 °C or lower; after such a stop CH stays off for at least 600 s (counted as already passed when CH was already 0, and not applied without a usable room temperature). A lit burn is first allowed to reach the minimum burn. PWM phases and CS continue In ECO only the main room counts (SATchEnable.h:27-30, SATchEnable.h:35-52, SATcontrol.ino:1513-1518, SATcontrol.ino:9514-9548).

#### 4b. Flow and return temperature validity

- The firmware keeps one feed for the flow (MsgID 25) and one for the return (MsgID 28). Only the boiler's own reply to a read feeds them; a frame made by the gateway, a replayed line and a parity error do not (OTGW-Core.ino:6530-6540).
- A sample is fresh while its age is below the window: 60 s for the flow, 5 minutes for the return (SATboilerFeed.h:104-107, SATcontrol.ino:3377, SATcontrol.ino:3382).
- The classes are Unsupported (Unknown-DataID), Valid, FreshZero (a fresh 0.0), NeverReceived, DataInvalid and Stale; only Valid and FreshZero count as fresh. A Data-Invalid reply does not end a sample that is still inside the window (SATboilerFeed.h:111-124).
- A flow that is not fresh causes the hand-back; in the class NeverReceived (no MsgID 25 reply at all this boot) this waits until 360 s after the SAT start; a Data-Invalid or Unknown-DataID reply gives another class and no wait (SATcontrol.ino:3381, SATcontrol.ino:4951-4955, SATboilerFeed.h:114-118). While the boiler fault bit is set, the fault stop runs instead of the hand-back (SATcontrol.ino:4960, SATcontrol.ino:4969-4975).

#### 5. The CS override in PWM mode: flame-off setpoint and modulation suppression

`satApplyPWM()` first takes the previous CS (the last control CS if above 10, else the requested setpoint) (SATcontrol.ino:1820), then the first matching row:

| # | Condition | CS | Citation |
|---|---|---|---|
| 0 | No flow temperature | Requested setpoint, with the pre-flame floor | SATcontrol.ino:1822-1827, SATcontrol.ino:2772-2775 |
| 1 | Hot water, or requested at or below the cold threshold | Previous CS | SATcontrol.ino:1828-1830 |
| 2 | OFF phase | 10 °C; hold cleared | SATcontrol.ino:1831-1833 |
| 3 | ON phase, overshoot protection off | Flame on: previous CS. Flame off: previous CS raised to the pre-flame floor | SATcontrol.ino:1838 |
| 4 | ON phase, flame off, no return value yet and the boiler not yet classed as without a return temperature | Previous CS raised to the pre-flame floor | SATcontrol.ino:1845 |
| 5 | ON phase, flame off | Flame-off hold, raised to `fMinStartSetpoint` | SATcontrol.ino:1846-1847 |
| 6 | ON phase, flame on, within `fModSupDelay` after flame on | The stored hold (recomputed from the live flow without a return temperature), or the previous CS if no hold is stored | SATcontrol.ino:1849-1853 |
| 7 | ON phase, flame on, delay passed | **Suppression**: `flow - fModSupOffset`, in [10, maximum] | SATcontrol.ino:1855-1857 |

- **Flame-off hold**: `return + fFlameOffOffset`, clamped to [cold setpoint, maximum]; without a return temperature the flow temperature replaces the return (SATcontrol.ino:1297-1303).
- **Pre-flame floor**: the larger of the cold setpoint and `fMinStartSetpoint`, capped at the maximum. The unfloored value is remembered as the previous CS (SATcontrol.ino:1332-1339, SATcontrol.ino:9617-9621).
- The delay of rows 6 and 7 counts from the cycle tracker's last flame-on time (SATcontrol.ino:1355-1357).

After this, the tick applies the clamp and the cold cutoff (part 2, steps 12 and 13).

**The 3 s refresh.** Between ticks `satPwmSuppressionRefresh()` recomputes the suppression CS when all of these hold (SATcontrol.ino:1863-1879): 3 s timer due; SAT enabled, active, not tripped; PWM ON phase; overshoot protection on; no simulated hot water; live fault and hot-water bits clear; valves open and no summer simmer; flame on and delay passed; flow temperature present; requested setpoint above the cold threshold; current final setpoint above 10. It caps the value at the effective maximum, stores it, and queues `CS=` only when it changed at 0.1 °C or the last send is 300 s old (SATcontrol.ino:1881-1887, SATcontrol.ino:701-715). It sends no MM or CH and does not change the phase.

**How suppression ends.** At the tick where the ON phase ends CS becomes 10. When the flame goes out the refresh stops and the next tick sends the flame-off hold; until then the last suppressed CS stays on the boiler (SATcontrol.ino:1874, SATcontrol.ino:9207). A pause, a mode change or a new loss of the flow temperature also ends it (SATcontrol.ino:1978, SATcontrol.ino:1911). During a hot-water draw nothing recomputes it.

**Keeping CS alive.** A tick sends CS when it changed or 29 s after the last send (SATcontrol.ino:723-744). Between ticks the CS repeat re-sends the last CS after 31 s, and retries a dropped one after 5 s; it pauses while the fault or hot-water bit is set (`SlaveStatus & 0x05`) (SATcontrol.ino:829-845). On a PIC board a keepalive re-sends the last CS of 8 °C or more after 31 s; it has no fault or hot-water gate, so `CS=` can go out during a draw (SATcontrol.ino:755-771). Repeats are capped at the current effective maximum (SATcontrol.ino:655-661).

**Boiler without a return temperature.** This applies when there is no fresh return value and either MsgID 28 is confirmed unsupported with no board sensor, or the value has been missing for 5 minutes; a fresh reading of exactly 0 without a board sensor also counts (SATcontrol.ino:3464-3472).

1. The hold uses the flow temperature, also inside the delay (SATcontrol.ino:1299, SATcontrol.ino:1853).
2. **Start-up flood.** After a CH flame-on in a PWM ON phase or in continuous mode, with overshoot protection on, for `fModSupDelay` one action per second: even seconds `CS=` hold, odd seconds `PM=25` (skipped while another `PM=` is pending) (SATcontrol.ino:2025-2035, SATcontrol.ino:2048-2085).
3. When the delay has passed, one forced `CS=` follows at once: the suppression value in PWM, the continuous rule in continuous mode (SATcontrol.ino:2056-2071).
4. `MI=500` is queued once per boot on PIC boards: at once for boilers with that manufacturer quirk, else after 5 minutes without a return temperature (SATcontrol.ino:2092-2106).

#### 6. Maximum relative modulation (MM)

`satComputeMM()` (SATcontrol.ino:563-571):

1. PWM mode (both phases): heat pump or hybrid gives `iMaxRelModulation`; any other source gives 0.
2. Other modes: `iMaxRelModulation`.
3. Heat pump or hybrid with a result of 0: 100.
4. Geminox quirk: at least 10.

Stops send the configured maximum without rules 3 and 4: fault, summer simmer, valves closed (SATcontrol.ino:9333, SATcontrol.ino:9390, SATcontrol.ino:9406), and the cold cutoff (SATcontrol.ino:1985, SATcontrol.ino:9684). During a hot-water draw MM is the non-PWM value (SATcontrol.ino:8928-8931).

MM and CH are sent when they change and repeated about once a minute (SATcontrol.ino:625-628, SATcontrol.ino:785-815). On Immergas, `TP=11:12=min(MM, 80)` is queued before every `MM=` (SATcontrol.ino:792-796). In PWM mode SAT sends the computed number, not `MM=T` (SATcontrol.ino:567, SATcontrol.ino:9691). `MM=T` is part of the release (SATcontrol.ino:909-914).

#### 7. Continuous mode CS (for comparison)

`satContinuousSetpoint()` (SATcontrol.ino:2807-2836). "Start rule" means overshoot protection on, no hot water, requested above the cold threshold.

1. Start rule, flame off: flame-off hold raised to `fMinStartSetpoint`; without a return value yet, the clamp below raised to the pre-flame floor (SATcontrol.ino:2810-2817).
2. Start rule, within `fModSupDelay` after a CH flame-on: the hold, else the previous CS (SATcontrol.ino:2819-2822).
3. Until 60 s after a CH flame-on: `max(requested, flow - fModSupOffset)` (SATcontrol.ino:2824-2828).
4. Protection off, flame off: the clamp below raised to the pre-flame floor (SATcontrol.ino:2833-2834).
5. Otherwise the clamp: flame off, flow missing or above 100, or flow at or below the request: the requested value. Else `floor = flow - fFlowOffset`; a rising request gives `max(requested, floor)`, otherwise `max(requested, min(floor, previous CS))` (SATcontrol.ino:2765-2793).

Every 5 s while the flame burns this is recomputed between ticks and sent through the CS sender (SATcontrol.ino:2843-2864).

#### 8. Timeline example (firmware defaults, radiators, gas boiler, `bOvershootProtection` on)

Assumed: radiators, gas boiler, defaults (3 cycles per hour, base offset 27.2, overshoot protection on), requested setpoint constant 40 °C, flow constant 47.2 °C, return 30 °C, previous CS from continuous mode, no hourly limit reached, control interval 30 s. The temperatures are inputs chosen for the arithmetic, not a measurement.

Duty = (40 - 27.2) / (47.2 - 27.2) = 0.64. Period 1200 s, range 3: on 768 s, off 432 s.

| Time | Event | State | CS | MM | CH |
|---|---|---|---|---|---|
| tick N, flame off, mode just became PWM through an end-of-cycle OVERSHOOT before this tick | PWM entry: ON without off wait | ON, waiting for ignition | Flame-off hold 30 + 18 = 48 | 0 | 1 |
| t1 | Flame on (loop pass) | still waiting until a tick | no new CS from the schedule | 0 | 1 |
| first tick after t1 | Flame sync: anchor and ignition = now | ON | 48 if less than 20 s since t1, else 46.2 | 0 | 1 |
| from t1 + 20 s, every 3 s | Refresh | ON | flow - 1 = 46.2 | not sent | not sent |
| first tick at least 768 s after the sync tick | ON expiry | OFF | 10 | 0 | 0 |
| first tick at least 432 s after that | New ON phase | ON | 48 with the flame off | 0 | 1 |

The duty of a tick uses the flow of that moment, so with a real boiler the times change from tick to tick. Citations: SATcontrol.ino:1622-1676, SATcontrol.ino:1726-1791, SATcontrol.ino:1846-1857, SATcontrol.ino:563-571, SATchEnable.h:99-102.

<a id="s4-formulas"></a>

### Formulas

Duty (SATcontrol.ino:1626-1644):

```
baseOffset = 20.0 underfloor, else 27.2                      (SATcontrol.ino:135-136, SATcontrol.ino:455-459)
BT = filtered value within 31 s after the ignition of this ON phase, else flow
if ON phase:            lastOnBT = BT
else if lastOnBT > 0:   BT = lastOnBT
BT = max(BT, baseOffset + 1)
duty = clamp((requested - baseOffset) / (BT - baseOffset), 0, 1)
```

Thresholds (SATcontrol.ino:1647-1649, SATcontrol.ino:1679-1682):

```
minOn     = 600 s heat pump, else 180 s                      (SATcontrol.ino:527-529)
period    = heat pump: iHpCycleSeconds (1800, 2400, 3600, 10800)
            hybrid: 2400 if set, else 1800
            else: 3600 / cycles per hour (3 or 4)            (SATcontrol.ino:515-555)
max       = 2 x period
dutyLower = minOn / period
dutyUpper = 1 - dutyLower
dutyMin   = dutyLower / 2
dutyMax   = 1 - dutyMin
```

On and off times, first matching row (SATcontrol.ino:1687-1736):

| Range | On time | Off time |
|---|---|---|
| duty >= dutyMax (5) | max, phase ON, no expiry | 0 |
| duty < dutyMin, flame on and no hot water | minOn | max - minOn |
| duty < dutyMin, otherwise | 0 (no ON phase) | max |
| duty <= dutyLower | minOn | minOn x (1 - duty) / duty, at most max - minOn |
| duty <= dutyUpper | duty x period, at least minOn | period - duty x period (computed before the floor) |
| otherwise (4) | minOn / (1 - duty) - minOn, at least minOn | minOn |

Setpoints:

```
flameOffHold = clamp((noReturn ? flow : return) + fFlameOffOffset, coldSetpoint, maximum)   (SATcontrol.ino:1297-1303)
suppression  = clamp(flow - fModSupOffset, 10, maximum)                                     (SATcontrol.ino:1346-1351)
CH = 0 if (not held and requested <= cold threshold) or band off
       or (PWM drives the setpoint and OFF phase), else 1                                   (SATchEnable.h:99-102)
PWM drives the setpoint = flow present, no hot water, requested > cold threshold,
       and (overshoot protection on or OFF phase)                                           (SATcontrol.ino:1808-1811)
```

<a id="s4-constants-and-defaults"></a>

### Constants and defaults

| Name | Value | Citation |
|---|---|---|
| Minimum on time: gas and hybrid / heat pump | 180 / 600 s | SATcontrol.ino:527-529 |
| Minimum off time: heat pump / others | 600 / 0 s | SATcontrol.ino:535-537 |
| Minimum burn hold floor `PWM_HEATER_STARTUP_MS` | 180 s | SATcontrol.ino:1275, SATcontrol.ino:1488-1491 |
| `PWM_IGNITION_WAIT_MS` | 600 s | SATcontrol.ino:1279 |
| BT filter window / slack / weight of the new sample | 30 s / 1 s / 0.3 | SATcontrol.ino:1284, SATcontrol.ino:1287, SATcontrol.ino:1662 |
| `iCyclesPerHour` default / allowed | 3 / 3 or 4 | SATtypes.h:655, settingStuff.ino:1593 |
| `iHpCycleSeconds` default / allowed | 1800 / 1800, 2400, 3600, 10800 | SATtypes.h:574, settingStuff.ino:1432 |
| Hourly ring size / window | 16 / 3600 s | SATcycles.ino:56, SATcycles.ino:404 |
| `iControlInterval` default / allowed | 30 / 10 to 300 s | SATtypes.h:577, settingStuff.ino:1457-1458 |
| `iMaxRelModulation` default / allowed | 100 / 0 to 100 % | SATtypes.h:585, settingStuff.ino:1467 |
| `fPwmSwitchMargin` default / allowed | 3.0 / 0.5 to 5.0 °C | SATtypes.h:588, settingStuff.ino:1470 |
| Margin migration | A stored 1.5 or 2.0 without the `SATpwmmargin3` marker becomes 3.0 once | settingStuff.ino:787-794 |
| Slope reset of 2.0.2 | A file without the `SATcurvereset202` marker gets the slope 2.0 once, and the window and the step history go (TASK-3984) | settingStuff.ino, block `sat-curvereset-migrate` |
| `fModSupDelay` default / allowed | 20 / 0 to 120 s | SATtypes.h:589, settingStuff.ino:1472 |
| `fModSupOffset` default / allowed (below the flow temperature) | 1.0 / 0 to 5 °C | SATtypes.h:590, settingStuff.ino:1473 |
| `fMinStartSetpoint` default / allowed | 22 / 10 to 80 °C | SATtypes.h:560-568, settingStuff.ino:1476 |
| `fFlameOffOffset` default / allowed | 18 / 0 to 30 °C | SATtypes.h:602, settingStuff.ino:1504 |
| `bOvershootProtection` default | true | SATtypes.h:605 |
| `fFlowOffset` default / allowed | 2.0 / 0.5 to 10 °C | SATtypes.h:606, settingStuff.ino:1509 |
| Underheat margin | 3.0 °C | SATcycles.ino:36 |
| Overshoot / underheat / saturation sustain | 60 / 180 / 300 s | SATcycles.ino:35, SATcycles.ino:40, SATcycles.ino:46 |
| Flame time before underheat counts | 180 s | SATcycles.ino:45 |
| Hot-water guard | 300 s | SATcycles.ino:50 |
| Cold setpoint radiators / underfloor | 28.2 / 22.0 °C | SATcontrol.ino:141-142 |
| Cold hysteresis radiators / underfloor | 0.5 / 0 °C | SATcontrol.ino:143-144 |
| Minimum CS | 10 °C | SATcontrol.ino:140 |
| Tolerance band / minimum CH off | 0.1 °C / 600 s | SATchEnable.h:27-30 |
| Continuous start window | 60 s | SATcontrol.ino:988 |
| Suppression / continuous refresh | 3 / 5 s | SATcontrol.ino:1003, SATcontrol.ino:1005 |
| CS repeat / slack / retry | 30 / 1 / 5 s | SATcontrol.ino:636-638 |
| MM and CH repeat | 60 s (1 s slack) | SATcontrol.ino:625-628 |
| Change-checked refresh of the 3 s CS | 300 s | SATcontrol.ino:618 |
| `SAT_PWM_MIN_ON_SEC`, `SAT_FLOW_OFFSET_CONTINUOUS` | 180, 5.0 (defined, not used) | SATcontrol.ino:146-147 |

<a id="s4-state-kept-between-passes"></a>

### State kept between passes

| Variable | Meaning | Citation |
|---|---|---|
| `state.sat.eControlMode` | OFF, CONTINUOUS, PWM | SATcontrol.ino:1938 |
| `state.sat.bPwmFlameRequested`, `fPwmDutyCycle` | Phase and last duty | SATtypes.h:246-247 |
| `_pwm_lastUpdateMs` | Phase anchor: the on time and off time count from it | SATcontrol.ino:1468, SATcontrol.ino:1672, SATcontrol.ino:1583, SATcontrol.ino:1901 |
| `_pwm_waitingForFlame`, `_pwm_flameOnMs` | Ignition wait and ignition time of this ON phase | SATcontrol.ino:1475-1481 |
| `_pwm_entryPending` | Next schedule step may start ON without off wait | SATcontrol.ino:1264, SATcontrol.ino:1622-1623 |
| `_pwm_paused` | PWM suspended, mode stays PWM | SATcontrol.ino:1265, SATcontrol.ino:1960-1961 |
| `_pwm_effectiveBoilerTemp`, `_pwm_lastOnFlowTemp` | Filtered BT; BT frozen for the OFF phase | SATcontrol.ino:1662, SATcontrol.ino:1635-1638 |
| `_pwm_flameOffHoldSetpoint` | Stored flame-off hold | SATcontrol.ino:1846 |
| `_sat_lastControlCS` | Previous CS | SATcontrol.ino:9616-9621 |
| Saved PWM flag | `/sat_pwm_state.json`, written when the value changes; not written while the mode is OFF. It decides whether PWM is restored after a restart | SATcontrol.ino:4447-4458, SATcontrol.ino:4483-4485 |
| Sustain timers and hot-water guard | Flags and start times | SATcycles.ino:203-228 |
| Hourly start ring | Start times of the last hour | SATcycles.ino:390-409 |
| Command cache | Last sent CS, MM, CH and times; cleared on OpenTherm coming online, among others | SATcontrol.ino:672-681, SATcontrol.ino:9084-9087 |

<a id="s4-outputs-to-the-boiler-to-entities"></a>

### Outputs (to the boiler, to entities)

**To the boiler** (tick end, in this order, SATcontrol.ino:9688-9698):

| Output | Command | Citation |
|---|---|---|
| Control setpoint | `CS=` with one decimal | SATcontrol.ino:723-744 |
| Maximum relative modulation | `MM=` (Immergas: `TP=11:12=` first) | SATcontrol.ino:785-804 |
| CH enable | `CH=1` or `CH=0` | SATcontrol.ino:808-815 |

Between ticks: the suppression refresh, the continuous refresh, the flood, the CS repeat and the PIC keepalive send `CS=` (part 5). Without a command interface for 5 ticks SAT trips and is disabled (SATcontrol.ino:155, SATcontrol.ino:9702-9709).

**To entities (MQTT):** `sat/mode` (actual mode) and `sat/control_mode` (SATcontrol.ino:5815-5818); `sat/setpoint` (SATcontrol.ino:6007); `sat/pwm_duty` (SATcontrol.ino:6071); `sat/cycles_this_hour` (PWM start count, SATcontrol.ino:6076); PWM phase topics `sat/pwm_phases_not_ignited`, `sat/pwm_last_cmd_on_s`, `sat/pwm_last_ignition_delay_s`, `sat/pwm_last_flame_on_s`, `sat/pwm_last_ignited` (SATcontrol.ino:6077-6083); `sat/current_modulation` (SATcontrol.ino:6185); `sat/modulation_state` OFF, HOT_WATER, PWM_OFF, COLD (flow below 22 °C) or ACTIVE (SATcontrol.ino:6341-6356); `sat/pwm_state` IDLE (mode not PWM), ON or OFF (SATcontrol.ino:6357-6362); `sat/requested_setpoint` (SATcontrol.ino:6374-6378). A pause has no status of its own; `sat/pwm_state` then reads OFF because the phase is OFF (SATcontrol.ino:1965, SATcontrol.ino:6357-6362).

**Status JSON:** `control_mode`, `pwm_switch_margin`, `cycles_this_hour`, PWM phase fields, `pwm_duty`, `pwm_flame_req`, `mod_suppressed`, `current_modulation` (SATcontrol.ino:5434, SATcontrol.ino:5470-5481, SATcontrol.ino:5518-5521, SATcontrol.ino:5560).

**PWM phase telemetry:** for each ON phase the firmware records commanded and final on time, length, ignition delay, flame time and whether it ended normally or was cut; the last 8 are kept and counters are summed (SATcontrol.ino:1373, SATcontrol.ino:1400-1451).

<a id="s4-edge-cases"></a>

### Edge cases

- **Overshoot protection off.** PWM is still entered (part 3). The schedule and the OFF phase (CS 10, CH 0) work as usual; the ON phase has no hold and no suppression, only the pre-flame floor (SATcontrol.ino:1831-1838, SATcontrol.ino:1808-1811). MM is still 0 for a gas boiler.
- **Hot water during PWM.** The ON and OFF timers keep running, a phase change can happen on a hot-water tick, and only MM is sent (SATcontrol.ino:9238-9269). A hot-water flame counts as "flame burning" for an ON start or flame sync made during the draw (SATcontrol.ino:1622-1676).
- **No ignition.** The ON phase waits 600 s, then runs on its normal timer from the phase start. There is no abort (SATcontrol.ino:1747-1761).
- **Relight inside an ON phase** (after a flame-out). The anchor and the ignition time stay; the code does not wait for ignition again (SATcontrol.ino:1653-1676). The suppression delay starts again from the new flame-on (SATcontrol.ino:1355-1357).
- **Range 5.** No expiry; the off time is 0, so after 300 s of qualifying ticks the saturation exit ends PWM (SATcontrol.ino:1705, SATcycles.ino:1477-1481).
- **Range 1 without flame.** On time 0, no ON phase starts (SATcontrol.ino:1716-1717, SATcontrol.ino:1771).
- **Request at the cold setpoint.** Equal counts as no demand (SATchEnable.h:73, SATcontrol.ino:1828).
- **Heat pump.** 600 s minimum on and off, its own period, no hourly limit, cold cut hold (SATcontrol.ino:527-555, SATcycles.ino:429, SATcontrol.ino:1537-1561). MM in PWM is the configured maximum, or 100 when that is 0.
- **Control interval above 60 s.** The sustain timers have no maximum gap; they fire on the first tick at least their length after the first qualifying tick (SATcycles.ino:211-218).

<a id="s4-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. **Writer of `iRequestedControlMode`.** `sat/control_mode` publishes it (SATcontrol.ino:5817); a search found no assignment besides the default 0 (SATtypes.h:252).
2. **Mode after a stop.** A setting that selects continuous instead of PWM after a stop was not found; a pause always resumes PWM (SATcontrol.ino:1989-1994).
3. **Unused code.** `satPwmAtMaxDuty()` and the flag `_pwm_mmRelease` with its 1.03 threshold have no effect on MM (SATcontrol.ino:1260, SATcontrol.ino:1692).
4. **Effect on the boiler.** What a boiler does with `CS = flow - 1` and `MM=0` is boiler behaviour and not in this firmware.
5. **Command handling below SAT.** How the PIC or OT-Direct turn `CS=`, `MM=` and `CH=` into OpenTherm messages was not read for this section.
6. **Timing on a device.** The timeline and the effect of the 30 s BT window at the default interval follow from the code; they were not measured.

---

<a id="s5"></a>
## Boiler state, flame and cycle tracking (OTGW firmware, as built)

Source: OTGW-firmware 2.0.0-beta.895, commit 3e6b7e4b6. Bare file names are relative to `src/OTGW-firmware/`; paths starting with `src/libraries/` are relative to the repository root. Statements marked "derived from the order of the code" follow from reading statement order; they were not run on a device or in a test. Code comments are not used as evidence of behaviour; where a comment disagrees with the code, the mismatch is listed under "Not found in the code / unclear".

<a id="s5-purpose"></a>

### Purpose

The firmware watches the boiler through separate pieces of code, not one shared snapshot:

1. **Cycle tracker (SATcycles.ino)**: a "cycle" is one flame-on period, from a flame OFF to ON edge to the next ON to OFF edge (SATcycles.ino:1077, SATcycles.ino:1139). At flame-off it classifies the cycle (SATtypes.h:63-74), records it in a 4 h window, a 24 h window of hourly buckets and a set of moving averages, and can switch between continuous and PWM control on the verdict (SATcycles.ino:1186-1258). It also keeps a rolling one-hour count of PWM starts (SATcycles.ino:388-440), a "cycle phase" label (SATcycles.ino:1334-1349) and the sustained-condition mode switches (SATcycles.ino:1383-1489).
2. **Boiler status evaluator** (`satUpdateBoilerStatus`, SATcontrol.ino:1063-1208): keeps its own previous flame, modulation, flow and setpoint values and its own flame timestamps (SATcontrol.ino:974-981), and derives one `SATBoilerStatus` label (SATtypes.h:104-110).
3. **Modulation reliability tracker** (`satUpdateModulationReliability`, SATcontrol.ino:6943-6966): an 8-value ring of flame-on modulation readings.
4. **Flame status tracker** (`satUpdateFlameStatus`, SATcontrol.ino:7024-7091): a health label (SATtypes.h:100-103).

Two further flame-based items are outside this section: the per-phase PWM records (commanded against realised ON time and ignition delay; telemetry, SATcontrol.ino:1399-1451) and the `no_ignition` and `heating_failure` diagnostic events (SATcontrol.ino:8992-9054, fed once per control tick at SATcontrol.ino:9664-9678).

<a id="s5-inputs"></a>

### Inputs

**Boiler values** (there is no frozen snapshot record; each function reads the live values when it runs):

| Value | Source | Where it is used in this area |
|---|---|---|
| flame | `satIsFlameOn()`: `Statusflags & 0x08`, or `state.sat.bSimFlameOn` in simulation (SATcontrol.ino:3475-3479) | edge detection (SATcontrol.ino:9155), boiler status (SATcontrol.ino:1065), modulation reliability (SATcontrol.ino:6946), flame status (SATcontrol.ino:7046), sustained overshoot switch (SATcycles.ino:1395), underheat exit (SATcycles.ino:1454) |
| hot water active | live slave bit `SlaveStatus & 0x04` or a simulated draw, read on every pass (SATcontrol.ino:9150-9152); `state.sat.bDhwActive`, refreshed only on the control tick (SATcontrol.ino:9228-9232); for cycle samples `Statusflags & 0x0004`, or `bDhwActive` in simulation (SATcycles.ino:1027-1035) | DHW guard; boiler status, off-with-demand, DHW guard; cycle kind and DHW-in-tail |
| central heating (`central_heating`) | cycle samples use the master CH-enable bit `Statusflags & 0x0100`, or in simulation a commanded setpoint above 10 °C (SATcycles.ino:1027-1035, SATcontrol.ino:140); off-with-demand uses the slave CH-mode bit `Statusflags & 0x02` (SATcycles.ino:1085) | cycle kind; off-with-demand |
| setpoint | `state.sat.fFinalSetpoint`, SAT's own control setpoint, not a value reported by the boiler. The control tick writes it (SATcontrol.ino:9623), and so do paths between ticks such as the 3 s PWM suppression refresh (SATcontrol.ino:1885) | boiler status, cycle start, per-sample error, off-with-demand, flame status |
| flow temperature | `satGetFlowTemp()`: `Tboiler` while the feed is fresh (60 s window), else 0.0; in simulation the modelled flow plus noise (SATcontrol.ino:3377, SATcontrol.ino:3434-3438) | everywhere in this area |
| return temperature | `satGetReturnTemp()`: `Tret` while fresh (MsgID 28 within 5 minutes, or the board sensor), else 0.0 (SATcontrol.ino:3382, SATcontrol.ino:3399-3402, SATcontrol.ino:3441-3445) | flow-return delta (SATcycles.ino:1280-1284) |
| relative modulation | `OTcurrentSystemState.RelModLevel` read directly, also in simulation (SATcontrol.ino:1066, SATcontrol.ino:6947) | boiler status, modulation reliability |

`Statusflags` holds the master status in the high byte and the slave status in the low byte (SATcontrol.ino:3478, OTGW-Core.ino:3241). It is written when a MsgID 0 frame passes the master-topic validity test (OTGW-Core.ino:3239-3241, OTGW-Core.ino:5716) and by the PS summary path (OTGW-Core.ino:5587-5589, OTGW-Core.ino:2731-2741). OT-Direct feeds its frames into the same parser through a queue (OTDirect.ino:1655-1684). In the low byte, bit 1 is slave "CH mode", bit 2 slave "DHW mode" and bit 3 "flame status" (OTGW-Core.ino:3210-3213).

**Controller values read by this area:**

| Value | Source |
|---|---|
| requested setpoint | `_sat_requestedSetpoint`: the request of the last control tick (SATcontrol.ino:1271, SATcontrol.ino:9506), recorded once per tail second (SATcycles.ino:1011-1014) |
| PWM mode | `state.sat.eControlMode == SAT_MODE_PWM` at flame-off (SATcycles.ino:1189) |
| PWM idle | `satPwmIsIdle()` (SATcontrol.ino:2008) |
| PWM on-time | `satPwmLastOnTimeMs()` (SATcontrol.ino:2003), set by the PWM schedule (SATcontrol.ino:1706, SATcontrol.ino:1736) |
| PWM off-time | `satPwmLastOffTimeMs()` (SATcontrol.ino:1999) |
| PWM phase | `state.sat.bPwmFlameRequested` (SATcycles.ino:1202, SATcycles.ino:1442) |
| heating-off marker | `state.sat.bHeatingOff`, set by the heating-off helper (SATcontrol.ino:1958), cleared when the tick writes a real control setpoint (SATcontrol.ino:9624) and by `satDisable()` (SATcontrol.ino:4676) |
| overshoot margin | `settings.sat.fPwmSwitchMargin`, default 3.0 °C (SATtypes.h:588), setting `SATpwmswitchmargin`, clamped to 0.5 to 5.0 (settingStuff.ino:1470); ADR-306 |

The cycle code stores no outside temperature and no maximum modulation per sample (SATcycles.ino:993-1043, SATcycles.ino:1263-1352).

<a id="s5-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

#### 1. When a pass runs (sampling cadence)

`loop()` calls `satControlLoop()` on every pass while no flash is in progress (OTGW-firmware.ino:1413, OTGW-firmware.ino:1450). It calls `satControlLoopRun()` (SATcontrol.ino:8900-8908). Flame tracking sits behind several early returns, in this order:

| Order | Gate that ends the pass | Citation |
|---|---|---|
| 1 | MQTT fallback step asks for it | SATcontrol.ino:9090 |
| 2 | SAT disabled or flashing (an active SAT is disabled first) | SATcontrol.ino:9095-9108 |
| (not a gate) | the simulation update runs here | SATcontrol.ino:9117 |
| 3 | safety trip | SATcontrol.ino:9123 |
| 4 | first 60 s after a boot | SATcontrol.ino:9135, SATcontrol.ino:4846-4854 |
| 5 | OpenTherm link lost | SATcontrol.ino:9137, SATcontrol.ino:4760-4796 |
| 6 | restart, outside-temperature and flow-temperature gates (including the hand-backs) | SATcontrol.ino:9140, SATcontrol.ino:4872-5004 |

Only a pass that gets past all of them runs edge detection (SATcontrol.ino:9154-9167) and `satCycleSample()` (SATcontrol.ino:9171). A flame edge during a gated span is therefore seen late, or not at all when the flame changes twice (derived from the order of the code). The exception is simulation, which calls `satCycleOnFlameChange()` itself at its own flame transitions, before gates 3 to 6 (SATcontrol.ino:7251-7264); the later call from edge detection does nothing because the handler only acts on a change of its own flame state (SATcycles.ino:1077, SATcycles.ino:1139).

Cadences:

| Cadence | What runs | Citation |
|---|---|---|
| every pass past the gates | DHW bit note, flame edge detection, `satCycleSample()` | SATcontrol.ino:9150-9171 |
| about 1 Hz (inside `satCycleSample`) | flow ring and tail ring sample | SATcycles.ino:1289-1302 |
| every 60 s | 4 h and 24 h window statistics | SATcontrol.ino:1001, SATcontrol.ino:9174-9177 |
| control tick, `iControlInterval` (default 30 s, clamped 10 to 300) | modulation reliability, flame status, boiler status, sustained switches | SATtypes.h:577, settingStuff.ino:1457, SATcontrol.ino:9207, SATcontrol.ino:9421-9434, SATcontrol.ino:9572-9596 |

The three status functions run only if the tick gets past these returns: hot water (SATcontrol.ino:9238-9269), boiler fault bit (SATcontrol.ino:9327-9340), summer simmer (SATcontrol.ino:9382-9395) and closed valves (SATcontrol.ino:9399-9411). On those ticks boiler status, flame status and modulation reliability keep their previous values. The cycle tracker runs before the tick, so it is not affected by them.

The cycle tracker and the boiler status evaluator detect flame edges independently: the tracker on every pass (SATcontrol.ino:9157), the evaluator only on control ticks through `_bs_prevFlame` (SATcontrol.ino:1073-1083, SATcontrol.ino:1204). On consecutive ticks that reach the evaluator its flame timestamps can lag the real edge by up to one control interval. The hot-water, boiler-fault, summer-simmer and closed-valve ticks return before it (SATcontrol.ino:9269, SATcontrol.ino:9339, SATcontrol.ino:9395, SATcontrol.ino:9411), so across such a span the lag can be as long as the span and short flames are not seen by it at all (derived from the order of the code).

#### 2. Start-up (firmware boot)

In the order the code runs:

1. `setup()` calls `initSAT()` (OTGW-firmware.ino:777).
2. `initSAT()` resets the PID, restores saved PID, energy, preset and heating-curve state (SATcontrol.ino:7105-7112), then calls `satCycleInit()` (SATcontrol.ino:7113). No other caller of `satCycleInit()` was found.
3. `satCycleInit()` (SATcycles.ino:320-386):
   - cycle flame state off, flame-on time 0, flame-off time = now (SATcycles.ino:322-324);
   - sustained-condition timers cleared (SATcycles.ino:328);
   - PWM start counter, flow ring, tail arrays, 4 h window and 24 h window emptied, and their `state.sat` outputs zeroed (SATcycles.ino:329-367);
   - shape accumulators reset, previous flame-off = now, "off gap known" = false, off-with-demand 0 (SATcycles.ino:368-381);
   - the intra-day heating-curve sample buffer emptied (SATcycles.ino:382-385).
4. `initSAT()` then resets PWM and sets SAT inactive with mode OFF (SATcontrol.ino:7114-7117), drops any heat request of the flame status tracker (SATcontrol.ino:7118), stamps the SAT start time (SATcontrol.ino:7130), and when SAT is enabled restores the control mode: continuous, or PWM when the saved PWM flag says so (SATcontrol.ino:7139-7141, SATcontrol.ino:4471-4480). ADR-305.
5. For the first 60 s no pass gets as far as edge detection, `satCycleSample()` or the control tick; the only exception is the simulation's own flame-change calls (part 1). The count starts at `initSAT()`, or at the gateway's own first OpenTherm frame on OT-Direct when that was earlier (SATcontrol.ino:4831-4854).
6. The restart step then decides once whether the restored state is valid: the PID state restored and a fresh outside temperature. If not, it hands the boiler back (SATcontrol.ino:4875-4893); without a command interface the step keeps waiting (SATcontrol.ino:4880). The step has its own 60 s wait for NTP, but it counts from the same moment as the 60 s silence, so it adds no time (SATcontrol.ino:4818, SATcontrol.ino:4831, SATcontrol.ino:4850, SATcontrol.ino:4876-4878). Outside simulation it then waits for a first boiler reply (SATcontrol.ino:4902), then for a fresh outside temperature (SATcontrol.ino:4907-4933), then for a fresh flow temperature; a flow temperature that was never received gets 360 s from the SAT start before it counts as missing (SATcontrol.ino:3381, SATcontrol.ino:4952-4979). While the boiler fault bit is set, the outside and flow gates let the pass through (SATcontrol.ino:4915, SATcontrol.ino:4930, SATcontrol.ino:4960, SATcontrol.ino:4975).
7. The first pass that gets through all gates runs edge detection, then `satCycleSample()` (SATcontrol.ino:9154-9171). On a takeover the first control tick comes in that same pass (SATcontrol.ino:4994-4996).

State at the first tracked pass:

- `_sat_prevFlameState` = false (SATcontrol.ino:984). If the flame is already burning, that pass sees an OFF to ON edge and starts a cycle at that moment (SATcontrol.ino:9157-9161). The off gap before it is unknown, because no flame-off sample came first (SATcycles.ino:1265-1269).
- At boot the start setpoint of such a cycle is 0: `fFinalSetpoint` is still 0 (SATtypes.h:201). The same happens after a hand-back, which sets it to 0 (SATcontrol.ino:4675), when the tracker last saw the flame off and the flame is on at the first pass after it; a cycle that was still open with the flame on continues with its old start setpoint, because the hand-back does not reset the edge memory (SATcontrol.ino:4637-4712, SATcontrol.ino:9157). In both 0 cases edge detection runs before the tick that writes the setpoint (SATcontrol.ino:9157-9161, SATcontrol.ino:9623). For that cycle the overshoot seconds and the shape metrics count the flow against 0 °C plus the margin, so nearly the whole burn is counted as overshoot, and the cycle phase does not change; the per-sample classifier errors use each second's own setpoint (derived from the order of the code; SATcycles.ino:1093, SATcycles.ino:1306, SATcycles.ino:1315-1343, SATcycles.ino:1004-1007).
- Boiler status = `SAT_BS_OFF`, not yet "known" (SATtypes.h:193-194); previous flame = false, flame timestamps 0 (SATcontrol.ino:974-981).
- Modulation reliable = true until a verdict is made (SATtypes.h:316).
- Flame status = `INSUFFICIENT_DATA` (SATtypes.h:326) for the first 6 calls (SATcontrol.ino:7040-7044).
- Last cycle class `NONE`, cycle count 0 (SATtypes.h:209-211).
- Nothing of the cycle tracker is restored from storage; no code writes the 4 h window to a file (SATcontrol.ino:4570-4578, SATcycles.ino:1754-1759).

`satDisable()` does not reset the cycle tracker or the boiler status; it clears the sustained-condition timers (SATcontrol.ino:4637-4712, SATcontrol.ino:4669).

#### 3. Boiler status evaluator, every control tick

`satUpdateBoilerStatus()` does, in this order:

1. Read flame, modulation, flow, `fFinalSetpoint` and the previous status (SATcontrol.ino:1065-1070).
2. On OFF to ON (own previous flame value) set `_bs_flameOnMs`; on ON to OFF set `_bs_flameOffMs` and latch "overshoot" when the previous tick's flow was at least the previous tick's setpoint + 3.0 °C and that setpoint was not below the cold setpoint. A flame OFF to ON clears the latch (SATcontrol.ino:1061, SATcontrol.ino:1073-1086).
3. Compute demand and the flow change since the previous call (SATcontrol.ino:1089-1099).
4. Classify (part 4).
5. On a status change set `_bs_stateEntryMs` (SATcontrol.ino:1198-1200).
6. Store the status, mark it known, and store flame, modulation, flow and setpoint as "previous" (SATcontrol.ino:1202-1207).

**Modulation reliability**, earlier in the same tick (SATcontrol.ino:9421-9425):

1. With the manufacturer quirk "no relative modulation" the tracker is skipped and `bModulationReliable` forced to false (SATtypes.h:98, SATcontrol.ino:9422-9425).
2. Otherwise only with the flame on and a modulation value that is not NaN and not negative (SATcontrol.ino:6946-6948).
3. The value goes into an 8-slot ring (SATcontrol.ino:6950-6951).
4. While fewer than 8 values were counted it returns without a verdict, including the call that makes the count 8 (SATcontrol.ino:6952-6955). The first verdict comes on the 9th flame-on tick (derived from the order of the code).
5. Reliable when at least 3 of the 8 values are >= 3.0; that number is also stored in `iModChangeCount` (SATcontrol.ino:6958-6965).

#### 4. Status classification (`satUpdateBoilerStatus`)

The branches are tested in this order:

| # | Condition | Status | Citation |
|---|---|---|---|
| 1 | flame on and `bDhwActive` | `HEATING_HOT_WATER` | SATcontrol.ino:1103-1106 |
| 2 | flame off, overshoot latch set and flow > setpoint (also on the first flame-off tick) | `OVERSHOOT_COOLING` | SATcontrol.ino:1107-1111 |
| 3 | flame off on this and the previous tick, less than 60 s since flame-off, previous status HEATING, AT_SETPOINT, COOLING or POST_CYCLE | `POST_CYCLE` | SATcontrol.ino:1116-1120 |
| 4 | same, demand, less than 180 s since flame-off | `ANTI_CYCLING` | SATcontrol.ino:1121-1123 |
| 5 | same, demand, time since flame-off >= stall threshold | `STALLED_IGNITION` | SATcontrol.ino:1124-1136 |
| 6 | same, demand, otherwise | `WAITING_FLAME` | SATcontrol.ino:1137-1139 |
| 7 | flame off on both ticks, none of the above | `IDLE` | SATcontrol.ino:1141-1143 |
| 8 | first flame-on tick, flow < setpoint - 6 | `PUMP_STARTING` | SATcontrol.ino:1145-1148 |
| 9 | first flame-on tick, otherwise | `IGNITION_SURGE` | SATcontrol.ino:1149-1151 |
| 10 | flame on, less than 30 s since `_bs_flameOnMs`, flow change >= 0.5 | `IGNITION_SURGE` | SATcontrol.ino:1158-1160 |
| 11 | flame on, less than 30 s, flow falling and setpoint - flow > 6 | `PUMP_STARTING` | SATcontrol.ino:1162-1165 |
| 12 | flame on, abs(flow - setpoint) <= 1.5 | `AT_SETPOINT` | SATcontrol.ino:1167-1169 |
| 13 | flame on, setpoint - flow > 6 | `PREHEATING` | SATcontrol.ino:1182-1183 |
| 14 | flame on, modulation direction > 0 | `MODULATING_UP` | SATcontrol.ino:1184-1185 |
| 15 | flame on, modulation direction < 0 | `MODULATING_DOWN` | SATcontrol.ino:1186-1187 |
| 16 | flame on, otherwise | `HEATING` | SATcontrol.ino:1188-1190 |
| 17 | flame off, previous tick flame on | `COOLING` (one tick) | SATcontrol.ino:1193-1196 |

Notes:

- **`OFF` is never assigned by the evaluator**: every branch above sets another value, so `OFF` holds only until the first evaluation (derived from the order of the code, SATcontrol.ino:1101-1196).
- **`HEATING_HOT_WATER` is unreachable through the control tick**: the hot-water branch of the tick returns before the only call (SATcontrol.ino:9238-9269, SATcontrol.ino:9434), so `bDhwActive` is false when the evaluator runs (derived from the order of the code).
- **The setpoint is the last value SAT wrote** before this point of the tick (SATcontrol.ino:1068); the tick writes its new value later (SATcontrol.ino:9623).
- **Stall threshold**: max(600 s, 3 x last cycle duration). The last cycle counts only while it ended at most 6 h ago; the comparison is `>=` (SATcontrol.ino:1129-1135, SATtypes.h:521-533).
- **Timing is per tick.** With a 30 s tick, `POST_CYCLE` can hold on the tick after `COOLING` (30 s after the observed flame-off) and no longer one tick later (derived from the order of the code).
- **Modulation direction** (SATcontrol.ino:1174-1181): when reliable, +1 if modulation rose more than 1.0, -1 if it fell more than 1.0, else 0, with no fall-back to the flow gradient. When not reliable: +1 if the flow change > 0.1, -1 if < -0.1, else 0.
- The status is for display: its readers found are MQTT, REST and telnet output (SATcontrol.ino:6034-6035, SATcontrol.ino:5369, networkStuff.ino:2159-2160, handleDebug.ino:224-225).

**Flame status tracker**, every control tick (SATcontrol.ino:9431), at most once per 10 s (SATcontrol.ino:7028). Each call first updates the "heat request": SAT is active, the last command put on the bus has CH on and a setpoint above the cold threshold (SATcontrol.ino:7018-7022). The request clock starts at the first call with a request and is dropped at the first call without one (SATcontrol.ino:7033-7038), by the hot-water bit on any pass (SATcontrol.ino:9151) and at `initSAT()` (SATcontrol.ino:7118). Then, first match wins:

| # | Condition | Flame status | Citation |
|---|---|---|---|
| 1 | fewer than 6 earlier calls | `INSUFFICIENT_DATA` | SATcontrol.ino:7040-7044 |
| 2 | SAT not active (unreachable: the tick sets `bActive` before the only call, SATcontrol.ino:9215, SATcontrol.ino:9431) | `IDLE_OK` | SATcontrol.ino:7048-7051 |
| 3 | safety tripped (unreachable for the same kind of reason: a tripped pass returns at SATcontrol.ino:9123; derived from the order of the code) | `STUCK_OFF` | SATcontrol.ino:7054-7057 |
| 4 | reported last cycle class is `SHORT` (not older than 6 h) | `SHORT_CYCLING` | SATcontrol.ino:7060-7063 |
| 5 | flame on and `fFinalSetpoint` < 5 °C (the value below 5 found in the code is the 0 before the first write and after a hand-back; the tracker runs before the tick writes it, so this can match only on such a tick; derived from the order of the code, SATcontrol.ino:4675, SATcontrol.ino:9431, SATcontrol.ino:9613-9623) | `STUCK_ON` | SATcontrol.ino:7066-7069 |
| 6 | flame off, heat request running, more than 300 s without flame, counted from the later of request start and last flame-off edge | `STUCK_OFF` | SATcontrol.ino:7074-7082 |
| 7 | PWM mode, PWM duty < 0.05, flame on | `PWM_SHORT` | SATcontrol.ino:7085-7088 |
| 8 | otherwise | `HEALTHY` | SATcontrol.ino:7090 |

#### 5. Cycle tracker, every pass (`satCycleOnFlameChange` and `satCycleSample`)

On each tracked pass, edge detection calls `satCycleOnFlameChange()` when the flame differs from the previous pass (SATcontrol.ino:9157-9161), then `satCycleSample()` runs (SATcontrol.ino:9171). The same edge clears the modulation-suppression flag at flame-off (SATcontrol.ino:9158), and a flame-on without hot water starts the continuous start window and, for a boiler without a return temperature, the start-up flood (SATcontrol.ino:9160-9166); those belong to the control sections.

1. **Flame OFF to ON** (SATcycles.ino:1077-1138):
   - off-with-demand duration (see Formulas) (SATcycles.ino:1082-1088);
   - mark the cycle open, start time = now, max and min flow = current flow, `_cycle_setpointAtStart` = `fFinalSetpoint`, overshoot seconds 0 (SATcycles.ino:1089-1095);
   - refresh `cycles_this_hour`; a flame edge does not add to the PWM start count (SATcycles.ino:1096-1097);
   - debug line, narration and WebSocket status message (SATcycles.ino:1098-1107);
   - empty the flow ring and seed it with the current flow; empty the tail arrays (SATcycles.ino:1108-1120);
   - zero the kind, DHW, delta and shape counters (SATcycles.ino:1121-1134);
   - take the flame-on sample as tail sample 0 and first kind count (SATcycles.ino:1137).
2. **While the flame is on** (`satCycleSample`, every tracked pass, SATcycles.ino:1263-1352). With no open cycle it only marks the off gap as known once a status frame with flame off has been seen (`Statusflags` not 0, or simulation) and returns (SATcycles.ino:1265-1269). Otherwise:
   - update max and min flow (SATcycles.ino:1275-1276);
   - with a return temperature between 10 and 100 °C add (flow - return) to the delta sum (SATcycles.ino:1280-1284);
   - when at least 1000 ms passed since the last sample: append the flow to the flow ring and take one tail sample (SATcycles.ino:1289-1295);
   - add the time since the previous call to the overshoot seconds when flow > start setpoint + margin (SATcycles.ino:1305-1308);
   - from 60 s after flame-on, update the shape metrics (SATcycles.ino:1313-1332);
   - update the cycle phase and remember this call's time (SATcycles.ino:1335-1351).

   One **tail sample** (SATcycles.ino:993-1043) stores the control error (flow - `fFinalSetpoint`, clamped to +-300 °C, or "none" when the setpoint is not above 0, the flow is not finite or `bHeatingOff` is set), stores the requested setpoint (or "none" when not above 0), and counts one sample as DHW, as CH without DHW, or as neither.
3. **Flame ON to OFF** (SATcycles.ino:1139-1259):
   - mark the cycle closed, tell the PWM start counter that the burn ended, record the flame-off time, phase = cooldown (SATcycles.ino:1141-1145);
   - duration = (now - flame-on) / 1000 (SATcycles.ino:1147);
   - debug line and WebSocket message with the room temperature (SATcycles.ino:1148-1158);
   - drop, or build and classify, then record (part 6).

**Cycle phase.** With the flame on: `startup` when flow < start setpoint - 1.5; `steady` when abs(flow - start setpoint) <= 1.5; otherwise unchanged (SATcycles.ino:1335-1343). Flame-off sets `cooldown` (SATcycles.ino:1144). The phase starts as `idle` (SATcycles.ino:155); no code was found that sets it back.

#### 6. Building a finished cycle

1. **Discard.** A flame with fewer than 3 samples (the flame-on sample included) is not a cycle: only the flame-off edge is remembered for the next off gap, and nothing else goes into the history or the statistics and no mode switches (SATcycles.ino:29, SATcycles.ino:1163-1169).
2. `p90` and `p10` come from the flow ring when it has at least 10 samples, else from the cycle maximum and minimum (SATcycles.ino:1171-1172). The ring holds 256 samples taken at least 1 s apart, so in a longer burn these percentiles cover only its last 256 samples, not the whole cycle; the maximum flow covers the whole cycle (SATcycles.ino:1275, SATcycles.ino:1290-1293, src/libraries/Platform/src/boards.h:133).
3. **Warm-up trim.** The oldest tail samples that lie before min(60 s, 0.25 x duration) after flame-on are dropped (SATcycles.ino:745-755, SATcycles.ino:1173). The tail therefore holds at most the last 180 samples (at least 1000 ms apart, so about 180 s), and never the warm-up.
4. Tail percentiles of the flow (`tailP90`, `tailP10`, `tailP50`) are computed, with the fallbacks `p90`, `p10` and their mean below 10 samples (SATcycles.ino:1176-1180). They reach the trace line only: the classifier receives `tailP90` and `tailP50` but does not read them (SATcycles.ino:937-985).
5. The classifier inputs are built: requested-setpoint metrics from the tail (SATcycles.ino:1186-1188), PWM enabled and on-time (SATcycles.ino:1189-1190), "DHW in tail" = the last DHW sample lies at or after max(warm-up, duration - 180 s) (SATcycles.ino:1195-1197), control-error percentiles (SATcycles.ino:1198-1199).
6. Classify (part 7) and record (part 8) (SATcycles.ino:1200-1248).
7. Remember this flame-off for the next cycle (SATcycles.ino:1251-1252).
8. Apply the verdict to the control mode (part 9) (SATcycles.ino:1258).

#### 7. Cycle classification (`_cycleClassify`)

Inputs: duration, kind, DHW in tail, PWM enabled, PWM idle and PWM ON at flame-off, the PWM on-time, the control-error p50/p90, the requested-setpoint p50 and error p90, and the start setpoint as a fall-back (SATcycles.ino:930-935, SATcycles.ino:1200-1204). The first matching rule wins:

| # | Condition | Result | Citation |
|---|---|---|---|
| 0 | fewer than 3 samples | not recorded | SATcycles.ino:1163 |
| 1 | duration <= 0 | `INSUFFICIENT` | SATcycles.ino:938 |
| 2 | kind unknown | `UNCERTAIN` | SATcycles.ino:941 |
| 3 | a DHW sample in the tail | `UNCERTAIN` | SATcycles.ino:944 |
| 4 | PWM and idle | `UNCERTAIN` | SATcycles.ino:947 |
| 5 | PWM, no requested-setpoint error available | `UNCERTAIN` | SATcycles.ino:955 |
| 6a | PWM, requested-setpoint error p90 <= -3.0, duration < 180 s | `UNCERTAIN` | SATcycles.ino:957-959 |
| 6b | PWM, same error, requested p50 below the cold setpoint | `UNCERTAIN` | SATcycles.ino:962 |
| 6c | PWM, same error, otherwise | `UNDERHEAT_PWM` | SATcycles.ino:963 |
| 7 | PWM ON at flame-off, on-time <= 0 or duration < 0.8 x on-time | `SHORT` | SATcycles.ino:966-969 |
| 8 | PWM, otherwise | `GOOD` | SATcycles.ino:970 |
| 9 | continuous, no tail sample with a control error | `UNCERTAIN` | SATcycles.ino:975 |
| 10 | continuous, control error p90 >= overshoot margin | `OVERSHOOT` | SATcycles.ino:977 |
| 11 | continuous, control error p50 <= -3.0 | `UNCERTAIN` if the requested p50 (else the start setpoint) is below the cold setpoint, else `UNDERHEAT` | SATcycles.ino:979-983 |
| 12 | otherwise | `GOOD` | SATcycles.ino:985 |

The cold setpoint here is 28.2 °C for radiators and 22.0 °C for underfloor, without hysteresis (SATcycles.ino:949, SATcontrol.ino:141-142, SATcontrol.ino:464-468; ADR-199, ADR-311). A short continuous burn is never `SHORT`. The 180 s test of rule 6a is ADR-307.

"PWM" means the control mode is PWM at flame-off (SATcycles.ino:1189). A PWM mode that is paused by a heating-off keeps the mode PWM (SATcontrol.ino:1959-1966), so such a cycle is judged by the PWM rules (derived from the order of the code; ADR-323).

The PWM idle flag of rule 4 is set by the PWM reset (SATcontrol.ino:1908), which a schedule step without a flow temperature also runs (SATcontrol.ino:1603-1612), and cleared by a schedule step (SATcontrol.ino:1617; a step held by the hourly start limit restores the old value, SATcontrol.ino:1784) or by a switch into PWM with a flow temperature (SATcontrol.ino:1934); the heating-off pause does not set it (SATcontrol.ino:1954-1985). A hot-water or mixed cycle without a hot-water sample in its tail is judged by the same rules as a central-heating cycle (SATcycles.ino:941-985).

#### 8. Recording into history

1. `_cycleRecord()` (SATcycles.ino:854-900): cycle count + 1; last class, end time, maximum flow, overshoot seconds, duration, kind and the CH and DHW fractions into `state.sat` (SATcycles.ino:858-873); moving averages of overshoot, underheat (both kinds) and long-cycle (> 600 s) shares and of the duty ratio (SATcycles.ino:875-894). The overshoot, underheat and duty averages are copied to `state.sat`; no reader of the long-cycle average was found (SATcycles.ino:896-899).
2. The requested-setpoint error and the shape metrics go to `state.sat` (SATcycles.ino:1208-1212), and a narration line with the verdict is written (SATcycles.ino:1215-1221).
3. 4 h window record (16 bytes, SATtypes.h:121-129): end time, on-time, preceding off gap, the `p90` of item 2 in part 6, mean flow-return delta (-1 when there is no data or the mean is negative), class (SATcycles.ino:1225-1244). The off gap is previous flame-off to this flame-on; an unknown gap is stored as a marker, and a known gap is capped just below that marker (SATcycles.ino:1229-1239).
4. 24 h window: the cycle is added to the current hourly bucket (SATcycles.ino:580-611, SATcycles.ino:1247).

#### 9. How cycle data feeds control decisions

- **End-of-cycle mode switch** (SATcycles.ino:1057-1069). A continuous cycle classified `OVERSHOOT` switches to PWM, if the mode is still continuous. A PWM cycle classified `UNDERHEAT_PWM` switches to continuous. No other class acts, and mode OFF is left alone. There is no setting that turns this off. ADR-305, ADR-306.
- **Sustained overshoot, continuous to PWM** (SATcycles.ino:1383-1424). Called on the control tick when the request is above the cold threshold and no tolerance-band pause is active; otherwise the timers are cleared (SATcontrol.ino:9572-9576). It requires continuous mode, no hot water now or in the 300 s after it, heating demand (valves open, no summer simmer, request above the cold threshold, SATcycles.ino:234-239), a lit flame and a known flow (SATcycles.ino:1387-1405). Flow >= requested + margin, held 60 s from the first qualifying tick, switches to PWM (SATcycles.ino:1408-1421). It runs before the mode is applied in the same tick. ADR-305, ADR-306, ADR-307.
- **A tolerance-band pause also blocks both PWM to continuous exits** (derived from the order of the code). On every control tick of a pause the `else` branch clears all three timers (SATcontrol.ino:9572-9576, SATcycles.ino:250-267); the exit check later in the same tick can only start them again (SATcontrol.ino:9592-9593, SATcycles.ino:211-217). So neither the underheat nor the saturation exit can fire while the pause lasts.
- **PWM to continuous exits** (SATcycles.ino:1437-1489), called after the PWM schedule of the tick when the request is above the cold threshold (SATcontrol.ino:9584-9596). Both require PWM mode, no hot water (and 300 s after), heating demand and the PWM ON phase (SATcycles.ino:1441-1446).
  - Underheat: flow <= requested - 3.0 for 180 s, counted only once the flame has burned at least 180 s; a missing flow clears the start (SATcycles.ino:1454-1471). ADR-307.
  - Saturation: PWM off-time 0 for 300 s; no flame condition (SATcycles.ino:1477-1486).
- **The sustained timers** fire on the first tick at least the set time after the first qualifying tick; a long gap between ticks counts in full (SATcycles.ino:211-219). They are cleared on every mode change (SATcontrol.ino:1927), on disable (SATcontrol.ino:4669), on reactivation (SATcontrol.ino:9218), on every tick with a tolerance-band pause or a request at or below the cold threshold (SATcontrol.ino:9575, SATcontrol.ino:9595), and on hot-water, fault, summer-simmer and heating-off ticks (SATcycles.ino:271-275, SATcontrol.ino:9338, SATcontrol.ino:9393, SATcontrol.ino:1983).
- **Hot water guard.** The end of a draw is stamped by the pass that sees the DHW bit drop (SATcycles.ino:282-289) and refreshed by each hot-water tick (SATcycles.ino:271-276); the guard holds during a draw and for 300 s after it (SATcycles.ino:223-227).
- **Flame-on time** is used by: the PWM hold of `fModSupDelay` (default 20 s) after flame-on (SATcontrol.ino:1355-1358, SATtypes.h:589), the underheat flame condition (SATcycles.ino:1454-1455), the minimum burn before a tolerance-band stop in continuous mode (SATcontrol.ino:1517-1518; ADR-343) and before a heat-pump or hybrid cold cutoff takes effect (SATcontrol.ino:1551-1552; ADR-350). In PWM the band wait uses the PWM controller's own flame-on anchor instead (SATcontrol.ino:1504-1505, SATcontrol.ino:1516). The PWM ON and OFF phases are not timed from the tracker's flame edges; they use the PWM controller's own anchor (SATcontrol.ino:1468, SATcontrol.ino:1672, SATcontrol.ino:1743; see the PWM section).
- **PWM start limit.** A new ON phase from ranges 1 to 4 is held while the rolling hour holds the maximum number of PWM starts (SATcontrol.ino:1776-1787). The maximum is 4 when the setting is 4 or more, else 3 (default 3); a heat pump has no limit (SATcontrol.ino:515-522, SATcycles.ino:424-431, SATtypes.h:655). The ON phase at PWM entry with the flame already burning is not held (SATcontrol.ino:1776). A start into range 5 (continuous ON) does not test the limit (SATcontrol.ino:1697-1702).
- **PWM start count.** One count per PWM ON start, lit or not; with the flame burning only the first start of that flame counts (SATcycles.ino:185-199, SATcontrol.ino:1474). An ON phase that starts during a tolerance-band pause is not counted until CH is allowed again while it still runs (SATcontrol.ino:1472, SATcontrol.ino:1568-1573). The ring holds 16 starts and drops entries older than one hour (SATcycles.ino:56, SATcycles.ino:400-409).
- **PWM on-time** feeds the `SHORT` test (SATcycles.ino:1190).
- **Last cycle duration** feeds the stall threshold (SATcontrol.ino:1131-1133).
- **Modulation reliability** is used for the modulation direction of the boiler status (SATcontrol.ino:1175) and is published (SATcontrol.ino:6186, restAPI.ino:1221).
- **Published only:** the 4 h and 24 h windows, the duty, overshoot and underheat moving averages (SATcontrol.ino:5501-5503; MQTT carries only duty and overshoot, SATcontrol.ino:6072-6073), off-with-demand, shape metrics, cycle phase, boiler status and flame status (SATcontrol.ino:5498-5516, SATcontrol.ino:6034-6136).

<a id="s5-formulas"></a>

### Formulas

Variable names are as in the code.

**Demand (boiler status)** (SATcontrol.ino:1089):
```
hasDemand = fFinalSetpoint > flow + 0.7
```

**Overshoot latch and cooling** (SATcontrol.ino:1076-1086, SATcontrol.ino:1107):
```
at flame ON->OFF:  latched = !(prevSetpoint < coldSetpoint) && prevFlow >= prevSetpoint + 3.0
at flame OFF->ON:  latched = false
OVERSHOOT_COOLING while !flame && latched && flow > fFinalSetpoint
```

**Stalled ignition threshold** (SATcontrol.ino:1129-1135):
```
threshold = 600000 ms
if last cycle not older than 6 h and fLastCycleDuration > 0:
    threshold = max(threshold, fLastCycleDuration * 3000 ms)
stalled = offDuration >= threshold
```

**Flow change per call** (SATcontrol.ino:1092-1099):
```
if _bs_prevBoilerTemp > 0.001 and (now - _bs_stateEntryMs) > 0.5 s:
    tempRate = flow - _bs_prevBoilerTemp        # per control tick, not per second
else tempRate = 0
```
`_bs_stateEntryMs` is the time of the last status change, not of the previous call (SATcontrol.ino:1198-1200).

**Modulation reliability** (SATcontrol.ino:6937-6965):
```
only when flame on, mod not NaN, mod >= 0
ring of the last 8 values; no verdict until the count had reached 8 on an earlier call
bModulationReliable = count(value >= 3.0) >= max(2, int(8 * 0.4))     # = 3
```

**Cycle kind** (SATcycles.ino:841-851, counted per 1 Hz sample, SATcycles.ino:1027-1042):
```
dhw = samples with Statusflags bit 2 (simulation: bDhwActive)
ch  = samples without DHW and with Statusflags bit 8 (simulation: fFinalSetpoint > 10)
DHW   if dhw/n > 0.8 and ch/n < 0.2
CH    if ch/n > 0.8 and dhw/n < 0.2
MIXED if dhw/n > 0.1 and ch/n > 0.1
else UNKNOWN
```
The published fractions are `dhw/n` and `ch/n` (SATcycles.ino:867-869); they need not add up to 1.

**Per-cycle errors at flame-off** (SATcycles.ino:761-832):
```
ctrlErrP50, ctrlErrP90 = percentiles over the tail samples of (flow - control setpoint of that second)
reqSpP50               = p50 over the tail samples of the requested setpoint
reqErrP90              = p90 over the tail samples of (flow - requested setpoint of that second)
```
Samples without the value in question are left out. With no requested setpoint at all, `reqSpP50` and `reqErrP90` are "missing"; with no finite flow beside one, only `reqErrP90` is missing (SATcycles.ino:796-832).

**Percentiles** of the tail are interpolated between the two sorted neighbours (SATcycles.ino:694-700):
```
pos   = (n - 1) * pct / 100
p     = sorted[floor(pos)] + (sorted[min(floor(pos)+1, n-1)] - sorted[floor(pos)]) * frac(pos)
```
The percentile of the flow ring (at most the last 256 samples) takes the lower neighbour, with no interpolation (SATcycles.ino:683-685).

**Warm-up trim** (SATcycles.ino:745-755):
```
warmup = min(60 s, 0.25 * duration)
drop the samples k with k * duration / totalSamples < warmup      # tolerance of 0.001 sample
```

**Overshoot seconds** (SATcycles.ino:1305-1308), whole cycle: the time since the previous call is added while `flow > _cycle_setpointAtStart + margin`. No rule of the classifier reads it.

**Shape metrics** (SATcycles.ino:1313-1332), from 60 s after flame-on, with `elapsed` = time since the previous call and `ctrlErr = flow - _cycle_setpointAtStart`:
```
abs(ctrlErr) <= 1.0 : timeInBand += elapsed
ctrlErr >= margin   : totalOvershoot += elapsed
                      first time: timeToFirstOvershoot = sinceOn
                      streak += elapsed
                      first time streak >= 60 s: timeToSustainedOvershoot = sinceOn
otherwise           : streak = 0
```
-1 means "none yet" (SATcycles.ino:1133-1134).

**Off-with-demand duration**, at flame OFF to ON (SATcycles.ino:1083-1087):
```
offSec = (now - _cycle_lastFlameOffMs) / 1000 if the off gap is known else 0
demandPresent = !bDhwActive and (Statusflags & 0x02) and fFinalSetpoint > flow
fOffWithDemandSec = demandPresent ? offSec : 0
```

**Moving averages** (SATcycles.ino:875-894), per recorded cycle, alpha 0.15:
```
x_new = 0.15 * sample + 0.85 * x_old
overshoot sample = 1 if class OVERSHOOT
underheat sample = 1 if class UNDERHEAT or UNDERHEAT_PWM
long sample      = 1 if durationSec > 600
duty sample      = min(1, durationSec / (now - previous flame-off))   # only when the off gap is known
```

**4 h window statistics** (SATcycles.ino:499-575), every 60 s over records with `now - endMs <= 4 h`:
```
i4hCycles            = number of such records (all classes)
f4hAvgOnSec          = sum(on) / n / 1000
f4hAvgOffSec         = sum(known off gaps) / number of known gaps / 1000, 0 when none
f4hAvgFlow           = mean of the per-cycle p90 flow (last 256 samples of each burn)
f4hOvershootFraction = count(OVERSHOOT) / n
f4hUnderheatFraction = count(UNDERHEAT or UNDERHEAT_PWM) / n
f4hDutyRatio         = min(1, sum(on) / 14 400 000 ms)
f4hFlowRetDeltaP50/P90 = value at rank floor(p * (m - 1) / 100) of the m per-cycle mean deltas >= 0
```
The duty divides by the full window length, also when the history is shorter. A known off gap is at most about 6.2 days (SATcycles.ino:169, SATcycles.ino:1239). When all 240 slots are inside the window, the duty uses the larger of the ring sum and the on-time sum of the hourly buckets, with the oldest hour counted in proportion to the part inside the window (SATcycles.ino:480-492, SATcycles.ino:552-555); that figure is an approximation, because a bucket holds the whole length of every burn that ended in its hour.

**24 h window statistics** (SATcycles.ino:580-653): one bucket per `millis() / 3 600 000` (uptime hour). Every 60 s the last 24 bucket indices are summed:
```
i24hCycles            = sum(nCycles), capped at 65535
f24hDutyRatio         = min(1, sum(onMs) / 86 400 000 ms)
f24hOvershootFraction = sum(nOvershoot) / sum(nCycles)
f24hUnderheatFraction = sum(nUnderheat) / sum(nCycles)
f24hLongCycleFraction = sum(nLong) / sum(nCycles)        # nLong: durationSec >= 600
```

**PWM starts in the last hour** (SATcycles.ino:400-409): the stored start times younger than 3 600 000 ms.

<a id="s5-constants-and-defaults"></a>

### Constants and defaults

| Name | Value | Unit | Citation |
|---|---|---|---|
| Minimum samples for a cycle | 3 | 1 Hz samples | SATcycles.ino:29 |
| `fPwmSwitchMargin` (`SATpwmswitchmargin`, 0.5 to 5.0) | 3.0 | °C | SATtypes.h:588, settingStuff.ino:1470 |
| `SAT_OVERSHOOT_SUSTAIN_MS` | 60000 | ms | SATcycles.ino:35 |
| `SAT_UNDERSHOOT_MARGIN_C` | 3.0 | °C | SATcycles.ino:36 |
| `SAT_UNDERHEAT_SUSTAIN_MS` | 180000 | ms | SATcycles.ino:40 |
| `SAT_UNDERHEAT_FLAME_MIN_MS` | 180000 | ms | SATcycles.ino:45 |
| `SAT_SATURATION_SUSTAIN_MS` | 300000 | ms | SATcycles.ino:46 |
| `SAT_UNDERHEAT_VERDICT_MIN_SEC` | 180 | s | SATcycles.ino:49 |
| `SAT_DHW_OVERSHOOT_GUARD_MS` | 300000 | ms | SATcycles.ino:50 |
| PWM short ratio | 0.8 | x PWM on-time | SATcycles.ino:968 |
| `SAT_OVERSHOOT_SUSTAIN_SEC` (shape metric streak) | 60 | s | SATcycles.ino:32 |
| `SAT_IN_BAND_MARGIN_C` | 1.0 | °C | SATcycles.ino:102 |
| `SAT_SHAPE_WARMUP_SEC` | 60 | s | SATcycles.ino:103 |
| `SAT_LONG_CYCLE_SEC` | 600 | s | SATcycles.ino:81 |
| `EMA_ALPHA` | 0.15 | per cycle | SATcycles.ino:246 |
| `SAT_MAX_CYCLES_PER_HOUR` (start ring size) | 16 | PWM starts | SATcycles.ino:56 |
| `SAT_WIN4H_SPAN_MS` | 14400000 | ms | SATcycles.ino:64 |
| `SAT_WIN4H_SIZE` | 240 | records | src/libraries/Platform/src/boards.h:132 |
| `SAT_FLOW_SAMPLE_SIZE` | 256 | samples (1 Hz) | src/libraries/Platform/src/boards.h:133 |
| `SAT_TAIL_SAMPLE_SIZE` | 180 | samples (1 Hz) | src/libraries/Platform/src/boards.h:134 |
| Ring sample gate | 1000 | ms | SATcycles.ino:1290 |
| Percentile minimum ring fill | 10 | samples | SATcycles.ino:1171-1178 |
| `SAT_DAILY_BUCKET_MS` / `SAT_DAILY_BUCKETS` | 3600000 / 24 | ms / buckets | SATcycles.ino:79-80 |
| Cycle phase band | 1.5 | °C | SATcycles.ino:1337 |
| Last cycle maximum age | 6 | h | SATtypes.h:521 |
| Window statistics timer | 60 | s | SATcontrol.ino:1001 |
| Control tick `iControlInterval` | 30 | s | SATtypes.h:577 |
| `BS_ANTI_CYCLE_MIN_OFF_MS` | 180000 | ms | SATcontrol.ino:1052 |
| `BS_STALLED_IGNITION_MIN_MS` | 600000 | ms | SATcontrol.ino:1053 |
| Stall ratio | 3.0 | x last cycle duration | SATcontrol.ino:1132 |
| `BS_POST_CYCLE_SETTLE_MS` | 60000 | ms | SATcontrol.ino:1054 |
| `BS_IGNITION_SURGE_WINDOW_MS` | 30000 | ms | SATcontrol.ino:1055 |
| `BS_DEMAND_HYSTERESIS` | 0.7 | °C | SATcontrol.ino:1056 |
| `BS_AT_SETPOINT_BAND` | 1.5 | °C | SATcontrol.ino:1057 |
| `BS_PUMP_START_DELTA` | 6.0 | °C | SATcontrol.ino:1058 |
| `BS_PREHEAT_DELTA` | 6.0 | °C | SATcontrol.ino:1059 |
| `BS_IGNITION_SURGE_RATE` | 0.5 | °C per tick | SATcontrol.ino:1060, SATcontrol.ino:1097 |
| `BS_OVERSHOOT_DELTA` | 3.0 | °C | SATcontrol.ino:1061 |
| Modulation direction step (reliable) | 1.0 | % per tick | SATcontrol.ino:1176-1177 |
| Flow gradient step (unreliable) | 0.1 / -0.1 | °C per tick | SATcontrol.ino:1179-1180 |
| `MOD_REL_MIN_SAMPLES` | 8 | samples | SATcontrol.ino:6937 |
| `MOD_REL_DELTA_THRESH` | 3.0 | % | SATcontrol.ino:6938 |
| Modulation required share | 0.4 (min 2) | of 8 | SATcontrol.ino:6962-6963 |
| Flame status warm-up | 6 | calls | SATcontrol.ino:7040 |
| Flame status rate limit | 10 | s | SATcontrol.ino:7028 |
| Stuck-on setpoint limit | 5 | °C | SATcontrol.ino:7066 |
| Stuck-off time without flame | 300 | s | SATcontrol.ino:7078 |
| PWM-short duty limit | 0.05 | duty | SATcontrol.ino:7085 |
| Cold setpoint radiators / underfloor | 28.2 / 22.0 | °C | SATcontrol.ino:141-142 |
| `SAT_MIN_SETPOINT` | 10.0 | °C | SATcontrol.ino:140 |
| `fModSupDelay` (0 to 120) | 20 | s | SATtypes.h:589, settingStuff.ino:1472 |
| Flow feed valid window / never-received boot grace | 60 / 360 | s | SATcontrol.ino:3377, SATcontrol.ino:3381 |

The cold threshold used by the sustained switches and the heat request is the cold setpoint plus, while the cold cutoff is latched, the cutoff hysteresis: 0.5 °C for radiators, none for underfloor (SATcontrol.ino:143-144, SATcontrol.ino:472-476, SATcontrol.ino:509-512; ADR-322).

<a id="s5-state-kept-between-passes"></a>

### State kept between passes

**Cycle tracker (SATcycles.ino, file statics):**
- Open cycle and sample counters, cycle phase (SATcycles.ino:141-156).
- Shape metrics, previous flame-off, "off gap known" (SATcycles.ino:160-169). Flow-return delta sum and count (SATcycles.ino:106-107).
- Flow ring (256) and the tail arrays for control error and requested setpoint (180) (SATcycles.ino:111-138). The tail flow is read from the flow ring (SATcycles.ino:703-706).
- Sustained-condition timers and the once-per-flame flag (SATcycles.ino:176-185); DHW end time (SATcycles.ino:203-205).
- Moving averages (SATcycles.ino:242-245), PWM start ring (SATcycles.ino:56-59), 4 h window (SATcycles.ino:66-69), 24 h buckets (SATcycles.ino:83-94).
- Edge-detection memory `_sat_prevFlameState` (SATcontrol.ino:984).

**Boiler status evaluator:** previous flame, modulation, flow and setpoint, overshoot latch, state entry and flame timestamps (SATcontrol.ino:974-981), plus `state.sat.eBoilerStatus` and `bBoilerStatusKnown` (SATtypes.h:193-194).

**Modulation reliability:** ring, head and count (SATcontrol.ino:6939-6941), `bModulationReliable`, `iModChangeCount` (SATtypes.h:316-317).

**Flame status:** last update, call count, heat request start and flag (SATcontrol.ino:7000-7006), `eFlameStatus` (SATtypes.h:326).

**Persisted:** nothing in this area. The shutdown save covers PID, energy, estimated energy, preset and heating-curve data (SATcontrol.ino:4570-4578). Every reboot starts this area empty. The control mode that the cycle verdicts and timers switch comes back from the saved PWM flag, which belongs to the mode logic (SATcontrol.ino:4471-4475).

<a id="s5-outputs-to-the-boiler-to-entities"></a>

### Outputs (to the boiler, to entities)

**To the boiler:** the tracking and status functions send no OpenTherm command themselves. They act through the control mode (SATcycles.ino:1062, SATcycles.ino:1067, SATcycles.ino:1421, SATcycles.ino:1464, SATcycles.ino:1480) and through the flame times, start count and last on-time read by the PWM and cutoff code (part 9).

**WebSocket and narration:** a status message and a narration line at flame-on and at flame-off; a discarded short flame gets the flame-off status message but no flame-off narration line (SATcycles.ino:1101-1107, SATcycles.ino:1150-1169, SATcycles.ino:1220-1221), and a narration line for each mode switch (SATcycles.ino:1063, SATcycles.ino:1068, SATcycles.ino:1418, SATcycles.ino:1465, SATcycles.ino:1481).

**MQTT** (`satPublishMQTT` returns when MQTT is off or not connected, or SAT is disabled, SATcontrol.ino:5917-5918; called from the hot-water, summer, valves and normal ends of the tick, SATcontrol.ino:9268, SATcontrol.ino:9394, SATcontrol.ino:9410, SATcontrol.ino:9759; also retried between ticks, SATcontrol.ino:9114, and run by the settings echo, SATcontrol.ino:6599):
- The topics from `sat/boiler_status` to `sat/modulation_reliable` below, except `sat/pwm_switch_margin`, are run-time topics: they are left out of the echo pass that republishes settings (SATcontrol.ino:5911, SATcontrol.ino:6003, SATcontrol.ino:6104, SATcontrol.ino:6171, SATcontrol.ino:6598-6600).
- The 24 h window values have no `sat/24h` topic; they are in the REST status only (SATcontrol.ino:5511-5515).
- `sat/boiler_status` (SATcontrol.ino:6034-6035, names SATcontrol.ino:1210-1233).
- `sat/cycle_class`: last class name, `none` once older than 6 h (SATcontrol.ino:6037-6045).
- `sat/cycle_attributes`: JSON with kind, `sample_count`, duration, maximum flow and the CH and DHW fractions, republished when the cycle count changes (SATcontrol.ino:6050-6069). `sample_count` carries the number of cycles since boot (SATcontrol.ino:6063).
- `sat/duty_ratio`, `sat/overshoot_fraction` (moving averages) (SATcontrol.ino:6072-6073).
- `sat/cycle_phase`, `sat/cycles_this_hour` (SATcontrol.ino:6075-6076).
- `sat/4h_cycles`, `sat/4h_avg_on_sec`, `sat/4h_avg_off_sec`, `sat/4h_avg_flow_temp`, `sat/4h_duty_ratio`, `sat/4h_overshoot_fraction`, `sat/4h_underheat_fraction`, `sat/4h_flow_ret_delta_p50`, `sat/4h_flow_ret_delta_p90` (SATcontrol.ino:6086-6094).
- `sat/pwm_switch_margin` (SATcontrol.ino:6102).
- `sat/flame_status`; `sat/flame_health` ON for STUCK_ON, STUCK_OFF, PWM_SHORT or SHORT_CYCLING, not published while INSUFFICIENT_DATA (SATcontrol.ino:6117-6137).
- `sat/modulation_reliable` (SATcontrol.ino:6186).
- `sat/device_health`: ON while the boiler status has not been evaluated since boot (SATcontrol.ino:6327-6329).
- `sat/cycle_health`: ON for class OVERSHOOT, UNDERHEAT, UNDERHEAT_PWM or SHORT, within 6 h (SATcontrol.ino:6330-6336).
- The climate attributes carry the last cycle duration as `boiler_flame_timing` (SATcontrol.ino:6524).

**REST:** the SAT status JSON carries cycle count, cycles this hour, last class (numeric, with the 6 h expiry), maximum flow, overshoot seconds, the duty, overshoot and underheat moving averages, the per-cycle metrics, the 24 h values and the cycle phase (SATcontrol.ino:5472-5516), and `modulation_reliable` (SATcontrol.ino:5636). With `?detail=full` the health JSON reports `sync_modulation` (= not reliable), cycle kind, duration, count and fractions, `flame_health`, `device_health`, `cycle_health` and `cycle_class`; true means problem, and `flame_health` is `null` while the flame status is INSUFFICIENT_DATA (restAPI.ino:1174-1247, restAPI.ino:1325, restAPI.ino:1337).

**Flush:** `POST /api/v2/sat/flush` and the MQTT flush command reset the PID state (integral, derivative and start-up flags), save it, and empty the 4 h window (restAPI.ino:1536-1540, MQTTstuff.ino:724-727, SATcontrol.ino:5010-5018, SATpid.ino:195-208). The window is emptied by the loop task at its next use (SATcycles.ino:444-450, SATcycles.ino:1754-1759). The cycle count, moving averages, PWM start count and 24 h buckets are not touched by it.

<a id="s5-edge-cases"></a>

### Edge cases

- **Flame already on when tracking starts.** The cycle starts at the first tracked pass, not at the real ignition, and its off gap is unknown: off-with-demand is 0, and the gap is left out of the duty average and the 4 h off average (SATcycles.ino:887-894, SATcycles.ino:1083, SATcycles.ino:1229-1231).
- **Gap in tracking mid-cycle** (derived from the order of the code). While a gate of part 1 returns, the open cycle is not closed. It closes at the next observed flame-off, so its duration includes the untracked time; off gaps measured after such a span include it too (SATcontrol.ino:9095-9140, SATcycles.ino:1147). The first sample after the span also adds the whole span to the overshoot seconds and shape metrics when its condition holds (SATcycles.ino:1305-1331, SATcycles.ino:1351).
- **Heating switched off during a burn.** Tail samples taken while `bHeatingOff` is set carry no control error, so they cannot produce a continuous `OVERSHOOT` or `UNDERHEAT`; a tail with none left is `UNCERTAIN` (SATcycles.ino:1004-1007, SATcycles.ino:975). Overshoot seconds and shape metrics still count that time (SATcycles.ino:1305-1332).
- **Heating switched off during a PWM burn** (derived from the order of the code). The requested setpoint of those seconds is still recorded and the PWM verdicts compare the flow with it, so they are not excluded there; a verdict of `UNDERHEAT_PWM` then switches to continuous. The pause ends the PWM ON phase, so the `SHORT` rule does not apply (SATcycles.ino:1011-1014, SATcycles.ino:953-970, SATcycles.ino:1065-1068, SATcontrol.ino:1963-1965).
- **Missing flow temperature** is returned as 0.0, which is a finite number. Samples taken then enter the flow ring and the errors as 0 °C. Normally the flow gate hands the boiler back and stops tracking first; it does not during the 360 s never-received grace or while the boiler fault bit is set (derived from the order of the code; SATcontrol.ino:3437, SATcontrol.ino:4953-4978, SATcycles.ino:1005).
- **Flow-return delta counter** (derived from the order of the code). The count of delta samples is a 16-bit number that rises on every tracked pass with a plausible return temperature, not once per second (SATcycles.ino:107, SATcycles.ino:1282-1283). In a burn with more than 65 535 such passes the count wraps while the sum keeps growing, which distorts the mean (SATcycles.ino:1232-1234).
- **Short cycles.** Below 10 flow samples `p90` and `p10` are the cycle maximum and minimum (SATcycles.ino:1171-1172).
- **After `OVERSHOOT_COOLING`** the status cannot become `POST_CYCLE`, because that status is not in the list of previous states (SATcontrol.ino:1116-1118).
- **Phase at flame-on.** The phase stays `cooldown` while the flow is more than 1.5 °C above the start setpoint (SATcycles.ino:1339-1343).
- **Short cycle and on-time.** `SHORT` needs PWM mode and the PWM ON phase at flame-off (SATcycles.ino:966-969).
- **Window time base.** Both windows count back from `millis()` at statistics time, so old cycles leave them without new cycles. The 24 h buckets are uptime hours, not clock hours (SATcycles.ino:516, SATcycles.ino:583, SATcycles.ino:618-625).
- **More than 240 cycles in 4 h:** the figures cover the newest 240, except the duty (SATcycles.ino:552-555, SATcycles.ino:1243-1244).
- **Simulation and modulation.** The boiler status and reliability tracker read the OpenTherm modulation value, not the simulated one (SATcontrol.ino:1066, SATcontrol.ino:6947, SATcontrol.ino:3481-3484).
- **Heating-curve samples at boot (outside this area).** `initSAT()` loads saved intra-day samples (SATcontrol.ino:7111, SATcycles.ino:1621-1636) and `satCycleInit()` then empties them (SATcontrol.ino:7113, SATcycles.ino:382-384).

<a id="s5-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. **Comment against code, window size.** SATtypes.h:112-113 names 30 and 360 slots; the size is 240 (src/libraries/Platform/src/boards.h:132).
2. **Comment against code, "wall-clock hour".** SATcycles.ino:578-579 says buckets follow the wall-clock hour; the code uses `millis()` (SATcycles.ino:583).
3. **Comment against code, temperature rate.** SATcontrol.ino:1091 says degrees per second; the code takes a difference per call (SATcontrol.ino:1097).
4. **Comment against code, flame status cadence.** SATcontrol.ino:7027 says every 10 seconds; the only caller is the control tick (SATcontrol.ino:9431), default 30 s.
5. **Field name against content.** `sample_count` in `sat/cycle_attributes` carries the cycle count (SATcontrol.ino:6061-6063).
6. **Comment against code, heating-off causes.** SATcycles.ino:999-1000 names cold cutoff, summer simmer and closed valves; the fault stop calls the same helper and sets the marker too (SATcontrol.ino:9330, SATcontrol.ino:1958).
7. **Comment against code, boot NTP wait.** SATcontrol.ino:4804-4807 describes the NTP wait as a step after the 60 s silence; both count from the same moment (SATcontrol.ino:4850, SATcontrol.ino:4876-4877).
8. **Unused buffer size.** `SAT_CYCLES_FILE_BUF_SIZE` is defined (src/libraries/Platform/src/boards.h:137); no user of it was found.
9. **Not found:** an event bus for cycle start and end (the mode switch is a direct call, SATcycles.ino:1258); a per-sample history of earlier cycles (only the last-cycle values, the 4 h records and the hourly buckets are kept); persistence of the modulation reliability verdict.

---

<a id="s6"></a>
## Areas, presets, window detection and thermostat sync (OTGW firmware, as implemented)

Source: OTGW-firmware at commit 3e6b7e4b6 (2.0.0-beta.895, version.h:10-18). Every statement cites a line or line range at that commit. Bare file names are relative to `src/OTGW-firmware/`. Worked examples are marked "computed" and follow only from the cited formulas. Statements marked "follows from the code, not run" were derived by reading; they were not executed on a device or in a test.

This document describes what the firmware does, not what it should do.

<a id="s6-purpose"></a>

### Purpose

The firmware runs one SAT controller with one target room temperature `settings.sat.fTargetTemp` (SATtypes.h:575), one heating curve and one main PID (SATcontrol.ino:9442-9453). Extra rooms enter in two separate, unrelated ways:

| Mechanism | What it is | Effect | Citation |
|---|---|---|---|
| Multi-area ("areas", `bMultiArea`) | Up to 4 pushed room temperatures with a weight each | Their weighted average is one of the sources of the main room temperature that the main PID uses | SATcontrol.ino:172, SATcontrol.ino:2946-2952, SATcontrol.ino:3900-3923 |
| Multi-zone ("zones", `iZoneCount`) | Up to 4 extra rooms, each with a pushed room temperature, a pushed setpoint and its own PID | The requested setpoint is raised to the zones output and then limited by the zone overshoot cap. A zone without usable inputs does not count | SATcontrol.ino:4027-4036, SATcontrol.ino:4131-4181, SATcontrol.ino:9460-9474 |

This section also covers:

- the choice of the room temperature source (SATcontrol.ino:2968-3017);
- presets (away, eco, comfort, sleep, activity, home) and their storage across a restart (SATcontrol.ino:2386-2445, SATcontrol.ino:2251-2356);
- publishing the preset name to a configurable topic ("preset sync") (SATcontrol.ino:2223-2232);
- following the wall thermostat's own room setpoint (MsgID 16) and pushing SAT's target to the thermostat with `TC=` (SATcontrol.ino:2459-2619, SATcontrol.ino:940-962);
- window open detection, which switches to the activity preset after a minimum open time (SATcontrol.ino:2687-2745);
- an external "valves open" flag that stops the boiler when false (SATcontrol.ino:9398-9412);
- how the target temperature is set and limited (SATcontrol.ino:4219-4241, settingStuff.ino:1433-1449).

The firmware does not control any other climate entity. Its contacts with other devices in this area are the thermostat on the OpenTherm bus (MsgID 16 in, `TC=` out), pushed MQTT and REST values, local sensors, and one MQTT topic for preset sync (OTGW-Core.ino:6428-6431, SATcontrol.ino:940-955, SATcontrol.ino:2223-2232).

<a id="s6-inputs"></a>

### Inputs

#### Main room temperature

`satGetRoomTemp()` picks one source (SATcontrol.ino:2968-3017):

1. In simulation mode: the simulated room temperature, or no value during a simulated sensor dropout (SATcontrol.ino:2971-2981).
2. The primary source set by `SATroomsource` (`auto` 0, default; `thermostat` 1; `external` 2; `ble` 3; `areas` 4) (SATtypes.h:547-552, SATtypes.h:684, SATcontrol.ino:2985-2989). A name or a number is accepted; anything else keeps the current value (SATcontrol.ino:3227-3239). A primary `thermostat` with a usable reading skips all other sources (SATcontrol.ino:2986-2987).
3. The other sources in the fixed order BLE, areas, external, skipping the primary already tried (SATcontrol.ino:2990-2993).
4. The thermostat room temperature `Tr` (MsgID 24) (SATcontrol.ino:2995, SATcontrol.ino:3010-3016).
5. No value (NaN) (SATcontrol.ino:3013).

This order is recorded in ADR-293.

| Source | Condition to be used | Citation |
|---|---|---|
| BLE | BLE enabled, a valid value, updated within 5 min | SATcontrol.ino:2936-2945, SATcontrol.ino:153 |
| Which BLE sensor | Only the pinned sensor. With `bBleFailover` on and a stale pin, the first fresh sensor that is assigned to an area. No pin: none | SATble.ino:889-902 |
| Areas | `bMultiArea` on, `iMultiAreaCount > 0`, and a weighted average exists | SATcontrol.ino:2946-2952 |
| External (MQTT `sat/indoor_temp`, REST `sat/externaltemp`) | `bUseExternalTemp` on (default off), accepted above -50 and below 100 °C, not older than `iSensorMaxAgeS` (default 300 s) | SATcontrol.ino:2954-2960, SATcontrol.ino:2920-2927, SATcontrol.ino:3627-3646, MQTTstuff.ino:762, restAPI.ino:1454-1468, SATtypes.h:578, SATtypes.h:651 |
| Thermostat `Tr` | A value that the thermostat itself reported counts as missing after 5 min without a refresh | SATcontrol.ino:2908-2916, SATcontrol.ino:154 |

An estimated room temperature exists for the MQTT-loss takeover (`bFallbackActive`): it is returned when `Tr` is below -10 or above 50 °C and a last known reading exists (SATcontrol.ino:2998-3004). See "Not found in the code / unclear", item 6.

On every control tick a value outside -10 to 50 °C, or NaN, counts as a lost room temperature: SAT keeps heating on the heating curve alone (SATcontrol.ino:2872-2875, SATcontrol.ino:9289-9303, SATcontrol.ino:9452-9453). Fireplace mode takes the same curve-only path while the sensor works (SATcontrol.ino:9292-9295, SATcontrol.ino:9314-9318). A usable value passes a time-based low-pass filter with a 45 s constant before it drives control (SATcontrol.ino:9308-9311, SATcontrol.ino:8820-8840).

#### Outside temperature

The first source that applies wins: simulation; an external value younger than 1 hour; a non-zero MsgID 27 value stamped less than 1 hour ago; a weather value fetched less than 1 hour ago; a 0.0 MsgID 27 value stamped less than 1 hour ago; the value restored at boot, measured less than 1 hour ago (SATcontrol.ino:3256, SATcontrol.ino:3283-3305). With no valid source SAT hands the boiler back and resumes when a valid value returns (SATcontrol.ino:4907-4942). In the control tick, a value outside -40 to 50 °C is replaced by 10 °C (SATcontrol.ino:8851-8855, SATcontrol.ino:9342).

#### Per area (multi-area), index 0 to 3

- A temperature, accepted when strictly between -50 and 100 °C; it marks the area valid and stamps the time (SATcontrol.ino:3869-3896).
- Sources: MQTT command `sat/area/<0-3>` (MQTTstuff.ino:1027-1036); REST `sat/area/<0-3>`, HTTP 400 on an invalid value (restAPI.ino:1735-1751); a Dallas DS18B20 whose address is mapped to the area (sensors_ext.ino:514-523); a BLE sensor whose MAC is mapped to the area (SATble.ino:869-880). The mapping is `settings.sat.sSensorArea[4][18]` (SATtypes.h:669, ADR-178).
- A weight `fAreaWeight[i]`, default 1.0, range 0 to 10 (SATtypes.h:648, settingStuff.ino:1577-1580).

#### Per zone (multi-zone), number 1 to 4

- `sat/zone/<n>/room_temp`: accepted from -10 to 50 °C (MQTTstuff.ino:1037-1044, SATcontrol.ino:3979-3993).
- `sat/zone/<n>/setpoint`: accepted from 5 to 30 °C (MQTTstuff.ino:1045-1046, SATcontrol.ino:3996-4012). A changed setpoint (at least 0.0495 °C) clears that zone's integral (SATcontrol.ino:4005-4006, SATtypes.h:515).
- Each accepted value stamps `iLastUpdateMs`, shared by both values (SATcontrol.ino:3990, SATcontrol.ino:4009).
- The only call sites of the zone handlers are in the MQTT parser (MQTTstuff.ino:1044, MQTTstuff.ino:1046).

#### Window

- One window state: MQTT command `sat/window` (MQTTstuff.ino:730-735, MQTTstuff.ino:775) or REST `sat/window`, HTTP 400 without a value (restAPI.ino:1542-1559). Payload `open`, `1` or `ON` (case-insensitive) means open; any other payload means closed.
- Detection must be enabled (`bWindowDetection`, default off) (SATcontrol.ino:2689, SATtypes.h:603).
- Minimum open time `iWindowMinOpenSec`, default 60 s, range 10 to 600 s (SATtypes.h:604, settingStuff.ino:1506).

#### Valves open

MQTT command `sat/valves_open`; `true`, `1` or `open` sets it true, anything else false (MQTTstuff.ino:737-742, MQTTstuff.ino:776). Default true (SATtypes.h:294).

#### Thermostat setpoint

Every MsgID 16 (`TrSet`) Write-Data frame sent by the thermostat that is not skipped and not replayed (OTGW-Core.ino:6428-6431).

#### Presets

Six temperature settings, saved in the settings file (SATtypes.h:579-584, settingStuff.ino:414-419). A preset is selected by MQTT `sat/preset` (MQTTstuff.ino:772), REST `sat/preset` or REST `sat/settings/preset` (restAPI.ino:1561-1573, restAPI.ino:1790-1792), or through the Home Assistant entities (see Outputs).

<a id="s6-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

#### 1. Start-up of the main thermostat

1. `setup()` reads the settings file (OTGW-firmware.ino:561-563). Values go through `updateSetting()`, so the same clamps apply as for a live change: target 5 to 30 °C (settingStuff.ino:1433-1449) and each preset to its own range (settingStuff.ino:1461-1466).
2. After the whole file is read: a file without `SATzonecount` gets 1 extra room (settingStuff.ino:822-826); a file without `SATfollowthermostat` gets the value of `bPushSetpoint` (settingStuff.ino:844-848); a file without `SATpvsurplusmaxage` that stores 21600 s as `SATsensormaxage` gets 300 s (settingStuff.ino:812-816). These changes are saved.
3. The web server, WebSocket and MQTT start (OTGW-firmware.ino:699-704).
4. Sensors are initialised, then `initSAT()` runs (OTGW-firmware.ino:775-777). It resets the main PID, loads the saved PID state, loads the preset state file, clears the command cache (so `TC=` counts as not yet sent) and restores the control mode when SAT is enabled (SATcontrol.ino:7105-7146). It sends no SAT setpoint command at this point (SATcontrol.ino:7128-7130).
5. Setup is marked complete (OTGW-firmware.ino:784). From here the loop calls `satControlLoop()` on every pass (OTGW-firmware.ino:1450).

State right after `initSAT()`:

| Item | State | Citation |
|---|---|---|
| Active preset, pre-custom target, window switch | Restored from `/sat/sat_preset.json` when the file is valid; else `none` and no saved values | SATcontrol.ino:2267-2292, SATcontrol.ino:2310, SATcontrol.ino:2327-2343 |
| Target | The held target from the preset file while a preset or window switch was active; else the value from the settings file | SATcontrol.ino:2283-2290 |
| Window open flag | Closed | SATtypes.h:296-297 |
| Valves open | True | SATtypes.h:294 |
| Areas | Invalid | SATtypes.h:437-439 |
| Zones | No room temperature, no setpoint | SATtypes.h:136-144, SATcontrol.ino:3930 |
| Follow-thermostat | No last value; no pending adoption | SATtypes.h:486-487 |

Then, on the loop passes:

1. On the first pass a pending control state reset is applied, before the PID state retry (SATcontrol.ino:9059, SATcontrol.ino:9068-9072).
2. The first time NTP reports synced, the PID state file is read (again), whatever `initSAT()` got from it (SATcontrol.ino:9068-9072, SATcontrol.ino:4351-4413).
3. With SAT enabled, two waits run in parallel from the same start: `initSAT()`, or on direct OpenTherm hardware the gateway's own first frame when that is earlier (SATcontrol.ino:4837-4844).
   - No SAT command is sent for 60 s (SATcontrol.ino:4831, SATcontrol.ino:4846-4854, SATcontrol.ino:9135).
   - A saved PID state that still waits for NTP time is waited for until 60 s after that start, so this wait ends together with the silence (SATcontrol.ino:4818, SATcontrol.ino:4875-4878).
4. SAT then decides whether the restored state is valid (PID state restored and a fresh outside temperature). If not, the decision first waits until an OpenTherm command interface is ready, then sends `CS=0`, `CH=1`, `MM=T` (SATcontrol.ino:4879-4893, SATcontrol.ino:909-912).
5. At that decision, with push-setpoint on, the target goes to the thermostat as `TC=`, also when the restored state was not valid (SATcontrol.ino:4897).
6. Control then waits for a boiler reply (not in simulation), a valid outside temperature and a fresh boiler flow temperature (SATcontrol.ino:4902, SATcontrol.ino:4907-4933, SATcontrol.ino:4951-4979). While MsgID 25 has never been received, the flow condition does not block for the first 360 s after `initSAT()` (SATcontrol.ino:3381, SATcontrol.ino:4952-4955). A boiler fault passes the outside and flow gates and goes on to the fault stop (SATcontrol.ino:4915, SATcontrol.ino:4960).
7. On the first pass through all these gates the control tick is made due at once (SATcontrol.ino:4994-4996); after that it runs on its timer (step 2) (SATcontrol.ino:9206-9212).

The first MsgID 16 value after boot is only recorded by follow-thermostat (SATcontrol.ino:2512). T frames are processed independently of the gates above (OTGW-Core.ino:6428-6431, SATcontrol.ino:2591-2602).

#### 2. Periodic timers

| What | Interval | Citation |
|---|---|---|
| Control tick (zone outputs, window timer check, commands) | `iControlInterval`, default 30 s, range 10 to 300 s | SATtypes.h:577, settingStuff.ino:1456-1459, SATcontrol.ino:9207 |
| PID service (main and zone integral and error) | 60 s, plus one step on the next pass of the service after a full PID reset (boot, `satDisable()`; not the control state reset of step 6), and one at once on the first valid room temperature after boot or a full reset | SATpid.ino:50, SATpid.ino:195-209, SATpid.ino:482-504, SATcontrol.ino:3946-3951 |
| Zone PID output | Every control tick, for every configured zone | SATcontrol.ino:9460-9471 |
| Window minimum open time | Checked on control ticks that reach the check | SATcontrol.ino:9369-9370 |
| Preset state file | Checked once a second, written on change; skipped while flashing or without a mounted filesystem | SATcontrol.ino:2348-2356, SATcontrol.ino:8903 |
| Re-send of an unchanged `TC=` | No timer; only after a command cache reset (including after a PIC restart), or after push is switched off and on; since 2.0.0-beta.932 (after the pinned commit, `satEnqueueIfChangedTC()`, TASK-3860) also at the next control tick when the command queue did not take it | SATcontrol.ino:940-962, SATcontrol.ino:672-682, SATcontrol.ino:850 |
| Area value staleness | 5 min | SATcontrol.ino:173, SATcontrol.ino:3910-3915 |
| Zone value staleness | `iZoneTimeoutS`, default 300 s, range 30 to 3600 s | SATtypes.h:662, settingStuff.ino:1602, SATcontrol.ino:4032 |

MQTT and REST commands call their handler directly when they arrive (MQTTstuff.ino:758-778, restAPI.ino:1439-1573). The heating curve is recalculated on every control tick that reaches it (SATcontrol.ino:9444-9446).

#### 3. Per area PID tick (every 60 s)

There is no per-area PID. Areas only feed the weighted average of the room temperature (SATcontrol.ino:3900-3923).

Each zone has its own PID. The PID service steps integral and error for every configured zone (`satZonePidAdvanceAll()`), and the control tick computes each zone output (`satZonePidOutput()`) (SATpid.ino:503, SATcontrol.ino:4085-4091, SATcontrol.ino:9467-9471):

1. A zone is usable when it is not OFF, has both a room temperature and a setpoint, was updated within `iZoneTimeoutS`, and both values are in range (SATcontrol.ino:4027-4036). For an unusable zone the integral and held error are set to 0 and its output to 10 °C (SATcontrol.ino:4018-4024, SATcontrol.ino:4056, SATcontrol.ino:4102).
2. The zone heating curve uses the zone's own setpoint and the shared outside temperature (SATcontrol.ino:4058, SATcontrol.ino:4104).
3. Error is `satPidError(setpoint, room)`, rounded to 3 decimals (SATcontrol.ino:4061, SATpid.ino:76-79).
4. Integral: inside the 0.1 °C deadband, add `ki * error * 60` and clamp to plus or minus the curve value. When the error leaves the deadband, the integral is halved once and then held (SATcontrol.ino:4070-4079, SATtypes.h:508; ADR-259).
5. Output is curve + Kp * held error + integral, with no derivative term, clamped between 10 °C and the SAT maximum setpoint (SATcontrol.ino:4099-4111).

Zone PID state is in RAM only (SATcontrol.ino:3930).

#### 4. Per control tick: combining main and rooms into one requested setpoint

Nothing below happens on a loop pass or tick that returns early. In order:

| Condition | What is sent instead | Citation |
|---|---|---|
| An MQTT-loss takeover is lifted on this pass while SAT is not enabled by the user | SAT is switched off (step 13) | SATcontrol.ino:8792-8803, SATcontrol.ino:9090 |
| SAT disabled or a flash update | A running SAT is switched off (step 13) | SATcontrol.ino:9095-9109 |
| Safety tripped | Nothing | SATcontrol.ino:9121-9123 |
| Boot silence, OpenTherm link loss, restart, outside or flow temperature gate (the last two let a boiler fault through; the flow gate also has the 360 s boot grace) | Nothing further after the hand-back of the gate | SATcontrol.ino:9135-9140, SATcontrol.ino:4872-4988 |
| Control timer not due | Nothing from the tick | SATcontrol.ino:9207 |
| Hot water active | `MM=` at the maximum only | SATcontrol.ino:9238-9270 |
| Boiler fault | `CS=10`, maximum `MM=`, `CH=0` | SATcontrol.ino:9327-9340 |

The window timer check runs here (SATcontrol.ino:9369-9370). Two more conditions return after it:

| Condition | What is sent | Citation |
|---|---|---|
| Summer mode active and `bSummerSimmer` on | `CS=10`, maximum `MM=`, `CH=0` | SATcontrol.ino:9382-9396 |
| `valves_open` is false | `CS=10`, maximum `MM=`, `CH=0`; no PID output this tick, the PID service keeps stepping | SATcontrol.ino:9398-9412 |

The requested setpoint is then formed as follows:

1. `effectiveTarget = fTargetTemp`, plus the PV boost when active (SATcontrol.ino:9442, SATcontrol.ino:8843-8849).
2. Main heating curve from `effectiveTarget` and the outside temperature. This main curve is the published curve value (SATcontrol.ino:9444-9446).
3. Main PID output, or the curve alone without a room temperature (SATcontrol.ino:9452-9453).
4. Zone block, for the configured zone count (SATcontrol.ino:9460-9474, SATcontrol.ino:4131-4181):
   1. Compute every configured zone's output (SATcontrol.ino:9467-9471).
   2. ECO (`iHeatingMode` 1): keep the main PID output (SATcontrol.ino:4135, SATcontrol.ino:9474).
   3. A zone counts when it is usable and its output is above the cold setpoint: 28.2 °C radiators, 22.0 °C underfloor (SATcontrol.ino:4146, SATcontrol.ino:141-142, SATcontrol.ino:464-468). No counted zone gives a zones output of 10 °C (SATcontrol.ino:4155).
   4. Zones output: sort the counted outputs ascending, `baseline = outputs[int(N * 0.75)]` (at most N - 1), `chosen = min(highest, baseline + 5.0)`, rounded to 1 decimal (SATcontrol.ino:4156-4168).
   5. `requested = max(main output, zones output)` (SATcontrol.ino:4170).
   6. Overshoot cap: each counted zone more than 0.3 °C above its setpoint gives `cold + 10 - 4 * degrees over`; the lowest wins, floored at the cold setpoint, rounded to 1 decimal; `requested = min(requested, cap)`. The cap can lower `requested` below the main PID output (SATcontrol.ino:4147-4151, SATcontrol.ino:4171-4175).
5. With at least one configured zone, the zone diagnostics are published (SATcontrol.ino:9481).
6. The solar gain offset is subtracted when solar gain is active and enabled and the mode is not ECO (SATcontrol.ino:9489-9491).
7. The result is clamped between 10 °C and the effective maximum setpoint (SATcontrol.ino:9495-9506).

The value then goes into the cold cutoff, the PWM or continuous control and the boiler commands (SATcontrol.ino:9508-9712). Those belong to other sections.

**Zones and the CH bit.** The tolerance band that can switch CH off looks at the largest `target - room` over the deciding rooms. In COMFORT every usable zone counts next to the main room; in ECO only the main room. When the main room temperature is lost (or fireplace mode is on), the usable zones alone decide in COMFORT; with no deciding room at all (no usable zone, or ECO) the band never blocks heating (SATcontrol.ino:9475-9478, SATchEnable.h:35-53). The band stops heating when every deciding room is at least 0.1 °C above target, subject to a minimum burn and a minimum CH-off time of 600 s (SATchEnable.h:27-30, SATcontrol.ino:9521-9528).

**ECO or COMFORT.** `iHeatingMode` (0 comfort, default; 1 eco) is set over MQTT `sat/heating_mode` or REST `sat/settings/heating_mode` with `eco`, `comfort`, 0 or 1 (SATtypes.h:654, SATcontrol.ino:5029-5039, MQTTstuff.ino:773, restAPI.ino:1793-1795). It changes three things in this section: no zone aggregation, a tolerance band limited to the main room, and no solar offset (SATcontrol.ino:9474, SATcontrol.ino:9477-9478, SATcontrol.ino:9489). It is not one of the presets (SATcontrol.ino:2391-2398).

The valve offset setting `fValveOffset` is stored, published and shown, but no use in control was found (SATtypes.h:656, settingStuff.ino:1594, SATcontrol.ino:5730, SATcontrol.ino:6304).

#### 5. Event: a room climate changes

There are no room climate entities. The counterparts are pushed values:

- A new area temperature only updates `fAreaTemp`, `bAreaValid` and the timestamp (SATcontrol.ino:3881-3896). It takes effect through the weighted average.
- A new zone room temperature or setpoint only updates the zone record, plus the integral clear on a setpoint change (SATcontrol.ino:3979-4012). The output uses it from the next control tick; the zone's error and integral move at the next PID step (SATcontrol.ino:4099-4105, SATcontrol.ino:4079).

#### 6. Event: the user sets a temperature

`satHandleTargetTemp(value)` is called from MQTT `sat/target` and REST `sat/target` (neither caller checks whether SAT is enabled), and from the Home Assistant card topic `sat/climate_target` only while SAT is enabled (SATcontrol.ino:4219-4241, MQTTstuff.ino:678, MQTTstuff.ino:682-684, restAPI.ino:1439-1453):

1. A missing or non-numeric value, or a value outside 5 to 30 °C, is rejected (SATcontrol.ino:4221-4225, SATcontrol.ino:4240). REST answers HTTP 400 (restAPI.ino:1448-1450).
2. If the value is within 0.05 °C of a preset temperature, that preset is selected through `satHandlePreset()`. The order is comfort, eco, away, sleep, activity, home; the first match wins (SATcontrol.ino:4229-4233, SATcontrol.ino:2370-2384).
3. Otherwise it is stored through `updateSetting("SATtargettemp")` (SATcontrol.ino:4235-4236). When the target really changes (at least 0.0495 °C), the active preset becomes `none`, the pre-custom target and any window switch are dropped, preset sync publishes `none` if a preset was active, and the integrals are reset (settingStuff.ino:1442-1447, SATcontrol.ino:2297-2306, SATtypes.h:515). An unchanged value keeps preset and window switch.

A changed target reaches the thermostat with `TC=` at a control tick that reaches the command block, if push-setpoint is on (SATcontrol.ino:9696-9701).

**Control state reset.** `satResetControlState()` only raises a flag; the loop task applies it on its next pass. It clears the main PID integral and raw derivative and every zone integral. The held errors stay, and it does not trigger an extra PID step (SATcontrol.ino:3937-3952, SATcontrol.ino:9059, SATpid.ino:183-192).

#### 7. Event: the user sets a preset

`satHandlePreset(value)` (SATcontrol.ino:2386-2445):

1. Unknown name: return without any change (SATcontrol.ino:2398). REST `sat/preset` still answers 200 (restAPI.ino:1571-1572).
2. If the window switch holds the target and the new choice is not `activity`, the window switch ends. The open window does not switch again until it closes and opens (SATcontrol.ino:2404-2409).
3. A preset other than `none`: if no pre-custom temperature is saved, the current target is saved there; then the preset temperature is written to the target (SATcontrol.ino:2413-2418). Going from one preset to another keeps the first saved value. Re-selecting the active preset writes its temperature again.
4. `none`: a saved pre-custom temperature is restored as the target and `sat/target` is published at once; the saved value is cleared (SATcontrol.ino:2421-2441).
5. When the target changed by 0.0495 °C or more, the control state is reset (SATcontrol.ino:2362-2365, SATcontrol.ino:2419, SATcontrol.ino:2427).
6. The preset name goes to the preset sync topic, if enabled (SATcontrol.ino:2444, SATcontrol.ino:2223-2232).

The preset state file is written within about a second (SATcontrol.ino:2348-2356). The settings file keeps the user's own target, not the preset temperature (SATcontrol.ino:2244-2249, settingStuff.ino:410).

#### 8. Event: the user sets the HVAC mode

There is no HVAC mode setter with heat and cool. The counterparts:

- `sat/enabled` switches SAT on or off through `updateSetting("SATenabled")`; an enable also clears a safety trip (SATcontrol.ino:4259-4265, MQTTstuff.ino:770). A real off to on change resets the control state (settingStuff.ino:1406-1408). Switching off calls `satDisable()` (settingStuff.ino:1395-1398).
- `sat/control_mode off` does the same as `sat/enabled 0`. Other values are ignored (SATcontrol.ino:5041-5056).
- The Home Assistant climate entity announces modes `off`, `heat`, `cool`, reads the mode from `hvac_mode`, and has no mode command (MQTTHaDiscovery.cpp:3113-3129).

#### 9. Event: the linked wall thermostat changes

`bFollowThermostat` is off by default (SATtypes.h:597).

**Switching it on.** Two user actions arm an immediate adoption: switching SAT on while follow is on, and switching follow on while SAT is on. A boot or a settings load arms nothing (SATcontrol.ino:2531-2537, settingStuff.ino:1427-1428, settingStuff.ino:1494-1499). While armed, the first thermostat value from 5 to 30 °C is adopted at once (SATcontrol.ino:2558-2565, SATcontrol.ino:2597-2602). Since 2.0.0-beta.1012 (after the pinned commit, TASK-3900) a SAT enable with push-setpoint on holds the old target back while the adoption is armed: neither the control tick nor the restart decision sends `TC=` until the first usable MsgID 16, for at most 5 minutes from the enable. Only the target from before the enable waits; another target goes out at the next control tick. A `TC=` that is still in force at the enable (the automatic takeover at MQTT loss) keeps its own time stamp (`satPushHoldAtSwitchOn()`, `satPushWaits()`, `updateSetting()`).

**Automatic switch-on, once.** At a real SAT enable after setup, once a thermostat line has been heard since boot, a stored flag `SATenabledonce` is set. If it was not set before and a thermostat is connected at that moment, follow-thermostat is switched on. Before the first thermostat line since boot the enable decides nothing and the flag stays free (SATcontrol.ino:2549-2556, settingStuff.ino:1414-1428, settingStuff.ino:434).

**Later changes.** On every thermostat MsgID 16 frame (SATcontrol.ino:2591-2602, SATcontrol.ino:2507-2521):

1. SAT disabled or option off: forget the last value and any candidate (SATcontrol.ino:2510).
2. Value outside 5 to 30 °C: ignore (SATcontrol.ino:2511).
3. No last value yet: record it (SATcontrol.ino:2512).
4. Change smaller than 0.095 °C from the last value: ignore and drop any candidate (SATcontrol.ino:2513).
5. Debounce: a new value must be seen in two consecutive frames within 0.051 °C of each other (SATcontrol.ino:2514). The confirmed value becomes the last value (SATcontrol.ino:2515-2516).
6. Push-setpoint off: adopt (SATcontrol.ino:2517).
7. Push-setpoint on: adopt only when a `TC=` reference exists (sent, or a value adopted, since boot) and the new value is more than 0.25 °C away from it. A value within 0.25 °C is SAT's own echo (SATcontrol.ino:2518-2520, SATcontrol.ino:933-938).

**Adopting** (SATcontrol.ino:2459-2485):

1. The active preset is cleared and the pre-custom temperature dropped, without restoring it (SATcontrol.ino:2463-2466).
2. The value is stored through `updateSetting("SATtargettemp")`. A real change also ends a window switch and resets the control state (SATcontrol.ino:2467, settingStuff.ino:1442-1447).
3. If the value equals a preset temperature (within 0.05 °C), that preset becomes active, with no pre-custom temperature, so a later `none` keeps the thermostat value. A window switch still standing ends, unless the match is `activity` (SATcontrol.ino:2464, SATcontrol.ino:2468-2478).
4. The value is marked as already on the thermostat, so no `TC=` is sent back (SATcontrol.ino:2480, SATcontrol.ino:933-938).
5. Preset sync publishes the new preset name (or `none`) when a preset was selected or cleared (SATcontrol.ino:2484).

**Pushing the target (`TC=`).** With `bPushSetpoint` on (default off), a control tick that reaches the command block sends `TC=<target>` with one decimal when the target rounded to 0.1 differs from the last one (SATtypes.h:596, SATcontrol.ino:9696-9701, SATcontrol.ino:940-949). A command cache reset sends it once more: at boot, when the OpenTherm bus comes back online, after a PIC restart, after `satDisable()`, and when SAT resumes after a gate (a boiler reply after an OpenTherm loss, the outside temperature or the flow temperature coming back) (SATcontrol.ino:672-682, SATcontrol.ino:7126, SATcontrol.ino:9084-9087, SATcontrol.ino:850, OTGW-Core.ino:6900, SATcontrol.ino:4711, SATcontrol.ino:4789-4791, SATcontrol.ino:4936, SATcontrol.ino:4982). Since 2.0.0-beta.1010 (after the pinned commit, TASK-3777) it is also sent once more when the gateway reports the thermostat connected again after a disconnect: only a value SAT pushed itself, not when `push_refused` was true at the disconnect, and not when SAT was switched off in between. A thermostat that has not shown a pushed value since the last extra push gets no further one. With `bFollowThermostat` off it goes out at once. With it on, the first MsgID 16 of the returned thermostat decides: its own setpoint from before the disconnect (within 0.095 C) or still the pushed value (within 0.25 C) means send; another value is adopted by the normal follow rule and nothing is sent. Until then the control tick sends no `TC=` either. When no usable value comes within 5 minutes the target is sent; a thermostat that never wrote MsgID 16 is not waited for. When SAT never saw the own setpoint, the value of the thermostat is adopted (`satNotifyThermostat()`, `satPushWaits()`, `satPushAgainStep()`, `satOnThermostatSetpoint()`). Switching push off only forgets the push; it sends no `TC=0` (SATcontrol.ino:957-962). Since 2.0.0-beta.932 (after the pinned commit, `satEnqueueIfChangedTC()`, TASK-3860) a push that the command queue of the gateway did not take is not noted as sent and goes out at the next control tick that reaches the command block. A push that first waits behind a command from the web page or REST, and is refused only when its turn comes, stays noted as sent until the target changes. For the first push after a SAT enable with follow-thermostat on, see event 9.

**Refused push (status only).** On each thermostat frame: if a `TC=` was pushed and the thermostat's setpoint still differs by more than 0.25 °C after 300 s, `push_refused` becomes true. A value within 0.25 °C clears it. SAT does not push again because of it (SATcontrol.ino:2576-2583, SATcontrol.ino:2611-2614).

**What the gateway does with `TC=`.** On OT-Direct in gateway mode, `TC=` only changes what the thermostat is answered; nothing is written to the boiler (OTDirect.ino:3862-3865; ADR-223, ADR-360). In master mode with no thermostat served, `TC=` writes MsgID 16 and MsgID 100 to the boiler; with a thermostat served it is answer state only (OTDirect.ino:3866-3868). What a PIC does with it is outside this firmware.

**When the override ends on OT-Direct.** An override is cleared by `TC=0` or `TT=0`, replaced by a new `TT=`/`TC=`, dropped when the thermostat disconnects, and released when the thermostat keeps sending its own setpoint (OTDirect.ino:4797-4827, OTDirect.ino:4275, OTDirect.ino:3989-4013). The release rule counts only MsgID 16 Write-Data frames after the thermostat has read MsgID 9 with the override: a frame within 0.25 °C marks the override accepted; before that the 4th differing frame releases it, after that the first differing frame does. A thermostat that never reads MsgID 9 never releases it (OTDirect.ino:3981-4013, OTDirect.ino:1030-1031). The release sends nothing to SAT: `TC=` goes out again only on a target change or a command cache reset (SATcontrol.ino:940-949).

**Override verdict (status only).** Every thermostat MsgID 16 frame, also with SAT off, is compared with the last accepted `TT=`/`TC=` from any sender: within 0.25 °C means followed, still different after 300 s means refused. It cancels nothing and is separate from `push_refused` (SATcontrol.ino:2593, OTGW-Core.ino:6025-6051, OTGW-Core.ino:6091-6111).

**Outside commands.** While SAT is enabled, `CS=`, `CH=`, `MM=`, `C2=`, `H2=`, `TT=`, `TC=`, `SH=`, `SM=`, `CE=`, `CL=`, `CC=`, `MH=`, `M2=` and `BS=` from other senders are refused; REST answers 409. The MQTT topic `otgw32/room_setpoint` is refused too. When SAT is switched on, and once after a restart with SAT on, SAT sends `BS=0`, which clears a room setpoint from outside (`satClearOutsideRoomSetpointStep()`) (OTGW-firmware.h:540-551, OTGW-Core.ino:4137-4140, restAPI.ino:550-553; ADR-179, ADR-380).

#### 10. Event: a window sensor changes (window open detection)

`satHandleWindow(isOpen)` (SATcontrol.ino:2687-2721) and `_satCheckWindowTimer()` (SATcontrol.ino:2724-2745):

1. Detection off: the call returns at once, for open and closed (SATcontrol.ino:2689).
2. Open while not yet open: mark open, store the open time, narrate "Window open detected: heating paused" (SATcontrol.ino:2691-2697). Target and preset do not change yet.
3. Open while already open: no change (SATcontrol.ino:2691).
4. On a control tick that reaches the check, when the window is open, not yet switched, and open for at least `iWindowMinOpenSec` (SATcontrol.ino:2726-2730):
   1. Save the current target and preset. From preset `none` the target is also saved as the pre-custom temperature (SATcontrol.ino:2732-2737).
   2. Select `activity` and write `fPresetActivity` (default 10 °C) to the target (SATcontrol.ino:2739-2740, SATtypes.h:583).
   3. Reset the control state when the target changed (SATcontrol.ino:2741).
5. Closed, while open or while a window switch holds the target: clear the open flag and time (SATcontrol.ino:2698-2704). If the preset is no longer `activity`, nothing is restored (SATcontrol.ino:2705-2709). Otherwise restore the saved target and preset, and reset the control state when the target changed (SATcontrol.ino:2710-2719).

Timing: the window check (SATcontrol.ino:9370) runs before the effective target is read (SATcontrol.ino:9442), so the activity temperature drives the heating curve and the tolerance band on the same tick, and `TC=` carries it on that tick when push is on (SATcontrol.ino:9698). The control state reset raised by the switch is applied only on the next loop pass, so the switching tick still uses the old integral and raw derivative (SATcontrol.ino:2741, SATcontrol.ino:3939-3952, SATcontrol.ino:9059). The PID's held error changes only at the next PID step (SATpid.ino:401-436).

The switch and the restore do not call preset sync (SATcontrol.ino:2698-2744). There is no direct heating-off action. The open flag also blocks the PV boost (SATcontrol.ino:3705-3710).

#### 11. Inside or outside sensor changes

There are no sensor-change events that start a calculation. Room and outside temperatures are read at the start of the control tick (SATcontrol.ino:9280-9282), and the PID service reads the room itself (SATpid.ino:492-493, SATcontrol.ino:8860-8866). The main curve uses the effective target and the outside temperature (SATcontrol.ino:9445); each zone curve uses its own setpoint and the outside temperature (SATcontrol.ino:4104).

#### 12. Service: reset integral

MQTT `sat/reset_integral` and REST `sat/reset_integral` or `sat/settings/reset_integral` call `satResetControlState()` (MQTTstuff.ino:723, MQTTstuff.ino:777, restAPI.ino:1531-1535, restAPI.ino:1768-1771).

#### 13. Shutdown

`satDisable()` (SATcontrol.ino:4637-4712):

1. Ends the control mode and PWM (a temporary hand-back keeps PWM paused), resets the main PID, raises the control state reset and saves learned state (SATcontrol.ino:4666-4682).
2. Sends `CS=0`, `CH=1`, `MM=T` (SATcontrol.ino:4707-4708, SATcontrol.ino:909-912), unless a hand-back was already sent (SATcontrol.ino:4691-4699).
3. When SAT stops for good (switched off, takeover lifted, safety trip), it also restores the boiler values SAT changed and sends `TC=0` if it had pushed a `TC=` (SATcontrol.ino:4655-4657, SATcontrol.ino:901-908).

It does not change the preset, the window state, the area values or the zone records other than the integrals (SATcontrol.ino:4637-4712). Before a reboot or filesystem write the preset state is saved with the other learned state (SATcontrol.ino:4570-4578). Areas, zones, the window open flag and the valves flag start from their defaults after a restart (SATtypes.h:294-297, SATtypes.h:437-439, SATcontrol.ino:3930).

<a id="s6-formulas"></a>

### Formulas

PID error, main and zone (SATpid.ino:76-79):

```
error = round((target - room) * 1000) / 1000
```

Heating curve, main and zone (SATcontrol.ino:1026-1045, SATcontrol.ino:135-137; ADR-198):

```
diff  = outside - 20
curve = 4*(target - 20) + 0.03*diff^2 - 0.4*diff
value = round1(base_offset + (coefficient / 4) * curve)
```

`base_offset` is 20.0 for underfloor and 27.2 otherwise (SATcontrol.ino:455-460). The coefficient default is 2.0 (SATtypes.h:576).

Multi-area weighted room temperature (SATcontrol.ino:3900-3923):

```
for i in 0 .. min(iMultiAreaCount, 4) - 1:
    skip if area i is not valid
    if now - last_update_i > 300 s: mark invalid, skip
    w = fAreaWeight[i]; skip if w <= 0
    sum_wt += temp_i * w;  sum_w += w
if sum_w <= 0: no value (fall through to the next source)
room = sum_wt / sum_w
```

Zone PID (SATcontrol.ino:4041-4046, SATcontrol.ino:4053-4112, SATtypes.h:512):

```
curve = heating_curve(zone_setpoint, outside)
kp = round6(2.0 * curve / (4 if underfloor else 3))
ki = round6(kp / 8400)
every PID step:
    error = round3(zone_setpoint - zone_room)
    if |error| <= 0.1:  I = clamp(I + ki * error * 60, -curve, +curve)
    else:               halve I once on leaving the band, then hold
    held_error = error
every control tick:
    output = clamp(curve + kp * held_error + I, 10, sat_max_setpoint)
```

Zone aggregation (`satAggregateZoneSetpoint()`, SATcontrol.ino:4131-4181), with `N` counted zones (usable and output above `cold`), `primary` the main PID output:

```
if ECO: result = primary
if N == 0: zones = 10
else:
    outputs sorted ascending
    idx    = min(int(N * 0.75), N - 1)
    chosen = min(outputs[N-1], outputs[idx] + 5.0)
    zones  = round1(chosen)
result = max(primary, zones)
for each counted zone with error = round3(setpoint - room) < -0.3:
    c = cold + 10 - 4 * (-error)
if any c: result = min(result, round1(max(lowest c, cold)))
```

The cap uses the live error (setpoint minus the latest room temperature), while the zone output uses the error held since the last PID step (SATcontrol.ino:9470, SATcontrol.ino:4105).

Computed examples of the aggregation alone, with the zone outputs taken as given inputs (radiators, cold 28.2, main PID output 30, no zone above its setpoint unless stated):

- N = 2, zone outputs 30, 40: idx 1, chosen 40, result 40.
- N = 4, zone outputs 30, 32, 34, 48: idx 3, chosen 48, result 48.
- One zone with output 25 (not above 28.2): not counted, result 30.
- One zone with output 40, 1.0 °C over its setpoint: zones 40, cap 28.2 + 10 - 4 = 34.2, result 34.2.
- The same zone 4.0 °C over, its output still 40 (for example before the next PID step): cap 22.2, floored to 28.2, result 28.2.

An overshoot also lowers the zone's own output at the next PID step (curve + Kp * held error + integral). Computed for radiators with curve 40 and integral 0: 1.0 °C over gives 40 - 26.7 = 13.3, which is below the cold setpoint, so the zone no longer counts and gives no cap (SATcontrol.ino:4105, SATcontrol.ino:4045, SATcontrol.ino:4146).

**SAT maximum setpoint** (zone output clamp) (SATcontrol.ino:335-337, SATcontrol.ino:362-399): the user's maximum flow setpoint, or when none is chosen 50 °C underfloor and 62 °C otherwise; limited to the boiler bounds and a hard ceiling of 50 (underfloor) or 80 °C. When none is chosen it is also limited by the global maximum, and by 40 °C for a heat pump.

**Effective maximum** (requested setpoint clamp) (SATcontrol.ino:434-446): the boiler's `MaxTSet` (75 °C when it reads below 30), limited by the SAT maximum setpoint and the hard ceiling, and by the global maximum `fMaxSetpoint` (default 65) when the user has chosen none (SATcontrol.ino:145, SATcontrol.ino:350-355, SATtypes.h:650).

Follow-thermostat decision: see behaviour step 9. Window timer (SATcontrol.ino:2729-2730):

```
switch when (millis() - iWindowOpenSinceMs) / 1000 >= iWindowMinOpenSec
```

<a id="s6-constants-and-defaults-table-name-value-unit-cit"></a>

### Constants and defaults

| Name | Value | Unit | Citation |
|---|---|---|---|
| `SAT_MIN_SETPOINT` | 10.0 | °C | SATcontrol.ino:140 |
| Cold setpoint, radiators / underfloor | 28.2 / 22.0 | °C | SATcontrol.ino:141-142 |
| `SAT_MAX_AREAS` | 4 | areas | SATcontrol.ino:172 |
| `SAT_AREA_STALE_MS` | 300000 (5 min) | ms | SATcontrol.ino:173 |
| `SAT_MAX_ZONES` | 4 | zones | SATcontrol.ino:3955 |
| Zone aggregation percentile / headroom | 0.75 / 5.0 | fraction / °C | SATcontrol.ino:4140, SATcontrol.ino:4163 |
| Zone overshoot margin / cooling headroom / cooling slope | 0.3 / 10.0 / 4.0 | °C, °C, °C per °C | SATcontrol.ino:4137-4139 |
| `iZoneCount` default / range | 0 / 0 to 4 (a settings file without the key: 1) | zones | SATtypes.h:661, settingStuff.ino:1600, settingStuff.ino:822-826 |
| `iZoneTimeoutS` default / range | 300 / 30 to 3600 | s | SATtypes.h:662, settingStuff.ino:1602 |
| Zone room temperature accepted | -10 to 50 | °C | SATcontrol.ino:3986 |
| Zone setpoint accepted | 5 to 30 | °C | SATcontrol.ino:4003 |
| Zone integral step | 60 | s | SATcontrol.ino:4072 |
| Zone Kp factor / divisor underfloor, other | 2.0 / 4, 3 | | SATtypes.h:512, SATcontrol.ino:4043-4045 |
| Zone Ki divisor | 8400 | | SATcontrol.ino:4060 |
| PID deadband | 0.1 | °C | SATtypes.h:508 |
| Changed-target threshold | 0.0495 | °C | SATtypes.h:515 |
| Tolerance band (above / below) / minimum CH off | 0.1 / 0.1 / 600 | °C, °C, s | SATchEnable.h:27-30 |
| Area temperature accepted | above -50, below 100 | °C | SATcontrol.ino:3872, SATcontrol.ino:3888 |
| `fAreaWeight` default / range | 1.0 / 0 to 10 | | SATtypes.h:648, settingStuff.ino:1577-1580 |
| `iMultiAreaCount` default / range | 0 / 0 to 4 | areas | SATtypes.h:647, settingStuff.ino:1576 |
| `bMultiArea` default | false | | SATtypes.h:646 |
| `iRoomSource` default | 0 (auto) | | SATtypes.h:684 |
| `bUseExternalTemp` default | false | | SATtypes.h:578 |
| `iSensorMaxAgeS` default / range | 300 / 60 to 86400 | s | SATtypes.h:651, settingStuff.ino:1582-1583 |
| Thermostat `Tr` and BLE staleness | 300000 | ms | SATcontrol.ino:153-154 |
| Room filter time constant | 45 | s | SATcontrol.ino:8822 |
| Outside temperature validity | 3600000 (1 h) | ms | SATcontrol.ino:3256 |
| Boot silence / longest wait for NTP | 60000 / 60000 | ms | SATcontrol.ino:4831, SATcontrol.ino:4818 |
| `fTargetTemp` default / range | 20.0 / 5 to 30 | °C | SATtypes.h:575, settingStuff.ino:1443 |
| Preset match tolerance | below 0.05 | °C | SATcontrol.ino:2381 |
| Preset `comfort` default / range | 21.0 / 15 to 28 | °C | SATtypes.h:579, settingStuff.ino:1461 |
| Preset `eco` default / range | 18.0 / 10 to 22 | °C | SATtypes.h:580, settingStuff.ino:1462 |
| Preset `away` default / range | 15.0 / 5 to 18 | °C | SATtypes.h:581, settingStuff.ino:1463 |
| Preset `sleep` default / range | 16.0 / 5 to 25 | °C | SATtypes.h:582, settingStuff.ino:1464 |
| Preset `activity` default / range | 10.0 / 5 to 20 | °C | SATtypes.h:583, settingStuff.ino:1465 |
| Preset `home` default / range | 18.0 / 10 to 25 | °C | SATtypes.h:584, settingStuff.ino:1466 |
| `bWindowDetection` default | false | | SATtypes.h:603 |
| `iWindowMinOpenSec` default / range | 60 / 10 to 600 | s | SATtypes.h:604, settingStuff.ino:1506 |
| `bPushSetpoint` default | false | | SATtypes.h:596 |
| `bFollowThermostat` default | false; equals `bPushSetpoint` when the key is absent from the file | | SATtypes.h:597, settingStuff.ino:844-848 |
| Follow-thermostat accepted range | 5 to 30 | °C | SATcontrol.ino:2511 |
| Follow-thermostat minimum change | 0.095 | °C | SATcontrol.ino:2513 |
| Follow-thermostat debounce match | 0.051, two consecutive frames | °C | SATcontrol.ino:2514 |
| Follow-thermostat echo window | 0.25 | °C | SATcontrol.ino:2519 |
| Refused push window / tolerance | 300000 / 0.25 | ms / °C | SATcontrol.ino:2580-2581 |
| `bPresetSync` default | false | | SATtypes.h:628 |
| `sPresetSyncTopic` | empty, max 64 characters | | SATtypes.h:629 |
| `iHeatingMode` default / range | 0 (comfort) / 0 to 1 | | SATtypes.h:654, settingStuff.ino:1592 |
| `fValveOffset` default / range | 0.0 / -1 to 1, no effect on control |  | SATtypes.h:656, settingStuff.ino:1594 |
| `bValvesOpen` default | true | | SATtypes.h:294 |
| `fTargetTempStep` default / range | 0.5 / 0.1 to 1.0 | °C | SATtypes.h:607, settingStuff.ino:1507 |
| `iControlInterval` default / range | 30 / 10 to 300 | s | SATtypes.h:577, settingStuff.ino:1457 |
| Heating curve base offset, underfloor / other | 20.0 / 27.2 | °C | SATcontrol.ino:135-136 |
| Heating curve coefficient default | 2.0 | | SATtypes.h:576 |
| HA climate entity range and step | 5 to 30, step 0.5 | °C | MQTTHaDiscovery.cpp:3175 |

<a id="s6-state-kept-between-passes"></a>

### State kept between passes

| State | Meaning | Persisted | Citation |
|---|---|---|---|
| `settings.sat.fTargetTemp` | Live target | Settings file key `SATtargettemp` holds the user's own target; a preset or window target is in the preset state file | SATtypes.h:575, settingStuff.ino:410, SATcontrol.ino:2253-2261 |
| `state.sat.eActivePreset` | Current preset | `/sat/sat_preset.json` | SATtypes.h:249, SATcontrol.ino:2256-2259 |
| `state.sat.fPreCustomTemp` | Target before the first preset; 0 = none | Same file | SATtypes.h:301, SATcontrol.ino:2258 |
| `state.sat.fPreWindowTarget`, `iPreWindowPreset`, `fPreActivityTemp` | Target and preset before the window switch | Same file (`fPreActivityTemp` is restored from the pre-window target) | SATtypes.h:298-302, SATcontrol.ino:2287-2289 |
| `state.sat.bWindowOpen`, `iWindowOpenSinceMs` | Window state and open time | No | SATtypes.h:296-297 |
| `state.sat.fAreaTemp[4]`, `bAreaValid[4]`, `iAreaLastMs[4]` | Area values | No | SATtypes.h:437-439 |
| `satZones[4]` | Zone records and zone PID memory | No | SATcontrol.ino:3930, SATtypes.h:136-148 |
| `state.sat.bValvesOpen` | External valves flag | No | SATtypes.h:294 |
| `state.sat.fLastSentTC`, `bTCAccountedValid`, `iTCPushMs`, `bPushRefused` | `TC=` bookkeeping | No | SATtypes.h:449-450, SATtypes.h:470, SATtypes.h:482 |
| Follow-thermostat detector fields and pending adoption | Last and candidate thermostat setpoint | No | SATtypes.h:485-487 |
| `bEnabledOnce` | Marker for the one-time follow switch-on | Settings file key `SATenabledonce` | SATtypes.h:598, settingStuff.ino:434 |
| Preset temperatures, window, zone, area, room source and sync settings | Configuration | Settings file | settingStuff.ino:414-419, settingStuff.ino:432-439, settingStuff.ino:464-465, settingStuff.ino:477-499, settingStuff.ino:515 |

<a id="s6-outputs-to-the-boiler-to-entities"></a>

### Outputs (to the boiler, to entities)

To the boiler and the thermostat, through the command queue:

- `CS=`, `MM=`, `CH=` at the end of a control tick; this section only shapes the requested setpoint and contributes rooms to the CH tolerance band (SATcontrol.ino:9688-9694).
- `CS=10`, `MM=<maximum>`, `CH=0` while `valves_open` is false (SATcontrol.ino:9403-9408).
- `TC=<target>` when push-setpoint is on, and `TC=0` at a final stop after a push (SATcontrol.ino:9697-9701, SATcontrol.ino:905). The push path does not branch on the board type (SATcontrol.ino:940-955).
- Window open has no command of its own; it changes the target (SATcontrol.ino:2739-2740).

To MQTT, under the device's own publish namespace (MQTTstuff.ino:2264-2266):

| Topic | Content | Citation |
|---|---|---|
| `sat/preset` (retained, also while SAT is off) | Preset name | SATcontrol.ino:5819 |
| `sat/target` (retained) | Target; also at once when preset `none` restores it | SATcontrol.ino:6010, SATcontrol.ino:2434-2439 |
| `sat/climate_target`, `sat/climate_current` (retained) | SAT target and room temperature while SAT is enabled, `TrSet` and `Tr` while off; on change and every 300 s | SATcontrol.ino:5862-5902 |
| `sat/room_source` (retained) | The configured primary source | SATcontrol.ino:5822 |
| `sat/room_temp_source` (retained) | The source in use: ble, areas, external, thermostat, simulation, estimate, none | SATcontrol.ino:6107, SATcontrol.ino:2890-2901 |
| `sat/push_refused` (retained) | Refused push status | SATcontrol.ino:5793 |
| `sat/valves_open`, `sat/window_open` | Flags | SATcontrol.ino:6139, SATcontrol.ino:6149 |
| `sat/pre_custom_temperature`, `sat/pre_activity_temperature` | Only while above 0 | SATcontrol.ino:6142-6147 |
| `sat/heating_mode`, `sat/zone_count` (retained) | `eco` or `comfort`; zone count | SATcontrol.ino:6301-6303 |
| `sat/area/<0-3>` | Area temperatures, when multi-area is on | SATcontrol.ino:6313-6319 |
| `sat/zone/<n>/active`, `output`, `error` (retained, on change) | Only for zones that have received data; `error` is setpoint minus room | SATcontrol.ino:4185-4216 |
| `<namespace>/<sPresetSyncTopic>` (retained) | Preset name, when preset sync is on, the topic is set and MQTT is connected | SATcontrol.ino:2223-2232 |

The SAT status JSON includes `zones` (per configured zone: index, room temperature, setpoint, active), `room_temp_source`, `active_preset` (number), `push_refused`, `room_source`, `valves_open`, `window_open`, `window_detection`, `push_setpoint`, `follow_thermostat`, `preset_sync` and `heating_mode` (SATcontrol.ino:5183-5195, SATcontrol.ino:5442, SATcontrol.ino:5497, SATcontrol.ino:5520, SATcontrol.ino:5534, SATcontrol.ino:5564, SATcontrol.ino:5583-5590, SATcontrol.ino:5664, SATcontrol.ino:5728).

Home Assistant discovery:

- The "Thermostat" climate entity reads and commands SAT's card topics. Its command topic is `sat/climate_target`: while SAT is enabled the value becomes SAT's target, otherwise it is queued as `TT=<value>`. It offers the six presets (not `none`) on `sat/preset` (MQTTHaDiscovery.cpp:3137-3167, MQTTHaDiscovery.cpp:3183-3191, MQTTstuff.ino:682-699; ADR-248).
- A "SAT Preset" select with `none` and the six presets (MQTTHaDiscovery.cpp:3604-3655).
- A `sat/target` sensor (MQTTHaDiscovery.cpp:294, MQTTHaDiscovery.cpp:1354).
- Per zone, `active`, `output` and `error` entities, for zones up to the zone count and for a zone above it that has fresh data (MQTTstuff.ino:3490-3497, SATcontrol.ino:3962-3976).

<a id="s6-edge-cases"></a>

### Edge cases

1. A zone that never received data, is stale or is out of range does not count. With no counted zone the zones output is 10 °C, which leaves the main PID output alone (SATcontrol.ino:4027-4036, SATcontrol.ino:4155, SATcontrol.ino:4170).
2. One counted zone can raise the main PID output; only its overshoot cap can lower it (SATcontrol.ino:4170-4175).
3. With at most 4 counted zones the percentile index is always the highest output, so the 5.0 headroom never binds (SATcontrol.ino:4163-4166, SATcontrol.ino:3955).
4. A zone above the zone count can appear in Home Assistant discovery, but it is not used in control (SATcontrol.ino:3962-3976, SATcontrol.ino:9461-9471).
5. Zone timeout uses one timestamp for both values. A zone whose setpoint keeps arriving but whose room temperature stopped stays usable on its last room temperature (follows from the code, not run) (SATcontrol.ino:3990, SATcontrol.ino:4009, SATcontrol.ino:4032).
6. A new or changed zone room temperature affects the zone's error only at the next PID step, up to 60 s later (SATcontrol.ino:4079, SATpid.ino:482-504). A new zone, or one that was excluded, has a held error of 0 until that step, so its output is its curve value (plus the integral) (SATcontrol.ino:4018-4024, SATcontrol.ino:4105).
7. When every area is stale or has weight 0, the next room source is used (SATcontrol.ino:3921, SATcontrol.ino:2949).
8. With the default values eco and home are both 18 °C, so setting 18 °C selects `eco` (SATtypes.h:580, SATtypes.h:584, SATcontrol.ino:2372-2382).
9. A manual target that matches no preset and really changes clears the preset, so a later `none` restores nothing (SATcontrol.ino:2297-2306, SATcontrol.ino:2425-2441).
10. A target change or a preset other than `activity` during a window switch stays when the window closes, except a target equal to the activity preset temperature when that is the first matching preset: it selects `activity` (SATcontrol.ino:2300-2304, SATcontrol.ino:2404-2409). Choosing `activity` during the switch does not end it, so the close restores the target and preset from before the switch and that choice is undone (follows from the code, not run) (SATcontrol.ino:4229-4233, SATcontrol.ino:2404, SATcontrol.ino:2705-2715).
11. Window open while the preset is already `activity`: the switch still happens and saves `activity` as the preset to restore (SATcontrol.ino:2724-2740).
12. Detection switched off while the window is open: the timer still switches (it does not check the setting), but a close is ignored. SAT stays on the activity temperature until detection is on again and a close arrives, or the preset or target is changed (follows from the code, not run) (SATcontrol.ino:2689, SATcontrol.ino:2724-2730).
13. After a restart during a window switch the activity target is held. A close restores the saved target; without a close it stays (follows from the code, not run) (SATcontrol.ino:2283-2290, SATcontrol.ino:2698-2719).
14. Any payload other than `open`, `1` or `ON` closes the window, for example `true` or `opened` (MQTTstuff.ino:730-734).
15. The switch to activity happens only on a control tick that reaches the check. During a long hot-water draw it waits (SATcontrol.ino:9238-9270, SATcontrol.ino:9370).
16. There is one window state. If several senders push to it, the last message wins (SATtypes.h:296, SATcontrol.ino:2687-2721).
17. The simulation event `window_open` changes a simulated heat loss factor; it does not set the window flag (SATcontrol.ino:8386-8394).
18. Follow thermostat with push-setpoint on: a later dial change is adopted only once a `TC=` reference exists (SATcontrol.ino:2518-2520).
19. Preset sync goes to a topic under the gateway's own publish namespace, not to an arbitrary absolute topic (MQTTstuff.ino:2264-2266).
20. `valves_open` false holds the boiler off until a `true` arrives; no timeout on this flag was found (SATcontrol.ino:9399-9412, MQTTstuff.ino:737-742).
21. Changing the temperature of the preset that is active does not change the target. The new value applies when that preset is selected again, or at the next window switch for `activity` (settingStuff.ino:1461-1466, SATcontrol.ino:2391-2418, SATcontrol.ino:2739-2740).

<a id="s6-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. The zone OFF flag `bOff` is read, but no line that sets it to true was found (SATtypes.h:144, SATcontrol.ino:4030, SATcontrol.ino:4201). The MQTT zone parser accepts only `room_temp` and `setpoint` (MQTTstuff.ino:1043-1049). An OFF zone is therefore not reachable from outside.
2. `fValveOffset` has no effect on control (see behaviour step 4).
3. There is no per-room "home" temperature table, no pushing of targets or HVAC modes to other climates and no per-room preset sync. The only outward pushes found are `TC=` and the preset sync topic (SATcontrol.ino:940-955, SATcontrol.ino:2223-2232).
4. What a PIC does with `TC=` and `TT=` is outside this firmware. A `TT=` sent through the gateway reaches SAT's target only if the thermostat's own MsgID 16 value changes (OTGW-Core.ino:6428-6431).
5. Units of `fValveOffset` are not stated beyond the range -1 to 1 (SATtypes.h:656).
6. The room temperature estimate branch tests `Tr < -10 or Tr > 50`, which is false for NaN. A missing or stale `Tr` therefore returns no value, not the estimate (follows from the code, not run) (SATcontrol.ino:2998-3013).
7. At boot, loading a stored target that differs from the default raises the control state reset. It is applied on the first loop pass, after `initSAT()` may already have loaded the PID state. The retry that reads the file again once NTP is synced brings the stored integral back, both when the first load was deferred and when it had succeeded. If the clock was valid at `initSAT()` but NTP is never reported synced, the loaded integral stays cleared (follows from the code, not run) (settingStuff.ino:1442-1446, SATcontrol.ino:7107, SATcontrol.ino:4379-4384, SATcontrol.ino:9059-9072).
8. Simulation mode writes synthetic values into these records: zone rooms when the zone count is above 1 (with a synthetic setpoint where none was pushed, and a fresh timestamp), and area temperatures when multi-area is on (SATcontrol.ino:7360-7397, SATcontrol.ino:7399-7430). The rest of the simulation model was not analysed for this section.
9. PID internals, PWM and continuous control, solar gain, PV boost, summer mode, the frost guard, the cold cutoff and the hand-back gates belong to other sections and are not specified here.

---

<a id="s7"></a>

## Solar gain, summer simmer, temperature history and health sensors (OTGW firmware)

Source: OTGW-firmware at commit 3e6b7e4b6 (2.0.0-beta.895, version.h:10). Every statement cites the firmware lines it was read from. Bare file names are relative to `src/OTGW-firmware/`. "(derived)" marks a statement that follows from the cited code by reading; it was not run on a device or in a test.

This document describes what the firmware does, not what it should do.

Naming note. The setting `bSummerSimmer` is an outdoor-temperature summer mode that switches heating off (SATtypes.h:642-644, SATcontrol.ino:9380-9396). It is not a comfort index.

This section covers:

1. Solar gain compensation (changes boiler control).
2. Summer mode, `bSummerSimmer` (changes boiler control).
3. Temperature error history: two recommendation mechanisms (advice only).
4. The error value and gas consumption outputs (display only).
5. Health, synchronisation and diagnostic outputs (display only), plus the window and valve inputs.

<a id="s7-purpose"></a>

### Purpose

**Solar gain compensation.** Detects that the room keeps warming while the boiler does little, and then lowers the requested setpoint by a fixed offset (SATcontrol.ino:8670-8696, SATcontrol.ino:9489-9491). With `bSolarFreezeIntegral` on it also holds the integral of the main PID (SATpid.ino:289). It is off by default (SATtypes.h:637).

**Summer mode.** When the outside temperature has stayed at or above a threshold for a number of hours, SAT stops heating: CS=10, CH=0, and the rest of the control tick is skipped (SATcontrol.ino:9380-9396). Off by default (SATtypes.h:642).

**Temperature history.** Two mechanisms produce advice about the heating curve:

- an hourly ring of the room error with mean and standard deviation (SATcontrol.ino:6868-6926);
- a daily-median recommendation over several days (SATcycles.ino:1656-1699, SATcycles.ino:1704-1745).

A search of the `.ino` files for readers of their results found publish, REST and persistence code only, no control code (SATcontrol.ino:5639-5644, SATcontrol.ino:6192-6252, restAPI.ino:1235-1240). The heating curve self-tune is a separate mechanism with its own data (SATcontrol.ino:9722-9739).

**Health sensors.** Problem flags published over MQTT for setpoint, modulation and CH synchronisation, pressure, device, cycle, flame, ignition and heating (SATcontrol.ino:6135, SATcontrol.ino:6179, SATcontrol.ino:6327-6336, SATcontrol.ino:6427-6451, SATcontrol.ino:5799-5800). No line was found where one of these flags directly changes a command to the boiler (search of the `.ino` and `.cpp` files for the flag variables). Two indirect uses exist: the modulation reliability flag, an input of the health JSON, also shapes the boiler status label (SATcontrol.ino:1175); and the no-ignition and heating-failure flags mark the hour for the curve self-tune (SATcontrol.ino:9728), which writes the heating curve coefficient (SATcontrol.ino:8183-8188).

<a id="s7-inputs"></a>

### Inputs

**Solar gain** (`satUpdateSolarGain`, SATcontrol.ino:8622-8711):

| Signal | Source | Citation |
|---|---|---|
| Room temperature | `satGetRoomTemp()`, unfiltered. Used only when it is a number from -10 to 50 °C and fireplace mode is off | SATcontrol.ino:8632, SATcontrol.ino:8637-8640, SATcontrol.ino:2872-2883 |
| Time | `millis()` | SATcontrol.ino:8633 |
| Flame | `satIsFlameOn()`: OpenTherm status bit 3, or the simulated flame | SATcontrol.ino:8681, SATcontrol.ino:3475-3479 |
| Relative modulation | the boiler's MsgID 17 value, known only when it was ever reported; in simulation the simulated modulation | SATcontrol.ino:8678-8681 |
| Valves open | `state.sat.bValvesOpen`, default true, set by the MQTT command `valves_open` ("true", "1" or "open" mean open, anything else closed) | SATtypes.h:294, MQTTstuff.ino:737-742, MQTTstuff.ino:776 |
| Sun elevation | an external MQTT value `sun_elevation` (-90 to 90) that is younger than 1 h; otherwise computed from the configured latitude and longitude and the NTP time (NOAA algorithm) | SATcontrol.ino:3771-3791, MQTTstuff.ino:774, SATcontrol.ino:3839-3866 |

The room temperature comes from one source. The auto order is pinned BLE sensor, weighted area temperature, external MQTT or REST value, then the thermostat (MsgID 24); the setting `SATroomsource` can put one of these first (ADR-293). In simulation the simulated room temperature is used instead. With no other source and no thermostat value the result is "no temperature". In SAT fallback mode, with a thermostat value outside -10 to 50 °C and an earlier reading known, the value is an estimate from the outside temperature (SATcontrol.ino:2968-3016). An external value older than `SATsensormaxage` (default 300 s) is not used (SATcontrol.ino:2920-2927, SATtypes.h:651; ADR-396).

**Summer mode** reads `satGetOutsideTemp()` (SATcontrol.ino:8738). The resolver takes, in order: the simulated value; an external value younger than 1 h; a fresh non-zero OpenTherm value; fresh weather data; a fresh OpenTherm value of exactly 0.0; a restored value younger than 1 h (SATcontrol.ino:3283-3305, SATcontrol.ino:3256). With none of these it returns the raw OpenTherm value (SATcontrol.ino:3302-3304, SATcontrol.ino:3326-3330). In normal flow the control tick does not run without a valid outside temperature, because the restart step hands the boiler back first (SATcontrol.ino:9140, SATcontrol.ino:4907-4923). Settings: `fSummerThreshold`, `iSummerMinHours` (SATtypes.h:643-644).

**Temperature history** reads `state.sat.fError`, target minus room rounded to 3 decimals (SATpid.ino:76-79, SATpid.ino:428). The PID state moves every 60 s (SATpid.ino:22, SATpid.ino:482-500), so the history functions sample the error held from the last PID step. After a restart the value is restored with the PID state (SATcontrol.ino:4398-4402).

**Pressure** reads `OTcurrentSystemState.CHPressure` in bar, default 0.0 (SATcontrol.ino:6722, OTGW-Core.h:73), the boiler's CH-mode bit `Statusflags & 0x0002` (SATcontrol.ino:6729), and the settings `fMinPressure`, `fMaxPressure`, `fMaxPressureDrop` (SATtypes.h:608-610).

<a id="s7-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

`satControlLoop()` is called from the main loop (OTGW-firmware.ino:1450). The features here run in the timed part of `satControlLoopRun()`, gated by `timerSATControl` (SATcontrol.ino:9206-9207). Its interval is `iControlInterval`, default 30 s, range 10 to 300 s (SATtypes.h:577, settingStuff.ino:1456-1459).

#### Start-up

Timeline from boot.

1. `setup()` calls `initSAT()` (OTGW-firmware.ino:777). It resets and reloads the PID state, the energy totals, the preset state and the daily-median ring (SATcontrol.ino:7105-7112). `satCycleInit()` then empties the intra-day sample buffer, keeps the daily ring and sets the recommendation text to "insufficient" (SATcontrol.ino:7113, SATcycles.ino:382-385).
2. Solar gain, the hourly error ring and the pressure window live in static variables that start empty (SATcontrol.ino:8616-8620, SATcontrol.ino:6869-6873, SATcontrol.ino:6705-6718). Summer mode starts inactive with 0 hours (SATtypes.h:434-435). Sun elevation starts invalid (SATtypes.h:428-429). No save or load code was found for these; `satPersistAllToFs()` writes PID, energy, estimated energy, preset and daily-median data (SATcontrol.ino:4570-4579).
3. Before any tick can run, the loop passes its gates: SAT enabled and not flashing, safety not tripped, 60 s of boot silence, the OpenTherm link step, then the restart step (boiler reply, outside temperature, flow temperature) (SATcontrol.ino:9094-9110, SATcontrol.ino:9123, SATcontrol.ino:9135-9140, SATcontrol.ino:4846-4854).
4. The window timer, pressure, sun elevation, solar gain, summer mode, history and most health evaluations first run on the first control tick that gets that far (SATcontrol.ino:9369-9434).
5. Earliest moments after that first tick (all derived from the timers below):

| Output | Earliest change | Citation |
|---|---|---|
| `sat/device_health` OFF | the first tick that reaches the boiler status update | SATcontrol.ino:9434, SATcontrol.ino:1203 |
| Sync sensors ON | 60 s after the first mismatching publish | SATcontrol.ino:6426, SATcontrol.ino:6438, SATcontrol.ino:6450 |
| Pressure alarm | 120 s after the first tick with an alarm condition | SATcontrol.ino:6843-6848 |
| Pressure drop rate | when at least 3 samples span 300 s | SATcontrol.ino:6781-6794 |
| Flame health evaluated | the seventh tick that calls it (six warm-up samples) | SATcontrol.ino:7040-7044 |
| Solar gain active | more than 10 min of qualifying conditions | SATcontrol.ino:8686-8692 |
| Summer mode active | after `iSummerMinHours` (default 6 h) above the threshold | SATcontrol.ino:8729-8749 |
| Hourly recommendation | on the sixth hourly sample, about 5 h later | SATcontrol.ino:6881-6899 |
| Daily recommendation | at a UTC day change, with 3 or more stored days | SATcycles.ino:1681-1698, SATcycles.ino:1711 |

#### Per control tick (default every 30 s, `satControlLoopRun`)

1. Returns that happen before everything in this section: hot water active (SATcontrol.ino:9238-9269) and boiler fault (SATcontrol.ino:9327-9339).
2. **Window timer** (SATcontrol.ino:9370). See "Window" below.
3. **Pressure** update, then the pressure status text (SATcontrol.ino:9373-9374).
4. **Sun elevation** step, then **solar gain** (SATcontrol.ino:9377-9378):
   1. Feature disabled: active flag false, published rise rate 0, condition timer and "was active" cleared, return. The stored sample and the rise-rate average are kept (SATcontrol.ino:8624-8630).
   2. Room temperature not usable: publish the previous rise rate and return. The active flag is left as it was (SATcontrol.ino:8637-8640).
   3. Rise rate: the first sample only stores temperature and time. Later, when more than 30 s have passed, the raw rate in °C per hour is blended into an average (SATcontrol.ino:8643-8652).
   4. Sun gate: a sun elevation older than 1 h is marked invalid. Without a valid value, or below `fSolarMinElevation`, solar gain is set inactive and its timers cleared (SATcontrol.ino:8657-8669).
   5. Detection terms: rising fast (average above `fSolarMinRiseRate`); low boiler output (flame off, or flame on with a known modulation of 20 % or less); valves open (SATcontrol.ino:8674-8682).
   6. Not active: all three must hold for more than 600 s. A tick where one fails restarts the timer (SATcontrol.ino:8684-8696).
   7. Active: it stays active while rising fast, and clears after more than 600 s of not rising fast. Modulation, flame and valves are not checked while active. The sun gate can clear it at once (SATcontrol.ino:8697-8710, SATcontrol.ino:8663-8669). Switching the feature off also clears it (SATcontrol.ino:8624-8629).
5. **Summer mode** (SATcontrol.ino:9381):
   1. Setting off: inactive, hours 0, check time cleared (SATcontrol.ino:8721-8726).
   2. The first call only stores the time. After that the logic runs when at least 300 s have passed (SATcontrol.ino:8728-8736).
   3. Not active: outside at or above the threshold adds the elapsed hours; reaching `iSummerMinHours` activates. Below the threshold resets the count to 0 (SATcontrol.ino:8741-8753).
   4. Active: outside below threshold minus 2 °C subtracts the elapsed hours; reaching 0 deactivates. Otherwise the count is raised back to at least `iSummerMinHours` (SATcontrol.ino:8739, SATcontrol.ino:8754-8769).
   5. While active and enabled, the tick sets the final setpoint to 10 °C, pauses PWM (in continuous mode the PWM state is reset), sends CS=10, MM=`iMaxRelModulation` and CH=0, publishes and returns (ADR-323; SATcontrol.ino:9382-9395, SATcontrol.ino:1954-1985).
6. **Valves closed:** the same three commands and return (SATcontrol.ino:9398-9412). The PID service also keeps stepping during summer mode and closed valves, because it runs before the tick (SATcontrol.ino:9195-9202, SATcontrol.ino:9409).
7. **History samples**, only with a usable room temperature: the hourly ring, then the daily-median sample (SATcontrol.ino:9414-9419).
8. **Health inputs:** modulation reliability, the second setpoint check, flame status, boiler status (SATcontrol.ino:9421-9434).
9. **Solar offset:** when solar gain is active and enabled and the heating mode is not ECO, `fSolarSetpointOffset` is subtracted from the requested setpoint (SATcontrol.ino:9489-9491). This comes after zone aggregation and before the clamp to 10 °C and the effective maximum, the cold cutoff and the PWM or continuous step (SATcontrol.ino:9460-9474, SATcontrol.ino:9505-9510).
10. **Diagnostic events** are evaluated, commands are sent, and `satPublishMQTT()` publishes (SATcontrol.ino:9671-9686, SATcontrol.ino:9759).

The integral freeze sits in the PID, not in the tick. With solar gain active and `bSolarFreezeIntegral` on, the whole integral update is skipped (SATpid.ino:289). Otherwise: outside the deadband the integral is halved once when the error leaves the band and then held (ADR-259); inside the band it accumulates (SATpid.ino:291-304). The zone PID integral has no solar condition (SATcontrol.ino:4072). The PID service runs before the tick that updates the solar flag, so a step uses the flag of the last tick that evaluated solar gain (SATcontrol.ino:9202, SATcontrol.ino:9378). Hot-water and fault ticks return before that evaluation, so the flag and the freeze stay as they were during them (SATcontrol.ino:9238-9269, SATcontrol.ino:9327-9340).

#### Per heating control loop (the 3 s suppression refresh)

- The PWM suppression refresh runs every 3 s (SATcontrol.ino:1003). It acts only in PWM mode in a flame-on phase after its hold, with overshoot protection on, and it stays out on fault, hot water, closed valves or summer mode (SATcontrol.ino:1863-1878). It has no solar term; it reads the requested setpoint only to compare it with the cold setpoint (SATcontrol.ino:1878-1887).
- The continuous-mode recompute also stays out with closed valves or summer mode (SATcontrol.ino:2848-2855). It works from the requested setpoint stored by the last tick, so the solar offset of that tick is included (SATcontrol.ino:9489-9506, SATcontrol.ino:2857).
- The start-up flood for a boiler without a return temperature has the same closed-valve and summer conditions (SATcontrol.ino:2023-2032).
- So a `valves_open` change that closes the valves stops both refreshes at once, while CS=10 and CH=0 follow at the next tick (derived from SATcontrol.ino:1873, SATcontrol.ino:2852, SATcontrol.ino:9399-9407).

#### Frost guard during summer mode and closed valves

In summer mode and with all valves closed the frost guard also acts: when the room is at or below 6 C, SAT sends `CS=30.0` with `CH=1` instead of `CS=10` with `CH=0`, until the room is 7 C (ADR-381, TASK-3780; `satFrostLifts()`, see [the frost guard](#s8-frost-guard)).

#### Window

Window detection is off by default (SATtypes.h:603). Its input is one flag, set by the MQTT command `window` or by POST or PUT on the REST SAT route `window`; "open", "1" or "ON" mean open, anything else closed (MQTTstuff.ino:730-735, restAPI.ino:1542-1556). With detection off, both are ignored (SATcontrol.ino:2689).

1. Open: the flag is set and a timer starts (SATcontrol.ino:2691-2697).
2. On a tick where the window has been open for at least `iWindowMinOpenSec`, the target and preset are saved, SAT switches to the Activity preset with target `fPresetActivity`, and the control state is reset if the target changed (SATcontrol.ino:2724-2744).
3. Close: the flag is cleared and, if the switch happened, the saved target and preset are restored (SATcontrol.ino:2698-2721).

The window switch also ends without a restore when the user picks a preset other than Activity or really changes the target; the same open window then does not switch again (SATcontrol.ino:2404-2410, SATcontrol.ino:2297-2307, settingStuff.ino:1444-1445, SATcontrol.ino:2727).

After a restart the switched preset and the saved target are restored, but the open flag is not (SATcontrol.ino:2285-2291, SATcontrol.ino:7110). SAT then stays on the Activity preset until a "closed" message restores the saved target, or the user changes preset or target (SATcontrol.ino:2698-2715).

The open flag has a second effect that does not wait for the minimum time: it stops the PV-surplus boost on the next control tick that gets past the early returns (SATcontrol.ino:9440, SATcontrol.ino:3704-3710).

#### Health sensor evaluation

The sync debouncers and most health topics are evaluated inside `satPublishMQTT()` (SATcontrol.ino:5909, SATcontrol.ino:6323-6337, SATcontrol.ino:6412-6453). It returns at once without MQTT or with SAT disabled (SATcontrol.ino:5917-5918). It is called from the control tick (SATcontrol.ino:9759), from the hot-water, summer and valves-closed paths (SATcontrol.ino:9268, SATcontrol.ino:9394, SATcontrol.ino:9410), from a 500 ms retry after a full outbox (SATcontrol.ino:9114) and from a settings-only pass that skips the health block (SATcontrol.ino:6598-6600, SATcontrol.ino:6307). With a normal 30 s tick the debouncers therefore advance about once per tick (derived).

**Sync sensors.** Each keeps a "mismatch since" time. An evaluation without mismatch clears it; the problem is reported once the mismatch has lasted 60 s (SATcontrol.ino:6418-6453).

- `sat/setpoint_sync`: the setpoint that SAT sends and boiler `TSet` differ by more than 0.5 °C while SAT is active (`satPublishMQTT()`). From beta.1032 the setpoint is the lifted one while the frost guard acts (`satFrostLiftCS()`).
- `sat/modulation_sync`: the integer of `iMaxRelModulation` differs from the integer of the boiler's `MaxRelModLevelSetting` while SAT is active (SATcontrol.ino:6430-6440). This compares the configured maximum, not the MM value of the tick.
- `sat/ch_sync`: "SAT active" differs from the boiler's CH-mode bit (slave status mask 0x02) (SATcontrol.ino:6442-6452). SAT stays active in states where it commands CH=0 (summer mode, valves closed, cold cutoff, PWM OFF phase, tolerance band pause), and also during hot water, so these states can report a problem after 60 s if the CH-mode bit is off (derived from SATcontrol.ino:9215, SATcontrol.ino:9238-9269, SATcontrol.ino:9382-9412, SATcontrol.ino:9692-9694).
- `sat/setpoint_mismatch` is a second, separate check: final setpoint and `TSet` differ by more than 1.0 °C for 60 s. While the final setpoint is below 1.0 it does not compare; from beta.1032 it then also clears both periods (`satCheckSetpointSync()`). It runs before the tick computes its new setpoint, so it compares the previous value (SATcontrol.ino:9428, SATcontrol.ino:9623).
- **A confirmed setpoint starts both setpoint periods again** (from beta.1032, TASK-3911, GitHub #751). For each MsgID 1 write to the boiler (R frame) that the boiler itself acknowledges (B frame, Write-Ack), `satOnBoilerCsWrite()` compares the written value with the present setpoint. Within 0.5 °C it clears `sat/setpoint_sync` and `sat/setpoint_mismatch` and their periods. A refusal, invalid data, an answer of the gateway itself and an answer without a write do not count. So the two statuses mean: for 60 s the values differed and the boiler confirmed no present setpoint. Status only.

**Pressure** (`satUpdatePressure`, SATcontrol.ino:6720-6866), once per tick that reaches it:

1. The first call stores the CH-mode bit. A later change of the bit suspends the drop rate for 600 s and clears the samples (SATcontrol.ino:6729-6741).
2. A raw pressure below 0.01 bar ends the update here; alarm, smoothed value and drop rate stay as they were (SATcontrol.ino:6743-6744). Step 9 still copies the raw reading (SATpressure.ino:35-36).
3. Smoothed pressure: initialised to the raw value, then an average with weight 0.05 (SATcontrol.ino:6748-6753).
4. Outside the suspension, a raw sample is stored at most every 30 s in a 121-slot buffer; samples older than 3600 s are evicted (SATcontrol.ino:6696-6706, SATcontrol.ino:6760-6779).
5. Drop rate by least squares with at least 3 samples spanning 300 s. After a CH-mode change the span must be 600 s (SATcontrol.ino:6781-6818). With the suspension this means no new rate for at least about 20 min after a change (derived).
6. Published drop rate: 0 while suspended; a newly computed value of 0 or more; otherwise the previous value is kept (SATcontrol.ino:6820-6825).
7. Alarm condition: smoothed below `fMinPressure`, or above `fMaxPressure`, or a drop rate computed on this tick above `fMaxPressureDrop` (SATcontrol.ino:6836-6841).
8. The condition must hold for 120 s; then `bPressureAlarm` is true and `bPressureHealthy` false. A tick without the condition clears both (SATcontrol.ino:6843-6863).
9. `satPressureHealthUpdate()` copies the raw pressure and sets "ok", "low" or "high". An alarm caused only by the drop rate reads "ok" (SATpressure.ino:33-54).

**Device health:** `sat/device_health` is ON while `bBoilerStatusKnown` is false (SATcontrol.ino:6327-6329). The first boiler status update sets it, and no line that clears it was found (SATcontrol.ino:1203, SATtypes.h:194). Ticks that return early (step 1, summer mode, valves closed) do not reach that update, so the flag stays ON while every tick since boot took such a path (derived from SATcontrol.ino:9395, SATcontrol.ino:9411, SATcontrol.ino:9434).

**Cycle health:** ON when the last cycle class is OVERSHOOT, UNDERHEAT, UNDERHEAT_PWM or SHORT (SATcontrol.ino:6330-6336). The class reads as NONE before any cycle and more than 6 h after the last one ended (SATtypes.h:521-533).

**Flame status and flame health:** evaluated at most every 10 s from the control tick. The first six evaluations only warm up (SATcontrol.ino:7040-7044). After that, in this order: SHORT_CYCLING when the last cycle class is SHORT; STUCK_ON with a flame and a final setpoint below 5 °C; STUCK_OFF after 5 min of a heat request without a flame; PWM_SHORT in PWM with a duty below 0.05 and a flame; else healthy (SATcontrol.ino:7059-7092). The code also has an idle result for SAT not active and a STUCK_OFF result after a safety trip (SATcontrol.ino:7048-7058), but the only caller is the control tick, which sets SAT active first and does not run while tripped (SATcontrol.ino:9123, SATcontrol.ino:9215, SATcontrol.ino:9431). `sat/flame_health` is ON for STUCK_ON, STUCK_OFF, PWM_SHORT and SHORT_CYCLING, and is not published while the status is INSUFFICIENT_DATA (SATcontrol.ino:6128-6137).

**Diagnostic events** (`satDiagEventsStep`, once per tick that reaches the send step; no control action):

- `no_ignition`: CH asked for 180 s in total without a flame and with the flow below CS. A PWM OFF phase pauses the count; a flame or a flow at or above CS resets it (SATcontrol.ino:8966, SATcontrol.ino:8999-9020).
- `heating_failure`: SAT at the maximum for a 15 min window with a valid room temperature and a room rise below 0.5 °C. A tolerance-band pause restarts the window; a raised flag is not cleared during such a pause (SATcontrol.ino:9022-9053). A gap of more than 1.5 tick intervals also restarts the window (SATcontrol.ino:8995-8997).
- A tick that returns early does not evaluate the events, so both flags keep their value through hot water, fault, summer mode and closed valves (SATcontrol.ino:9238-9412, SATcontrol.ino:9665-9678).
- A SAT switch-off or hand-back clears both flags (SATcontrol.ino:8979-8990, SATcontrol.ino:4661). While either flag is set the self-tune tick is marked with a diagnostic event (SATcontrol.ino:9728).

<a id="s7-formulas"></a>

### Formulas

**Indoor rise rate**, °C per hour (SATcontrol.ino:8643-8652):

```
if prevMs > 0 and (now - prevMs) > 30000 ms:
    dtHours     = (now - prevMs) / 3600000
    rawRate     = (roomTemp - prevRoomTemp) / dtHours
    riseRateEma = 0.3 * rawRate + 0.7 * riseRateEma
    prevRoomTemp = roomTemp; prevMs = now
```

The average starts at 0.0 (SATcontrol.ino:8618). Computed example: a constant raw rate of 1.0 °C/h gives 0.3, 0.51, 0.657 after three samples.

**Solar gain detection** (SATcontrol.ino:8657-8710):

```
if no valid sun elevation or elevation < fSolarMinElevation:  inactive, timers cleared
risingFast = riseRateEma > fSolarMinRiseRate
lowOutput  = flame off or (modulation known and modulation <= 20)
if not active:  active after risingFast and lowOutput and valvesOpen for > 600 s
else:           inactive after not risingFast for > 600 s
```

**Requested setpoint with solar gain** (SATcontrol.ino:9489-9506):

```
if bSolarGainActive and bSolarGainEnable and iHeatingMode != ECO:
    pidOutput = pidOutput - fSolarSetpointOffset
pidOutput = clamp(pidOutput, 10, effectiveMax)
```

**Summer mode counter**, per check at least 300 s apart (SATcontrol.ino:8734-8769):

```
dtHours = time since the previous check
not active: outside >= threshold -> hours += dtHours; active when hours >= iSummerMinHours
            outside <  threshold -> hours = 0
active:     outside <  threshold - 2 -> hours -= dtHours; inactive when hours <= 0
            otherwise               -> hours = max(hours, iSummerMinHours)
```

**Room error** (SATpid.ino:76-79):

```
error = round((target - room) * 1000) / 1000      (positive = room too cold)
```

**Hourly error ring** (SATcontrol.ino:6876-6925):

```
once per 3600 s (first call samples at once): append fError to a 24 slot ring
if count < 6: recommendation = insufficient, mean = 0
mean   = sum / count
stddev = sqrt(sum((s - mean)^2) / count)
mean >  0.2 -> increase        (0.2 = 2 * deadband 0.1)
mean < -0.2 -> decrease
else        -> hold
```

The hour timer restarts before the active check (SATcontrol.ino:6881-6885). The function is reached only on ticks that get past the early returns with a usable room temperature, so a due sample is delayed, not replaced (derived from SATcontrol.ino:9382-9418).

**Daily-median recommendation** (SATcycles.ino:1656-1745):

```
every such tick (SAT active): append roomError = -fError to the intra-day ring (1440 slots)
first call with a set clock: remember dayNum = unixTime / 86400, no commit
when dayNum increases:
    if intra-day count >= 2: store median(intra-day) in a 30 day ring
    clear the intra-day ring; recompute the text; save
text (needs >= 3 stored days):
    last 3 medians all < -0.5 -> increase
    last 3 medians all >  0.5 -> decrease
    else                      -> hold
median = sorted[n / 2]        (upper middle element for even n)
```

The sign is opposite to the hourly ring: positive means the room is warmer than the target (SATcycles.ino:1660). The day boundary is a UTC day (SATcycles.ino:1673). With a 30 s tick, 1440 slots hold about 12 h, so the median covers roughly the last 12 h before the day change (derived from SATcycles.ino:1663-1666, src/libraries/Platform/src/boards.h:135-136).

**Pressure** (SATcontrol.ino:6748-6815):

```
smoothed = raw                               (when smoothed < 0.01)
smoothed = 0.05 * raw + 0.95 * smoothed      (afterwards)
slope    = (n*sum(t*p) - sum(t)*sum(p)) / (n*sum(t^2) - sum(t)^2)   (skipped when |denominator| <= 0.001)
dropRate = -slope * 3600                     (bar/h, positive = falling)
```

`t` is in seconds and `p` in bar, both measured from the oldest sample (SATcontrol.ino:6799-6805). With a 30 s tick the smoothing weight corresponds to about 20 ticks, or 10 min (computed).

**Gas consumption**, m³/h (SATcontrol.ino:6393-6410). Published only when `fMinConsumption` and `fMaxConsumption` are both above 0:

```
value = min + RelModLevel / 100 * (max - min)     while the flame is on, else 0
sat/consumption_dhw = value when DHW is active
sat/consumption     = value when CH mode is active and DHW is not
```

In simulation the simulated flame counts as CH mode and there is no DHW (SATcontrol.ino:6400-6403).

<a id="s7-constants-and-defaults-table-name-value-unit-cit"></a>

### Constants and defaults (table: name | value | unit | citation)

| Name | Value | Unit | Citation |
|---|---|---|---|
| `iControlInterval` default / range | 30 / 10 to 300 | s | SATtypes.h:577, settingStuff.ino:1457 |
| PWM suppression refresh | 3 | s | SATcontrol.ino:1003 |
| `bSolarGainEnable` default | false | bool | SATtypes.h:637 |
| `fSolarMinRiseRate` default / range | 0.6 / 0.1 to 5.0 | °C/h | SATtypes.h:638, settingStuff.ino:1569 |
| `fSolarSetpointOffset` default / range | 2.0 / 0.5 to 10.0 | °C | SATtypes.h:639, settingStuff.ino:1570 |
| `fSolarMinElevation` default / range | 12.0 / -10 to 45 | degrees | SATtypes.h:640, settingStuff.ino:1571 |
| `bSolarFreezeIntegral` default | true | bool | SATtypes.h:657 |
| Rise-rate minimum sample gap | > 30 | s | SATcontrol.ino:8643 |
| Rise-rate weights | 0.3 new, 0.7 old | - | SATcontrol.ino:8646 |
| Low modulation limit | <= 20 | % | SATcontrol.ino:8681 |
| Solar activate / clear time | > 600 | s | SATcontrol.ino:8688, SATcontrol.ino:8701 |
| Sun elevation maximum age | 3600 | s | SATcontrol.ino:3841, SATcontrol.ino:8659 |
| `bSummerSimmer` default | false | bool | SATtypes.h:642 |
| `fSummerThreshold` default / range | 18.0 / 5 to 35 | °C | SATtypes.h:643, settingStuff.ino:1573 |
| `iSummerMinHours` default / range | 6 / 1 to 48 | h | SATtypes.h:644, settingStuff.ino:1574 |
| Summer check interval | 300 | s | SATcontrol.ino:8717 |
| Summer deactivation hysteresis | 2.0 | °C | SATcontrol.ino:8739 |
| `SAT_MIN_SETPOINT` | 10.0 | °C | SATcontrol.ino:140 |
| PID deadband | 0.1 | °C | SATtypes.h:508 |
| Hourly ring size / interval / minimum | 24 / 3600 / 6 | samples, s, samples | SATcontrol.ino:6870, SATcontrol.ino:6874, SATcontrol.ino:6895 |
| `HCR_DAYS` / `HCR_INTRADAY_SIZE` | 30 / 1440 | days, samples | src/libraries/Platform/src/boards.h:135-136 |
| Daily threshold / sustain | 0.5 / 3 | °C, days | SATcycles.ino:297-298 |
| Intra-day samples saved | at most 96 | samples | SATcycles.ino:1567-1568 |
| Sync delay | 60 | s | SATcontrol.ino:6426 |
| `sat/setpoint_sync` tolerance | 0.5 | °C | SATcontrol.ino:6422 |
| `sat/setpoint_mismatch` tolerance | 1.0 | °C | SATcontrol.ino:6981 |
| Pressure suspension / minimum span / span after CH change | 600 / 300 / 600 | s | SATcontrol.ino:6702-6703, SATcontrol.ino:6793-6794 |
| Pressure sample interval / window / slots | 30 / 3600 / 121 | s, s, samples | SATcontrol.ino:6696-6704 |
| Pressure alarm confirmation | 120 | s | SATcontrol.ino:6848 |
| `fMinPressure` default / range | 0.8 / 0 to 3 | bar | SATtypes.h:608, settingStuff.ino:1510 |
| `fMaxPressure` default / range | 2.5 / 1 to 4 | bar | SATtypes.h:609, settingStuff.ino:1511 |
| `fMaxPressureDrop` default / range | 0.3 / 0.05 to 2 | bar/h | SATtypes.h:610, settingStuff.ino:1512 |
| `bWindowDetection` default | false | bool | SATtypes.h:603 |
| `iWindowMinOpenSec` default / range | 60 / 10 to 600 | s | SATtypes.h:604, settingStuff.ino:1506 |
| `fPresetActivity` default / range | 10 / 5 to 20 | °C | SATtypes.h:583, settingStuff.ino:1465 |
| `fMinConsumption`, `fMaxConsumption` default / range | 0 / 0 to 8 | m³/h | SATtypes.h:625-626, settingStuff.ino:1542-1543 |
| Last cycle class maximum age | 6 | h | SATtypes.h:521 |
| No-ignition time / heating-failure window / minimum rise | 180 / 900 / 0.5 | s, s, °C | SATcontrol.ino:8966-8968 |

<a id="s7-state-kept-between-passes"></a>

### State kept between passes

| Owner | State | Kept across restart | Citation |
|---|---|---|---|
| Solar gain | previous sample, rise-rate average, condition timer, active flag | No | SATcontrol.ino:8616-8620 |
| Sun input | elevation, validity, time stamps, local or external | No | SATtypes.h:428-432 |
| Summer mode | active flag, hour count, last check time | No | SATtypes.h:434-435, SATcontrol.ino:8716 |
| Hourly ring | 24 errors, count, index, last sample time; results | No. No line outside the sampler clears it | SATcontrol.ino:6869-6890 |
| Daily median | up to 30 daily medians | Yes, `/sat/sat_hcr.json`, at each day change and in `satPersistAllToFs()`. Not written in simulation | SATcycles.ino:1546-1553, SATcycles.ino:1697-1698, SATcontrol.ino:4577 |
| Daily median | intra-day ring | Up to 96 saved and loaded, then emptied at start-up | SATcycles.ino:1567-1578, SATcycles.ino:382-384 |
| Daily median | last committed day | No | SATcycles.ino:312 |
| Pressure | sample buffer, CH-mode tracking, suspension | No | SATcontrol.ino:6705-6718 |
| Pressure | smoothed value, drop rate, alarm | No | SATtypes.h:304-308 |
| Sync | three "mismatch since" times; the second check's time and flag | No | SATcontrol.ino:6418, SATcontrol.ino:6430, SATcontrol.ino:6442, SATcontrol.ino:6983-6993 |
| Window | open flag, open time | No | SATcontrol.ino:2693-2695 |
| Window | pre-window target and preset | Yes, with the preset state | SATcontrol.ino:2286-2288 |

<a id="s7-outputs-to-the-boiler-to-entities"></a>

### Outputs (to the boiler, to entities)

**To the boiler.**

- Solar gain lowers the requested setpoint by `fSolarSetpointOffset` (SATcontrol.ino:9489-9491). The cold cutoff and the mode switches work with the lowered value, so it can switch heating off (SATcontrol.ino:9508, SATcontrol.ino:9573, SATcontrol.ino:9593).
- With `bSolarFreezeIntegral` on, the main PID integral is held during solar gain (SATpid.ino:289).
- An open window stops the PV-surplus boost on the next tick that reaches the boost step, also before the preset switch (SATcontrol.ino:9440, SATcontrol.ino:3704-3710).

**To the heating curve self-tune.** Independent of the solar gain setting, the tuner counts an hour as clean only when a sun elevation is known and below 12 degrees (SATcontrol.ino:9725, SATcontrol.ino:7486-7487, SATcurveTune.h:25).
- Summer mode and closed valves send CS=10, MM=`iMaxRelModulation`, CH=0 (SATcontrol.ino:9387-9392, SATcontrol.ino:9403-9408). The senders transmit a changed value at once and repeat an unchanged CS after about 30 s, MM and CH after about 60 s (ADR-207, ADR-235; SATcontrol.ino:636, SATcontrol.ino:625, SATcontrol.ino:723-731).
- An open window changes the target to the Activity preset (SATcontrol.ino:2737-2741).

**To entities.** The MQTT topics below come from `satPublishMQTT()`, sent on change plus a 7 to 11 min heartbeat (ADR-111) (SATcontrol.ino:5931), unless another function is named.

| Topic or field | Content | Citation |
|---|---|---|
| `sat/solar_gain`, `sat/indoor_rise_rate` | active flag, averaged rise rate | SATcontrol.ino:6275-6276 |
| `sat/solar_gain_sun_elevation` | sun elevation, only while valid | SATcontrol.ino:6277-6279 |
| `sat/summer_active`, `sat/summer_hours_above` | summer mode and hour count | SATcontrol.ino:6281-6282 |
| `sat/valves_open`, `sat/window_open` | the two inputs | SATcontrol.ino:6139, SATcontrol.ino:6149 |
| `sat/error` | `fError` | SATcontrol.ino:6013 |
| `sat/curve_recommendation` | hourly ring: insufficient, increase, decrease, hold | SATcontrol.ino:6192-6198 |
| `sat/curve_recommendation_attributes` | JSON: `error_threshold`, `daily_mean_error` (hourly ring mean), `daily_sample_count` (hourly ring count), `recent_mean_error` (last `fError`) | SATcontrol.ino:6199-6208 |
| `sat/heating_curve_recommendation` | daily-median text, retained | SATcontrol.ino:6210 |
| `sat/error_mean`, `sat/error_stddev` | hourly ring mean and standard deviation | SATcontrol.ino:6251-6252 |
| `sat/pressure`, `sat/pressure_drop_rate`, `sat/pressure_alarm` | smoothed pressure, drop rate, confirmed alarm | SATcontrol.ino:6175-6177 |
| `sat/pressure_health` | "ON" = problem | SATcontrol.ino:6179 |
| `sat/ch_pressure`, `sat/ch_pressure_status` | raw pressure; "ok", "low", "high" | SATpressure.ino:61-70 |
| `sat/modulation_reliable`, `sat/setpoint_mismatch` | modulation reliability; second setpoint check | SATcontrol.ino:6186-6187 |
| `sat/setpoint_sync`, `sat/modulation_sync`, `sat/ch_sync` | "ON" = problem after 60 s | SATcontrol.ino:6427, SATcontrol.ino:6439, SATcontrol.ino:6451 |
| `sat/device_health`, `sat/cycle_health`, `sat/flame_health` | "ON" = problem | SATcontrol.ino:6327-6336, SATcontrol.ino:6135 |
| `sat/no_ignition`, `sat/heating_failure` | diagnostic flags; sent by the core state publisher on every loop pass with MQTT connected, also with SAT off | SATcontrol.ino:5787-5800, SATcontrol.ino:8913 |
| `sat/push_refused`, `sat/sh_rejected`, `sat/pm25_no_slot`, `sat/cs_not_delivered`, `sat/room_temp_lost`, `sat/ot_link_lost`, `sat/outside_temp_missing`, `sat/flow_temp_missing`, `sat/confirm_state`, `sat/stop_reason` | further problem flags of the core state publisher; their causes belong to other sections | SATcontrol.ino:5793-5802 |
| `sat/summer_threshold`, `sat/window_detection_enable` | setting echoes | SATcontrol.ino:6474, SATcontrol.ino:6495 |
| `sat/consumption`, `sat/consumption_dhw` | gas consumption | SATcontrol.ino:6408-6409 |
| `sat/solar_gain_enable`, `sat/summer_simmer_enable`, `sat/solar_freeze_integral` | setting echoes | SATcontrol.ino:6305, SATcontrol.ino:6491-6492 |

**Home Assistant discovery** exists for:

- a valves-open binary sensor (MQTTHaDiscovery.cpp:1526);
- problem binary sensors: flame, device, cycle and pressure health, the three sync sensors, no ignition, heating failure (MQTTHaDiscovery.cpp:1525, MQTTHaDiscovery.cpp:1528-1533, MQTTHaDiscovery.cpp:1538-1539);
- a window binary sensor (MQTTHaDiscovery.cpp:1534);
- sensors for error, CH pressure and its status, pressure drop rate, the daily-median recommendation and both consumption values (MQTTHaDiscovery.cpp:1352, MQTTHaDiscovery.cpp:1359, MQTTHaDiscovery.cpp:1400-1405, MQTTHaDiscovery.cpp:1422-1424);
- switches for solar gain, summer mode and window detection (MQTTHaDiscovery.cpp:3505-3517, MQTTHaDiscovery.cpp:3541-3547).

**Settings commands over MQTT:** `summer_simmer`, `summer_threshold`, `summer_min_hours`, `min_pressure`, `max_pressure`, `max_pressure_drop`, `solar_gain`, `window_detection`, `solar_freeze_integral`, `solar_min_elevation` (MQTTstuff.ino:801-803, MQTTstuff.ino:820-822, MQTTstuff.ino:829-830, MQTTstuff.ino:835, MQTTstuff.ino:840).

**REST.** The SAT status JSON carries the window, valve, pressure, recommendation, solar, sun elevation source and summer fields (SATcontrol.ino:5583-5584, SATcontrol.ino:5633-5644, SATcontrol.ino:5672-5687). With `detail=full` a health JSON is returned instead (restAPI.ino:1325, restAPI.ino:1174-1252): `sync_setpoint` is the 1.0 °C check, `sync_modulation` is "modulation not reliable", `sync_ch` is the CH comparison without delay; `flame_health` (null while insufficient data), `device_health` and `cycle_health` are true for a problem (restAPI.ino:1176-1195, restAPI.ino:1219-1246).

**Modulation reliability** (read by the health JSON and the boiler status) is judged over the last 8 flame-on samples, one per full tick, first on the ninth such sample: reliable when at least 3 of the 8 are 3 % or higher. Boilers flagged as having no relative modulation read unreliable (SATcontrol.ino:6937-6964, SATcontrol.ino:9422-9425, SATcontrol.ino:1175).

<a id="s7-edge-cases"></a>

### Edge cases

- **ECO mode.** No solar offset is applied (SATcontrol.ino:9489). Detection still runs and the integral freeze still applies (SATcontrol.ino:9378, SATpid.ino:289).
- **No sun elevation.** Without a fresh external value, and without NTP time or a location, solar gain stays off (SATcontrol.ino:3851-3855, SATcontrol.ino:8663-8669).
- **Room temperature lost or fireplace mode while solar gain is active.** The function returns before the sun gate and the release timer, so the active flag stays, and with it the offset and the freeze, until a usable room temperature returns (derived from SATcontrol.ino:8637-8640, SATcontrol.ino:9489).
- **Flame on without a modulation value.** It does not count as low output, so solar gain can then start only while the flame is off (SATcontrol.ino:8678-8681).
- **Ticks that skip solar gain.** The 600 s timers compare time stamps, so a hot-water draw or other gap counts toward them when the condition holds before and after (derived from SATcontrol.ino:8687-8701). The first rise rate after a gap or after re-enabling spans the whole gap (derived from SATcontrol.ino:8643-8647).
- **Summer mode after a gap.** The next check adds or subtracts the whole elapsed time based on one outdoor reading. No code outside `satUpdateSummerSimmer()` clears the counter or the last check time, so this includes time with SAT switched off; disabling the summer setting while SAT is not ticking has no effect until a tick runs (derived from SATcontrol.ino:8721-8736).
- **Summer mode release.** Every check at or above threshold minus 2 °C refills the count, so release needs `iSummerMinHours` of checks below it since the last such refill (derived from SATcontrol.ino:8755-8768).
- **Summer mode after a restart.** It starts inactive, so SAT can heat for at least `iSummerMinHours` on a warm day (derived from SATtypes.h:434-435, SATcontrol.ino:8745).
- **History while not heating.** Both mechanisms are skipped on ticks with hot water, a fault, summer mode, closed valves or no usable room temperature (SATcontrol.ino:9269-9419). They still sample during a cold cutoff, which is applied later in the tick (SATcontrol.ino:9416-9419, SATcontrol.ino:9654-9660).
- **Flags on early-return ticks.** The setpoint mismatch check, modulation reliability, flame status and boiler status are not updated on those ticks either, so their last values stay (SATcontrol.ino:9238-9434).
- **Daily recommendation after a restart.** The text stays "insufficient" until the next UTC day change recomputes it, also when 3 or more days were restored (derived from SATcycles.ino:385, SATcycles.ino:1681-1697).
- **Daily recommendation after a SAT disable or hand-back.** `satDisable()` clears the daily ring in memory, and the hand-backs for OpenTherm loss, outside temperature and flow temperature use it. The reset is unconditional in `satDisable()`, and the next save writes the cleared data (derived from SATcontrol.ino:4682, SATcontrol.ino:4785, SATcontrol.ino:4918, SATcontrol.ino:4963, SATcycles.ino:1644-1652).
- **Window detection switched off while a window is open.** Later "closed" messages are ignored and the tick timer does not check the setting, so the switch to Activity can still happen (derived from SATcontrol.ino:2689, SATcontrol.ino:2724-2730).
- **Several window sensors.** There is one flag; any "closed" message ends the window state (SATcontrol.ino:2698-2704).
- **Boiler fault.** The history, health and solar updates are all skipped while the fault bit is set, because the tick returns first (SATcontrol.ino:9327-9339). Unlike the hot-water, summer and valves-closed returns, this return does not call `satPublishMQTT()`, so the sync timers are not evaluated by the tick (SATcontrol.ino:9327-9339, SATcontrol.ino:9268, SATcontrol.ino:9394, SATcontrol.ino:9410).
- **Solar flag after a disable or hand-back.** Only `satUpdateSolarGain()` writes the flag (SATcontrol.ino:8622-8711), so `satDisable()` leaves it set; after a resume a PID step that runs before the first solar evaluation can still be frozen (derived from SATcontrol.ino:9202, SATcontrol.ino:9378, SATpid.ino:289).
- **SAT switched off.** `satPublishMQTT()` returns early, so its health topics keep the last value sent (SATcontrol.ino:5917-5918).
- **Drop rate sign.** A negative fit is neither stored nor alarmed, so an earlier positive value can stay published while the alarm condition is false (SATcontrol.ino:6820-6841). The field comment says "negative when suspended", while the code writes 0 (SATtypes.h:305, SATcontrol.ino:6821-6822).
- **Pressure limits use the smoothed value, the drop rate uses raw samples** (SATcontrol.ino:6771, SATcontrol.ino:6839-6840).
- **Setpoint mismatch latch.** A disable sets the final setpoint to 0 and the check returns below 1.0, so a raised flag stays until SAT controls again (derived from SATcontrol.ino:4675, SATcontrol.ino:6978).
- **Simulation scenario `solar_gain`.** It warms the simulated room by a set amount per minute (default 0.5 °C) for a set time (default 10 min); detection runs through the normal code (SATcontrol.ino:8398-8405, SATcontrol.ino:7305-7307).

<a id="s7-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

1. **Discovery entities** for `sat/curve_recommendation`, `sat/error_mean`, `sat/error_stddev`, `sat/indoor_rise_rate`, `sat/summer_active`, `sat/setpoint_mismatch`, `sat/pressure` and `sat/pressure_alarm` were not found by a search of MQTTHaDiscovery.cpp for those topic names.
2. **Stale pressure.** `iLastSeenPressureMs` is written; no alarm for an old reading was found (SATcontrol.ino:6746, SATtypes.h:311).
3. **Exact solar sampling cadence at a 30 s tick.** The "more than 30 s" test against a 30 s interval makes the cadence depend on loop timing (SATcontrol.ino:8643, SATtypes.h:577).
4. **Comments that do not match the code.** The daily-median comments say "~every 15 min", "1-min intervals" and "last 7 days", while the sample is taken per control tick and the ring holds 30 days (SATcycles.ino:1654, SATcycles.ino:308, SATcycles.ino:1517, SATcontrol.ino:9418, src/libraries/Platform/src/boards.h:135).
5. **Two setpoint checks with different tolerances** (0.5 and 1.0 °C); no reason was found (SATcontrol.ino:6422, SATcontrol.ino:6981).
6. **REST and MQTT sync definitions differ** (restAPI.ino:1177-1182, SATcontrol.ino:6418-6452).
7. **No persistence of solar, summer, hourly ring and pressure state.** No save code was found, and no statement whether this is intended (SATcontrol.ino:4570-4579).
8. **STUCK_ON after a resume.** The test is a flame with a final setpoint below 5 °C (SATcontrol.ino:7065-7068), while a regulating tick writes at least 10 °C (SATcontrol.ino:9613-9623). A disable or hand-back leaves the final setpoint at 0 (SATcontrol.ino:4675), and the flame status step of the next full tick runs before that tick writes a new one (SATcontrol.ino:9431, SATcontrol.ino:9623). With the warm-up done, a burning flame and no SHORT cycle class, that first tick can therefore report STUCK_ON (derived; not run).
9. **Pressure CH bit comment.** The comment above the CH-mode tracking names status bit 8 (the master CH enable), while the code reads mask 0x0002, the boiler's CH-mode bit (SATcontrol.ino:6711-6713, SATcontrol.ino:6729).

---

<a id="s8"></a>

## Boiler I/O, DHW, limits and safety, configuration defaults (OTGW firmware, as implemented)

Source: OTGW-firmware at commit 3e6b7e4b6 (2.0.0-beta.895, version.h:10-18). Every statement cites a line or line range at that commit. Bare file names are relative to `src/OTGW-firmware/`. Statements marked "follows from the code, not run" were derived by reading; they were not executed on a device or in a test.

This document describes what the firmware does, not what it should do.

<a id="s8-purpose"></a>

### Purpose

This section covers what SAT writes to the boiler and how, what it does with domestic hot water (DHW), which limits apply to the control setpoint, what happens when something is missing or wrong, and which configuration defaults are involved. Start-up timing is in [section 1](#s1), PID in [section 2](#s2), the heating curve in [section 3](#s3), PWM and modulation suppression in [section 4](#s4), rooms, presets and thermostat sync in [section 6](#s6).

<a id="s8-inputs"></a>

### Inputs

| Value | Source in the firmware | Citation |
|---|---|---|
| Boiler fault, DHW active, flame | slave status bit 0 and bit 2; flame is bit 3 of the status word (simulated value in a simulation) | SATcontrol.ino:9327, SATcontrol.ino:9231, SATcontrol.ino:3475-3478 |
| MaxTSet and its bounds | MsgID 57, MsgID 49 | SATcontrol.ino:436, SATcontrol.ino:393 |
| Reported control setpoint | MsgID 1 `TSet`, only for the two setpoint sync statuses | SATcontrol.ino:6974-6975, SATcontrol.ino:6421 |
| CH water pressure | `CHPressure` | SATcontrol.ino:6722 |
| Flow and return temperature | feeds with their age | SATcontrol.ino:4952-4955, SATcontrol.ino:2183 |
| Manufacturer | MsgID 3 MemberID | SATcontrol.ino:282-297 |
| Outside temperature | valid for 1 hour | SATcontrol.ino:3256, SATcontrol.ino:3307-3310 |
| Flow temperature validity | 60 s | SATcontrol.ino:3377 |
| Room temperature, "valves open" | see [section 6](#s6) | SATcontrol.ino:9281, MQTTstuff.ino:737-742 |

- Settings, listed in [Constants and defaults](#s8-constants-and-defaults).
- MQTT commands `set/<node>/sat/<name>` come from one table; a row calls a handler or writes a setting, among them `enabled`, `control_mode`, `valves_open`, `max_modulation`, `dhw_setpoint`, `dhw_enabled`, `dhw_enable`, `interval`, `push_setpoint`, `overshoot_protection`, `simulation`, `manufacturer` and `heating_system` (MQTTstuff.ino:758-851).
- In this section "SAT enabled" means the setting `bEnabled` is on, or the MQTT fallback is active. Where only the setting counts, this text says `bEnabled`. The code tests both together for the control run, the refusal of outside commands and the frost guard alike (SATcontrol.ino:4615-4631).
- Which transport exists: a PIC board (Original OTGW) or OT-Direct (OTGW32). Both are reached through `addCommandToQueue()` (OTGW-Core.ino:4079-4221).

<a id="s8-behaviour-step-by-step-in-time-order"></a>

### Behaviour step by step, in time order

#### A. Start-up

`initSAT()` sends no setpoint, CH or modulation command. It resets the PID, restores the stored files, sets the mode to OFF, restores the saved control mode when `bEnabled` is on, and starts the `PM=` request chain when that is wanted (SATcontrol.ino:7103-7153). A PIC board always starts the chain; OT-Direct only with `bEnabled` on (SATcontrol.ino:7098-7101). The 60 s boot silence below does not hold back this chain, nor the restore that is pending while SAT is off (SATcontrol.ino:7152, SATcontrol.ino:9098-9100, SATcontrol.ino:9135).

```
initSAT       restore files, mode OFF, command cache cleared     SATcontrol.ino:7105-7126
              bEnabled: CONTINUOUS, or PWM from saved flag    SATcontrol.ino:7139-7141, 4471-4475
              PM= request chain                                  SATcontrol.ino:7152
passes        deferred PID restore once NTP time is set          SATcontrol.ino:9068-9072
              disabled: pending restore of SH/SW/TC only         SATcontrol.ino:9095-9109
              enabled: the control run stops here for 60 s       SATcontrol.ino:9135, 4846-4853
                counted from initSAT, or from the first own
                OT-Direct frame when that came earlier           SATcontrol.ino:4837-4844
then          link gate; 30 s window from the first pass here,
                no boiler reply in it: hand-back                 SATcontrol.ino:9137, 4754-4764, 4779-4788
              restart decision                                   SATcontrol.ino:4875-4900
                restored PID state and fresh outside temp:
                  no CS, CH or MM from this step
                otherwise: CS=0, CH=1, MM=T
                both cases, push setpoint on: TC=<target>        SATcontrol.ino:4897
              wait for a first boiler reply (not in simulation)  SATcontrol.ino:4902
              wait for a fresh outside temperature               SATcontrol.ino:4907-4933
              wait for a valid flow temperature                  SATcontrol.ino:4951-4978
takeover      control tick is due in the same pass               SATcontrol.ino:4994-4996, 9207
```

A boiler fault lets the pass through the outside and flow waits, so the fault stop runs (SATcontrol.ino:4915, SATcontrol.ino:4960). The restart decision has its own limit of 60 s for the wait on NTP time, counted from the same moment as the boot silence, so it has already passed when the decision is first reached (SATcontrol.ino:4818, SATcontrol.ino:4876-4878). When the restored state is not valid and there is no command interface, the run waits at the decision (SATcontrol.ino:4880).

The full timeline, including a later enable, is in [section 1](#s1).

#### B. Timers

| What | Period | Citation |
|---|---|---|
| Control tick | `iControlInterval`, default 30 s, setting range 10 to 300 s | SATtypes.h:577, SATcontrol.ino:7137, SATcontrol.ino:9207 |
| Repeat of an unchanged `CS=` | 30 s: a control tick sends it again from 29 s, between ticks it is repeated at 31 s | SATcontrol.ino:636-637, SATcontrol.ino:728-729, SATcontrol.ino:844-845 |
| Retry of a `CS=` the queue dropped | 5 s | SATcontrol.ino:638, SATcontrol.ino:833-838 |
| Extra `CS=` keepalive, PIC board, value 8 or higher | 31 s without a send | SATcontrol.ino:755-762 |
| Repeat of an unchanged `MM=` and `CH=` | from 59 s, at the next tick that sends them | SATcontrol.ino:625, SATcontrol.ino:788-789, SATcontrol.ino:809-810 |
| PWM suppression refresh of `CS=`, see section 4 | 3 s | SATcontrol.ino:1003, SATcontrol.ino:9189 |
| Continuous mode clamp refresh of `CS=`, see section 4 | 5 s | SATcontrol.ino:1005, SATcontrol.ino:2845 |
| No-return start-up flood of `CS=`, see section 4 | checked every pass | SATcontrol.ino:9186 |
| PID service | every pass calls it; own timing, see section 2 | SATcontrol.ino:9202 |
| PID state save | at most once per 900 s, only on a change, after a room temperature was seen and with a set clock | `satPidPeriodicSave()` |
| Summer check | 300 s | SATcontrol.ino:8717, SATcontrol.ino:8733 |
| Frost guard evaluation | 5 s | SATcontrol.ino:3043, SATcontrol.ino:3167 |

#### C. Per control loop pass

`satControlLoop()` is called from the main loop, and only while no firmware or PIC flash is running (OTGW-firmware.ino:1413, OTGW-firmware.ino:1450). Each pass runs, in order: queued WebSocket lines, preset persistence, idle power, boiler limits from MsgID 15, the control run, the frost guard, core state publish and the Home Assistant climate bridge (SATcontrol.ino:8900-8919).

The control run executes these steps in order. A step that "returns" ends the run for that pass.

1. Apply a requested state reset, the curve self-tune clock, the end of a simulation, a pending hand-back retry and the deferred PID load (SATcontrol.ino:9059-9072).
2. Consume a "boiler detected" event and switch simulation off when a boiler is present (SATcontrol.ino:9078-9079).
3. When the OpenTherm link goes from offline to online, clear the command cache (SATcontrol.ino:9084-9088).
4. MQTT fallback step (SATcontrol.ino:9090).
5. SAT disabled: call `satDisable()` if SAT was active, otherwise send a pending restore; return (SATcontrol.ino:9095-9109). This step also tests for flashing (SATcontrol.ino:9095), but the main loop does not call SAT during a flash (OTGW-firmware.ino:1413).
6. Publish retry, simulation update, thermal learning (SATcontrol.ino:9114-9119).
7. Safety trip: return (SATcontrol.ino:9122-9123).
8. Boot silence, settings echo, link gate, restart gates; each gate can return (SATcontrol.ino:9135-9140).
9. `SH=`, `MI=500`, `PM=25`, `PM=28`, save of the PWM flag (SATcontrol.ino:9142-9146).
10. Flame and cycle bookkeeping, `CS=` keepalive, delivery watch, no-return start-up flood, PWM and continuous refreshes, command resend, PID service, DHW setpoint sync (SATcontrol.ino:9150-9204).
11. If the control tick is not due: return (SATcontrol.ino:9207).

On a due tick:

1. SAT is marked active; mode OFF becomes CONTINUOUS (SATcontrol.ino:9215-9222).
2. DHW detection, power and energy (SATcontrol.ino:9228-9236). During DHW the tick takes the [DHW branch](#s8-f-dhw) and returns (SATcontrol.ino:9238-9269).
3. Room temperature is read and filtered (SATcontrol.ino:9281-9311).
4. [Boiler fault stop](#s8-g-limits-and-safety-fallbacks) (SATcontrol.ino:9327-9340).
5. Outside temperature default (SATcontrol.ino:9342).
6. Window timer, pressure, sun elevation, solar gain (SATcontrol.ino:9370-9378).
7. Summer simmer stop, then closed-valves stop (SATcontrol.ino:9381-9412).
8. Curve recommendation, modulation reliability, setpoint sync check (SATcontrol.ino:9416-9428).
9. PV boost, heating curve, PID, extra rooms, tolerance band (SATcontrol.ino:9440-9478, SATcontrol.ino:9533-9550).
10. Mode switching, PWM schedule, setpoint, clamp to 10 and the effective maximum (SATcontrol.ino:9554-9614).
11. Maximum modulation, cold cutoff (SATcontrol.ino:9631-9659).
12. Send `CS=`, `MM=`, `CH=`, then `TC=` (SATcontrol.ino:9684-9701).
13. PID save, curve tune sample, `SATTICK` log line, MQTT publish (SATcontrol.ino:9719-9759).

##### Send rules for CS, MM, CH and TC

- `CS=` is rounded to tenths and sent when the value changed or the last send is at least 29 s old. A send the queue dropped is not cached and is retried after 5 s (SATcontrol.ino:723-745).
- Between ticks, `satCmdResend()` repeats the last `CS=` when it is 31 s old. It runs only while SAT is active and a tick send has armed it, and does nothing while the slave status shows fault or DHW (SATcontrol.ino:829-846).
- `MM=` is sent on change and repeated after 59 s. With the manufacturer set to Immergas by the user, `TP=11:12=<min(MM, 80)>` goes first (SATcontrol.ino:785-805, SATcontrol.ino:274-277).
- `CH=` is sent on change and repeated after 59 s (SATcontrol.ino:808-816).
- `TC=<target>` is sent only when the target changed since the last one SAT sent or adopted; there is no periodic refresh (SATcontrol.ino:940-954). With `bPushSetpoint` off, the tracking is cleared (SATcontrol.ino:9697-9701, SATcontrol.ino:958-962).
- A dropped `CS=`, `MM=` or `CH=` is sent again because it is not cached (SATcontrol.ino:735-740, SATcontrol.ino:800, SATcontrol.ino:811). Since 2.0.0-beta.932 (after the pinned commit, `satEnqueueIfChangedTC()`, TASK-3860) the same holds for `TC=`. The result of `SH=` and `SW=` is not checked, so a drop of one of these is not retried at once (SATcontrol.ino:424-425, SATcontrol.ino:8891-8893).
- When SAT sees the OpenTherm link come back, or the PIC restarts, the command cache is cleared and the next tick sends everything again (SATcontrol.ino:672-682, SATcontrol.ino:850).
- The command queue holds 20 entries (OTGW-Core.h:785). A PIC command that the PIC does not confirm is sent up to 5 times; after the fifth send it leaves the queue with a `[dropped]` event on the WebSocket (OTGW-Core.ino:3968-3969, OTGW-Core.ino:4354-4366). The drop is also published on MQTT (OTGW-Core.ino:3986-3992). The queue pauses 2 s after serial bridge traffic (OTGW-Core.ino:3970). SAT does not send the command again because of the drop; for a dropped `TC=` the override tracking only clears its pending state (OTGW-Core.ino:3986-3992, OTGW-Core.ino:6076-6088).
- A board without a command interface (no PIC, no OT-Direct) counts failed ticks. At 5 in a row the safety trip is set and `satDisable()` runs; the `bEnabled` setting is not changed (SATcontrol.ino:9702-9711, SATcontrol.ino:155).

#### D. Per transport

| Subject | PIC board (Original OTGW) | OT-Direct (OTGW32) | Citation |
|---|---|---|---|
| Path | command queue to the PIC, paced on the command echo | the queue routes to `handleOTDirectCommand()` | OTGW-Core.ino:4090-4117, OTGW-Core.ino:4222-4375 |
| Expiry of `CS=` | SAT's keepalive skips values below 8; the code comment gives as reason that the PIC does not expire them | 63.5 s heartbeat for external values; value below 8 never expires; no expiry while SAT is enabled | SATcontrol.ino:760, OTDirect.ino:1062-1071, OTDirect.ino:3581 |
| Missing flow temperature | SAT asks with `PM=25` | the poll is PIC only | SATcontrol.ino:2151-2165 |
| Start-up flood after a CH ignition, boiler without a return temperature | `CS=` every 2 s and `PM=25` in between | the same | SATcontrol.ino:2037-2085 |
| Missing return temperature | SAT asks with `PM=28` | gateway mode with a thermostat and SAT active: a thermostat read slot is used to read MsgID 28 | SATcontrol.ino:2193-2199, OTDirect.ino:3113-3135 |
| `MI=500` once per boot | yes, for boilers with the quirk or with no return temperature for 300 s | not sent | SATcontrol.ino:2095-2107 |
| Thermostat writes of MsgID 1 | handled by the PIC | master mode: acknowledged, not applied while SAT is enabled | OTDirect.ino:4349-4362 |

The `PM=25` poll sends only when all gates hold: PIC, SAT enabled, SAT active or waiting for flow, no simulation, gateway mode, no PS=1, MsgID 25 not reported unsupported, the thermostat has not read MsgID 25 for 300 s, the last flow sample is at least 20 s old, and a slot the PIC can use was seen in the last 120 s (SATcontrol.ino:2128-2169, SATpm25Poll.h:29-31). There is also a 10 s hold-off after a fault edge, at least 20 s between two requests, and no request while another `PM=` or priority message is pending (SATpm25Poll.h:32, SATcontrol.ino:2162-2164). SAT status reports "no slot" when SAT needs the value but no slot was seen, or the last request was not answered (SATcontrol.ino:2141-2161). `PM=28` is sent at most once per return-age window under the same kind of gates (SATcontrol.ino:2180-2203).

What each command does on OT-Direct:

| Command | Effect | Citation |
|---|---|---|
| `CS=` | MsgID 1 override; `CS=0` clears it | OTDirect.ino:4760-4795 |
| `MM=` | MsgID 14 write; a non-numeric value clears it | OTDirect.ino:4961-4987 |
| `CH=` | CH enable of the gateway's status | OTDirect.ino:5106-5112 |
| `TC=` | room setpoint override; `TC=0` clears it | OTDirect.ino:4797-4808 |
| `SW=`, `SH=` | MsgID 56 / 57 write, checked against the boiler bounds and stored | OTDirect.ino:4915-4959 |
| `HW=` | hot water enable | OTDirect.ino:5084-5105 |
| `PM=` | immediate read of the MsgID | OTDirect.ino:5516-5547 |
| `MI=` | message interval | OTDirect.ino:5750-5778 |

##### Commands from outside while SAT is enabled

While SAT is enabled, `CS`, `CH`, `MM`, `C2`, `H2`, `TT`, `TC`, `SH`, `SM`, `CE`, `CL`, `CC`, `MH`, `M2` and `BS` sent through the command queue or the OT-Direct handler by anything other than SAT are refused; the refusal is counted and logged (OTGW-firmware.h:540-551, OTGW-Core.ino:4137-4140, OTDirect.ino:4743, restAPI.ino:550). Other commands, hot water (`HW=`, `SW=`, `BW=`, `MW=`) among them, are not on this list (OTGW-firmware.h:544-552). The refusal is described in ADR-179 and ADR-380 and the bridge filter in ADR-217. On a PIC board the serial bridge is filtered per line while SAT is enabled and passes bytes through otherwise. A bridge connection that sent a non-text byte while SAT was disabled stays unfiltered until it disconnects (OTGW-Core.ino:7081-7165).

##### Delivery watch (PIC board)

While SAT is active in gateway mode (no PS=1, no simulation), holds `CH=1` with a `CS` of 8 or higher and no MsgID 1 frame is seen on the bus for 120 s, the status "control setpoint not delivered" is set and narrated. It changes no command (SATcontrol.ino:2631-2643, SATcontrol.ino:2659-2681).

#### E. Simulation

Simulation can only be switched on when no real boiler is present; a detected boiler switches it off again (settingStuff.ino:1546-1564, restAPI.ino:1850-1857, SATcontrol.ino:9078-9079). While it runs, the PIC and OT-Direct send paths hold frames back (OTGW-Core.ino:4686, OTDirect.ino:2559). When it ends, the PID state and heating-curve data are reloaded from the stored files (SATcontrol.ino:8940-8951).

<a id="s8-f-dhw"></a>

#### F. DHW

- **Detection.** Slave status bit 2, or a running simulated draw (SATcontrol.ino:9228-9232).
- **During a draw** the tick pauses heating control: the resend is disarmed, the cold cutoff hold is released, `MM=` is set to the maximum modulation value, status is published and the tick returns (SATcontrol.ino:9238-9269). No `CS=` or `CH=` is sent by the tick. The PIC `CS=` keepalive runs before the tick and is not gated on DHW (SATcontrol.ino:757-771, SATcontrol.ino:9180). The 3 s and 5 s refreshes, the start-up flood and the resend are gated on the live DHW bit (SATcontrol.ino:1872, SATcontrol.ino:2851, SATcontrol.ino:2029, SATcontrol.ino:831).
- **What can still go out during a draw.** `SH=`, `MI=500`, the `PM=` polls and the `SW=` sync run before the DHW branch and are not gated on it (SATcontrol.ino:9142-9145, SATcontrol.ino:9204, SATcontrol.ino:9238).
- **PWM during a draw.** In PWM mode the schedule keeps running when the last requested setpoint is above the cold threshold; it changes only the phase (SATcontrol.ino:9247-9251).
- **The value of `MM=`** is the non-PWM value of the MM formula below (SATcontrol.ino:8928-8931).
- **After a draw** overshoot and PWM exit counting stay off for 300 s (SATcycles.ino:50, SATcycles.ino:223-227).
- **DHW setpoint.** With `bDhwEnabled` on and `fDhwSetpoint` between 30 and 60, SAT sends `SW=<integer>` when the value changes and again after a hand-back restored it (SATcontrol.ino:8879-8894, SATtypes.h:556-557). Outside that range nothing is sent.
- **Power and status during a draw.** Power and energy are updated before the DHW branch (SATcontrol.ino:9235-9236); the published modulation state can be `HOT_WATER` (SATcontrol.ino:6346).
- **DHW enable.** A change of `bDhwEnable` sends `HW=1` or `HW=0` once, only when the boiler reports a storage tank (MsgID 3 bit 11) (settingStuff.ino:1478-1491).

<a id="s8-g-limits-and-safety-fallbacks"></a>

#### G. Limits and safety fallbacks

**Boiler fault** (ADR-347). With slave status bit 0 set, each due tick without DHW pauses PWM, sends `CS=10`, `MM=<configured maximum>` and `CH=0`, and returns. The resend is disarmed so that the stop values are not repeated after the fault has cleared (SATcontrol.ino:9327-9339). The stop is part of the control tick, so it starts on the next due tick that reaches it, and it is not reached during the boot silence or while the OpenTherm link is lost (SATcontrol.ino:9135-9137, SATcontrol.ino:9207). A fault that starts during an outside or flow temperature hand-back ends that hand-back (SATcontrol.ino:4923-4931, SATcontrol.ino:4969-4975).

**Summer simmer** (off by default). After the outside temperature has been at or above the threshold for `iSummerMinHours`, summer is active. It clears after the hours counter has run down while the temperature is more than 2 degrees below the threshold; a check at or above that line fills the counter again. The check runs every 5 minutes, from a control tick (SATcontrol.ino:8719-8769, SATcontrol.ino:9381). While active, each tick pauses PWM and sends `CS=10`, `MM`, `CH=0` (SATcontrol.ino:9381-9395).

**Valves closed.** When `valves_open` is false, the tick does the same as summer simmer (SATcontrol.ino:9399-9411).

**Cold cutoff** (hold rule for heat pump and hybrid: ADR-350). When the requested setpoint is at or below the cold setpoint (28.2 radiators, 22.0 underfloor) the setpoint becomes 10 and PWM is paused (SATcontrol.ino:9643-9659, SATcontrol.ino:141-142). Radiators need 0.5 degrees above the cold setpoint to heat again; underfloor none (SATcontrol.ino:143-144, SATchEnable.h:71-74). On a heat pump or hybrid the cutoff can be held until the flame has burned its minimum time (SATcontrol.ino:9509-9511, SATcontrol.ino:9643); see [section 4](#s4). The cutoff, summer simmer, valves closed and fault stops all send the configured maximum modulation as it is, so the rules of the `MM=` formula below do not apply to them (SATcontrol.ino:9333, SATcontrol.ino:9390, SATcontrol.ino:9406, SATcontrol.ino:1985).

**Tolerance band** (ADR-250). When every deciding room is at least 0.1 above its target, the tick sends `CH=0` only; `CS=`, PWM and the PID keep running. The stop waits for a minimum burn, and CH then stays off for at least 600 s (SATcontrol.ino:9512-9538, SATchEnable.h:27-30, SATchEnable.h:96-103). Details are in [section 4](#s4).

**MQTT fallback** (opt-in, off by default). When MQTT is enabled, was connected, has been lost for more than 5 minutes, `bEnabled` is off and the user did not switch SAT off since, SAT takes over. It is lifted when MQTT returns, the option or MQTT is switched off, or the user enables or disables SAT; lifting calls `satDisable()` when `bEnabled` is off (SATcontrol.ino:8775-8803, settingStuff.ino:1394-1397, SATtypes.h:601). The only fallback reason the code sets is "MQTT lost" (SATcontrol.ino:8787).

**OpenTherm link lost** (ADR-371). When no boiler reply has been seen for 30 s, SAT hands the boiler back once and pauses PWM. It resumes on the next new boiler reply. Simulation and a PIC in PS=1 mode are exempt: neither starts a loss, a loss that already stands is held in PS=1 mode, and simulation ends it (SATcontrol.ino:4744-4795).

**Outside temperature missing.** When there is no fresh outside temperature, SAT hands the boiler back once and waits. It resumes when the value returns (SATcontrol.ino:4907-4942). A boiler fault takes priority over this wait, so the fault stop runs (SATcontrol.ino:4915, SATcontrol.ino:4923-4930).

**Flow temperature missing** (ADR-333). The same for a stale boiler flow temperature. A value that was never received is tolerated for 360 s after `initSAT()` at boot; a boiler fault wins over this hand-back too (SATcontrol.ino:4951-4978). On resume with a flame burning, a paused PWM cycle keeps its off time (SATcontrol.ino:4980-4986, SATcontrol.ino:4865-4869).

**Safety trip.** The only place that sets it is the missing command interface (SATcontrol.ino:9704-9709). It is hard to reach. At boot without an interface the run waits before the control tick (SATcontrol.ino:4880, SATcontrol.ino:4902). When the interface goes away at run time, the flow temperature becomes stale after 60 s and the flow gate then ends the pass before the tick, while only ticks that reach the send step count and five of them at the default 30 s interval take longer (SATcontrol.ino:3387, SATcontrol.ino:4951-4978, SATcontrol.ino:9688-9705). A short control interval, or a simulation, where the flow always counts as valid, can reach it (SATcontrol.ino:3386) (follows from the code, not run). The hand-back the trip starts cannot be queued without an interface, so it stays pending and is retried every pass (OTGW-Core.ino:4109-4110, SATcontrol.ino:4708, SATcontrol.ino:916-920) (follows from the code, not run). The trip stops the control run (SATcontrol.ino:9122-9123). It is a runtime flag: an enable command or a change of the setting from off to on clears it, and so does a restart (SATcontrol.ino:4248-4265, settingStuff.ino:1401-1402, SATcontrol.ino:7117).

**Room temperature lost or fireplace mode.** Without a usable room temperature (invalid, or `bFireplaceMode` on) SAT keeps heating on the heating curve alone, without a trip (SATcontrol.ino:9294-9318, SATcontrol.ino:9452-9453).

**Setpoint sync** (status only). Two statuses compare the setpoint that SAT sends with the reported `TSet`, both after 60 s: `sat/setpoint_mismatch` at more than 1.0 degrees (`satCheckSetpointSync()`) and `sat/setpoint_sync` at more than 0.5 degrees while SAT is active (`satPublishMQTT()`). From beta.1032 the 60 s start again each time the boiler confirms the present setpoint (`satOnBoilerCsWrite()`, TASK-3911).

**Pressure** (status only, no command). Pressure is smoothed with factor 0.05. The alarm needs 120 s of low, high or fast-dropping pressure; the drop rate comes from a regression over up to one hour of 30 s samples, with a 600 s pause after a change of the CH mode status bit (SATcontrol.ino:6700-6703, SATcontrol.ino:6729-6863).

**No ignition and heating failure** (status only). "No ignition" is set after 180 s of asking for CH with no flame and flow below `CS`. "Heating failure" is set when, over 900 s at the maximum, the room rose less than 0.5 degrees (SATcontrol.ino:8966-8968, SATcontrol.ino:8992-9053).

##### Stop and hand-back paths

| Trigger | Sent | PWM | Resume | Citation |
|---|---|---|---|---|
| SAT switched off, or fallback lifted | `CS=0`, `CH=1`, `MM=T`, plus restore | mode OFF, reset | enable | SATcontrol.ino:4666-4708 |
| Flashing | nothing, because the SAT loop is not called (follows from the code, not run; a flash that starts inside a pass would reach the disable branch) | unchanged | flash ends | OTGW-firmware.ino:1413, OTGW-firmware.ino:1450 |
| Safety trip | `CS=0`, `CH=1`, `MM=T`, plus restore, attempted; cannot be queued without a command interface | mode OFF, reset | enable or restart | SATcontrol.ino:9706-9709, OTGW-Core.ino:4109-4110 |
| Link, outside or flow missing | `CS=0`, `CH=1`, `MM=T` | paused if it was PWM | automatic | SATcontrol.ino:4785, SATcontrol.ino:4918, SATcontrol.ino:4963 |
| Restart without valid state | `CS=0`, `CH=1`, `MM=T` (no restore) | unchanged | gates open | SATcontrol.ino:4886-4890 |
| Boiler fault | `CS=10`, `MM=<configured>`, `CH=0` | paused | fault bit clears | SATcontrol.ino:9327-9339 |
| Summer, valves closed | `CS=10`, `MM=<configured>`, `CH=0` | paused | condition clears | SATcontrol.ino:9382-9411 |
| Cold cutoff | `CS=10`, `MM=<configured>`, `CH=0` | paused | request above the cold setpoint plus hysteresis | SATcontrol.ino:9508, SATcontrol.ino:9654-9659, SATcontrol.ino:9690-9694 |
| Tolerance band | `CH=0`; `CS=` and `MM=` as computed | keeps running | a deciding room below target plus 0.1, after at least 600 s | SATcontrol.ino:9514-9538, SATcontrol.ino:9690-9694 |

`satDisable()` also clears the active flag, the requested and final setpoint and the control state, resets the PID, saves energy totals and resets the curve recommendation (SATcontrol.ino:4641-4682). If a link, outside or flow hand-back already stands, it sends only the restore, and only when SAT is being switched off or tripped (SATcontrol.ino:4654-4657, SATcontrol.ino:4691-4698). A hand-back the queue dropped is retried every pass until SAT controls again (SATcontrol.ino:916-920).

**Restore.** Before its first `SH=` or `SW=`, SAT remembers the boiler's MsgID 57 or 56 value and stores it in the settings (SATcontrol.ino:873-895). The restore sends those values back, plus `TC=0` when SAT pushed a `TC=` (SATcontrol.ino:901-907). A restore still pending while SAT is off is retried at most every 5 s (SATcontrol.ino:4606-4612).

<a id="s8-frost-guard"></a>

##### Frost guard

The guard (`satFrostGuardService()`, SATcontrol.ino) is evaluated every 5 s, also with SAT off, and at once when the thermostat starts asking for heat while the guard is on (ADR-379, ADR-381, ADR-398, TASK-3772, TASK-3780; register entries 460, 461, 485, 699 and 700).

- **Conditions to act:** room at or below 6.0 (off at 7.0), a connected thermostat asks for no heat, no pending hand-back, not in monitor mode, not while flashing (`satFrostGuardDecide()`, `satFrostGuardStep()`). After a restart it waits 60 s of uptime with SAT off, and until the end of the boot silence with SAT on (`satBootSilenceOver()`).
- **While SAT controls** the guard sends nothing and only keeps its state. When it is on and SAT asks for no heat, SAT sends `CS` = 30.0 or its own value when that is higher, never above the effective maximum, with `CH=1` (`satFrostLifts()`, `satFrostLiftCS()`). SAT asks for no heat in the cold cutoff, with CH off for the tolerance band, in summer simmer and with all valves closed (`state.sat.bNoHeatAsked`, set by the control tick); the off phase of PWM is not one of these. `fFinalSetpoint`, `MM`, PWM and the PID keep the values of SAT. What the thermostat asks does not count here. A boiler fault ends the guard: `CS=10`, `CH=0`. During a hot water draw nothing is sent. When the guard goes on or off, SAT sends its values again at once (`satFrostSatEdge()`). When it goes off in a PWM pause on a gateway where the setpoint did not reach the boiler before, that is `CH=0` and then the calculated setpoint, by the same rule as in the tick (`satOptionAPause()`, TASK-3979).
- **Not counted while the guard heats:** a burn with heat of the guard is dropped whole as a cycle, also when SAT asked for heat in another part of it; the ignition diagnostics and the tuner hour skip it (`_cycle_frostHeat`, `satFlameHeatRequested()`, `satCurveTuneNoteNotControlling()`).
- **The thermostat asks for heat** when CH enable is on in its last MsgID 0 and its last MsgID 1 is above 10.0 C. While one of the two has not come in since it appeared, it counts as asking (`satFrostThermostatAsks()`). The values come from its own frames (`satFrostOnThermostatFrame()`), never from the stored bus values, which can hold what the gateway sent. A frame with a parity error and a replayed line do not count.
- **It stays out** for 130 s after a user `CS=` of 8 or higher (`satFrostUserCsInForce()`). A user `CS=` below 8 does not keep it out, and overrules the thermostat: the guard then also acts when the thermostat asks for heat (`satFrostUserCsLow()`). SAT controls while it is enabled and has not handed back for a missing outside or flow temperature (`satFrostOwnerInput()`). A link-lost hand-back does not count as handed back here: the guard keeps its state, sends nothing and is not shown as on.
- **Room temperature:** the chosen source when that is BLE, external or thermostat, then BLE, then external, then the thermostat's own MsgID 24 (`satFrostRoomTemp()`). The first valid one counts, not the coldest. The area average is not used. The external and the thermostat value are at most 300 s old, the external one less when `iSensorMaxAgeS` is smaller. Values outside -50 to 50 C do not count, and a MsgID 24 of exactly 0.0 is ignored. A retained MQTT value does not count for the guard, although SAT itself uses it (SATcontrol.ino:3627-3641, ADR-396).
- **Action with SAT off or handed back:** `CS=30.0` and `CH=1` on entry and every 30 s, and at the next evaluation after a user `CS=` below 8 or `CS=0` took the place of its own. On release `CS=0`, or the user's own `CS=` when that is below 8. When a user `CS=` of 8 or higher takes over, the guard drops without sending. When SAT is switched on or off or hands back, a guard that is on stays on.
- **Reading lost while active:** the guard holds for at most 5 h 55 min after the last valid reading (SATcontrol.ino:3047, SATcontrol.ino:3083). When the source of the last valid reading is switched off, the hold ends at once (`satFrostRoomSourceOff()`).
- **State:** REST `frost_guard_active`, `frost_guard_state` (`active`, `active_no_room_temp`, `ready`, `no_room_temp`, `off`), `frost_guard_room_temp` and `frost_guard_room_temp_source`. No MQTT topic and no Home Assistant entity (ADR-294).

<a id="s8-formulas"></a>

### Formulas

**Effective maximum setpoint** (SATcontrol.ino:434-446):

```
m = MsgID 57 value; if m < 30: m = 75
u = user max flow setpoint, or 62 (radiators) / 50 (underfloor) when not chosen
    clamped to the MsgID 49 bounds (else 20..80) and to 80 / 50
    when not chosen: also <= global max, and <= 40 for a heat pump
m = min(m, u, 80 or 50); when not chosen also min(m, global max)
global max = fMaxSetpoint, or 65 when below 30 or above 80
```

(SATcontrol.ino:335-394, SATcontrol.ino:350-355, SATcontrol.ino:145, SATtypes.h:560-561)

**`SH=`** is sent only when the user chose a maximum flow setpoint: on change, and again after a restart or a restore. The value is the rounded, clamped user value; the heat pump and global caps do not apply to a chosen value (SATcontrol.ino:411-427, SATcontrol.ino:362-374).

**Maximum modulation** (SATcontrol.ino:563-572):

```
PWM mode:        heat pump or hybrid -> iMaxRelModulation, else 0
continuous mode: iMaxRelModulation
heat pump or hybrid and result 0 -> 100
Geminox: result at least 10
```

There is no upper limit for Immergas on `MM=`; only the `TP=` value is capped at 80 (SATcontrol.ino:563-572, SATcontrol.ino:794).

**CH enable** (SATchEnable.h:96-103, called at SATcontrol.ino:9694):

```
CH=0 if the cold cutoff is not held and requested <= cold threshold
CH=0 if the tolerance band holds heating off
CH=0 if PWM drives the setpoint and the PWM phase is OFF
CH=1 otherwise
```

**Boiler limits from MsgID 15.** The value is looked at once per minute (SATcontrol.ino:5254-5256). After 3 equal looks, `fBoilerCapacity` takes the maximum capacity and `fBoilerMinPower` the capacity times the minimum modulation percentage, when they differ by at least 0.5 kW (a stored minimum of 0 is replaced regardless, SATcontrol.ino:5278); then 60 looks are held off (SATcontrol.ino:5239-5286).

<a id="s8-constants-and-defaults"></a>

### Constants and defaults

| Constant | Value | Citation |
|---|---|---|
| Minimum setpoint | 10 | SATcontrol.ino:140 |
| Cold setpoint radiators / underfloor | 28.2 / 22.0 | SATcontrol.ino:141-142 |
| Cold hysteresis radiators / underfloor | 0.5 / 0.0 | SATcontrol.ino:143-144 |
| Default MaxTSet when MsgID 57 is below 30 | 75 | SATcontrol.ino:145 |
| Hard maximum underfloor / radiators | 50 / 80 | SATcontrol.ino:150-151 |
| Global maximum fallback | 65 | SATcontrol.ino:152 |
| Room sample stale (BLE, thermostat) | 300 s | SATcontrol.ino:153-154 |
| Failed ticks before the safety trip | 5 | SATcontrol.ino:155 |
| Link lost | 30 s | SATcontrol.ino:4744 |
| Longest wait for NTP at the restart decision (counted like the boot silence) | 60 s | SATcontrol.ino:4818 |
| Boot silence | 60 s | SATcontrol.ino:4831 |
| Tolerance band / minimum off | 0.1 and 0.1 / 600 s | SATchEnable.h:27-30 |
| Command queue retries / interval | 5 / 5 s | OTGW-Core.ino:3968-3969 |
| Command queue size | 20 | OTGW-Core.h:785 |
| Outside temperature validity | 1 h | SATcontrol.ino:3256 |
| Flow temperature validity / never-received grace | 60 s / 360 s | SATcontrol.ino:3377, SATcontrol.ino:3381 |
| DHW guard of the overshoot and exit counts | 300 s | SATcycles.ino:50 |
| OT-Direct `CS=` heartbeat | 63.5 s | OTDirect.ino:1062 |
| Minimum PWM on time (gas / heat pump) | 180 / 600 s | SATcontrol.ino:527-530 |
| Minimum PWM off time (gas / heat pump) | 0 / 600 s | SATcontrol.ino:535-538 |

Heating system AUTO behaves as radiators, heating source AUTO as gas boiler (SATcontrol.ino:301-321).

MemberIDs used for detection: Atag, Baxi, Brotge, DeDietrich and Geminox 4, Ferroli 9, Ideal 6, Immergas and Sime 27, Intergas 173, Itho 29, Nefit 131, Radiant 41, Remeha 11, Vaillant 24, Viessmann 33, Worcester 95 (SATcontrol.ino:218-237).

**Manufacturer quirks** (SATcontrol.ino:218-238, SATtypes.h:96-99): Geminox has a 10 percent minimum modulation and no relative modulation; Ideal, Intergas and Nefit have no relative modulation and get `MI=500`; Immergas gets the `TP=` write, only when the user selected it (SATcontrol.ino:274-277).

| Setting | Default | Range on write | Citation |
|---|---|---|---|
| `bEnabled` | false | | SATtypes.h:571 |
| `iHeatingSystem` | auto | 0..2 | SATtypes.h:572, settingStuff.ino:1430 |
| `iHeatingSource` | auto | 0..3 | SATtypes.h:573, settingStuff.ino:1431 |
| `iHpCycleSeconds` | 1800 | 1800, 2400, 3600, 10800 | SATtypes.h:574, settingStuff.ino:1432 |
| `fTargetTemp` | 20.0 | 5..30 | SATtypes.h:575, settingStuff.ino:1443 |
| `fHeatingCurveCoeff` | 2.0 | 0.1..5.0; `heating_curve_coeff` (MQTT since TASK-1485, REST since TASK-1496; no `heating_curve` alias on either) | SATtypes.h:576, settingStuff.ino:1450-1452, MQTTstuff.ino:813, restAPI.ino:1876-1877 |
| `iControlInterval` | 30 s | 10..300 | SATtypes.h:577, settingStuff.ino:1456-1459 |
| `iMaxRelModulation` | 100 | 0..100 | SATtypes.h:585, settingStuff.ino:1467 |
| `fDhwSetpoint` | 0 (inactive) | 0..60, used from 30 | SATtypes.h:591, settingStuff.ino:1474 |
| `fMaxTSetUser` (`SATmaxsetpoint`) | 0 (not chosen) | 0 or 20..80; 1..19 rejected | SATtypes.h:592, settingStuff.ino:968-979 |
| `fMinStartSetpoint` | 22 | 10..80 | SATtypes.h:593, SATtypes.h:566-568, settingStuff.ino:1476 |
| `bUseExternalTemp` | false | | SATtypes.h:578, settingStuff.ino:1460 |
| presets comfort / eco / away / sleep / activity / home | 21 / 18 / 15 / 16 / 10 / 18 | see section 6 | SATtypes.h:579-584, settingStuff.ino:1461-1466 |
| `fPwmSwitchMargin` | 3.0 | 0.5..5 | SATtypes.h:588, settingStuff.ino:1470 |
| `fModSupDelay` / `fModSupOffset` | 20 s / 1.0 | 0..120 / 0..5 | SATtypes.h:589-590, settingStuff.ino:1472-1473 |
| `bDhwEnabled` | false | | SATtypes.h:594 |
| `bDhwEnable` | true | | SATtypes.h:595 |
| `bPushSetpoint` | false | | SATtypes.h:596 |
| `bFollowThermostat` | false; switched on once at a SAT enable with a thermostat | | SATtypes.h:597, settingStuff.ino:1410-1423 |
| `bCurveSelfTune` | true | | SATtypes.h:599 |
| `bFireplaceMode` | false | | SATtypes.h:600 |
| `bMqttFallback` | false | | SATtypes.h:601 |
| `fFlameOffOffset` | 18.0 | 0..30 | SATtypes.h:602, settingStuff.ino:1504 |
| `bOvershootProtection` | true | | SATtypes.h:605, settingStuff.ino:1508 |
| `fFlowOffset` | 2.0 | 0.5..10 | SATtypes.h:606, settingStuff.ino:1509 |
| `fTargetTempStep` | 0.5 | 0.1..1 | SATtypes.h:607, settingStuff.ino:1507 |
| `fMinPressure` / `fMaxPressure` / `fMaxPressureDrop` | 0.8 / 2.5 / 0.3 | 0..3 / 1..4 / 0.05..2 | SATtypes.h:608-610, settingStuff.ino:1510-1512 |
| `iManufacturer` | auto | 0 to the last table entry | SATtypes.h:611, settingStuff.ino:1513 |
| `fBoilerCapacity` | 24 kW | 1..100 | SATtypes.h:617, settingStuff.ino:1537 |
| `fDhwCapacity` / `fBoilerMinPower` | 0 / 0 | 0..100 | SATtypes.h:618-619, settingStuff.ino:1538-1539 |
| `fBoilerRatedKW` / `fBoilerEfficiency` | 0 / 0.92 | 0..200 / 0.5..1.0 | SATtypes.h:621-622, settingStuff.ino:1540-1541 |
| `bSimulation` | false | refused with a boiler present | SATtypes.h:631, settingStuff.ino:1546-1564 |
| `bSolarGainEnable` / `fSolarSetpointOffset` | false / 2.0 | - / 0.5..10 | SATtypes.h:637-639, settingStuff.ino:1568-1570 |
| `bSummerSimmer` / threshold / hours | false / 18 / 6 | 5..35 / 1..48 | SATtypes.h:642-644, settingStuff.ino:1572-1574 |
| `fMaxSetpoint` | 65 | no setter found | SATtypes.h:650, SATcontrol.ino:352 |
| `iSensorMaxAgeS` | 300 s | 60..86400 | SATtypes.h:651, settingStuff.ino:1582-1586 |
| `iPvSurplusMaxAgeS` | 21600 s | 60..86400 | SATtypes.h:652, settingStuff.ino:1587-1590 |
| `bErrorMonitoring` | false | | SATtypes.h:653, settingStuff.ino:1591 |
| `iHeatingMode` | 0 (comfort) | 0..1 | SATtypes.h:654, settingStuff.ino:1592 |
| `fValveOffset` | 0.0 | -1..1 | SATtypes.h:656, settingStuff.ino:1594 |
| `iCyclesPerHour` | 3 | 3 or 4 | SATtypes.h:655, settingStuff.ino:1593 |
| `iAfterStop` (`SATafterstop`), experimental | 0 (go on in PWM after a heating stop) | 0..1; 1 = the first heating tick after the stop changes to continuous (`satPwmResumeAfterHeaterOff()`, ADR-374, TASK-3738) | SATtypes.h, settingStuff.ino |
| `iRoomSource` | 0 | see section 6 | SATtypes.h:684 |
| `bWindowDetection` / `iWindowMinOpenSec` | false / 60 s | - / 10..600 | SATtypes.h:603-604, settingStuff.ino:1505-1506 |
| `bWeatherEnable` / `iWeatherInterval` | false / 900 s | - / 900..3600 | SATtypes.h:613-615, settingStuff.ino:1514, settingStuff.ino:1531-1535 |
| `fMinConsumption` / `fMaxConsumption` | 0 / 0 | 0..8 | SATtypes.h:625-626, settingStuff.ino:1542-1543 |
| `bPresetSync` / `sPresetSyncTopic` | false / empty | | SATtypes.h:628-629, settingStuff.ino:1544-1545 |
| `fSimHeatRate` / `fSimCoolRate` | 0.5 / 0.1 | 0.01..5 | SATtypes.h:632-633, settingStuff.ino:1565-1566 |
| `fThermalCoeff` | 0.05 | 0.005..0.3 | SATtypes.h:635, settingStuff.ino:1567 |
| `fSolarMinRiseRate` / `fSolarMinElevation` | 0.6 / 12 | 0.1..5 / -10..45 | SATtypes.h:638-640, settingStuff.ino:1569-1571 |
| `bMultiArea` / `iMultiAreaCount` / `fAreaWeight` | false / 0 / 1.0 each | - / 0..4 / 0..10 | SATtypes.h:646-648, settingStuff.ino:1575-1580 |
| `bSolarFreezeIntegral` | true | | SATtypes.h:657, settingStuff.ino:1595 |
| `iSatFlushThresholdH` | 24 h | 1..720 | SATtypes.h:659, settingStuff.ino:1596 |
| `iZoneCount` / `iZoneTimeoutS` | 0 / 300 s | 0..4 / 30..3600 | SATtypes.h:661-662, settingStuff.ino:1598-1602 |

| `bEnabledOnce` | false | internal marker | SATtypes.h:598, settingStuff.ino:1501 |
| `iPreSatMaxTSet` / `iPreSatDhwSet` | 0 / 0 | 0..100, restore bookkeeping | SATtypes.h:586-587, settingStuff.ino:1468-1469 |
| `sSensorArea` (4 entries) | empty | see section 6 | SATtypes.h:669 |
| `bPvBoostEnabled`, threshold, hold, delta, indoor maximum, maximum duration | false, 1500 W, 120 s, 1.5, 23.0, 240 min | see section 6 | SATtypes.h:671-676 |
| BLE settings (enable, failover, sensor choice, interval, name filter, roster) | BLE allowed, failover off, no sensor | see section 6 | SATtypes.h:681-705 |

Many of these settings are also writable through MQTT `set/<node>/sat/...` names that map to the same setter (MQTTstuff.ino:758-851).

<a id="s8-state-kept-between-passes"></a>

### State kept between passes

- The command cache: last `CS`, `MM`, `CH` with their send times, and the pending `CS` retry (SATcontrol.ino:672-682, SATcontrol.ino:735-744).
- Restore bookkeeping: pre-SAT MsgID 57 and 56 values, which of `SH`, `SW`, `TC` SAT changed, and a pending hand-back (SATcontrol.ino:855-881). The two pre-SAT values are persisted in the settings (SATcontrol.ino:4595-4601).
- Hand-back reasons: link lost, outside missing, flow missing, fallback active, safety tripped (SATcontrol.ino:4654-4660, SATcontrol.ino:8786, SATcontrol.ino:9707).
- Files restored at start: PID state, energy, gas estimate, preset, curve data (SATcontrol.ino:7105-7111); PWM enabled flag (SATcontrol.ino:4429-4443).

<a id="s8-outputs-to-the-boiler-to-monitoring"></a>

### Outputs to the boiler and to monitoring

| Command | When | Citation |
|---|---|---|
| `CS=` | control value, stop values, hand-back (`CS=0`), frost guard | SATcontrol.ino:723-771, SATcontrol.ino:909-910, SATcontrol.ino:3184-3198 |
| `MM=` | maximum modulation; `MM=T` on hand-back | SATcontrol.ino:785-799, SATcontrol.ino:912 |
| `CH=` | heating enable; `CH=1` on hand-back and frost guard entry | SATcontrol.ino:808-816, SATcontrol.ino:911, SATcontrol.ino:3186 |
| `TC=` | push setpoint; `TC=0` on restore | SATcontrol.ino:940-946, SATcontrol.ino:905 |
| `SH=`, `SW=` | user maximum, DHW setpoint, restore | SATcontrol.ino:422-424, SATcontrol.ino:8888-8891, SATcontrol.ino:896-904 |
| `HW=` | DHW enable change | settingStuff.ino:1486-1488 |
| `PM=3`, `PM=15`, `PM=48` | boot request chain | SATcontrol.ino:7152, OTGW-Core.ino:4514 |
| `PM=25` | PIC poll; also the start-up flood on both boards | SATcontrol.ino:2165, SATcontrol.ino:2084 |
| `PM=28`, `MI=500` | PIC board only | SATcontrol.ino:2193-2199, SATcontrol.ino:2097-2105 |
| `TP=11:12=` | Immergas selected, before each `MM=` of the control path, not before the hand-back `MM=T` | SATcontrol.ino:792-796, SATcontrol.ino:912 |

Monitoring: core state topics are published on every pass on change, including `sat/fallback_active`, `sat/ot_link_lost`, `sat/outside_temp_missing` and `sat/flow_temp_missing` (SATcontrol.ino:8913, SATcontrol.ino:5792-5802). The full set follows on ticks and on the early returns for DHW, summer and closed valves (SATcontrol.ino:9268, SATcontrol.ino:9394, SATcontrol.ino:9410, SATcontrol.ino:9759). The status JSON carries `frost_guard_active` (SATcontrol.ino:5553).

**MQTT `control_mode`** accepts only `off`, which switches SAT off. Any other value is ignored and narrated (SATcontrol.ino:5041-5055).

<a id="s8-edge-cases"></a>

### Edge cases

1. A boiler fault during a DHW draw is not acted on by the fault stop until the draw ends, because the DHW branch returns first (SATcontrol.ino:9238-9269, SATcontrol.ino:9327). Follows from the code, not run.
2. The MQTT fallback needs a connection since boot (SATcontrol.ino:8778-8781).
3. A chosen maximum flow setpoint is not limited by the global maximum or the heat pump cap (SATcontrol.ino:373, SATcontrol.ino:384, SATcontrol.ino:444).
4. An Immergas boiler detected automatically gets no `TP=` write (SATcontrol.ino:274-277).
5. A frost guard that is active when SAT takes over stays active and sends no `CS=0`; SAT sends the 30 C when it asks for no heat itself (`satFrostGuardDecide()`, TASK-3780).
6. With SAT enabled and the OpenTherm link lost, the frost guard sends nothing and is not shown as on; it keeps its state for when the link is back (tests/test_sat_frost_sat_on_3780.py).
7. Detection takes the first table entry with the MemberID, so ID 4 gives Atag and ID 27 gives Immergas. A Geminox detected automatically therefore gets neither the 10 percent minimum modulation nor the no-relative-modulation flag; the user has to select it (SATcontrol.ino:282-297, SATcontrol.ino:218-238).

<a id="s8-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

- A setter for `fMaxSetpoint` (the global maximum): not found in the code. The name `SATmaxsetpoint` writes the user maximum flow setpoint instead (settingStuff.ino:1475).
- An MQTT SAT command for the heating source or the heat pump cycle length: not found in the MQTT command table (MQTTstuff.ino:758-851). Both exist as persisted settings (settingStuff.ino:408-409).
- A code path that sets the fallback reason "thermostat lost": not found (SATtypes.h:61, SATcontrol.ino:8787).
- What the PIC or the boiler does with a command after receiving it is outside this source tree and is not described here.
- None of the timelines in this section was verified on a device for this document.

---

<a id="s9"></a>

## Interfaces and features not covered above (OTGW firmware)

Source: OTGW-firmware at commit 3e6b7e4b6 (2.0.0-beta.895). Bare file names are relative to `src/OTGW-firmware/`. This section describes what the firmware does, not what it should do.

<a id="s9-purpose"></a>

### Purpose

This section describes the parts of SAT that feed it or expose it: the Bluetooth sensors, the weather fetch, the learned thermal drop, the power and energy figures, curve markers, simulation events, the REST routes, the MQTT topics, Home Assistant discovery and persisted files. The control behaviour itself is in the sections above.

<a id="s9-inputs"></a>

### Inputs

| Input | Source | Citation |
|---|---|---|
| Bluetooth sensor adverts | ATC (service 0x181A), BTHome (0xFCD2), Xiaomi MiBeacon (0xFE95) | SATble.ino:474-521 |
| Weather | Open-Meteo over plain HTTP, for the coordinates of the general location setting | SATweather.ino:94-107, SATweather.ino:472-473 |
| Area temperatures | MQTT, REST, a mapped DS18B20 or a mapped Bluetooth sensor | MQTTstuff.ino:1027-1036, restAPI.ino:1734-1751, sensors_ext.ino:515-518, SATble.ino:872-879 |
| External indoor, external outdoor, solar surplus | MQTT and REST | MQTTstuff.ino:762-763, MQTTstuff.ino:768, restAPI.ino:1454-1500 |

<a id="s9-behaviour-step-by-step-in-time-order"></a>

### Behaviour (step by step, in time order)

#### A. Bluetooth room sensors

The scanner runs from the main loop, separate from the control loop (OTGW-firmware.ino:1450-1452).

1. **Gate.** Bluetooth is active only when the setting is on and the board has PSRAM (SATble.ino:630-632). The stored risk acknowledgement does not open this gate (SATble.ino:629-632; ADR-257).
2. **At boot**, SAT initialisation calls the start routine directly; it returns when Bluetooth is not active or not needed, and this path has no free-heap check (SATcontrol.ino:7134, SATble.ino:668-676).
3. **Start only when used** (ADR-365). The stack starts when a pinned sensor exists, an area is mapped to a Bluetooth address, a roster slot has a label or a bindkey, or a search was requested (SATble.ino:638-648, SATble.ino:713-716).
4. **Late start.** When not yet started, each loop pass checks the need. This start waits until at least 72000 bytes of heap are free and retries every 60 s (SATble.ino:654-655, SATble.ino:752-766). If the Bluetooth stack itself fails to start, it is not tried again until a restart (SATble.ino:670-676).
5. **Scan.** Passive and continuous, interval 160 ms with an 80 ms window (SATble.ino:680-694, ADR-151).
6. **Decoding, per advert.** ATC first, then BTHome, then MiBeacon (SATble.ino:474-521). An encrypted MiBeacon is decoded only when its sensor is in the roster with a bindkey (SATble.ino:502-516, ADR-154). An advert that none of the three decodes is counted and dropped (SATble.ino:523-527).
7. **Roster.** A sensor takes its existing slot or the first empty one. With all slots taken it is counted and ignored (SATble.ino:441-454, SATble.ino:549-554). With the ingest name filter on, a new sensor whose advertised name does not start with the prefix is not admitted; a sensor without a name is admitted (SATble.ino:425-431, SATble.ino:569-572). The roster holds 8 sensors (SATtypes.h:543).
8. **Processing pass**, every `SATbleinterval` seconds: store the slot count if it changed, remove slots whose name no longer matches the ingest filter (the pinned sensor is kept), then update the SAT state (SATble.ino:774-822, SATble.ino:728-746).
9. **Freshness.** A sensor not heard for more than 5 minutes is skipped (SATble.ino:42, SATble.ino:854-861).
10. **Areas.** Every fresh sensor mapped to an area writes its temperature to that area (SATble.ino:872-879).
11. **Which sensor drives SAT.** The pinned sensor when it is fresh. Otherwise, with a pin set and failover on, the first fresh sensor that is assigned to an area (and has a temperature). Otherwise none. There is no automatic selection without a pin (SATble.ino:895-919; ADR-293).
12. **Result.** Temperature, humidity, battery and signal go into the SAT state with the time the advert was received (SATble.ino:925-930). The room source selection treats a value older than 5 minutes as stale and takes the next source (SATcontrol.ino:2936-2945).
13. **Forget** removes the slot, its label and bindkey (and the pin, when it was the pinned sensor), and clears the Home Assistant discovery of the selected sensor if it was published (SATble.ino:1247-1289).

#### B. Weather

Also run from the main loop, also while SAT is off (OTGW-firmware.ino:1453, SATweather.ino:626-629).

1. A finished fetch is applied first, even when the feature was switched off meanwhile (SATweather.ino:626-629).
2. A changed location asks for a fetch 5 s later (SATweather.ino:613-634). The waits of items 3 and 4 still apply to it (SATweather.ino:637-654).
3. Nothing is fetched in the first 300 s after boot (SATweather.ino:28, SATweather.ino:637).
4. No fetch while the boiler's outside temperature (MsgID 27) is non-zero and has more than 10 minutes of validity left (SATweather.ino:644, SATcontrol.ino:3276-3281).
5. Until the first successful fetch: retry after 60 s, doubling, capped at the poll interval (SATweather.ino:29, SATweather.ino:561-571, SATweather.ino:665-673).
6. After that: every `SATweatherinterval`, 900 to 3600 s (SATweather.ino:674-676, settingStuff.ino:1531-1535).
7. A request starts only when weather is enabled, coordinates are not 0,0, no fetch is running and the heap is not critical. A worker task runs the HTTP request (SATweather.ino:479-504, SATweather.ino:387-446).
8. A failed fetch increments an error counter and keeps the old values. A good one marks the data valid and stamps it (SATweather.ino:507-534).

The setting is off by default (SATtypes.h:613-615).

#### C. Thermal drop learning and room estimate

1. Learning runs while SAT is enabled, only when the previous pass controlled the boiler (SATcontrol.ino:8474, SATcontrol.ino:8516-8520, SATcontrol.ino:8906-8907).
2. A decay period needs flame off, a valid room and outdoor temperature, fireplace mode off and an indoor-outdoor difference of at least 2 °C (SATcontrol.ino:8524-8538, SATcontrol.ino:161).
3. Every 5 minutes, a drop of at least 0.05 °C gives a sample; samples from 0.005 to 0.3 are averaged with weight 0.1 (SATcontrol.ino:8541-8555, SATcontrol.ino:158, SATcontrol.ino:162-165).
4. The model is valid after 24 h of accumulated samples (SATcontrol.ino:8558-8561, SATcontrol.ino:160). The coefficient is saved at most hourly, not in simulation (SATcontrol.ino:8564-8570, SATcontrol.ino:159). Simulation learns on a separate copy (SATcontrol.ino:8503-8511).
5. In MQTT fallback, when no other room source delivers, a thermostat room temperature that exists but is outside -10 to 50 °C is replaced by an estimate from a known earlier value, clamped to 5 to 35 °C (SATcontrol.ino:2999-3003, SATcontrol.ino:8596-8610, SATcontrol.ino:166-167).
6. The learning pass reads that same room value, finds it valid and stores it as the last known value with the current time (SATcontrol.ino:8478-8487). The estimate therefore continues step by step from its own previous value.

#### D. Boiler power, energy and limits from MsgID 15

1. **Range.** Maximum: MsgID 15 capacity, else a typed setting other than 24 kW, else the 24 kW estimate. Minimum: MsgID 15 percentage (of the reported capacity, or of the capacity setting when none is reported), else the typed minimum, else 20 % of the maximum; never above the maximum (SATcontrol.ino:5204-5232).
2. **Sync into settings**, on each pass, also while SAT is off (SATcontrol.ino:8905). One look per minute of uptime. After 3 equal non-zero readings, a capacity or minimum that differs by at least 0.5 kW overwrites the setting (a stored minimum of 0 is always filled in, SATcontrol.ino:5278); after such a write there is no further look for 60 minutes (SATcontrol.ino:5239-5286). Both are capped at 100 kW (SATcontrol.ino:5242, SATcontrol.ino:5269, SATcontrol.ino:5277).
3. **Current power** is 0 with the flame off. Otherwise it is minimum plus relative modulation times the range; during hot water the DHW capacity replaces the maximum when set (SATcontrol.ino:6632-6651). In simulation it is simulated modulation times the boiler capacity and no energy is counted (SATcontrol.ino:6638-6659).
4. **Energy** is power times elapsed time; gaps of 1 h or more are not counted (SATcontrol.ino:6662-6669). With a rated input power set, an estimated input energy is also counted: power divided by efficiency, capped at the rated value (SATcontrol.ino:6674-6688).
5. **Saving.** The energy total hourly; the estimate at each 0.1 kWh boundary, not on the hourly timer (SATcontrol.ino:6609-6619, SATcontrol.ino:4494). Both are also saved when SAT is disabled, and written back from memory after a filesystem update when SAT state was loaded before the write (SATcontrol.ino:4680-4681, SATcontrol.ino:4570-4576, OTGW-ModUpdateServer-esp32.h:921). When SAT is not active the current power is 0 and the integration restarts (SATcontrol.ino:6624-6630).

#### E. Curve markers and sensor-area mapping

- Markers are reference points (outdoor temperature, flow temperature, label) stored on the device; at most 20, in at most 2560 bytes (satMarkers.ino:25-28, restAPI.ino:1937-1994). Changes are made in a RAM copy and written by the loop through a temporary file (satMarkers.ino:193-206, satMarkers.ino:236-242).
- The sensor-area mapping assigns one DS18B20 address or Bluetooth address to each of 4 areas (restAPI.ino:1999-2064). A mapped DS18B20 reading is routed to its area in the sensor poll (sensors_ext.ino:515-518).

#### F. Simulation events and test hook

Events are accepted only while simulation is on, default duration 600 s (SATcontrol.ino:8382-8384, restAPI.ino:1512-1515).

| Event | Effect of `value` | Citation |
|---|---|---|
| `window_open` | heat loss multiplier, default 3, 1 to 20 | SATcontrol.ino:8386-8396 |
| `solar_gain` | °C per minute, default 0.5, 0 to 5 | SATcontrol.ino:8398-8408 |
| `sensor_noise` | amplitude in °C, 0 or absent means 0.5, at most 5; a negative value switches it off | SATcontrol.ino:8410-8426 |
| `sensor_dropout` | value 0 with duration 0 switches it off | SATcontrol.ino:8428-8439 |
| `dhw_demand` | hot-water draw, default 120 s; value 0 with duration 0 switches it off | SATcontrol.ino:8448-8462, SATcontrol.ino:210 |
| `tune_hour` | length in seconds of a self-tune hour, 60 to 3600 (1 to 59 become 60); 0, a negative value or over 3600 restores 3600; the tuner is restarted | SATcontrol.ino:8441-8446, SATcontrol.ino:8090-8105 |

`POST sat/force-boiler` makes SAT treat a boiler as present, for testing (restAPI.ino:1340-1359, SATcontrol.ino:3550-3552, SATcontrol.ino:3569-3573; ADR-162). A real boiler frame during simulation switches simulation off and saves that (SATcontrol.ino:3580-3620).

#### G. REST API (`/api/v2/sat`)

Every route checks HTTP authentication (restAPI.ino:1317-1319).

| Route | Behaviour | Citation |
|---|---|---|
| `GET` root or `status` | status JSON; 503 when the largest free block is under 6144 bytes. `?detail=full` gives the health JSON, which has no such check | restAPI.ino:1321-1338, restAPI.ino:1174, SATcontrol.ino:5362, SATcontrol.ino:5347 |
| `target` | 5 to 30 °C; a value equal to a preset activates that preset | restAPI.ino:1439-1453, SATcontrol.ino:4225-4236 |
| `externaltemp`, `externaloutdoor` | external indoor and outdoor temperature, over -50 and under 100 | restAPI.ino:1454-1483, SATcontrol.ino:3633, SATcontrol.ino:3760 |
| `pvsurplus` | 0 to 50000 W | restAPI.ino:1486-1500 |
| `enable`, `preset`, `window`, `mode` | enabling also clears a safety trip; `mode` acts only on `off` and answers ok for other values (ADR-305) | restAPI.ino:1542-1586, restAPI.ino:1693-1705, SATcontrol.ino:4259-4267, SATcontrol.ino:5041-5055 |
| `reset_integral` | requests a reset of the PID terms and the zone integrals, applied by the control loop | restAPI.ino:1531-1535, SATcontrol.ino:3939-3951, SATcontrol.ino:9059 |
| `flush` | resets the PID, saves the zeroed state and empties the cycle window | restAPI.ino:1536-1540, SATcontrol.ino:5010-5017 |
| `area/<0-3>` | area temperature | restAPI.ino:1734-1751 |
| `settings/<name>` | writes one setting by its MQTT-style name; 404 for an unknown name, 400 for a missing or refused value, 409 for switching simulation on while a boiler is present | restAPI.ino:1753-1785, restAPI.ino:1809-1815, restAPI.ino:1850-1857, restAPI.ino:1925-1927 |
| `sim/event` | section F; 409 when simulation is off | restAPI.ino:1506-1529 |
| `weather`, `weather/needs-setup` | weather JSON; needs setup after 300 s without MsgID 27 value and without weather data | restAPI.ino:1706-1732 |
| `ble/roster` | GET, PUT or POST, DELETE by `idx` 0 to 7; the bindkey can be written but is read only as `has_bindkey` (ADR-161) | restAPI.ino:1361-1434 |
| `ble/discovery`, `select`, `label`, `forget`, `bindkey`, `rescan` | `select`, `label` and `forget` give 404 for a MAC not in the roster; `bindkey` adds an unknown sensor, 507 when the roster is full | restAPI.ino:1596-1687 |
| `markers` | GET, POST (outside -15 to 25, flow 10 to 90), DELETE `<id>`; 409 at 20, 503 when busy | restAPI.ino:1937-1994 |
| `sensor-areas` | GET, or PATCH, POST, PUT with `area` and `sensor` (16 hex, MAC or empty) | restAPI.ino:1999-2064 |

The `settings/<name>` route does not accept every MQTT command name: for example `zone_count`, `zone_timeout_s`, `solar_min_elevation`, `flush_threshold_h`, `weather_lat` and `pv_boost_threshold_w` exist over MQTT (MQTTstuff.ino:836-843) but have no branch in the route chain, which ends at restAPI.ino:1920-1927.

Outside commands are covered with the thermostat sync section; in short, while SAT is enabled `CS=`, `CH=`, `C2=`, `MM=`, `H2=`, `TT=` and `TC=` are refused and counted (OTGW-firmware.h:541-550, SATcontrol.ino:5062-5070; ADR-380), and dropped port 25238 lines are counted (SATcontrol.ino:5077-5081; ADR-217). "Enabled" includes MQTT fallback (SATcontrol.ino:4615-4618).

#### H. MQTT commands

Commands arrive as `sat/<name>` under the command topic tree; `sat/area/<0-3>` and `sat/zone/<n>/room_temp|setpoint` have their own handling, and an unknown name is only logged (MQTTstuff.ino:1003-1054). The names are one table (MQTTstuff.ino:758-850). `climate_target` sets the SAT target while SAT is enabled and sends `TT=` otherwise (MQTTstuff.ino:682-698; ADR-248). `valves_open` is true for `true`, `1` or `open` (MQTTstuff.ino:737-741).

| Command names | Effect or setting written | Citation |
|---|---|---|
| `target`, `climate_target` | SAT target (see above) | MQTTstuff.ino:760-761 |
| `indoor_temp`, `outdoor_temp`, `pv_surplus_w`, `sun_elevation` | external inputs | MQTTstuff.ino:762-774 |
| `enabled`, `control_mode`, `preset`, `heating_mode` | own handlers | MQTTstuff.ino:770-773 |
| `window`, `valves_open`, `reset_integral`, `flush` | own handlers | MQTTstuff.ino:775-778 |
| `pwm_switch_margin`, `heating_system`, `room_source`, `manufacturer`, `max_modulation` | the setting of the same meaning | MQTTstuff.ino:781-785 |
| `dhw_setpoint`, `max_setpoint`, `min_start_setpoint`, `dhw_enabled`, `dhw_enable`, `interval`, `push_setpoint`, `flame_off_offset` | settings | MQTTstuff.ino:786-793 |
| `overshoot_protection`, `follow_thermostat`, `curve_self_tune`, `fireplace_mode`, `mqtt_fallback`, `external_temp`, `flow_offset` | settings | MQTTstuff.ino:794-800 |
| `summer_simmer`, `summer_threshold`, `summer_min_hours`, `simulation` | settings | MQTTstuff.ino:801-804 |
| `ble_enable`, `ble_failover`, `ble_mac`, `ble_interval`, `preset_sync`, `preset_sync_topic` | settings | MQTTstuff.ino:805-810 |
| `multi_area`, `multi_area_count`, `heating_curve_coeff`, `mod_sup_delay`, `mod_sup_offset` | settings | MQTTstuff.ino:811-815 |
| `boiler_capacity`, `dhw_capacity`, `boiler_min_power`, `target_temp_step`, `min_pressure`, `max_pressure`, `max_pressure_drop` | settings | MQTTstuff.ino:816-822 |
| `preset_comfort`, `preset_eco`, `preset_away`, `preset_sleep`, `preset_activity`, `preset_home` | preset temperatures | MQTTstuff.ino:823-828 |
| `solar_gain`, `window_detection`, `sensor_max_age`, `error_monitoring`, `cycles_per_hour`, `valve_offset`, `solar_freeze_integral` | settings | MQTTstuff.ino:829-835 |
| `zone_count`, `weather_lat`, `weather_lon`, `zone_timeout_s`, `solar_min_elevation`, `flush_threshold_h` | settings | MQTTstuff.ino:836-841 |
| `pv_boost_enabled`, `pv_boost_threshold_w`, `pv_boost_hold_s`, `pv_boost_delta_c`, `pv_boost_max_indoor_c`, `pv_boost_max_duration_min`, `pv_surplus_max_age` | solar surplus boost settings | MQTTstuff.ino:769, MQTTstuff.ino:843-848 |

Settings not listed with a range elsewhere (value is clamped to the range):

| Setting | Range | Citation |
|---|---|---|
| Target temperature, curve coefficient | 5 to 30 °C, 0.1 to 5.0 | settingStuff.ino:1443, settingStuff.ino:1452 |
| Preset comfort, eco, away | 15 to 28, 10 to 22, 5 to 18 °C | settingStuff.ino:1461-1463 |
| Preset sleep, activity, home | 5 to 25, 5 to 20, 10 to 25 °C | settingStuff.ino:1464-1466 |
| Solar boost threshold, hold, rise | 100 to 10000 W, 30 to 600 s, 0.5 to 5 °C | settingStuff.ino:1617-1619 |
| Solar boost indoor ceiling, maximum duration | 18 to 28 °C, 30 to 1440 min | settingStuff.ino:1620-1621 |
| Bluetooth interval | 10 to 300 s (default 30) | settingStuff.ino:1634, SATtypes.h:687 |
| Bluetooth failover | off by default | SATtypes.h:683 |
| Bluetooth name prefix, ingest filter | empty, off | SATtypes.h:695-696 |

#### I. MQTT publishing

1. **Core state** is evaluated on every control pass while MQTT is connected, also with SAT off, and sent on change or heartbeat: enabled, active, mode, control mode, preset, room source and the fault flags, retained (SATcontrol.ino:5785-5822, SATcontrol.ino:8913). `mode` is `off` when SAT is disabled or tripped (SATcontrol.ino:5812-5815).
2. **Climate bridge**, `sat/climate_target` and `sat/climate_current`, retained: SAT values while SAT is enabled, else the thermostat's `TrSet` and `Tr`, repeated every 300 s (SATcontrol.ino:5875-5898, OTGW-Core.ino:2584; ADR-248).
3. **The full set** is sent only while SAT is enabled and MQTT is connected (SATcontrol.ino:5909-5918). This includes the weather and Bluetooth topics (SATcontrol.ino:6551-6555).
4. **Enabled but not controlling:** the settings echo alone is published, again after a setting change and after a reconnect (at most once a minute) (SATcontrol.ino:6579-6600).
5. **When a value is sent:** first time, a change of at least its tolerance, a heartbeat of 7 to 11 minutes (the first one after the first send falls anywhere in 0 to 11 minutes), or after Home Assistant came back (SATmqttPublish.cpp:104-121, SATmqttPublish.h:57-77, SATmqttPublish.h:143-158; ADR-111).
6. **Back-pressure.** With more than 24 messages in the outbox, or when the shared pacer refuses, the topic is skipped and retried in a later pass; after 5 s of pacer refusals one topic per 500 ms goes through anyway, while the older gate is open (SATmqttPublish.cpp:71-94, SATmqttPublish.h:112, SATmqttPublish.h:89, SATcontrol.ino:6558; ADR-265).
7. **JSON attribute topics:** `sat/pid_attributes`, `sat/cycle_attributes`, `sat/curve_recommendation_attributes`, `sat/curve_tune/steps/history` and `sat/climate_attributes` (SATcontrol.ino:6024, SATcontrol.ino:6068, SATcontrol.ino:6207, SATcontrol.ino:6241, SATcontrol.ino:6546).
8. `sat/heating_curve_coeff` is published with 1 decimal and a tolerance of 0.1, so a self-tune step of 0.05 is not by itself sent at once (SATcontrol.ino:6461, SATmqttPublish.h:144).

**Further topic groups** (all under `sat/`; the table is not a complete list, other topics are named in the sections above or not listed):

| Topics | Meaning | Retained | Citation |
|---|---|---|---|
| `safety_tripped`, `external_temp_enable`, `simulation_available` | core state | yes | SATcontrol.ino:5791-5807 |
| `room_temp`, `outside_temp`; `room_temp_source`, `outside_src` | values used; their sources | no; yes | SATcontrol.ino:6105-6110 |
| `pv_surplus_w`, `pv_surplus_valid`, `pv_boost_active`, `pv_boost_applied_c` | solar surplus state | yes | SATcontrol.ino:6156-6159 |
| `pv_boost_enabled`, `pv_boost_threshold_w`, `pv_boost_hold_s`, `pv_boost_delta_c`, `pv_boost_max_indoor_c`, `pv_boost_max_duration_min`, `pv_surplus_max_age` | solar surplus settings | yes | SATcontrol.ino:6163-6169 |
| `curve_tune/window_hours`, `last_decision`, `last_reason`, `steps/count`, `steps/run`, `steps/sign_flips`, `steps/confidence` | self-tune progress (all under `curve_tune/`) | no | SATcontrol.ino:6222-6236 |
| `power`, `energy_total`, `energy_estimated_kwh` | power and energy; the estimate only with a rated input set | no, yes, yes | SATcontrol.ino:6257-6262 |
| `thermal_coeff`, `thermal_drop_rate`, `thermal_model_valid`, `estimated_room` | thermal learning | coefficient and validity yes | SATcontrol.ino:6267-6270 |
| `sim/last_cmd` | last command blocked in simulation | no | SATcontrol.ino:6292-6293 |
| `sensor_max_age`, `error_monitoring`, `cycles_per_hour`, `valve_offset` | settings echo | yes | SATcontrol.ino:6299-6304 |
| `area/0` to `area/3` | area temperatures, with multi-area on | no | SATcontrol.ino:6313-6319 |
| `flame_off_offset`, `min_start_setpoint`, `flow_offset`, `mod_sup_delay`, `mod_sup_offset`, `boiler_capacity`, `dhw_capacity`, `boiler_min_power`, `boiler_rated_kw`, `boiler_efficiency`, `summer_threshold`, `target_temp_step` | settings echo | yes | SATcontrol.ino:6464-6475 |
| `weather_lat`, `weather_lon`, `preset_comfort`, `preset_eco`, `preset_away`, `preset_sleep`, `preset_activity`, `preset_home`, `heating_system`, `manufacturer_id` | settings echo | yes | SATcontrol.ino:6480-6489 |
| `multi_area_enable`, `simulation_enable`, `overshoot_protection_enable`, `push_setpoint_enable`, `follow_thermostat_enable`, `curve_self_tune_enable`, `fireplace_mode`, `preset_sync_enable` | switch states | yes | SATcontrol.ino:6493-6501 |
| `weather/temperature`, `apparent_temp`, `humidity`, `wind_speed`, `cloud_cover`, `wind_direction`, `wind_gusts`, `pressure_msl`, `precipitation`, `rain`, `snowfall`, `weather_code`, `is_day` | weather values (all under `weather/`); only with weather enabled and valid data | no | SATweather.ino:767-768, SATweather.ino:783-799 |

**Bluetooth topics.** Flat `sat/ble_temp`, `ble_humidity`, `ble_sensor_rssi`, `ble_battery` (when valid), `ble_sensor_count` and `ble_temp_valid`; per-sensor topics and discovery only for the pinned sensor while it is fresh (SATble.ino:954-1030). The per-sensor Home Assistant entities expire when values stop (ADR-303, MQTTstuff.ino:4168).

#### J. Home Assistant discovery

- Switches: solar gain, summer simmer, external temperature, multi-area, follow thermostat, simulation (unavailable while a boiler answers, ADR-255), window detection, push setpoint, preset sync, DHW enabled, DHW enable, overshoot protection, curve self-tune, fireplace mode and SAT enabled (MQTTHaDiscovery.cpp:3505-3596).
- Selects: preset and heating system (MQTTHaDiscovery.cpp:3637-3648).
- One publication step sends these switches, the selects and the numbers for maximum flow setpoint and maximum relative modulation; the DHW enable switch only when the boiler's MsgID 3 reports the feature; it also clears retired entities (MQTTstuff.ino:3808-3833). SAT sensor entities are not listed in this section.
- Zone entities `active`, `output` and `error` per configured or recently fed zone (MQTTstuff.ino:3490-3497, SATcontrol.ino:3962-3975), followed by the solar surplus boost entities: the switch and five numbers always, the three telemetry entities only with the boost enabled (MQTTstuff.ino:3500-3505, MQTTstuff.ino:3619-3632).
- The heating system select offers `0` to `3` (MQTTHaDiscovery.cpp:3604-3660), while the setting is limited to 0 to 2 (settingStuff.ino:1430).

#### K. Status JSON and web page

The status JSON is built from a copy of the state taken at the start of the request (SATcontrol.ino:5349-5368). Besides scalar fields it carries `zones`, `pwm_phases` and `curve_tune` (SATcontrol.ino:5185, SATcontrol.ino:5481, SATcontrol.ino:5594-5601). The SAT page of the web interface polls it every 5 s while visible (data/v2.js:8721) and writes through the REST routes above (data/v2.js:8730-8733).

#### L. Other behaviour

- While SAT simulation or the OpenTherm simulation is on, commands are not sent to the boiler bus; in SAT simulation the last ones are remembered (SATcontrol.ino:3499-3519).
- SAT status lines for the web page go through a ring buffer; when full the oldest is dropped and a "lines dropped" line follows (SATcontrol.ino:57-66, SATcontrol.ino:73-86, SATcontrol.ino:91-105).
- The monitor graph history stores the room temperature SAT uses, while SAT is on (graphHistoryStuff.ino:68, SATcontrol.ino:3020-3023; ADR-291, ADR-256).

<a id="s9-formulas"></a>

### Formulas

- Current power (kW) = `min + (modulation / 100) * (max - min)` (SATcontrol.ino:6650).
- Room estimate = `last - coefficient * (last - outdoor) * hours`, clamped (SATcontrol.ino:8598-8607).
- Thermal sample = `drop per hour / (room - outdoor)` (SATcontrol.ino:8548-8549).

<a id="s9-constants-and-defaults"></a>

### Constants and defaults

| Name | Value | Citation |
|---|---|---|
| Bluetooth stale limit | 300 s | SATble.ino:42 |
| Bluetooth late-start heap, retry | 72000 B, 60 s | SATble.ino:654-655 |
| Weather start delay, first retry | 300 s, 60 s | SATweather.ino:28-29 |
| Weather interval | 900 to 3600 s | settingStuff.ino:1534 |
| Outdoor and room limits for thermal learning | -40 to 50 °C, -10 to 50 °C | SATcontrol.ino:8480-8481 |
| Energy save | 3600 s | SATcontrol.ino:4494 |
| External sensor and solar surplus maximum age setting | 60 to 86400 s each | settingStuff.ino:1582-1590 |
| Zone count, zone timeout | 0 to 4, 30 to 3600 s | settingStuff.ino:1598-1602 |
| Control interval | 10 to 300 s | settingStuff.ino:1456-1458 |

<a id="s9-state-kept-between-passes"></a>

### State kept between passes

Persisted files of SAT: preset, PID state, PWM flag, energy, estimated energy, self-tune window, self-tune step history and curve recommendation (SATcontrol.ino:2310, SATcontrol.ino:4297, SATcontrol.ino:4422, SATcontrol.ino:4489, SATcontrol.ino:4524, SATcontrol.ino:8017, SATcontrol.ino:8040, SATcycles.ino:300), plus the markers file (satMarkers.ino:27). The cycle window is kept in memory only; a flush removes the file an older version may have left (SATcycles.ino:1749-1758). A filesystem update carries the files listed here over to the new image, each up to a size limit (OTGW-ModUpdateServer-esp32.h:1008-1021). The Bluetooth roster, pin and bindkeys are settings (SATble.ino:1179, SATble.ino:1200, SATble.ino:1235-1239).

<a id="s9-outputs-to-the-boiler-to-monitoring"></a>

### Outputs (to the boiler, to monitoring)

The features in this section that themselves build a boiler command are `TT=` from `climate_target` while SAT is off (MQTTstuff.ino:691-697) and `HW=0` or `HW=1` when the DHW enable setting changes and MsgID 3 reports the feature (settingStuff.ino:1486-1488). Other inputs listed here (target, preset, window, enable and so on) reach the boiler through the control behaviour in the sections above. Monitoring outputs are in sections G to K.

<a id="s9-edge-cases"></a>

### Edge cases

- Bluetooth off, or a board without PSRAM: no scan and no Bluetooth topics (SATble.ino:750-752, SATble.ino:956-957).
- A pinned sensor that goes silent with failover off leaves SAT without a Bluetooth value; the room source order moves on (SATble.ino:911-918, SATcontrol.ino:2990-2993).
- The room estimate applies to a thermostat value that exists but is out of range. A never seen or stale thermostat value is NaN, which does not satisfy that test, so with no other source SAT reports no room temperature (SATcontrol.ino:2989-3013).

<a id="s9-not-found-in-the-code-unclear"></a>

### Not found in the code / unclear

- A way to have Bluetooth select a sensor without a pin: not found in the code; an area assignment only matters for failover when a pin is set (SATble.ino:895-919).
- A reader of the stored Bluetooth risk acknowledgement that changes behaviour: not found; it is only stored and reported (SATble.ino:629, SATble.ino:1120, settingStuff.ino:1626).

---

<a id="appendix-verification"></a>

*The line numbers in the record below belong to the older commit `d3cffb7c4` that added it, not to `3e6b7e4b6`.*

## Missing-return start-up: verification record and comparison with the OpenTherm specification (TASK-1412.12, LL-018)

**Status:** host-verified on the real code; the physical ignition on both transports is NOT verified (bench item, TASK-1412.21). The specification of the behaviour is not repeated here: it is in the Sergeant D entries below and in the code they are cited against.

### Recorded interpretation of entry 45 and Q40 (read before the tests were written)

| What | Where it is recorded | Code |
|---|---|---|
| "No return temperature" = the boiler answered Unknown-DataID to MsgID 28, provisionally ("for now", Q40 B) | `sergeant-d-corrections.md` entry 84 | `satNoReturnTemp()` SATcontrol.ino:2552 |
| A valid board sensor ('R') counts as a return: no flood, thermo-nova hold | entry 135 | `satReturnFresh()` + `picBoardTretValid()` |
| Start-up hold for such a boiler = flow + 18 (not return + 18) for 20 s, then suppression flow - 1; replaces entry 45's "flow-based suppression from the start" | entry 149 | `satPwmFlameOffHold()` :1143 |
| The CS / PM=25 flood (CS at t = 0, 2, 4 ..., PM=25 at t = 1, 3, 5 ...) runs inside those 20 s, from every CH flame off-to-on | entries 45, 142, 151 | `satNoReturnFloodOnFlameEdge/Step()` :1743, :1753 |
| MI=500 on PIC boards only, once, when the firmware knows there is no return temperature (or the Ideal/Intergas/Nefit quirk) | entry 141 | `satMiStep()` :1796 |
| Return invalid or absent for 5 minutes counts as no return | entry 217 (QD-5 A) | `satReturnMissingLong()` :2504 |
| Flow older than 60 s, Data-Invalid or Unknown-DataID counts as missing | entries 218, 241 | `satFlowFeedClass()`, `SAT_FLOW_VALID_MS` :2472 |

Our implementation choices that are NOT recorded decisions (Conf-1371, `open-questions.md` row, still "queued, not asked"): (a) the Unknown-DataID verdict counts only when a boiler frame of THIS boot confirmed it (entry 84 says the persisted verdict survives a restart); (b) a board-sensor reading is valid for 5 minutes; (c) MI=500 waits 300 s of uninterrupted no-return (entry 141 says "once the firmware knows"). In the boot window before a boiler answer the hold is the cold-setpoint floor (28.2 C in the test), not return + 18 and not flow + 18; the tests pin that as current behaviour, not as an approved one.

### What the host tests execute (tests/test_sat_no_return_startup.py, LL-018c..LL-018j)

The measurement validity (SATboilerFeed.h, the processOT feed hook), the PWM hold, the flood and `satMiStep()` run as one program fed by modelled boiler frames. Mutating `satNoReturnTemp()` (no 5-minute path), `satMiStep()` (no PIC check), the flood arming (no no-return check) or the return window (30 s instead of 300 s) turns it red.

### Sample age and ignition sequence against the OpenTherm v4.2 specification

| Specification (docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md) | What it says | What the model and the code show |
|---|---|---|
| section 4.3.1, lines 1088-1116 | slave answers in 20..400 ms; the master waits MWT = 100 ms between conversations and communicates at least every MCI = 1 s (1.15 s max) | The model answers a PM=25 300 ms after the command. With the answer, the flow sample behind each flood CS is 100-700 ms old (the first CS of the flood: up to the thermostat poll interval, 4.0 s in the run, entry 241 field data: median 5.0 s, p95 6.9 s). Without an answer inside the flood the sample behind a CS is 0.1-4.1 s old. |
| section 4.4.1, lines 1201-1225 | Read-Data is answered by Read-Ack, Data-Invalid (known, value not available) or Unknown-DataID (not implemented) | Matches the three feed events of `SatFeedEvent`; Data-Invalid keeps the last valid sample until the window ends (entry 217), Unknown-DataID is `Unsupported` at once. |
| IDs 25 and 28, lines 1880, 1883 | both read-only f8.8 (-40..127 C); the specification does not make them mandatory | A boiler need not implement 28, which is the premise of entries 45 and 84. |
| section 5.3.1, lines 1583-1588 and bit 3 "Flame status", line 1446 | MsgID 0 is mandatory and carries the flame bit | The flame edge that arms the flood comes from this bit (`satIsFlameOn()`). |
| (not in the specification) | nothing about ignition timing, a boiler's anti-cycle delay, how fresh a read must be, or a priority read | The 2-3 s guidance (entry 23) and the anti-cycle lockout are not specified by OpenTherm; they cannot be checked against it. In the lockout case the tests only prove that SAT waits (hold clamped to the effective maximum, no PM=25 and no flood before the flame, flood armed by the flame edge, 20 s counted from it). |

### Transports, proven separately

- **PIC:** `PM=25` and `MI=500` are commands in the PIC queue (`addCommandToQueue()`); the PIC keeps ONE priority message, so SAT skips PM=25 while another PM= is pending (`pmChainBusy()`, OTGW-Core.ino:4342; tests LL-018g, incl. the TASK-1572 priority-slot tests of tests/test_pic_pm_chain.py). MI=500 is sent once, after 5 minutes of no-return, never on OT-Direct.
- **OT-Direct:** there is no PIC; `PM=n` is the `PM` branch of the command handler (OTDirect.ino). It makes the schedule entry 16 intervals late, so it goes before every other value (or it enqueues a one-shot read for an ID that is not in the schedule). `scheduleMasterRequest()` sends one frame per turn, 1000 ms apart by default (ADR-378). With an empty command queue a `PM=25` takes the next turn. A status (MsgID 0) that is 3 s old goes first, by Robert's choice, and `PM=25` then takes the turn after it. Host test, not a measurement: 766 ms without and 1766 ms with a status before it (LL-018h, LL-018j). The queue and the table take turns, so a waiting command can add a turn. The specification sets no limit for one MsgID: its 1.15 s (section 4.3.1) is the longest time between any two frames.
- **Not provable on the host:** whether MI=500 changes anything in gateway mode (the OTGW documentation describes MI for stand-alone mode, entry 45), the real age of the MsgID 25 sample, the boiler's real anti-cycle delay, and physical ignition. A replay or a command echo ("CS: 58.0") shows that SAT asked, not that the burner lit. These stay bench items for TASK-1412.21 on a PIC board and on an OT-Direct board.

### Open items found by this verification

1. Conf-1371 (above) is still not asked of Sergeant D.
2. TASK-1384: enabling SAT at runtime does not start the boot PM chain (`pmChainStart()` is called only from `initSAT()`); MI=500 is covered because `satMiStep()` runs every pass. TASK-1384 AC2 (Sergeant D's OK) is not recorded. LL-018i.
3. OTD-PM25: closed. The order is part of ADR-378, which Robert accepted; it is a rule for sending, not for SAT control. LL-018j checks it.
4. The "Not found in the code" item 6 above ("No `PM=25` ... in the firmware") is stale since TASK-1371.
