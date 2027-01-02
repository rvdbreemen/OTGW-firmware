---
id: "ADR-354"
title: "OT engine runs in its own FreeRTOS task above loop and async_tcp, woken by the OpenTherm interrupts"
status: "Proposed"
date: "2026-12-18"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-123"
  - "ADR-241"
  - "ADR-300"
  - "ADR-330"
  - "ADR-355"
  - "ADR-356"
  - "ADR-378"
  - "ADR-242"
  - "ADR-376"
topics:
  - "opentherm"
  - "ot-direct"
  - "freertos-task"
  - "relay-latency"
aliases:
  - "OT engine task"
  - "OpenTherm task above loop"
  - "gateway 7 ms rule"
components:
  - "OT-Direct engine"
  - "OpenTherm scheduler and relay"
symbols:
  - "loopOTDirect"
  - "doBackgroundTasks"
  - "platformTaskCreatePinned"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-354 OT engine runs in its own FreeRTOS task above loop and async_tcp, woken by the OpenTherm interrupts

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

Terms: OT (OpenTherm), ISR (interrupt service routine), GPIO (general purpose input output pin), TX and RX (transmit and receive), MCI (master communication interval of the OpenTherm specification), CPU (central processing unit), RAM (random access memory), REST (representational state transfer, the web API), MQTT (message queuing telemetry transport), PIC (the microcontroller of the classic gateway), SAT (the smart autotune thermostat), WDT (watchdog timer), AC (acceptance criterion), API (application programming interface), ESP (the ESP32-S3 chip), IDF (the Espressif IoT development framework), IRAM (instruction RAM), KB (kilobyte), OTA (over the air update), OTGW (OpenTherm Gateway), RMT (remote control transceiver peripheral), TASK (the prefix of a backlog task id), TCP (transmission control protocol), TX (transmit).

On the OTGW32 the ESP32-S3 is the gateway: there is no PIC, so the OT engine (`loopOTDirect()`, the master scheduler, the thermostat relay and the answers held for the thermostat) runs inside the Arduino `loop()` task. Facts at origin/dev dbfc8b4c3 (2026-12-18), read and not run. Line numbers and numbers in this list are of that day; the state of today is in the next section:

- `loopOTDirect()` is called from `doBackgroundTasks()` on the loop task (`OTGW-firmware.ino:1150`). So the pace of the whole OT conversation is the pace of `loop()`: MQTT, telnet, SAT, the file system status and everything else share that turn. The bench unit .76 on beta.642 showed a loop gap watermark of 580 ms (OT timing analysis of 2026-12-17, section e, telnet banner "maxLoopGap 580 ms").
- Both OT interrupts (the GPTimer alarm of the TX and the GPIO edge interrupt of the RX) are most likely on core 1, next to the loop task and the async TCP task (`-DCONFIG_ASYNC_TCP_RUNNING_CORE=1`, `platformio.ini:71`); WiFi and the lwIP task run on core 0. The core of the OT interrupts follows from where they are registered and is assumed from IDF behaviour, not verified in the IDF source.
- The OpenTherm specification v4.2 asks a gateway to pass a message within 7 ms (p.27, 4.3.2) and the master to communicate at least every 1 s plus 15 % (p.26-27). The relay today is paced by the loop, not by those numbers; the library holds a slave answer for at least 50 ms (`RESPONSE_TIME`, `OpenTherm.cpp:531`), which keeps the thermostat answer inside its 20 to 400 ms window but does not meet the 7 ms rule. Whether a real boiler or thermostat complains is not known.
- There is precedent for a pinned task: the PIC serial task (`startPICSerialTask()`, `OTGW-Core.ino:944`, stack 4096, priority 1, ADR-123), `fsWriter` (stack 5120) and the telemetry task. The OTGW32 has no PSRAM, so a new task stack comes from internal RAM.

TASK-3521 removes the network gate in front of `loopOTDirect()`. That fixes a silence of about 60 s on WiFi loss, but not a loop that is slow for another reason (a long file system call, an MQTT publish, a REST burst).

## State on 2026-12-31

Read at origin/dev a078e99a6, not run. The numbers come from the build ledgers and from TASK-3522 and TASK-3920.

**What changed since the proposal**

