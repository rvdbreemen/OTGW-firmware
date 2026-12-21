---
id: TASK-3522
title: >-
  OT-Direct: built-in OT timing histogram, frame-gap and stall counters on a
  prerelease-only debug endpoint (so the bench can measure OpenTherm timing
  without an outside instrument)
status: To Do
assignee: []
created_date: '2026-12-17T23:05:49Z'
updated_date: '2026-12-21T09:20:52Z'
labels:
  - enhancement
  - opentherm
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1444000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
We cannot measure OpenTherm timing on our own bench; the only numbers come from the PIC firmware author's Test 2 (OTGW32 with WiFi: std dev 25.9 us, periods 865 to 1159 us, 26 failed of 54648; a PIC OTGW: std 4.5 us, 986 to 1005 us). The TX edges are written by a GPTimer alarm interrupt (OpenTherm.cpp:198-228) that calls flash-resident digitalWrite(), so edge time is the alarm time plus interrupt latency. This task adds a measuring tool, no behaviour change: in the TX interrupt read the timer count at entry and record lateness = now minus alarm in a 32 bin histogram (10 us bins plus the maximum), and count frames, the longest gap between master frames, the longest relay latency (thermostat stop bit to boiler start bit) and stall events; expose them on a prerelease-only debug endpoint and on the telnet status line. Expected cost: about 200 bytes of RAM and a few instructions per edge. Source: improvement 6 of the OT timing analysis (OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md, local file). It also makes TASK-3521 measurable without a second OTGW. Honest limit, to be written in the endpoint doc: it measures interrupt entry, not the line (output stage and rise time are not in it), shares the clock of the unit under test, so it is a relative tool; absolute claims need a logic analyzer or the PIC diagnostic.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The endpoint exists only in prerelease builds (compiled out or refusing in a stable build, shown by a build or test) and returns the lateness histogram (32 bins of 10 us plus maximum), frame count, longest gap between master frames, longest relay latency and the stall count, as JSON built without ArduinoJson (ADR-146)
- [ ] #2 Cost measured and recorded in the build ledger: RAM bytes added (expected about 200), interrupt cycles added per edge, flash bytes added; the interrupt code stays IRAM resident, no floating point, no logging and no allocation inside the interrupt
- [ ] #3 The endpoint answer is small enough for the REST admission rule (ADR-300) and does not raise the unit's own load: 60 minutes of the b642 poller recipe with the endpoint polled once a second shows no new 503 pattern compared with the same run without it (numbers named)
- [ ] #4 Baseline run recorded on beta.642 or later on an OTGW32: 60 minutes under the b642 poller load, histogram p50, p99 and maximum lateness, longest gap and longest relay latency, in the build ledger; the result is compared with the 130 to 160 us tail seen by the PIC author's instrument: if our histogram shows no tail while his does, the delay lies outside the interrupt (output path) and that is written down
- [ ] #5 A host test of the bin and counter arithmetic (pure functions: bin index, maximum, wrap of the timer count) is red on a wrong binning and green on the right one
- [ ] #6 The telnet status line shows the maximum gap and the stall count; the limits of the tool (interrupt entry only, same clock, relative) are written in the endpoint's doc comment and in the task notes
- [ ] #7 Hardware capture of the TX pin (Robert 2026-12-21, interactive 10:20, on the proposal to add it: 'Neem het advies over.'): an RMT RX channel on the OT TX pad timestamps the edges of every Nth master frame in hardware (resolution 0.25 us or finer) and feeds a second histogram of the mid-bit period (900 to 1150 us window, 10 us bins, min, max, sum and sum of squares for the std dev, out-of-window count); it works unchanged for the GPTimer path and for the RMT TX path, so builds with library 51aa68e, e150abf and -DOPENTHERM_TX_RMT are measured the same way; prerelease only, no allocation per frame, RX path of the OT engine untouched
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related: TASK-3521. Source analysis: improvement 6 of OTGW-field-data/_comms/ot_timing_analysis_2026-12-17.md (local). Later improvements that need this tool first: IRAM register-direct TX edge write, RMT TX (Proposed ADR to follow), OT task (Proposed ADR to follow). No release decision for those.

