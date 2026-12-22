---
id: TASK-3622
title: >-
  Epic: OpenTherm continuity without network and OT-Direct TX timing, bench
  handover (TASK-3521, 3617, 3618, 3522, 3620, 3621)
status: To Do
assignee: []
created_date: '2026-12-20T20:19:00Z'
updated_date: '2026-12-22T12:10:17Z'
labels:
  - epic
  - opentherm
  - network
  - performance
milestone: 2.1.0
dependencies:
  - TASK-3521
  - TASK-3617
  - TASK-3618
  - TASK-3522
  - TASK-3620
  - TASK-3621
priority: high
ordinal: 3615000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Handover epic. Collects the work started in the cloud session of 2026-12-20 (PR #735, branch claude/gallant-allen-euv97y) so a bench session can run it step by step once an OTGW32 bench unit is free. Goal, in Robert's words (2026-12-20): "Het hele doel was dat de OT engine blijft werken onafhankelijk van wifi beschikbaarheid." Second goal: bring the OT-Direct TX timing at least to the level of OT-Thing on the same hardware.

## Child tasks

| Task | What | State at handover | Milestone |
|---|---|---|---|
| TASK-3521 | OT engine runs when the network is down (loopOTDirect() out of the isNetworkUp() gate) | code + host test done (2269806, beta.687); bench AC1-3, AC5, AC6, field AC8 open | 2.0.0 |
| TASK-3617 | MQTT, WebSocket and webhook stop at once on link loss and stay silent in the AP fallback (isUplinkUp()) | code + host test done (be0e0c7 beta.688, 6a93964 beta.689); bench AC5, AC6 open | 2.0.0 |
| TASK-3618 | Non-blocking boot: no WiFi wait in setup(), non-blocking WiFiManager portal without timeout (route 1) | code + host tests done (97dccba, beta.690); bench AC1-5 open | 2.0.0 |
| TASK-3522 | Built-in OT timing histogram, frame gap and stall counters (prerelease debug endpoint) | To Do, needs implementing first: it is the measuring tool for most bench steps | 2.0.0 |
| TASK-3620 | OpenTherm library: TX edge written from IRAM, GPTimer interrupt priority 3 | library e150abf + pointer 3ec374d (beta.691); AC1, AC5 done; bench AC2-4 open | 2.0.0 |
| TASK-3621 | Heap walks out of the hot paths (one cached largest-free-block value, sampled in an OT frame gap) | To Do, nothing implemented | 2.0.0 |
| TASK-3619 | OT engine in its own FreeRTOS task (route 3, ADR-354, scenario 2) | To Do, decision depends on the measurements below; not a dependency of this epic | 2.1.0 |

## Why: the facts this rests on

1. Spec: a master sends a frame at least every 1 s (+15 %, so 1150 ms); a line that stays low for 5 s or more reads as a heat demand in the safety logic (OpenTherm v4.2 p.24, p.26-27). Before TASK-3521 the OT-Direct engine stopped for about 60 s after a WiFi loss (gate in doBackgroundTasks(), OTGW-firmware.ino), and with wifinoportal until WiFi came back.
2. Boot (read in code, TASK-3618 notes): startWiFi() ran before initOTDirect() and blocked 120 s on an unreachable saved network, and with no credentials ran WiFiManager's blocking portal for 240 s followed by a restart, in a loop. Host test red on the old code: 'startWiFi() blocked setup() 120 s', 'RESTART at 247 s, WiFi: config portal timeout'.
3. Heap: without an uplink the MQTT outbox and the WebSocket queues kept filling (espMqttClient with UseInternalTask::NO, pumped only behind the gate). Robert, 2026-12-20: "Zodra netwerk weggevallen is moeten de MQTT send en websocket niet langer gevuld worden. Die drukt op heap en dat heb je onvoldoende." and "Alleen in een echte verbinding via wifi of ethernet mag je data zenden."
4. TX timing, measured by the PIC firmware author with hardware capture (std dev of the TX bit time): our firmware 25.9 us with WiFi (26 failed samples), 20.2 us without; OT-Thing 12.4 / 12.3 us (0 failed); PIC OTGW 4.5 us. No measurement on our own bench yet.
5. OT-Thing comparison (TASK-3522 notes, read in code): same library (Phunkafizer/opentherm_library 720cee9; our submodule is that plus 51aa68e, then e150abf), same mechanism (GPTimer 1 MHz, alarm every 500 us, 68 half bits from the interrupt; RX on a GPIO CHANGE interrupt), same core (both call begin() from setup(), so the interrupts live on core 1), no own OT task, async_tcp on core 1 in both. So the difference is not the mechanism but what surrounds it.
6. Hypotheses for the difference (TASK-3522 notes): H1 more work on core 1 (our webhook task, a heavier loop, heap walks; on the OTGW32 the telemetry task is dormant without consent); H2 the GPIO ISR service flag (OT-Thing ESP_INTR_FLAG_IRAM, ours 0; affects RX only, and copying it alone risks a cache-disabled panic because the Arduino wrapper __onPinInterrupt, digitalRead and micros are flash code here: esp32-hal-gpio.c:198, :185, esp32-hal-misc.c:204); H3 framework version (ours pinned pioarduino 55.03.35, Arduino 3.3.5, IDF 5.5.1; OT-Thing floating 'stable', version tjfs used unknown); H4 the 16 KB instruction cache (CONFIG_ESP32S3_INSTRUCTION_CACHE_SIZE 0x4000) with a TX interrupt that called flash code per edge.
7. Disassembly (TASK-3620 AC1): before, onTxTimer called __digitalWrite (0x42097360) and micros (0x420951cc) in flash on every edge; after e150abf every per-edge call stays in IRAM (0x4037xxxx). Only gptimer_stop at the frame end, after the last edge, is still flash.
8. Heap walks (TASK-3621): platformMaxFreeBlock() = heap_caps_get_largest_free_block(), understood to walk all heap blocks under the heap lock (a critical section masking the OT interrupts on that core; not verifiable in the precompiled libs). Called per REST request (admission and stream presize), per MQTT pacer step and at 1 Hz, all on core 1. The per-message gates canPublishMQTT/canSendWebSocket/getHeapHealth read only the O(1) free heap.
9. Shared weak spot left after TASK-3620: the GPTimer interrupt is not IRAM-safe (sdkconfig has CONFIG_GPTIMER_ISR_HANDLER_IN_IRAM only), so a flash write still stalls the TX edges, and every critical section on core 1 still masks it (up to level 3).

## Research sources

- OT timing analysis "OTGW32 OpenTherm timing: drie scenario's" (coordinator, 2026-12-20, pasted in the session; based on #core-dev-talk and OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md, local): scenario 1 measure and remove masking, scenario 2 isolate core 1 (ADR-354), scenario 3 RMT TX and bypass relay (ADR-355, ADR-356, spike lane/poc-rmt-spike).
- Reference code: other-projects/OT-Thing-OTGW32 (the OTGW32 port; its lib folder is an empty submodule) and other-projects/OT-Thing-Phunkafizer/Firmware/lib/opentherm_library (720cee9). Key lines: OpenTherm.cpp begin 53-125, onTxTimer 197-227, sendFrame 229-258; OT-Thing main.cpp:315 (gpio_install_isr_service with ESP_INTR_FLAG_IRAM), :347; otcontrol.cpp:278-279, :369-387.
- Our code: OTDirect.ino:101-102 (ISRs), :1529, :1540 (begin), loopOTDirect() :2923; platform_esp32.h:1358 (ISR service flag); webhook.ino:339 (core 1 task); restAPI.ino:104-110 and webServerCompat.h:758 (heap walks); MQTTstuff.ino:2180-2183 (pacer).
- Robert's decisions in this session (2026-12-20, interactive): route 1 for 2.0.0 and route 3 for 2.1.0 ("Route 1 en dan testen. Als dat werkt dan is dat voor 2.0.0. En route 38: dan voor 2.1.0", read as route 3); TASK-3620 "ja voer je voorstel uit."; gitlink override "Je mag bewust de gitlink-hook;bump en test overrullen. Je mag de firmware pointer zetten."; TASK-3621 "maak voor de heap-walk-optimalisatie een aparte taak aan."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every child task listed in the description is Done with its own evidence, or carries a waiver in Robert's words; TASK-3619 is decided (start in 2.1.0 or drop) on the step 3 to 5 measurements
- [ ] #2 Steps 1 to 5 of the plan are run on an OTGW32 bench unit by the bench-tester, each result with a build ledger line naming the build (githash), the run count, the spread and the limiter
- [ ] #3 The step 6 decision (RMT, IRAM-safe GPTimer, core isolation or framework question) is put to Robert as one question with options, consequences and a recommendation, and his answer is recorded here
- [ ] #4 The OpenTherm library branch claude/tx-isr-iram-priority (e150abf) is merged in rvdbreemen/opentherm_library or the firmware pointer points at a commit on its default branch
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Bench runbook. Do the steps in order; each ends in a checkable state (directive "sequence verifiable units"). Before every measurement write down which result changes the decision and the noise floor; after it, name the limiter and rule out bench artefacts (telnet debug flags, replay, loopback). One build ledger per build (scripts/buildledger.py); a result without a ledger line is no evidence.

Step 0. Prepare (no bench needed)
- Builds: the zips of this session lived in an ephemeral cloud container and are gone. Rebuild with ./build.sh from the commits: OLD baseline = origin/dev before 2269806 (beta.686 or earlier, no TASK-3521); A = 97dccba (beta.690: TASK-3521, 3617, 3618, without 3620); B = 3ec374d or later on the branch (beta.691: plus TASK-3620). The OpenTherm pointer of B is e150abf on rvdbreemen/opentherm_library branch claude/tx-isr-iram-priority: keep that branch until it is merged there.
- Implement TASK-3522 (histogram, frame gap, stall counters) on top of B. Most steps below need it; without it, use the USB serial frame log or an external monitor on the boiler line and name the method.
- Optional in the same build: the measuring part of TASK-3621 (duration and calls per second of platformMaxFreeBlock(), prerelease only).
- Save /api/v2/settings before any filesystem write on the bench unit.

Step 1. Continuity, RED on OLD (bench-tester)
- TASK-3521 AC1: AP and uplink off for 120 s, longest master frame gap (expected about 60 s).
- TASK-3618 AC1: boot with the saved AP off, time from boot to the first master frame (expected 120 s or more).
- Boot without credentials: portal blocks and the unit restarts after about 240 s (control for TASK-3618 AC3).

Step 2. Continuity, GREEN on A (or B)
- TASK-3521 AC2 (gap 1150 ms or less in the 120 s run), AC3 (same with wifinoportal), AC5 (10 min off: heap and largest block flat, loop gap under 1000 ms), AC6 (engine stops while flashing, PIC path untouched).
- TASK-3617 AC5 (WiFi off 120 s with MQTT, open UI and a webhook: no outbox growth, no WS sends, no webhook; clean reconnect and webhook converges) and AC6 (AP fallback: no broker connect, no publish, no WS, no webhook).
- TASK-3618 AC2 (first master frame within 10 s, no gap above 1150 ms in 180 s, AP fallback after about 60 s, rejoin), AC3 (no credentials: engine within 10 s, portal on its own AP, no restart after 240 s, a saved configuration joins), AC4 (normal boot unchanged, services up), AC5 (wifinoportal and the ADR-211 supervisor-restart boot). Also check the OLED config screen and that mDNS and NTP come back after an offline setup(); and port 80 while the portal runs (the portal's server holds it, ours binds after the restart).

Step 3. TX timing baseline on A (without TASK-3620)
- TASK-3522 AC3 and AC4: 60 min under the b642 poller load, histogram p50, p99, max lateness, longest gap, longest relay latency; 3 runs; compare with the 130 to 160 us tail of the PIC author's instrument.
- Ablation, one load off at a time, 3 runs each: MQTT, web UI, telnet debug, SAT; then the webhook task moved to core 0 (platformTaskCreatePinnedCore, PLATFORM_CORE_PROTOCOL) as a test build (H1).
- Decision rule (timing analysis): an intervention counts only when the median std dev (or p99) over 3 runs moves more than the spread between those runs.

Step 4. TASK-3620 on B against A
- AC2: gptimer_new_timer at priority 3 succeeds (log), valid boiler responses. AC3: frame unchanged on the wire (capture or frame log). AC4: TX timing before (A) and after (B), 3 runs each, same rule. Expectation (not proven): the cache miss per edge is gone, so the spread falls towards or below OT-Thing; the flash-write stalls stay.

Step 5. TASK-3621
- Measure walk duration and calls per second (AC1) and decide with those numbers. If worth it: cache plus sampler in the OT frame gap, behaviour kept (503 under memory pressure, pacer holds), bench before and after (AC5).

Step 6. Decide the next structural step (Robert)
- Tail remains at flash writes: speed up scenario 3 (RMT TX, ADR-355 spike to the bench) or make the GPTimer interrupt IRAM-safe (CONFIG_GPTIMER_ISR_IRAM_SAFE needs custom_sdkconfig, a framework hybrid build).
- App work on core 1 proven as the cause and not removable: scenario 2 / TASK-3619 (2.1.0).
- Nothing improves by removing load: cause in cache or framework; then ask tjfs for the binary and framework version (posting in #core-dev-talk needs Robert's yes).

Step 7. Field
- TASK-3521 AC8: after the beta that carries it, one WiFi-loss event on an OT-Direct unit shows no master frame gap above 1150 ms, or Robert records a waiver.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