- **The network no longer stops the engine** (TASK-3521). `runOTDirectEngine()` (`OTGW-firmware.ino:1276`) runs with the network (`:1332`), without it (`:1358`) and while the boot waits for a cable (`Ethernet.ino:734`). With WiFi refused for 205 s the longest gap was 1.139 s, with 0 stalls (beta.823, ledger of 2026-12-24).
- **The hardware makes the bits** (ADR-355, Accepted). The RMT peripheral times the edges of a frame, so the timing inside a frame no longer depends on a task or an interrupt per edge. The histogram that this ADR waited for is empty on such a line by design. Robert replaced it in TASK-3522 AC4 on 2026-12-22 ("A. Aanpassen aan RMT (Recommended)") by the frame count, the longest gap, the stalls and a measurement on the pin.
- **The gateway as master sends one frame per second** (ADR-378), where the limit is 1.15 s. A frame may therefore start at most 150 ms late.
- **What is left for this ADR is the time between frames and the time to pass a frame on,** not the shape of a frame.

**What was measured.** A stall is a gap of more than 1.15 s between the starts of two master frames. All runs are on an OTGW32 without PSRAM, as master, without a thermostat and without a boiler. The table mixes two message schedules: ADR-378 came in beta.897, so the beta.774 rows are from before it and the later rows from after it. Compare a row only with the rest row of the same schedule.

| Situation | Longest gap | Stalls | Source |
|---|---|---|---|
| Before ADR-378: rest, 10 windows of 60 s | 1.136 to 1.140 s | 0 | beta.774 |
| Before ADR-378: page reload every 10 s, 5 windows of 60 s | 1.216 s | 1 | beta.774 |
| Before ADR-378: setting saved every 10 s, 5 windows of 60 s | 1.456 s | 4 | beta.774 |
| After ADR-378: rest, five windows of 2 min | 1.053 to 1.104 s | 0 | TASK-3920 |
| After ADR-378: uploads of 60 kB one after another, five runs of 10 min | 1.62 to 1.85 s | 83 to 102 per run | TASK-3920 |
| After ADR-378: the same with 20 settings saves and an update, three runs | 2.07 to 2.43 s | 66 to 84 per run | beta.1042, 1043 and 1044 |
| Start of the unit, several builds from beta.709 to beta.823 | 4.8 to 5.9 s | 1 or 2 per start | TASK-3618 |

The gap during the start is a separate case. It is the rest of `setup()` after the first frame: nothing calls the engine until `setup()` has ended (reading of 2026-12-23 for TASK-3618). Robert accepted one gap of at most 7 s there on that day. An engine task that is started early could shorten it, because it would run next to `setup()`. That is an expectation from reading, not a measurement, and it needs a check of what the engine uses before `setup()` has ended.

**What these numbers do not say**

- **The number of stalls says less than the length of the gaps.** The limit is close to the normal rhythm: on the builds after ADR-378 a frame at rest came up to 1.053 to 1.104 s after the one before, so a delay of 50 to 100 ms already counts as a stall. With a boiler that answers the margin should be about 150 ms (ADR-378), so the count can be lower there. That case was not measured, and the bench will not get a simulator for it (Q51, 2027-01-01).
- **The longest gaps are real delays.** Against the rest value of the same builds, sending was held up for about 0.5 to 0.8 s in the five upload runs and for about 1.0 to 1.4 s in the three runs with settings saves. That is far more than the margin with a boiler too, so a boiler that answers is not expected to make them disappear.
- **The cause is not known** (TASK-3920 AC1). In the beta.774 windows with settings saves the loop gap mark rose from 221 to 595 ms. That points at the loop, but it does not show what held it.
- **There is no number for the relay time.** It needs a thermostat frame, and `max_relay_us` was 0 in every run that recorded it. The counter keeps the longest time only, not a percentile. It will not be measured for this ADR: Robert answered "nee gaan we niet doen" on 2027-01-01 to question Q51, which asked how to measure it (see When to build it).

**Conflict with ADR-242 (Accepted).** ADR-242 says that every OT-Direct state change runs on the loop task, and that a command from SAT, which also runs there, gets `Sent` or `Dropped` back at once. With an engine task the loop task is no longer the writer. Accepting this ADR therefore amends ADR-242; see the Decision.

## Decision

Proposal (Proposed, not accepted; no release is decided): the bus part of the OT engine moves into its own FreeRTOS task, pinned to the core of the OT interrupts, at a priority above the loop task and above the async TCP task. The task is woken by a task notification (frame received, frame sent) and by a short tick for the timeouts, and it does only what must not wait: `otMaster.process()`, `otSlave.process()`, the thermostat relay, the master scheduler and the offline logic. Everything else stays in `loop()` and talks to the task through queues that already exist: the OT frame queue of ADR-123 for frames, and the command ring of ADR-242 for commands. Settings and mode changes keep using the atomic flags of today (`otdModeSettingChanged()`).

**What this amends in ADR-242.** The rule "one writer" stays, but the writer becomes the engine task instead of the loop task. A command of SAT then goes through the ring as well and gets `Queued` instead of `Sent` or `Dropped`. How SAT learns that a command was dropped has to be designed first (Open Questions).

