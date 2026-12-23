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

On the OTGW32 the ESP32-S3 is the gateway: there is no PIC, so the OT engine (`loopOTDirect()`, the master scheduler, the thermostat relay and the answers held for the thermostat) runs inside the Arduino `loop()` task. Facts at origin/dev dbfc8b4c3, read and not run:

- `loopOTDirect()` is called from `doBackgroundTasks()` on the loop task (`OTGW-firmware.ino:1150`). So the pace of the whole OT conversation is the pace of `loop()`: MQTT, telnet, SAT, the file system status and everything else share that turn. The bench unit .76 on beta.642 showed a loop gap watermark of 580 ms (OT timing analysis of 2026-12-17, section e, telnet banner "maxLoopGap 580 ms").
- Both OT interrupts (the GPTimer alarm of the TX and the GPIO edge interrupt of the RX) are most likely on core 1, next to the loop task and the async TCP task (`-DCONFIG_ASYNC_TCP_RUNNING_CORE=1`, `platformio.ini:71`); WiFi and the lwIP task run on core 0. The core of the OT interrupts follows from where they are registered and is assumed from IDF behaviour, not verified in the IDF source.
- The OpenTherm specification v4.2 asks a gateway to pass a message within 7 ms (p.27, 4.3.2) and the master to communicate at least every 1 s plus 15 % (p.26-27). The relay today is paced by the loop, not by those numbers; the library holds a slave answer for at least 50 ms (`RESPONSE_TIME`, `OpenTherm.cpp:531`), which keeps the thermostat answer inside its 20 to 400 ms window but does not meet the 7 ms rule. Whether a real boiler or thermostat complains is not known.
- There is precedent for a pinned task: the PIC serial task (`startPICSerialTask()`, `OTGW-Core.ino:944`, stack 4096, priority 1, ADR-123), `fsWriter` (stack 5120) and the telemetry task. The OTGW32 has no PSRAM, so a new task stack comes from internal RAM.

TASK-3521 removes the network gate in front of `loopOTDirect()`. That fixes a silence of about 60 s on WiFi loss, but not a loop that is slow for another reason (a long file system call, an MQTT publish, a REST burst).

## State on 2026-12-21

Facts read at origin/dev a9a32daff, not run. TASK-3521 landed: `runOTDirectEngine()` (`OTGW-firmware.ino:1211`) runs inside the network branch (`:1267`) and in the new no-network branch (`:1293`, guarded by `!isFlashing()`), so the silence of about 60 s on WiFi loss named above is fixed. TASK-3618 (non-blocking WiFi boot) and TASK-3617 (MQTT, WebSocket and webhook stop at once when the link drops) also landed. TASK-3522 (counters and the baseline histogram) is still To Do, so the gate "if the numbers say the loop is the limiter" is not met and this ADR stays Proposed. TASK-3619 (route 3, this ADR) exists for 2.1.0. TASK-3620 (IRAM TX edge, GPTimer priority 3) changes the timing baseline that TASK-3522 will measure; take the baseline on a build that includes it.


## Decision

Proposal (Proposed, not accepted; no release is decided): the bus part of the OT engine moves into its own FreeRTOS task, pinned to the core of the OT interrupts, at a priority above the loop task and above the async TCP task. The task is woken by a task notification from the OT interrupts (frame received, frame sent, timeout) and by a short tick, and it does only what must not wait: `otMaster.process()`, `otSlave.process()`, the thermostat relay, the master scheduler and the offline logic. Everything else stays in `loop()` and talks to the task through the queues that already exist (the OT frame queue of ADR-123) and a small command ring with its own lock. Settings and mode changes keep using the atomic flags of today (`otdModeSettingChanged()`).

The order of work is: TASK-3521 (no network gate), then TASK-3522 (counters, so the relay latency becomes a number), then this ADR if the numbers say the loop is the limiter.

## Decision Contract

### Must

- Only the OT task calls `process()` of the master and the slave and the relay; other code reads a snapshot taken under a short lock (the ADR-090 pattern), never the live engine state.
- The OT task never waits on a lock that the loop task can hold for long, never calls REST, MQTT, WebSocket, file system or telnet output directly, and never allocates after init; its per-pass budget is bounded (proposal 1 ms, open parameter) so it cannot starve WiFi and the async TCP task on the same core.
- The stack high-water mark and the longest pass of the task are exported on the debug endpoint of TASK-3522.
- Flash and OTA guards stay as today: the engine is skipped while an ESP or PIC flash is active.

### Must Not