OT-Thing comparison (2026-12-20, read in this session; Robert asked for it to be noted here). Conclusion: the OTGW32 runs the same OT timing mechanism as OT-Thing, so the jitter gap (25.9 vs 12.4 us, the PIC firmware author's Test 2) does not come from the way frames are sent. The baseline and ablation runs of this task should test the hypotheses below.

Same: library = Phunkafizer/opentherm_library 720cee9 (OT-Thing upstream other-projects/OT-Thing-Phunkafizer/Firmware/lib/opentherm_library); our submodule src/libraries/OpenTherm is 720cee9 plus one commit 51aa68e (micros wrap, stuck TX_DATA, isReady after 2^31 us; nothing in the ISR timing path). TX: GPTimer 1 MHz, auto-reload alarm every 500 us, onTxTimer (IRAM) writes the next of 68 half bits (OpenTherm.cpp:53-104, 197-258). RX: GPIO CHANGE interrupt, micros() timestamps. Both call begin() from setup(), so both ISRs live on core 1 (OT-Thing otcontrol.cpp:278-279 via main.cpp:347; ours OTDirect.ino:1529, 1540). No own OT task in either; async_tcp on core 1 in both (CONFIG_ASYNC_TCP_RUNNING_CORE=1). Unknown: the library commit tjfs built (the OTGW32 snapshot's lib folder is an empty submodule).

Shared weak spot: onTxTimer is IRAM but calls setActiveState/setIdleState = digitalWrite (flash); the GPTimer ISR is not IRAM-safe (sdkconfig has CONFIG_GPTIMER_ISR_HANDLER_IN_IRAM only), so every flash write stalls the TX edges in both firmwares, and every portENTER_CRITICAL on core 1 (heap lock in malloc/free and heap walks) masks the OT interrupts.

Differences = hypotheses to measure: (H1) more work on core 1. Ours: loopTask (doBackgroundTasks: MQTT pump, SAT, telnet, OLED, heap walks per publish and per REST request, restAPI.ino:109-110), async_tcp, plus own tasks pinned to APP_CPU_NUM by platformTaskCreatePinned(): webhook (prio 1, also the weather fetch with HTTPClient, webhook.ino:339), remote telemetry (prio 1, RemoteTelemetryDevice.h:1392), picSerial (PIC boards only, OTGW-Core.ino:946). Core 0: WiFi, lwIP, NimBLE, fswriter (TASK-1989). OT-Thing core 1: loopTask (portal, MQTT, otcontrol, sensors, display) and async_tcp only, and its loop sleeps 1 ms per pass (hwYield vTaskDelay(1), otcontrol.cpp:369-372). Cheap ablation: move webhook and telemetry to core 0 (platformTaskCreatePinnedCore, PLATFORM_CORE_PROTOCOL) for one run.

(H2) GPIO ISR service flag: OT-Thing installs it with ESP_INTR_FLAG_IRAM before otcontrol.begin() (OT-Thing main.cpp:315); we install it with ARDUINO_ISR_FLAG (platform_esp32.h:1358) = 0 because CONFIG_ARDUINO_ISR_IRAM is off (esp32-hal.h:48-54), so our RX interrupt is disabled during flash windows and theirs is not. This affects receive, not the TX bit time that was measured; their handler calls non-IRAM digitalRead/micros/LED write in those windows, which looks like a crash risk rather than a gain (inference, not tested). (H3) framework: ours pinned pioarduino 55.03.35 (Arduino 3.3.5, IDF 5.5.1); OT-Thing builds against a floating 'stable', the version tjfs used is unknown (ask tjfs together with the binary and whether MQTT and web UI were active).

Correction and addition (2026-12-20, same session). (1) H1: on the OTGW32 the remote telemetry task stays dormant without the user-consent flag (no PSRAM), so on that board the extra core-1 task is mainly the webhook task. PSRAM bus contention does not apply to the OTGW32 (no PSRAM); it can on a Classic S3 with PSRAM. (2) H4, instruction cache: the Arduino libs set CONFIG_ESP32S3_INSTRUCTION_CACHE_SIZE 0x4000 (16 KB). onTxTimer calls digitalWrite, which is in flash (ARDUINO_ISR_ATTR is empty because CONFIG_ARDUINO_ISR_IRAM is off, esp32-hal-gpio.c:168), so under load each edge can take an I-cache miss; our image (about 2.3 MB) evicts more than OT-Thing's. That spreads all edges by a few us, while masking produces a tail: the histogram should separate the two. (3) H2 detail: with ESP_INTR_FLAG_IRAM the Arduino attachInterrupt path still runs flash code during a cache-off window (__onPinInterrupt esp32-hal-gpio.c:198, digitalRead :185, micros esp32-hal-misc.c:204), so copying OT-Thing's flag alone risks a 'cache disabled' panic on an RX edge during a flash write.

Part of epic TASK-3622 (bench handover, 2026-12-20): its plan gives the bench order and the builds to use for this task.

Architect note 2026-12-21 on ADR-355 and ADR-354: TASK-3620 (IRAM TX edge, GPTimer priority 3, library e150abf) landed before this baseline. Take the baseline on a build that includes 3620, and say in the ledger which build it is, so the ADR-355 spike gate (RMT only if the tail remains) and the ADR-354 gate (OT task only if the loop is the limiter) read the same numbers. TASK-3521 landed (runOTDirectEngine, OTGW-firmware.ino:1211, :1267, :1293).

2026-12-21 10:20 (laptop clock), Robert interactive: (1) flashing and bench runs go to otgw-bench-tester of the OTGW team; (2) hardware capture added as AC7; (3) run length: 'Neem het advies over.' = 10 min per run, 3 runs per build, one 60 min run on the winner. Why AC7: the ISR lateness histogram of AC1 has no meaning on the RMT TX path (no interrupt per edge), so without a capture outside the transmit path there is no number to compare RMT with. Limits: measures the pad, not the line behind the output stage; same clock as the unit, so relative; a glitch at the GPIO to RMT pad switch still needs a scope. Not verified yet: that an RMT RX channel can read a pad that the GPTimer path drives as plain GPIO output and that RMT TX drives through the GPIO matrix (expected: input enable on the same pad), and the RAM cost of one RX channel.
<!-- SECTION:NOTES:END -->