**When to build it.** Robert chose on 2026-12-31 to measure first (Q45, answer "A"). This ADR comes back to him only when the condition in step 4 is proven. The order is:

1. TASK-3920 AC1 shows what holds up the sending, with the longest loop gap and the longest OpenTherm gap taken in the same run.
2. If one call holds the loop, shorten or move that call first (alternative E). It is a smaller change.
3. The upload test is repeated on the bench, without a boiler.
4. This ADR is built only if the loop is shown to be the cause and gaps above 1.15 s remain after step 2, or if different calls cause them one after another.

**What changed on 2027-01-01.** The order of Q45 also had the upload test with a boiler simulator and a thermostat simulator. Robert dropped that part (Q51: "nee gaan we niet doen"). The bench gets no simulator, and the relay time is not measured at a tester either. This has two results:

- **The test without a boiler is the harder one for the time limit.** A frame may start about 116 ms late there and about 150 ms late with a boiler that answers (reading for TASK-3920, not measured). So no gap above 1.15 s without a boiler most likely means none with a boiler too; the work of handling the answers is not in that reading, and damaged answers during an upload stay unmeasured. The other way round is not certain: a frame that is between 116 and 150 ms late breaks the limit on the bench only. Before this ADR goes back to Robert, the report therefore says how many of the gaps that remain are more than 150 ms late.
- **The relay time is no proven reason for this ADR.** Only the gaps between frames can decide it. A shorter relay time stays an expectation.

If step 3 shows no gap above 1.15 s, this ADR is rejected or waits. If the delay comes from the flash chip itself, a task of its own does not remove it, because code in flash stands still for every task during an erase or a write.

## Decision Contract

### Must

- Only the OT task calls `process()` of the master and the slave and the relay; other code reads a snapshot taken under a short lock (the ADR-090 pattern), never the live engine state.
- The OT task never waits on a lock that the loop task can hold for long, never calls REST, MQTT, WebSocket, file system or telnet output directly, and never allocates after init; its per-pass budget is bounded (proposal 1 ms, open parameter) so it cannot starve WiFi and the async TCP task on the same core.
- The stack high-water mark and the longest pass of the task are exported on the debug endpoint of TASK-3522.
- Flash and OTA guards stay as today: the engine is skipped while an ESP or PIC flash is active.

### Must Not

- Run the engine on a PIC board (the combo build with a PIC keeps its path unchanged).
- Raise the task above the priority that the WiFi supervisor and the async TCP task need to answer (ADR-300, ADR-330): the priority value is an open parameter to be read from the build, not guessed.
- Claim a gain without the longest gap and the stalls of TASK-3522 before and after, on the same bench set-up.
- Claim a shorter relay time as a fact: it is not measured (Q51).
- Compare a run without a boiler with a run with a boiler that answers: the gap at rest differs.

### Exceptions

- None.

### Verification

- The gap: 10 minutes of uploads one after another, on the bench without a boiler, give no gap above 1.15 s; the old build gives them. Falsified if a gap above 1.15 s remains.
- The relay time (thermostat stop bit to boiler start bit) is not verified: the bench has no thermostat and no boiler, and gets no simulator (Q51). Whether the 7 ms rule is met stays unknown, and that risk is named when this ADR is put to Robert.
- A forced loop stall of 10 s (a prerelease debug command that blocks `loop()`): the longest gap between master frames stays at or below 1150 ms; red on the old build.
- Host test of the notification and command-ring logic (pure functions), red on a lost wake-up, green on the fix.
- Stack and heap: stack high-water mark and free internal RAM before and after, in the build ledger.

## Alternatives Considered

- **A. Only TASK-3521 (remove the network gate), keep the engine in `loop()`.** Cheapest and needed anyway. Done. It fixed the silence without a network, and the gaps under file writes remained.
- **B. Run the engine from an `esp_timer` callback.** The `esp_timer` task has no core affinity of its own (`CONFIG_ESP_TIMER_TASK_AFFINITY 0x0`) and shares its queue with other timers; the callback context is not ours to size. Rejected: no control of priority and latency.
- **C. Move the OT engine and interrupts to core 0.** Core 0 carries WiFi and lwIP, which mask interrupts for longer, the opposite of the goal. Rejected.
- **D. Raise the priority of the loop task.** The loop task runs everything, so a higher priority would starve the async TCP task and WiFi callbacks. Rejected: wrong granularity.
- **E. Shorten or move the call that holds the loop.** The smallest change, and it keeps ADR-242 as it is. It fixes one cause and not the next one. Goes first when TASK-3920 finds a single cause.
- **F. Do nothing.** Possible if no gap above 1.15 s remains after alternative E.