- Run the engine on a PIC board (the combo build with a PIC keeps its path unchanged).
- Raise the task above the priority that the WiFi supervisor and the async TCP task need to answer (ADR-300, ADR-330): the priority value is an open parameter to be read from the build, not guessed.
- Claim a latency gain without the measured histogram of TASK-3522 before and after.

### Exceptions

- None.

### Verification

- TASK-3522 counters: relay latency (thermostat stop bit to boiler start bit) p99 below 7 ms under the b642 poller load; falsified if p99 stays above 7 ms in a loaded run.
- A forced loop stall of 10 s (a prerelease debug command that blocks `loop()`): the longest gap between master frames stays at or below 1150 ms; red on the old build.
- Host test of the notification and command-ring logic (pure functions), red on a lost wake-up, green on the fix.
- Stack and heap: stack high-water mark and free internal RAM before and after, in the build ledger.

## Alternatives Considered

- **A. Only TASK-3521 (remove the network gate), keep the engine in `loop()`.** Cheapest and needed anyway. Rejected as the whole answer only if the TASK-3522 numbers show the loop pace limits the relay; until then it is the right first step, and this ADR stays a proposal.
- **B. Run the engine from an `esp_timer` callback.** The `esp_timer` task has no core affinity of its own (`CONFIG_ESP_TIMER_TASK_AFFINITY 0x0`) and shares its queue with other timers; the callback context is not ours to size. Rejected: no control of priority and latency.
- **C. Move the OT engine and interrupts to core 0.** Core 0 carries WiFi and lwIP, which mask interrupts for longer, the opposite of the goal. Rejected.
- **D. Raise the priority of the loop task.** The loop task runs everything, so a higher priority would starve the async TCP task and WiFi callbacks. Rejected: wrong granularity.

## Consequences

**Positive:**

- The master communication interval and the relay latency no longer depend on what `loop()` is doing; the 7 ms gateway rule becomes reachable.
- The engine is a unit that can be measured and tested on its own.

**Negative:**

- About 4 to 8 KB of internal RAM for the stack on a board without PSRAM (estimate from the existing tasks, to be measured).
- Concurrency risk in a file of about 5000 lines (`OTDirect.ino`) whose state is today used by REST, MQTT and SAT from the loop thread; every such access needs a snapshot or a lock. This is the main cost and the reason the order of work puts measurement first.
- A busy engine at a high priority can delay WiFi and the async TCP task; bounded by the per-pass budget, to be proven under load.
- A cache-disabled window (a file system write) still delays a non-IRAM-safe interrupt, whatever task runs; that is the subject of the RMT proposal (ADR-355), not of this one.

## Open Questions

- [ ] Priority of the OT task against the async TCP task and WiFi (read the values from the build, then choose).
- [ ] Core of the OT interrupts: confirm in the IDF source that they are on core 1, then pin the task to the same core.
- [ ] Per-pass budget (proposal 1 ms) and tick (proposal 5 ms to 10 ms).
- [ ] Whether to start only after TASK-3521 and the TASK-3522 baseline (recommended) or earlier.
- [ ] Waits for the TASK-3522 histogram baseline: Robert (interactive in the command line session, about 02:20 on 2026-12-18, relayed by the coordinator) chose "Nog niet, eerst histogram (Recommended)". The ADR stays Proposed until the histogram shows whether the loop or the interrupt limits the timing.
- [ ] Release: not decided (Robert, 2026-12-18: no release decision for these proposals).

## Related Decisions

- **ADR-123**: the concurrency model; this ADR would add one pinned task for the OT-Direct bus next to the PIC task.
- **ADR-241**: the master mode relay of thermostat writes; the relay moves into the task, its rules do not change.
- **ADR-300 and ADR-330**: the engine must not starve REST admission or the WiFi supervisor.
- **ADR-355**: hardware-generated TX frames; independent, both attack OT timing from different sides.
- **ADR-356**: the stall fail-safe needs a supervisor context that does not run in the loop.

## References

- `src/OTGW-firmware/OTGW-firmware.ino:1130-1175`, `src/OTGW-firmware/OTDirect.ino:2851-3022` (`loopOTDirect()`), `src/OTGW-firmware/OTGW-Core.ino:944`, `platformio.ini:60-71` (origin/dev dbfc8b4c3).
- OpenTherm specification v4.2, `docs/opentherm specification/OpenTherm-Protocol-Specification-v4.2.md`, p.26-27.
- Source analysis (local file, not in the repository): `OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md`, improvement 3 and section d.
- Tasks: TASK-3521, TASK-3522.
- Review status (2026-12-18): author read only, no second reader. A full independent read happens when Robert chooses this ADR for a release.