## Consequences

**Positive:**

- The time between frames and the relay time no longer depend on what `loop()` is doing; the 7 ms gateway rule becomes reachable. For the relay time this is an expectation; it is not measured.
- The engine is a unit that can be measured and tested on its own.

**Negative:**

- About 4 to 8 KB of internal RAM for the stack on a board without PSRAM (estimate from the existing tasks, to be measured).
- Concurrency risk in `OTDirect.ino`, whose state today has one writer, the loop task (ADR-242), and is read by REST, MQTT and SAT; every such access needs a snapshot or a lock. This is the main cost and the reason the order of work puts measurement first.
- A busy engine at a high priority can delay WiFi and the async TCP task; bounded by the per-pass budget, to be proven under load.
- A cache-disabled window (a file system write) still delays a non-IRAM-safe interrupt, whatever task runs; ADR-355 takes the bits of a frame out of that window, but not the start of the next frame.

## Open Questions

- [ ] What holds up the sending: the loop, the file system lock or the flash chip (TASK-3920 AC1).
- [x] How large the gaps are with a boiler that answers, and how long the relay time is with a thermostat. Not answered, and no longer asked: both need a simulator on the bench, and Robert dropped that on 2027-01-01 ("Q51: nee gaan we niet doen", Discord direct message 1588478950055616704, his answer to question Q51, message 1588319083940683947).
- [ ] How SAT learns that a command was dropped when it no longer gets the answer at once (ADR-242).
- [ ] Priority of the OT task. Read from the build: the async TCP task runs at 10 (`platformio.ini:86`) and the PIC serial task at 1 (`OTGW-Core.ino:959`). The value for WiFi was not read.
- [ ] Core of the OT receive interrupt: confirm in the IDF source that it is core 1, then pin the task to the same core.
- [ ] Per-pass budget (proposal 1 ms) and tick (proposal 5 ms to 10 ms).
- [x] Which measurement replaces the histogram of TASK-3522. On 2026-12-18, about 02:20, Robert chose "Nog niet, eerst histogram (Recommended)" (relayed by the coordinator). That histogram stays empty on a line that sends with RMT. Closed by Robert on 2026-12-31 with "A" (Discord direct message 1588298559621693523, his answer to question Q45, message 1588278089530482720): the longest gap, the number of stalls and the relay time replace it. TASK-3920 finds the cause first. After that came the measurement with a boiler simulator and a thermostat simulator, and a single call that holds up the sending is fixed first. The measurement with the simulators, and with it the relay time, was dropped on 2027-01-01 (the question above).
- [x] Release. On 2026-12-20 Robert chose 2.1.0 (TASK-3619: "En route 38: dan voor 2.1.0.", read there as route 3, this ADR). The answer "A" of 2026-12-31 changes that: the task of its own is probably not in the first 2.1.0 beta. No release is set for it. He has not accepted the decision itself.

## Related Decisions

- **ADR-123**: the concurrency model; this ADR would add one pinned task for the OT-Direct bus next to the PIC task.
- **ADR-242**: one writer for the OT-Direct state; amended when this ADR is accepted (the engine task becomes the writer).
- **ADR-376**: the switch from master to gateway mode at the first thermostat frame; it supersedes ADR-241. The switch moves into the task, its rules do not change.
- **ADR-378**: one frame per second as master, which sets the margin of 150 ms.
- **ADR-300 and ADR-330**: the engine must not starve REST admission or the WiFi supervisor.
- **ADR-355**: the hardware times the bits inside a frame; this ADR is about the time between frames.
- **ADR-356**: the stall fail-safe needs a supervisor context that does not run in the loop.

## References

- `src/OTGW-firmware/OTGW-firmware.ino:1130-1175`, `src/OTGW-firmware/OTDirect.ino:2851-3022` (`loopOTDirect()`), `src/OTGW-firmware/OTGW-Core.ino:944`, `platformio.ini:60-71` (origin/dev dbfc8b4c3).
- OpenTherm specification v4.2, `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`, p.26-27.
- Source analysis (local file, not in the repository): `OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md`, improvement 3 and section d.
- Numbers: `OTGW-field-data/_builds/2.0.0-beta.774+32c9fd5.md` (line 60), `2.0.0-beta.1042+754da91.md` (line 49), `OTGW-field-data/bench-unit2/ram/rc5/ctrl.json` (local files).
- Tasks: TASK-3521, TASK-3522, TASK-3619 (the build), TASK-3920 (the gaps).
- Review status (2026-12-18): author read only, no second reader. A full independent read happens when Robert chooses this ADR for a release. Text brought up to date on 2026-12-31 and on 2027-01-01 (Q51), also author read only.
